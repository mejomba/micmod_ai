"""Read-only, bounded sales-line report using the Phase 12A evidence loader."""
from io import BytesIO

from django import forms
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook

from factor.models import FactorItem
from factor.services.supply_schedule_read import load_supply_lines
from factor.supply_schedule_views import STATUS, REASONS
from .forecast_presentation import display_date, label
from .scheduling_center_sales import visible_invoices, customer_condition, customer_owner_condition
from .scheduling_center_render import render_centre

MAX_CANDIDATES = 500
FACETS = {
    'all': ('همه','All'), 'incomplete': ('کامل تأمین نشده','Not fully supplied'),
    'ready': ('تأمین کامل','Fully supplied'), 'partial': ('تأمین جزئی','Partially supplied'),
    'unready': ('بدون مقدار تأییدشده','No confirmed supply'),
    'review': ('نیازمند بررسی','Needs review'),
}
HEADERS = (
    ('فاکتور (شناسه پرتال)','Invoice (portal ID)'), ('ردیف','Line'),
    ('مشتری','Customer'), ('SKU / پارت نامبر','SKU / part number'),
    ('تعداد موردنیاز','Required'), ('تأمین تأییدشده','Confirmed supply'),
    ('باقی‌مانده','Remaining'), ('بدون تاریخ معتبر','Unknown quantity'),
    ('اولین آمادگی','First availability'), ('تاریخ بخش بعدی','Next supply date'),
    ('مقدار بخش بعدی','Next supply quantity'), ('تکمیل تأمین','Complete supply'),
    ('وضعیت','Status'), ('دلیل','Reason'),
)


def can_view_invoice_centre(user):
    return bool(user.is_authenticated and user.is_active and
                user.has_perm('workflow.view_workflowforecast') and
                (user.has_perm('factor.view_factor') or user.has_perm('factor.change_factor')))


class InvoiceFilters(forms.Form):
    customer = forms.CharField(required=False,max_length=150)
    factor_id = forms.IntegerField(required=False,min_value=1,max_value=9223372036854775807)
    sales_creator = forms.CharField(required=False,max_length=150)
    customer_owner = forms.CharField(required=False,max_length=150)
    search = forms.CharField(required=False,max_length=150)
    sku = forms.CharField(required=False,max_length=100)
    category = forms.CharField(required=False,max_length=100)

    def __init__(self,data,fa):
        super().__init__(data)
        labels = {
            'customer': ('نام یا شناسه سپیداری مشتری','Customer name or Sepidar party ID'),
            'factor_id': ('شناسه پرتال فاکتور','Invoice portal ID'),
            'sales_creator': ('نام کاربری ایجادکننده سند فروش','Sales document creator username'),
            'customer_owner': ('مسئول فعلی گروه مشتری (نام کاربری)','Current customer-group owner (username)'),
            'search': ('SKU یا پارت نامبر','SKU or part number'),
            'sku': ('SKU دقیق','Exact SKU'),
            'category': ('گروه خرید کالا','Item purchase group'),
            'facet': ('وضعیت تأمین','Supply status'),
        }
        self.fields['facet'] = forms.ChoiceField(required=False,choices=[
            (key,label(FACETS,key,fa)) for key in FACETS])
        for key,field in self.fields.items():
            if key in ('customer','sku','factor_id'):
                field.widget.attrs.update({'data-sc-lookup':key,'autocomplete':'off'})
            field.label = label(labels,key,fa)
            field.widget.attrs['class'] = 'form-control form-control-sm'


def candidate_lines(user, filters):
    invoices = visible_invoices(user).filter(sepidar_id__isnull=True)
    if filters.get('factor_id'):
        invoices = invoices.filter(pk=filters['factor_id'])
    if filters.get('customer'):
        invoices = invoices.filter(customer_condition(filters['customer'],invoice=True))
    if filters.get('sales_creator'):
        invoices = invoices.filter(creator_user__username__icontains=filters['sales_creator'])
    if filters.get('customer_owner'):
        invoices = invoices.filter(customer_owner_condition(filters['customer_owner'],invoice=True))
    lines = FactorItem.objects.filter(is_deleted=False,
        factor_id__in=invoices.order_by().values('pk'))
    if filters.get('search'):
        term = filters['search']
        lines = lines.filter(Q(goods_code__sku__icontains=term) |
                             Q(goods_code__part_number__icontains=term))
    if filters.get('sku'):
        lines = lines.filter(goods_code__sku__iexact=filters['sku'])
    if filters.get('category'):
        lines = lines.filter(goods_code__purchase_group__title__icontains=filters['category'])
    return lines.select_related('factor__customer_party_id','factor__q__customer_party_id',
                                'goods_code').order_by('factor_id','pk')


def coverage_key(result):
    if result is None or result.status == 'discrepancy':
        return 'review'
    if result.status == 'ready':
        return 'ready'
    return 'partial' if result.confirmed else 'unready'


def line_values(line, entry, fa):
    result = entry['result']
    key = coverage_key(result)
    trusted = result is not None and key != 'review'
    customer = line.factor.customer_party_id or (
        line.factor.q.customer_party_id if line.factor.q_id else None)
    item = line.goods_code
    reason = entry['reason']
    return [
        line.factor_id, line.pk, customer.title if customer else '—',
        ' / '.join(str(x) for x in (item.sku,item.part_number) if x) if item else '—',
        result.required if result else None, result.confirmed if trusted else None,
        result.remaining if trusted else None, result.unknown if trusted else None,
        display_date(result.first_available,fa) if trusted else '—',
        display_date(result.next_date,fa) if trusted else '—',
        result.next_quantity if trusted and result.next_date else None,
        display_date(result.complete_date,fa) if trusted else '—',
        label(STATUS,result.status,fa) if result else label(FACETS,'review',fa),
        label(REASONS,reason,fa) if reason else (
            label(STATUS,'discrepancy',fa) if key == 'review' else '—'),
    ]


def presentation_row(line,entry,fa):
    return dict(cells=line_values(line,entry,fa),
        url=reverse('factor:factor.view' if not line.factor.is_safe else 'factor:safe.factor.view',
                    args=[line.factor_id]))


def export_rows(headers, rows, fa):
    wb = Workbook()
    sheet = wb.active
    sheet.title = 'Invoice supply'
    sheet.sheet_view.rightToLeft = fa
    sheet.append(headers)
    for row in rows:
        sheet.append(row['cells'])
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value,str):
                cell.data_type = 's'
    sheet.freeze_panes = 'A2'
    sheet.auto_filter.ref = sheet.dimensions
    data = BytesIO()
    wb.save(data)
    response = HttpResponse(data.getvalue(),content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="invoice-supply-centre.xlsx"'
    return response


def invoice_centre(request, fa, tabs):
    if not can_view_invoice_centre(request.user):
        raise PermissionDenied
    data = request.GET.copy()
    data.pop('_fragment',None)
    data.setdefault('facet','all')
    form = InvoiceFilters(data,fa)
    ctx = dict(fa=fa,kind='invoice',tabs=tabs,form=form,filter_fields=[
        field for field in form if field.name!='facet'],limit=MAX_CANDIDATES)

    def render_page(status=200):
        return render_centre(request,'invoice_center',ctx,status=status)

    if not form.is_valid():
        return render_page(400)
    filters = form.cleaned_data
    # Never evaluate every invoice in the database. Reject an overly broad
    # query rather than silently computing incorrect counts or exporting a subset.
    lines = list(candidate_lines(request.user,filters)[:MAX_CANDIDATES+1])
    if len(lines)>MAX_CANDIDATES:
        ctx['too_many'] = True
        return render_page(400)
    projected = load_supply_lines(lines,request.user,today=timezone.localdate())
    counts = dict.fromkeys(FACETS,0)
    rows = []
    facet = filters.get('facet') or 'all'
    for line in lines:
        entry = projected[line.pk]
        key = coverage_key(entry['result'])
        counts['all'] += 1
        counts[key] += 1
        if key != 'ready':
            counts['incomplete'] += 1
        if facet in ('all',key) or (facet=='incomplete' and key!='ready'):
            rows.append((line,entry))
    headers = [pair[0 if fa else 1] for pair in HEADERS]
    if request.GET.get('export')=='xlsx':
        return export_rows(headers,(presentation_row(line,entry,fa) for line,entry in rows),fa)
    params = data.copy()
    params['kind'] = 'invoice'
    params['lang'] = 'fa' if fa else 'en'
    for key in ('page','export'):
        params.pop(key,None)
    cards = []
    for key in FACETS:
        card_params = params.copy()
        card_params['facet'] = key
        cards.append(dict(title=label(FACETS,key,fa),count=counts[key],
                          active=key==facet,query=card_params.urlencode()))
    export = params.copy()
    export['export'] = 'xlsx'
    page = Paginator(rows,50).get_page(request.GET.get('page'))
    # Coverage is still computed over every bounded candidate for exact
    # counts. Format dates, labels and links only for the visible HTML page.
    page.object_list = [presentation_row(line,entry,fa) for line,entry in page.object_list]
    ctx.update(has_results=True,headers=headers,cards=cards,
        page=page,
        query=params.urlencode(),export_query=export.urlencode())
    return render_page()

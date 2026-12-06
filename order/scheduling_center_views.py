"""Scheduling centre HTML and bounded Excel export share one filtered queryset."""
from io import BytesIO

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from .forecast_presentation import is_farsi, display_date, display_datetime, stage_label, label, METHODS
from .milestone_history import choices
from .order_schedule_overview import STATUS, SOURCE
from .scheduling_center import (annotated_queryset, selected_queryset,
    summary, dates_and_flags, FACETS, SORTS)

from .scheduling_center_invoice import invoice_centre
from .scheduling_center_lookup import lookup_response, LOOKUPS
from .scheduling_center_render import render_centre
from .scheduling_center_performance import CountedPaginator, report_rows
from .scheduling_center_saved import allowed_kinds, apply_saved, InvalidSavedView
from .scheduling_center_trade import TRADE_VIEWS, CAPACITY_COLUMNS, capacity_values
from .scheduling_center_receipts import RECEIPT_COLUMNS, receipt_values
from .scheduling_center_management import (VIEWS as MANAGEMENT_VIEWS, MANAGEMENT_COLUMNS, STAGE_COLUMNS,
    STAGE_VIEWS, StageLimit, milestone_columns, stage_diagnostics, management_values,
    STAGE_SUMMARY_HEADERS, stage_summary)

MAX_EXPORT = 10000
COLUMNS = {
    'document': ('سند','Document'), 'sku': ('کد کالا / پارت نامبر','SKU / part number'),
    'stage': ('مرحله فعلی','Current stage'), 'assignee': ('مسئول فعلی','Current assignee'),
    'supplier': ('تأمین‌کننده','Supplier'), 'customers': ('مشتریان مرتبط مجاز','Permitted related customers'),
    'lifecycle_state': ('وضعیت عملیاتی سفارش','Order lifecycle'), 'transport': ('روش حمل','Transport'),
    'initial': ('پیش‌بینی اولیه','Initial forecast'), 'calculated': ('محاسباتی','Calculated'),
    'declared': ('اعلامی','Declared'), 'effective': ('تاریخ مؤثر معتبر','Valid effective date'),
    'actual': ('واقعی','Actual'), 'source': ('منبع','Source'), 'status': ('وضعیت','Status'),
    'variance': ('انحراف (روز)','Variance (days)'), 'distance': ('فاصله تا موعد (روز)','Days until due'),
    'updated': ('آخرین محاسبه','Last calculated'), 'revision': ('نسخه پیش‌بینی / سیاست','Forecast / policy revision'),
    'queue': ('به‌روزرسانی','Refresh'),
    'order_qty': ('تعداد نهایی سفارش','Final order quantity'),
    'gio_qty': ('تعداد ثبت‌شده GIO','Active GIO quantity'),
    'packed_qty': ('تعداد ثبت‌شده پکینگ','Active Packing quantity'),
    'gio_capacity': ('ظرفیت GIO اکنون','GIO capacity now'),
    'packing_capacity': ('ظرفیت پکینگ اکنون','Packing capacity now'),
    'packing_remaining': ('باقی‌مانده پکینگ','Remaining Packing quantity'),
    'gio_remaining': ('باقی‌مانده GIO','Remaining GIO quantity'),
    'receipt_snapshot_received': ('رسید مرکزی (مقدار ذخیره‌شده)','Central received (snapshot qty)'),
    'receipt_snapshot_remaining': ('باقی‌مانده رسید (مقدار ذخیره‌شده)','Remaining receipt (snapshot qty)'),
    'receipt_snapshot_at': ('زمان ثبت Snapshot رسید','Receipt snapshot recorded at'),
    'allocation_check': ('کنترل تخصیص','Allocation check'),
    'trade_date': ('تاریخ مبنای نمای آتی','Upcoming view date'),
    'declaration_gap': ('اختلاف اعلامی − محاسباتی (روز)','Declared − calculated (days)'),
    'diagnostic_reason': ('دلیل نیاز به بررسی','Review reason'),
    'stage_entered': ('ورود واقعی به مرحله','Actual stage entry'),
    'stage_days': ('حضور در مرحله (روز تقویمی)','Stage age (calendar days)'),
    'stage_standard': ('مدت استاندارد سیاست','Policy standard duration'),
    'stage_due': ('موعد استاندارد مرحله','Standard stage due date'),
    'stage_excess': ('فاصله از موعد استاندارد (روز)','Days past standard due'),
    'stage_review': ('وضعیت استاندارد مرحله','Stage standard review'),
}
ORDER_ONLY = {'sku','supplier','customers','lifecycle_state',*CAPACITY_COLUMNS,*RECEIPT_COLUMNS}
DEFAULTS = ('document','sku','stage','assignee','transport','initial','effective','actual','status','variance','distance','queue')
FACET_LABELS = {
    'all': ('همه','All'), 'actual': ('واقعی','Actual'), 'within3': ('تا ۳ روز آینده','Within 3 days'),
    'within7': ('تا ۷ روز آینده','Within 7 days'), 'overdue': ('گذشته از موعد','Overdue'),
    'slipped': ('عقب‌تر از پیش‌بینی اولیه','Slipped vs initial'), 'unknown': ('نامشخص / نیازمند بررسی','Unknown / review'),
    'queued': ('در صف به‌روزرسانی','Refresh pending'),
}
SORT_LABELS = {'date':('نزدیک‌ترین تاریخ','Earliest date'),'date_desc':('دورترین تاریخ','Latest date'),
    'variance':('بیشترین انحراف','Largest variance'),'document':('شماره سند','Document'),
    'updated':('آخرین محاسبه','Last calculated'),'stage_age':('بیشترین مدت حضور در مرحله','Longest stage age')}
TITLES = {
    'kind':('نوع سند','Document type'), 'milestone':('نقطه عطف','Milestone'),
    'search':('شماره سند / کالا','Document / item'), 'stage':('مرحله (نام ثبت‌شده)','Stage (stored name)'),
    'assignee':('نام کاربری مسئول','Assignee username'), 'supplier':('تأمین‌کننده','Supplier'),
    'brand':('برند','Brand'), 'trade_user':('کارشناس بازرگانی','Trade username'),
    'transport':('روش حمل','Transport'), 'status':('وضعیت پیش‌بینی ذخیره‌شده','Stored forecast status'),
    'source':('منبع تاریخ','Date source'), 'date_from':('از تاریخ مؤثر (میلادی)','Effective date from'),
    'date_to':('تا تاریخ مؤثر (میلادی)','Effective date to'), 'sort':('ترتیب','Sort'),
    'columns':('ستون‌ها','Columns'), 'facet':('گروه آماری','Summary filter'),
    'customer':('نام یا شناسه سپیداری مشتری','Customer name or Sepidar party ID'),
    'factor_id':('شناسه پرتال فاکتور','Invoice portal ID'),
    'quotation_id':('شناسه پرتال پیش‌فاکتور','Quotation portal ID'),
    'sales_creator':('نام کاربری ایجادکننده سند فروش','Sales document creator username'),
    'customer_owner':('مسئول فعلی گروه مشتری (نام کاربری)','Current customer-group owner (username)'),
    'gio_id':('شناسه پرتال GIO','GIO portal ID'), 'packing_id':('شناسه پرتال پکینگ','Packing portal ID'),
    'lifecycle':('وضعیت عملیاتی سفارش','Order lifecycle'),
    'workload_scope':('دامنه داشبورد','Dashboard scope'),
    'sku':('SKU دقیق','Exact SKU'), 'category':('گروه خرید کالا','Item purchase group'),
    'trade_view':('نمای بازرگانی','Trade view'),
    'management_view':('نمای مدیریتی','Management view'),
}
KINDS = {'order':('سفارش‌ها','Orders'),'packing':('پکینگ‌ها','Packings'),'invoice':('تأمین فاکتورها','Invoice supply')}


def column_labels(kind,fa):
    result = {key:label(COLUMNS,key,fa) for key in COLUMNS if kind=='order' or key not in ORDER_ONLY}
    result.update(milestone_columns(kind,fa))
    return result


def pairs(mapping, fa):
    return [(key,label(mapping,key,fa)) for key in mapping]


class CenterFilters(forms.Form):
    search = forms.CharField(required=False,max_length=150)
    stage = forms.CharField(required=False,max_length=100)
    assignee = forms.CharField(required=False,max_length=150)
    supplier = forms.CharField(required=False,max_length=100)
    brand = forms.CharField(required=False,max_length=100)
    trade_user = forms.CharField(required=False,max_length=150)
    customer = forms.CharField(required=False,max_length=150)
    factor_id = forms.IntegerField(required=False,min_value=1,max_value=9223372036854775807)
    quotation_id = forms.IntegerField(required=False,min_value=1,max_value=9223372036854775807)
    sales_creator = forms.CharField(required=False,max_length=150)
    customer_owner = forms.CharField(required=False,max_length=150)
    gio_id = forms.IntegerField(required=False,min_value=1,max_value=9223372036854775807)
    packing_id = forms.IntegerField(required=False,min_value=1,max_value=9223372036854775807)
    sku = forms.CharField(required=False,max_length=100)
    category = forms.CharField(required=False,max_length=100)
    date_from = forms.DateField(required=False,input_formats=['%Y-%m-%d'],widget=forms.DateInput(attrs={'type':'date'}))
    date_to = forms.DateField(required=False,input_formats=['%Y-%m-%d'],widget=forms.DateInput(attrs={'type':'date'}))

    def __init__(self, data, kind, fa):
        super().__init__(data)
        if kind != 'order':
            for key in ('supplier','brand','trade_user','customer','factor_id','quotation_id','sales_creator','customer_owner','gio_id','packing_id','sku','category'):
                del self.fields[key]
        else:
            self.fields['lifecycle'] = forms.ChoiceField(required=False,choices=[('', 'همه غیرلغوشده' if fa else 'All non-cancelled'),
                ('open','باز' if fa else 'Open'),('closed','بسته' if fa else 'Closed'),
                ('cancelled','لغوشده (گزارش تاریخی)' if fa else 'Cancelled (historical review)')])
        for key, options in (('transport',METHODS),('status',STATUS),('source',SOURCE),
                              ('sort',SORT_LABELS),('facet',FACET_LABELS)):
            if key == 'status':
                options = {k:v for k,v in options.items() if k in ('actual','estimated','provisional','declared','incomplete','cancelled','missing')}
            if key == 'source':
                options = {k:v for k,v in options.items() if k != 'none'}
            self.fields[key] = forms.ChoiceField(required=False,choices=[('', '—')]+pairs(options,fa))
        self.fields['workload_scope'] = forms.ChoiceField(required=False,choices=[('', '—'),
            ('active','اسناد فعال (داشبورد)' if fa else 'Active documents (dashboard)'),
            ('forecast','پیش‌بینی معتبر آینده / گذشته (داشبورد)' if fa else 'Valid planned dates (dashboard)')])
        self.fields['trade_view'] = forms.ChoiceField(required=False,
            choices=[('', '—')]+[(key,titles[0 if fa else 1]) for key,titles in TRADE_VIEWS[kind].items()])
        self.fields['management_view'] = forms.ChoiceField(required=False,
            choices=[('', '—')]+pairs(MANAGEMENT_VIEWS,fa))
        self.fields['milestone'] = forms.ChoiceField(required=True,
            choices=[(v['key'],v['title']) for v in choices(kind,fa).values()])
        self.fields['columns'] = forms.MultipleChoiceField(required=False,widget=forms.CheckboxSelectMultiple,
            choices=list(column_labels(kind,fa).items()))
        for key, field in self.fields.items():
            if key in LOOKUPS[kind]:
                field.widget.attrs.update({'data-sc-lookup':key,'autocomplete':'off'})
            field.label = label(TITLES,key,fa)
            if key != 'columns':
                field.widget.attrs['class'] = 'form-select form-select-sm' if isinstance(field.widget,forms.Select) else 'form-control form-control-sm'

    def clean(self):
        data = super().clean()
        if data.get('date_from') and data.get('date_to') and data['date_from'] > data['date_to']:
            raise forms.ValidationError('Invalid date range / بازه تاریخ نامعتبر است')
        if data.get('lifecycle')=='cancelled' and data.get('workload_scope'):
            raise forms.ValidationError('Cancelled review cannot use active dashboard scope / دامنه فعال برای سفارش لغوشده نامعتبر است.')
        if data.get('lifecycle')=='cancelled' and (data.get('trade_view') or data.get('management_view') or
                data.get('sort')=='stage_age' or set(data.get('columns') or ()) & (set(MANAGEMENT_COLUMNS)|set(CAPACITY_COLUMNS)|set(RECEIPT_COLUMNS)|{'trade_date'})):
            raise forms.ValidationError('لغوشده: نماها و ظرفیت عملیاتی قابل انتخاب نیستند. / Cancelled review excludes operational views and capacity/diagnostic columns.')
        return data


def cell_values(obj, kind, fa, today, stage_data=None, columns=()):
    flags = dates_and_flags(obj,today)
    values = {
        'document': obj.document_number or str(obj.pk),
        'sku': ' / '.join(str(v) for v in (getattr(obj,'final_sku',None),getattr(obj,'final_part',None)) if v) or '—',
        'stage': stage_label(obj.last_work_flow.current_state_name if obj.last_work_flow else None,fa),
        'assignee': obj.last_work_flow.to_user.username if obj.last_work_flow and obj.last_work_flow.to_user else '—',
        'supplier': getattr(obj,'supplier_name',None) or '—',
        'transport': label(METHODS,obj.transport,fa),
        'initial': display_date(obj.sc_initial_at,fa) + (' *' if obj.sc_backfill else ''),
        'calculated': display_date(obj.sc_calculated_at,fa), 'declared': display_date(obj.sc_declared_at,fa),
        'effective': display_date(flags['day'],fa), 'actual': display_date(obj.sc_actual_at,fa),
        'source': label(SOURCE,obj.sc_source or 'none',fa),
        'status': label(STATUS,obj.sc_status or 'missing',fa),
        'variance': flags['delta'], 'distance': flags['distance'],
        'updated': display_datetime(obj.sc_recorded_at,fa),
        'revision': ('%s / v%s' % (obj.sc_revision,obj.sc_policy_version)) if obj.sc_revision else '—',
        'queue': label(FACET_LABELS,'queued',fa) if flags['queued'] else '—',
        'trade_date': display_date(getattr(obj,'trade_day',None),fa),
    }
    if kind=='order':
        names = [getattr(obj,'sc_direct_customer',None),getattr(obj,'sc_quote_customer',None)]
        names += (getattr(obj,'sc_invoice_customers',None) or '').split('؛ ')
        values['customers'] = '؛ '.join(dict.fromkeys(name for name in names if name)) or '—'
        if set(columns)&set(RECEIPT_COLUMNS):
            values.update(receipt_values(obj,fa))
        values['lifecycle_state'] = (('لغوشده' if fa else 'Cancelled') if getattr(obj,'sc_cancelled',False) else
            ('بسته' if fa else 'Closed') if getattr(obj,'sc_closed',False) else ('باز' if fa else 'Open'))
    if kind == 'order' and (not columns or set(columns)&set(CAPACITY_COLUMNS)):
        values.update(capacity_values(obj,fa))
    if not columns or any(key in MANAGEMENT_COLUMNS or key.startswith('ms_') for key in columns):
        values.update(management_values(obj,kind,fa,today,stage_data or {},columns))
    return values,flags


def excel_response(qs, columns, kind, fa, today, milestone, trade_view=None, management_view=None, stage_data=None):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Scheduling'
    ws.sheet_view.rightToLeft = fa
    labels = column_labels(kind,fa)
    ws.append([labels[key] for key in columns])
    for cell in ws[1]:
        cell.font = Font(bold=True,color='FFFFFF')
        cell.fill = PatternFill('solid',fgColor='334155')
        cell.alignment = Alignment(horizontal='center')
    selected_ids = []
    # Read at most limit + 1 in the ordered query itself. No separate COUNT
    # or partial workbook if more rows match (including concurrent inserts).
    for index,obj in enumerate(report_rows(qs,kind)[:MAX_EXPORT+1].iterator(chunk_size=300)):
        if index == MAX_EXPORT:
            return HttpResponse('Export limit: 10,000 rows. Narrow the filters. / فیلترها را محدود کنید.',status=400)
        if stage_data:
            selected_ids.append(obj.pk)
        values,_ = cell_values(obj,kind,fa,today,stage_data,columns)
        ws.append([values[key] for key in columns])
        for cell in ws[ws.max_row]:
            if isinstance(cell.value,str):
                # Prevent formula injection from operational free-text fields.
                cell.data_type = 's'
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for i,key in enumerate(columns,1):
        ws.column_dimensions[get_column_letter(i)].width = 28 if key in ('sku','stage','supplier','updated') else 22
    info = wb.create_sheet('Info')
    info.sheet_view.rightToLeft = fa
    info.append(['نقطه عطف' if fa else 'Milestone',choices(kind,fa)[milestone]['title']])
    if trade_view:
        info.append(['نمای بازرگانی' if fa else 'Trade view',TRADE_VIEWS[kind][trade_view][0 if fa else 1]])
    if management_view:
        info.append(['نمای مدیریتی' if fa else 'Management view',label(MANAGEMENT_VIEWS,management_view,fa)])
    if set(columns)&set(STAGE_COLUMNS):
        info.append(['استاندارد مرحله' if fa else 'Stage standard','سیاست نسخه پیش‌بینی و تقویم آن؛ مدت حضور و فاصله از موعد به روز تقویمی. نامشخص یعنی شواهد کافی نیست.' if fa else 'Pinned forecast policy and its calendars; stage age and due-date excess are calendar days. Unknown means insufficient evidence.'])
    info.append(['تاریخ' if fa else 'Date',display_date(today,fa)])
    info.append(['توضیح' if fa else 'Note','پیش‌بینی ذخیره‌شده؛ * = بازسازی اولیه. تاریخ نامعتبر یا در صف پنهان است. موعد تحویل مشتری نیست.' if fa else 'Stored forecasts only. * = backfill. Queued or invalid dates withheld. Not a delivery promise.'])
    if stage_data:
        stages = wb.create_sheet('Stage summary')
        stages.sheet_view.rightToLeft = fa
        stages.append([header[0 if fa else 1] for header in STAGE_SUMMARY_HEADERS])
        for row in stage_summary(stage_data,selected_ids,kind,fa):
            stages.append(row)
        stages.freeze_panes = 'A2'
        stages.auto_filter.ref = stages.dimensions
        for cell in stages[1]:
            cell.font = Font(bold=True,color='FFFFFF')
            cell.fill = PatternFill('solid',fgColor='334155')
            stages.column_dimensions[cell.column_letter].width = 28
    stream = BytesIO()
    wb.save(stream)
    response = HttpResponse(stream.getvalue(),content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="scheduling-center.xlsx"'
    return response


@login_required
@require_GET
@never_cache
def scheduling_center(request):
    kinds = allowed_kinds(request.user)
    if not kinds:
        raise PermissionDenied
    fa = is_farsi(request)
    if 'saved_view' in request.GET:
        # Applying a preference always rechecks ownership, kind and schema.
        # Canonicalize to the normal report query; no stored result or access.
        if set(request.GET)-{'saved_view','lang','_fragment'}:
            return HttpResponse('Invalid saved view request',status=400)
        try:
            canonical = apply_saved(request,kinds,fa)
        except InvalidSavedView:
            return HttpResponse('نمای ذخیره‌شده نیازمند اصلاح است / Saved view requires updating',status=400)
        if request.GET.get('_fragment')!='1':
            return HttpResponseRedirect(reverse('order:scheduling.center')+'?'+canonical.urlencode())
        request.sc_canonical_query = canonical.urlencode()
        canonical['_fragment'] = '1'
        request.GET = canonical
    kind = request.GET.get('kind') or kinds[0]
    if kind not in kinds:
        raise PermissionDenied
    if 'lookup' in request.GET:
        return lookup_response(request,kind)
    if kind == 'invoice':
        tabs = [{'key':k,'title':label(KINDS,k,fa),'active':k==kind} for k in kinds]
        return invoice_centre(request, fa, tabs)
    today = timezone.localdate()
    data = request.GET.copy()
    data.pop('_fragment',None)
    preset = TRADE_VIEWS[kind].get(data.get('trade_view'))
    data.setdefault('milestone',preset[2] if preset else 'complete_receipt')
    data.setdefault('sort','date')
    data.setdefault('facet','all')
    if 'columns' not in data and 'columns_selected' not in data:
        defaults = DEFAULTS + CAPACITY_COLUMNS if preset and kind=='order' else DEFAULTS
        if data.get('management_view') in MANAGEMENT_VIEWS:
            defaults += ('declaration_gap','diagnostic_reason')
            if data.get('management_view') in STAGE_VIEWS:
                defaults += STAGE_COLUMNS
        if data.get('trade_view') in ('gio_near','packing_near','receipt_near'):
            defaults += ('trade_date',)
        data.setlist('columns',[k for k in defaults if kind=='order' or k not in ORDER_ONLY])
    data['columns_selected'] = '1'
    form = CenterFilters(data,kind,fa)
    tabs = [{'key':k,'title':label(KINDS,k,fa),'active':k==kind} for k in kinds]
    ctx = dict(fa=fa,kind=kind,tabs=tabs,form=form,filter_fields=[f for f in form if f.name not in ('columns','facet')])
    if not form.is_valid():
        return render_centre(request,'center',ctx,status=400)
    filters = form.cleaned_data
    milestone = filters['milestone']
    labels = column_labels(kind,fa)
    columns = ['document']+[k for k in labels if k!='document' and k in filters['columns']]
    qs = annotated_queryset(request.user,kind,milestone,filters,today=today)
    try:
        qs,stage_data = stage_diagnostics(qs,kind,filters,timezone.now())
    except StageLimit:
        message = ('برای بررسی مرحله، فیلترها را به حداکثر ۵۰۰ سند محدود کنید.' if fa else 'Narrow filters to at most 500 documents for stage diagnostics.')
        if request.GET.get('export')=='xlsx':
            return HttpResponse(message,status=400)
        ctx['stage_limit'] = message
        return render_centre(request,'center',ctx,status=400)
    selected = selected_queryset(qs,filters,today)
    if request.GET.get('export')=='xlsx':
        return excel_response(selected,columns,kind,fa,today,milestone,filters.get('trade_view'),
                              filters.get('management_view'),stage_data)
    counts = summary(qs,today)
    if stage_data:
        ctx['stage_summary_headers'] = [header[0 if fa else 1] for header in STAGE_SUMMARY_HEADERS]
        ctx['stage_summary_rows'] = stage_summary(stage_data,selected.order_by().values_list('pk',flat=True),kind,fa)
    page = CountedPaginator(report_rows(selected,kind),50,
        total=counts[filters.get('facet') or 'all']).get_page(request.GET.get('page'))
    params = data.copy()
    params['kind'] = kind
    params['lang'] = 'fa' if fa else 'en'
    for k in ('page','export'):
        params.pop(k,None)
    cards = []
    for key in FACETS:
        card_params = params.copy()
        card_params['facet'] = key
        cards.append(dict(key=key,title=label(FACET_LABELS,key,fa),count=counts[key],
                          active=key==(filters.get('facet') or 'all'),query=card_params.urlencode()))
    rows = []
    for obj in page:
        values,flags = cell_values(obj,kind,fa,today,stage_data,columns)
        rows.append(dict(cells=[dict(key=k,value=values[k]) for k in columns], flags=flags,
            document_url=reverse('order:order.view.safe' if kind=='order' else 'order:packing.update',args=[obj.pk]),
            history_url=reverse('scheduling:history',args=[kind,obj.pk])+'?milestone='+milestone))
    sales_shortcuts = []
    if kind == 'order' and filters.get('lifecycle')!='cancelled':
        for key, target, facet, title in (
            ('arrival','first_receipt','within7',('اولین رسید تا ۷ روز','First receipt within 7 days')),
            ('late',milestone,'overdue',('گذشته از موعد نقطه عطف','Selected milestone overdue')),
            ('unknown',milestone,'unknown',('تاریخ نامشخص نقطه عطف','Selected milestone unknown')),
        ):
            shortcut = params.copy()
            shortcut.update({'milestone':target,'facet':facet})
            # QueryDict.update appends, so overwrite explicitly.
            shortcut['milestone'] = target
            shortcut['facet'] = facet
            sales_shortcuts.append(dict(title=title[0 if fa else 1],query=shortcut.urlencode()))
    trade_shortcuts = []
    for key,titles in (TRADE_VIEWS[kind].items() if filters.get('lifecycle')!='cancelled' else ()):
        shortcut = params.copy()
        shortcut['trade_view'] = key
        shortcut['milestone'] = titles[2]
        shortcut['facet'] = 'all'
        shortcut_columns = columns + (list(CAPACITY_COLUMNS) if kind=='order' else [])
        if key in ('gio_near','packing_near','receipt_near'):
            shortcut_columns += ['trade_date']
        shortcut.setlist('columns',list(dict.fromkeys(shortcut_columns)))
        trade_shortcuts.append(dict(title=titles[0 if fa else 1],query=shortcut.urlencode(),
                                    active=key==filters.get('trade_view')))
    clear_trade = params.copy()
    clear_trade.pop('trade_view',None)
    management_shortcuts = []
    for key in (MANAGEMENT_VIEWS if filters.get('lifecycle')!='cancelled' else ()):
        shortcut = params.copy()
        shortcut['management_view'] = key
        shortcut['facet'] = 'all'
        extra = ['diagnostic_reason','declaration_gap']
        if key in STAGE_VIEWS:
            extra += list(STAGE_COLUMNS)
            shortcut['sort'] = 'stage_age'
        shortcut.setlist('columns',list(dict.fromkeys(columns+extra)))
        management_shortcuts.append(dict(title=label(MANAGEMENT_VIEWS,key,fa),query=shortcut.urlencode(),
                                    active=key==filters.get('management_view')))
    clear_management = params.copy()
    clear_management.pop('management_view',None)
    if filters.get('management_view') in STAGE_VIEWS:
        clear_management.setlist('columns',[key for key in columns if key not in STAGE_COLUMNS])
        if filters.get('sort')=='stage_age':
            clear_management['sort']='date'
    export_params = params.copy()
    export_params['export'] = 'xlsx'
    ctx.update(cancelled_review=filters.get('lifecycle')=='cancelled',has_results=True,page=page,rows=rows,headers=[labels[k] for k in columns],cards=cards,
               query=params.urlencode(),export_query=export_params.urlencode(),
               milestone_title=choices(kind,fa)[milestone]['title'],sales_shortcuts=sales_shortcuts,
               trade_shortcuts=trade_shortcuts,clear_trade_query=clear_trade.urlencode(),
               trade_active=filters.get('trade_view'),management_shortcuts=management_shortcuts,
               management_active=filters.get('management_view'),clear_management_query=clear_management.urlencode())
    return render_centre(request,'center',ctx)

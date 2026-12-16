from copy import deepcopy
import re
import datetime
import threading
import time

from django.contrib import messages
from django.core.cache import cache
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.forms import inlineformset_factory
from django.http import JsonResponse, HttpResponse
from django.template.loader import render_to_string
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.utils.html import escape, format_html
from django.views import generic
from django.views.generic import View
from django.contrib.auth.mixins import LoginRequiredMixin
from rest_framework.status import HTTP_403_FORBIDDEN

from accounts.templatetags.accounts_tag import has_one_group
from ajax_datatable.views import AjaxDatatableView

from jalali_date.templatetags.jalali_tags import to_jalali
from django.db.models import IntegerField, F, Q, When, Case, Sum, Value, FloatField, Avg
from django.db.models.functions import Cast, Coalesce

from dw.models import DimOrder
from micmod_base.models import QuotationItem
from sepidar.api_call import SepidarApiCall
from sepidar.models import Item as sepidar_item
from changelog.models import ChangeLog
from micmod_base.base import Currency
from sepidar.models import Item as SepidarItem, Dl
from tools.datatable import CustomAjaxDatatableView
from transportation.models import TradeTransportationMethod
from .forms import PriceInquiryFileCreateForm, PriceInquiryResultCreateForm, SalesPriceInqueryLogForm, \
    InquiryResultForm, PriceInquiryResult2CreateForm, SupplierModelForm, CurrencyAmountForm
from .models import PriceInquiryFile, PriceInquiryResult, SalesPriceInqueryLog, InquiryResult, Supplier, AllowedInquiry, \
    CurrencyAmount
from extra_data.models import Item, PriceSettings, ItemWeight, ItemStockSummary, Customer
from core.views import BaseView, JsonTemplateResponseMixin, Base, CustomAjaxDataTable
from core.unified_filters import FilterAccessError, FilterValidationError
from .unified_sku_filters import MARKER as SKU_FILTER_MARKER, validate_request as validate_sku_request, filtered_queryset as sku_filtered_queryset
from .sku_stock_filters import StockUnavailable
from .unified_sku_filters import validate_draw_window, validate_draw_native
from translator import get_text as _

from tools.utils import show_error, get_tuple_value_list, to_jalali_date, timer
from tools.form_tools import get_choice_field
from .tasks import update_price_list, update_components, db_backup, cleanup_filesystem

from tools.utils import round_price
from dal import autocomplete
from tools.utils import parse_number


class PriceInquiryFileCreateView(LoginRequiredMixin,
                                 BaseView,
                                 ):
    """
    price inquiry file create
    """
    form_struct = {
        'form': PriceInquiryFileCreateForm,
        'childes': [
            {
                'form': inlineformset_factory(
                    PriceInquiryFile,
                    PriceInquiryResult,
                    # form=PriceInquiryResultCreateForm,
                    form=PriceInquiryResult2CreateForm,
                    extra=1,
                    # fields=qi_fields,
                ),
                'childes': [{}]
            },
        ]
    }
    flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'PriceInquiryFileCreateView')
    model = PriceInquiryFile
    has_formset = True
    formset_model = PriceInquiryResult
    extra_formset = 1
    template_name = 'inquiry/price_inquiry_file_update_or_create.html'
    success_message = '%(item)s create'
    related_name_fk = 'inquery_result'
    formset_fk_field = 'price_inquiry_file'

    def get_success_url(self):
        return reverse_lazy('inquiry:price_inquiry_file.view-related', kwargs={'pk': self.object.pk})

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        return kwargs

    def form_valid(self, form):
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return context


class PriceInquiryFileListView(LoginRequiredMixin, generic.ListView):
    """
    price inquiry file list
    """
    model = PriceInquiryFile
    template_name = 'inquiry/price_inquiry_file_list.html'
    context_object_name = 'items'


class PriceInquiryFileRelatedView(LoginRequiredMixin, generic.DetailView):
    """
    price inquiry file view-related
    """
    model = PriceInquiryFile
    context_object_name = 'item'
    template_name = 'inquiry/price_inquiry_file_view_related.html'
    form_class = PriceInquiryFileCreateForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form'] = self.form_class
        if self.request.user.has_perms(('inquiry.view_inquiryresult',)):
            context['related_price_inquiry_files'] = PriceInquiryResult.objects.filter(
                price_inquiry_file=self.kwargs['pk'])
        return context


class PriceInquiryFileUpdateView(LoginRequiredMixin,
                                 BaseView,
                                 ):
    """
    price inquiry file update
    """
    form_struct = {
        'form': PriceInquiryFileCreateForm,
        'childes': [
            {
                'form': inlineformset_factory(
                    PriceInquiryFile,
                    PriceInquiryResult,
                    form=PriceInquiryResultCreateForm,
                    extra=1,
                    # fields=qi_fields,
                ),
                'childes': [{}]
            },
        ]
    }
    flow_config = Base.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'PriceInquiryFileUpdateView')
    has_formset = True
    formset_model = PriceInquiryResult
    model = PriceInquiryFile
    template_name = 'inquiry/price_inquiry_file_update_or_create.html'
    success_message = '%(item)s update'
    context_object_name = 'priceinquiryfile'
    related_name_fk = 'inquery_result'
    formset_fk_field = 'price_inquiry_file'
    wf_to_user_permission = 'inquiry.change_priceinquiryfile'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        """initial work flow form kwargs"""
        return kwargs

    def get_success_url(self):
        return reverse_lazy('inquiry:price_inquiry_file.view-related', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if flow := self.get_flow(context[self.context_object_name]):
            context['flow'] = flow.order_by('-id')

        context['object_logs'] = ChangeLog.get_log(context[self.context_object_name])

        related_obj = context[self.context_object_name].inquery_result.all()

        context['detail_logs'] = []
        for item in related_obj:
            context['detail_logs'].append(ChangeLog.get_log(item))

        return context


class SkuListDataTableView(CustomAjaxDataTable):
    model = Item
    show_date_filters = True
    show_column_filters = True
    title = 'sku_list'
    length_menu = [[10, 25, 50, 100, 500], [10, 25, 50, 100, 500]]
    search_values_separator = '+'
    not_search_values_separator = '|'
    render_row_details_template_name = 'inquiry_detail_on_item_list.html'
    from translator import get_text as _
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'visible': False, "orderable": True},
        {'name': 'sku_int', 'searchable': True, 'visible': True, 'title': _('sku'), 'className': 'py-1 ',
         'defaultContent': '<a href"#">test</a>'},
        {'name': 'part_number', 'visible': True, 'title': f"<div style='width:90px'>{_('part_number')}</div>", 'className': 'py-1 part_number_search'},
        {'name': 'sepidar_qty', 'visible': True, 'title': "<div style='width:100px'>موجودی سپیدار</div>", 'className': 'py-1', 'orderable': False, 'searchable': False},
        {'name': 'free_qty', 'visible': True, 'title': "<div style='width:100px'>موجودی آزاد</div>", 'className': 'py-1', 'orderable': False, 'searchable': False},
        {'name': 'parent', 'visible': True, 'searchable': True, 'lookup_field': '__sku__icontains'},
        {'name': 'brand', 'visible': True, 'title': _('brand'), 'className': 'py-1 ', 'lookup_field': '__title__icontains'},
        {'name': 'sale_group', 'visible': True, 'title': _('group sell'), 'className': 'py-1 sale_group_search', 'lookup_field': '__title__icontains'},
        {'name': 'purchase_group', 'visible': True, 'title': _('group buy'), 'className': 'py-1 purchase_group_search', 'lookup_field': '__title__icontains'},
        {'name': 'package', 'visible': True, 'title': _('package'), 'className': 'py-1 package_search'},
        {'name': 'package2', 'visible': True, 'title': _('package2'), 'className': 'py-1 package_search', 'lookup_field': '__title__icontains'},
        {'name': 'created_date', 'visible': True, },
        {'name': 'sepidar_id_0', 'visible': True, },
        {'name': 'weight', 'title': 'وزن نهایی', 'visible': True, 'searchable': False, 'orderable': False},
        {'name': 'trade_last_weight', 'title': 'وزن بازرگانی', 'visible': True, 'searchable': False, 'orderable': False},
        {'name': 'wh_last_weight', 'title': 'وزن انبار', 'visible': True, 'searchable': False, 'orderable': False},
        # {'name': 'weight_percentage', 'title': 'اختلاف وزن', 'visible': True, 'searchable': False, 'orderable': True},
        # {'name': 'package_weight_avg', 'visible': True, 'title': '<div style="max-width:50px;max-width: 60px;text-wrap: auto;">میانگین وزن پکیج</div>', 'searchable': False, 'orderable': False},
        # {'name': 'package_weight_diff', 'visible': True, 'title': '<div style="max-width: 70px;text-wrap: auto;">اختلاف میانگین پکیج و وزن نهایی</div>', 'searchable': False, 'orderable': False},
        {'name': 'duplicate_item', 'visible': True, 'searchable': False},
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Legacy CEO lookup and package columns mutate this list.
        self.column_defs = deepcopy(self.column_defs)

    @staticmethod
    def _no_store(response):
        add_never_cache_headers(response)
        return response

    def dispatch(self, request, *args, **kwargs):
        # The catalog page already requires login; direct table/row-detail
        # URLs must not bypass that requirement. No new role grants.
        if not (request.user.is_authenticated and request.user.is_active):
            return self._no_store(JsonResponse({"filter_errors": {"_": "forbidden"}}, status=403))
        marked = SKU_FILTER_MARKER in request.POST or SKU_FILTER_MARKER in request.GET
        if marked:
            # ajax-datatable's actual row-details action is "details".
            # Allow only POST draws, never GET, initialize or any action.
            if (request.method != "POST" or SKU_FILTER_MARKER in request.GET
                    or "draw" not in request.POST
                    or any(request.POST.getlist("action")) or any(request.GET.getlist("action"))):
                return self._no_store(JsonResponse({"filter_errors": {"_": "invalid_action"}}, status=400))
        elif (request.GET if request.method == "GET" else request.POST).get("action") == "details":
            data = request.GET if request.method == "GET" else request.POST
            key = self.table_row_id_fieldname
            ids = data.getlist(key)
            if (len(ids) != 1 or not ids[0].isascii() or not ids[0].isdigit()
                    or len(ids[0]) > 19 or not 0 < int(ids[0]) <= 9223372036854775807
                    or not self.model.objects.get_access_object(request.user).filter(pk=int(ids[0])).exists()):
                return self._no_store(JsonResponse({"error": "not_found"}, status=404))
        return self._no_store(super().dispatch(request, *args, **kwargs))

    def get(self, request, *args, **kwargs):
        if SKU_FILTER_MARKER not in request.POST:
            return super().get(request, *args, **kwargs)
        try:
            self._sku_validated_request = (request, validate_sku_request(request.user, request.POST))
            validate_draw_window(request.POST)
            validate_draw_native(request.POST, getattr(self, "column_specs", ()))
        except FilterAccessError:
            return self._no_store(JsonResponse({"filter_errors": {"_": "forbidden"}}, status=403))
        except FilterValidationError as exc:
            raw_draw = request.POST.get("draw", "0")
            draw = int(raw_draw) if raw_draw.isascii() and raw_draw.isdigit() and len(raw_draw) <= 9 else 0
            return self._no_store(JsonResponse({"draw": draw, "recordsTotal": 0, "recordsFiltered": 0,
                                                "data": [], "filter_errors": exc.errors}))
        try:
            response = super().get(request, *args, **kwargs)
        except StockUnavailable as exc:
            raw_draw = request.POST.get("draw", "0")
            draw = int(raw_draw) if raw_draw.isascii() and raw_draw.isdigit() and len(raw_draw) <= 9 else 0
            response = JsonResponse({"draw": draw, "recordsTotal": 0, "recordsFiltered": 0,
                                     "data": [], "filter_errors": exc.errors})
        return self._no_store(response)

    def get_response_metadata(self, qs):
        if SKU_FILTER_MARKER not in self.request.POST:
            return super().get_response_metadata(qs)
        # New conditions are read-only pending independent bulk policy.
        result = {"count": qs.count(), "sku_bulk_available": False}
        user = self.request.user
        if user.is_superuser or user.groups.filter(name="CEO").exists():
            result["avg"] = qs.aggregate(
                sea_avg=Avg(Coalesce('sea_extra_cost_percentage', Value(0.0))),
                kala_avg=Avg(Coalesce('extra_cost_percentage', Value(0.0))),
                air_avg=Avg(Coalesce('air_extra_cost_percentage', Value(0.0))),
                express_avg=Avg(Coalesce('express_extra_cost_percentage', Value(0.0))))
        return result

    def get_initial_order(self, request):
        res = super().get_initial_order(request)
        return []

    def get_initial_queryset(self, request=None):
        if SKU_FILTER_MARKER in self.request.POST:
            try:
                validated = getattr(self, "_sku_validated_request", None)
                mode, raw = (validated[1] if validated and validated[0] is self.request else
                             validate_sku_request(self.request.user, self.request.POST))
            except (FilterAccessError, FilterValidationError):
                return self.model.objects.none()
            self._sku_stock_selection = None
            scope = self.model.objects.get_access_object(self.request.user)
            qs = sku_filtered_queryset(self.request.user, scope, mode, raw,
                                       self._legacy_initial_queryset,
                                       on_stock=lambda selection: setattr(self, "_sku_stock_selection", selection))
            # Legacy weight mode rebuild drops the table annotation.
            if 'sku_int' not in qs.query.annotations:
                qs = qs.annotate(sku_int=Cast('sku', IntegerField()))
            return qs
        import json
        status_array = json.loads(self.request.POST.get('status_array'))
        search_list = []

        qs = self.model.objects.get_access_object(self.request.user)
        qs = qs.filter(*search_list)
        return self._legacy_initial_queryset(self.request.POST.get('q'), qs)

    def _legacy_initial_queryset(self, q, qs):
        # Shared legacy mode/order implementation. The 6D-2 read-only preview
        # validates q before calling this method; the unmarked table retains
        # its existing request contract and all historic modes.
        qs = qs.annotate(sku_int=Cast('sku', IntegerField()))

        if q == 'sales_user':
            qs = qs.filter(creator_user__groups__name=q)
        elif q == 'not_confirm':
            qs = qs.filter(technical_confirm=False)
        elif q == 'weight_percentage':
            self.initial_order = [["id", "des"], ]
            qry = """
            select distinct(WH.sku_id), WH.id, WH.sku_id sku from
	(
	SELECT  "extra_data_itemweight"."id", "extra_data_itemweight"."created_date", "extra_data_itemweight"."last_update_date", "extra_data_itemweight"."is_deleted",
	"extra_data_itemweight"."creator_user_id", "extra_data_itemweight"."editor_user_id", "extra_data_itemweight"."sku_id", "extra_data_itemweight"."weight"
	FROM "extra_data_itemweight" 
	INNER JOIN "auth_user" ON ("extra_data_itemweight"."creator_user_id" = "auth_user"."id") 
	INNER JOIN "auth_user_groups" ON ("auth_user"."id" = "auth_user_groups"."user_id") 
	INNER JOIN "auth_group" ON ("auth_user_groups"."group_id" = "auth_group"."id") 
	WHERE (NOT "extra_data_itemweight"."is_deleted" AND "extra_data_itemweight"."sku_id" in (select id from extra_data_item ) AND "extra_data_itemweight"."creator_user_id" IS NOT NULL AND "auth_group"."name" in ('trade_user', 'trade_admin') ) ORDER BY "extra_data_itemweight"."id" asc
) TRADE,
	(
	SELECT  "extra_data_itemweight"."id", "extra_data_itemweight"."created_date", "extra_data_itemweight"."last_update_date", "extra_data_itemweight"."is_deleted",
	"extra_data_itemweight"."creator_user_id", "extra_data_itemweight"."editor_user_id", "extra_data_itemweight"."sku_id", "extra_data_itemweight"."weight"
	FROM "extra_data_itemweight" 
	INNER JOIN "auth_user" ON ("extra_data_itemweight"."creator_user_id" = "auth_user"."id") 
	INNER JOIN "auth_user_groups" ON ("auth_user"."id" = "auth_user_groups"."user_id") 
	INNER JOIN "auth_group" ON ("auth_user_groups"."group_id" = "auth_group"."id") 
	WHERE (NOT "extra_data_itemweight"."is_deleted" AND "extra_data_itemweight"."sku_id" in (select id from extra_data_item ) AND "extra_data_itemweight"."creator_user_id" IS NOT NULL AND "auth_group"."name" in ('wh_user', 'wh_admin')) ORDER BY "extra_data_itemweight"."id" asc
	) WH
	where TRADE.sku_id=WH.sku_id """

            raw = self.model.objects.raw(qry)
            ids = [x.sku for x in raw]
            qs = qs.filter(id__in=ids)
            qs = sorted(qs, key=lambda x: x.weight_percentage, reverse=True)
            qs = filter(lambda x: x.weight_percentage > 10, qs)
            pk_list = [item.pk for item in qs]
            preserved = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(pk_list)])
            qs = self.model.objects.filter(pk__in=pk_list).order_by(preserved)
        elif q == 'partnumber_diff':
            from sepidar.api_call import SepidarApiCall
            res = SepidarApiCall.get_all_items()
            for page in range(res.get('total_page', 0)):
                res = SepidarApiCall.get_all_items(page)
            pass

        ordered_qs = qs.annotate(total_quantity=Coalesce(Sum('stock_summary__quantity'), Value(0, output_field=FloatField()))).order_by('-total_quantity')

        return ordered_qs

    def get_column_defs(self, request):
        column = super().get_column_defs(request)
        if request.POST.get('q') == 'package_weight_percentage':
            column.append({'name': 'weight_percentage', 'title': 'اختلاف وزن', 'visible': True, 'searchable': False, 'orderable': True}) if {'name': 'weight_percentage', 'title': 'اختلاف وزن', 'visible': True, 'searchable': False, 'orderable': True} not in column else ''
            column.append({'name': 'package_weight_avg', 'visible': True, 'title': '<div style="max-width:50px;max-width: 60px;text-wrap: auto;">میانگین وزن پکیج</div>', 'searchable': False, 'orderable': False}) if {'name': 'package_weight_avg', 'visible': True, 'title': '<div style="max-width:50px;max-width: 60px;text-wrap: auto;">میانگین وزن پکیج</div>', 'searchable': False, 'orderable': False} not in column else ''
            column.append({'name': 'package_weight_diff', 'visible': True, 'title': '<div style="max-width: 70px;text-wrap: auto;">اختلاف میانگین پکیج و وزن نهایی</div>', 'searchable': False, 'orderable': False}) if {'name': 'package_weight_diff', 'visible': True, 'title': '<div style="max-width: 70px;text-wrap: auto;">اختلاف میانگین پکیج و وزن نهایی</div>', 'searchable': False, 'orderable': False} not in column else ''
        else:
            column = column[:18]
        if (request.user.is_superuser or 'total_admin' in request.user.groups.values_list('name', flat=True)) and ('express_extra_cost_percentage' != column[-1].get('name') or 'package_weight_diff' != column[-1].get('name')):
            column.append({'name': 'extra_cost_percentage', 'visible': True}) if {'name': 'extra_cost_percentage', 'visible': True} not in column else ''
            column.append({'name': 'sea_extra_cost_percentage', 'visible': True}) if {'name': 'sea_extra_cost_percentage', 'visible': True} not in column else ''
            column.append({'name': 'air_extra_cost_percentage', 'visible': True}) if {'name': 'air_extra_cost_percentage', 'visible': True} not in column else ''
            column.append({'name': 'express_extra_cost_percentage', 'visible': True}) if {'name': 'express_extra_cost_percentage', 'visible': True} not in column else ''
        elif request.user.is_superuser or 'total_admin' in request.user.groups.values_list('name', flat=True) and 'express_extra_cost_percentage' == column[-1].get('name'):
            pass
        else:
            column = column[:18]

        if request.user.groups.filter(name='CEO').exists():
            for row in self.column_defs:
                if row.get('name') == 'part_number':
                    row.update({'lookup_field': '__icontains'})
                if row.get('name') == 'purchase_group':
                    row.update({'lookup_field': '__title__iexact'})
                if row.get('name') == 'sale_group':
                    row.update({'lookup_field': '__title__iexact'})
                if row.get('name') == 'package':
                    row.update({'lookup_field': '__iexact'})
        return column

    def optimize_queryset(self, qs):
        qs = super().optimize_queryset(qs)
        if SKU_FILTER_MARKER not in self.request.POST:
            return qs
        # The generic optimization only knows the declared column names.
        # The computed sku_int/technical status/HTML also need sku and
        # technical_confirm, and related __str__ reads must not lazy-load
        # a related object per row. Project the actual render dependencies.
        related_fields = ("parent", "brand", "sale_group", "purchase_group", "package2")
        concrete = {field.name for field in self.model._meta.concrete_fields}
        fields = {"id", "sku", "technical_confirm", "part_number", *related_fields}
        fields.update(spec["name"] for spec in self.column_specs if spec["name"] in concrete)
        fields.update(("parent__sku", "brand__title", "sale_group__title",
                       "purchase_group__title", "package2__title"))
        return qs.defer(None).select_related(*related_fields).only(*sorted(fields))

    def prepare_results(self, request, qs):
        if SKU_FILTER_MARKER not in request.POST:
            return super().prepare_results(request, qs)
        from .sku_page_weights import load_page_weights
        objects = list(qs)
        weights = load_page_weights([obj.pk for obj in objects])
        try:
            if objects:
                self._sku_page_content_type_id = self.model.content_type().id
            for obj in objects:
                if obj.pk in weights:
                    obj._sku_page_weights = weights[obj.pk]
            return super().prepare_results(request, objects)
        finally:
            # Only these instances, only during this rendering pass.
            self.__dict__.pop("_sku_page_content_type_id", None)
            for obj in objects:
                obj.__dict__.pop("_sku_page_weights", None)

    def customize_row(self, row, obj):
        if self.request.POST.get('q') == 'package_weight_percentage':
            items = obj.package2.item_set.all() if obj.package2 else []
            weights = [item.weight for item in items if item.weight is not None]
            avg_weight = sum(weights) / len(weights) if weights else 0
            row['package_weight_avg'] = round(avg_weight, 4)
            effective_weight = obj.weight
            if not effective_weight or not avg_weight:
                row['package_weight_diff'] = '-'
            else:
                row['package_weight_diff'] = f'{round(((avg_weight / effective_weight) - 1) * 100, 1)} %'

        row['sku_int'] = format_html('<a class="fw-bold" href="{}">{}</a>',
                                     reverse('extra_data:sku.update', args=(obj.id,)), obj.sku or '_')
        row['technical_confirm'] = f'<b class="text-success" >Yes</b>' if obj.technical_confirm else '<p>No</p>'
        weight_percentage = obj.weight_percentage
        x = 'text-danger' if abs(weight_percentage or 0) >= 20 else ''
        row['weight_percentage'] = f'<b class="{x}">% {weight_percentage}</b>' \
            if weight_percentage else '<p>-</p>'
        content_type_id = getattr(self, "_sku_page_content_type_id", None)
        if content_type_id is None:
            content_type_id = obj.content_type().id
        row['duplicate_item'] = f'<a href="/extra_data/item/create/?object_id={obj.pk}&ctt_id={content_type_id}&request_type=duplicate" class="" target="_blank"><i class="ki-duotone ki-copy fs-2qx"></i></a>'

        sepidar_qty_str, free_qty_str = self.qty_str(obj)
        row['sepidar_qty'] = sepidar_qty_str
        row['free_qty'] = free_qty_str


        # ========================
        # row['sepidar_qty'] = obj.total_quantity
        # row['free_qty'] = 'x'
        # ========================

    def x(self, obj):
        obj.stock_summary.all()
    def qty_str(self, obj):
        selection = getattr(self, "_sku_stock_selection", None)
        if selection is not None:
            rows = selection.rows_by_pk.get(obj.pk)
            if rows is None:
                return 0, 0
            return self._render_stock_rows(
                obj, ((row.name, row.sepidar, row.reserved) for row in rows),
                total_quantity=sum(row.sepidar for row in rows))
        all_stock_quantity = cache.get('all_stock_quantity')
        if not all_stock_quantity:
            print('not in cache...')
            all_stock_quantity = SepidarApiCall.get_stock_quantity_list()
            l = []
            for item, stocks in all_stock_quantity.items():
                for stock, quantity in stocks.items():
                    stock_code = stock.split('__')[0]
                    iss = ItemStockSummary(item_id=item, quantity=quantity, fiscalyearref=settings.SEPIDAR_CONST_DATA['fiscalyearref'], stockref=stock_code)
                    l.append(iss)
            ItemStockSummary.objects.bulk_create(
                l,  # لیست اشیاء
                update_conflicts=True,  # فعال کردن حالت upsert
                update_fields=['quantity'],  # فیلدهایی که در صورت وجود به‌روز شوند
                unique_fields=['item', 'fiscalyearref', 'stockref'],  # فیلد(های) منحصربفرد برای تشخیص رکورد موجود
                batch_size=500
            )

            cache.set('all_stock_quantity', all_stock_quantity, 120)
            print('set in cache...')

        stocks = all_stock_quantity.get(str(obj.sku))
        if not stocks:
            return 0, 0
        def legacy_rows():
            for code_name, sepidar_quantity in stocks.items():
                if sepidar_quantity == 0:
                    continue
                code, name = code_name.split('__')
                yield name, sepidar_quantity, obj.reserved_count_in_portal(code)
        return self._render_stock_rows(obj, legacy_rows())

    def _render_stock_rows(self, obj, rows, total_quantity=None):
        sepidar_qty_str = ''
        free_qty_str = ''
        reserve_detail_btn = ''
        for name, sepidar_quantity, portal_reserve in rows:
            free = sepidar_quantity - portal_reserve

            safe_name = escape(name.replace("انبار", ""))
            sepidar_qty_str += f'{safe_name}: {parse_number(sepidar_quantity):,} <br>'
            free_qty_str += f'{safe_name}: {parse_number(free):,} <br>'

            if portal_reserve:
                reserve_detail_btn = f'''<span class="cursor-pointer" data-sku="{escape(obj.sku)}" onclick="getPortalReserveQuantity(event)" data-bs-toggle="modal" data-bs-target="#id_kt_empty_modal">
                                            <i class="ki-duotone ki-question-2 fs-1 text-primary">
                                             <span class="path1"></span>
                                             <span class="path2"></span>
                                             <span class="path3"></span>
                                            </i>
                                        </span>'''

        free_qty_str += reserve_detail_btn
        total = obj.total_quantity if total_quantity is None else total_quantity
        sepidar_qty_str += f'\n<hr> جمع: {parse_number(total):,}'

        return sepidar_qty_str, free_qty_str


def sku_list(request):
    items = Item.objects.all()
    obj = dict()
    obj['items'] = []
    count = 0
    for item in items:
        item_json = dict()
        item_json['id'] = item.pk
        item_json['part_number'] = item.part_number
        item_json['brand'] = item.brand
        item_json['quality'] = item.quality
        item_json['group_sell'] = item.group_sell
        item_json['group_buy'] = item.group_buy
        item_json['group_customs'] = item.group_customs
        item_json['package'] = item.package

        count += 1

        obj['items'].append(item_json)
    obj['total_count'] = count
    return JsonResponse(obj)


class InquiryResultListView(BaseView):
    model = PriceInquiryResult
    form_class = PriceInquiryResult2CreateForm
    template_name = 'inquiry/inquiry_result_list_or_create.html'

    def get_success_url(self):
        sku = self.request.GET.get('sku')
        path = reverse('inquiry:inquiry_result.list')
        if 'submit/copy' in self.request.POST:
            path += f"?sku={sku if sku else self.object.sku.pk}"
        self.success_url = path
        return path

    def setup(self, request, *args, **kwargs):
        if request.POST.get('obj_pk') and request.POST.get('obj_pk') != 'None':
            kwargs.update({'pk': request.POST.get('obj_pk')})
        if request.GET.get('pk') and not request.POST:
            kwargs.update({'pk': request.GET.get('pk')})
        super().setup(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        object_id = self.request.GET.get('pk')
        obj = PriceInquiryResult.objects.filter(pk=object_id).first()
        if not obj:
            obj = self.model(sku_id=self.request.GET.get('sku'), active=True)
            obj.is_new = True
        obj.user = self.request.user
        if obj:
            if obj.pk:
                if self.request.user.base_group == 'bazar':
                    obj.price_expire_date = obj.price_expire_date or 3
                    obj.currency_type_id = 1
                context.update({
                    'form': self.form_class(instance=obj)
                })
            else:
                if self.request.user.base_group == 'bazar':
                    obj.price_expire_date = 3
                    obj.currency_type_id = 1
                else:
                    obj.currency_type_id = None
                context.update({
                    'form': self.form_class(instance=obj)
                })
        if self.request.GET.get('pk'):
            context['submit_copy'] = False
            context['form'].instance.submit_copy = False
        context['app_name'] = self.request.resolver_match.app_name

        return context

    def post(self, request, *args, **kwargs):
        print('post')
        return super().post(request, *args, **kwargs)

    def get(self, *args, **kwargs):
        return super().get(*args, **kwargs)

    def form_valid(self, form):
        from django.utils import timezone
        qi_id = self.request.GET.get('qi_id')
        submit_for_qi = self.request.POST.get('submit_for_qi')
        last_price = self.object.price if self.object else 0
        res = super().form_valid(form)

        if self.object and last_price and self.object.price != last_price:
            self.object.price_update_date = timezone.now()
            if self.request.user.base_group == 'bazar':
                self.object.goods_market_date = timezone.now()
            self.object.extra_data.request = self.request
            self.object.save()

        if form.cleaned_data['update_price'] and self.object:
            self.object.price_update_date = timezone.now()
            if self.request.user.base_group == 'bazar':
                self.object.goods_market_date = timezone.now()
            self.object.extra_data.request = self.request
            self.object.save()

        if self.object and self.object.item_weight and 'item_weight' in form.changed_data and self.object.sku.weight != self.object.item_weight:
            item_weight = ItemWeight.objects.create(sku=self.object.sku, weight=self.object.item_weight)
            item_weight.extra_data.request = self.request
            item_weight.save()

        """save transportation method for sku, supplier, purchase_group"""
        if self.object.trade_transportation_method_json:
            try:
                if not self.object.sku.trade_transportation_method_json:
                    self.object.sku.trade_transportation_method_json = self.object.trade_transportation_method_json
                    self.object.extra_data.request = self.request
                    self.object.sku.save()
            except Exception as e:
                pass

            try:
                if not self.object.sku.purchase_group.trade_transportation_method_json:
                    """توی صورت جلسه درباره این که روی گروه خرید هم ثبت شود چیزی نبود"""
                    # self.object.sku.purchase_group.trade_transportation_method_json = self.object.trade_transportation_method_json
                    # self.object.sku.purchase_group.extra_data.request = self.request
                    # self.object.sku.purchase_group.save()
            except Exception as e:
                pass

            try:
                if not self.object.supplier.trade_transportation_method_json:
                    self.object.supplier.trade_transportation_method_json = self.object.trade_transportation_method_json
                    self.object.supplier.extra_data.request = self.request
                    self.object.supplier.save()
            except Exception as e:
                pass

        """save quotation_item inquiry result"""
        if submit_for_qi and qi_id:
            qi_obj = QuotationItem.objects.filter(pk=qi_id).first()
            qi_obj.extra_data.request = self.request
            if self.request.user.base_group == 'bazar':
                qi_obj.local_price_inquiry_done = True  # آقای اسدی گفتن وقتی ثبت برای پیش فاکتور رو میزنن لزومی نداره که دوباره برن ذخیره کنن پس خودکار تایید بشه
                qi_obj.bazar_price_code = self.object
                qi_obj.save()
            elif self.request.user.base_group == 'trade':
                # qi_obj.foreign_price_inquiry_done = True  # خانم شیوا ابراهیمی گفتن این مورد رو لازم ندارن و خودشون باید تیک تایید رو بزنن
                qi_obj.trade_price_code = self.object
                qi_obj.save()

            iqr_obj = qi_obj.quotation_item_rel.first()
            iqr_form = InquiryResultForm(self.request.POST, instance=iqr_obj)
            if iqr_form.is_valid():
                iqr_obj = iqr_form.save()
                iqr_obj.quotation_item = qi_obj
                iqr_obj.extra_data.request = self.request
                iqr_obj.save()

        return res


class InquiryResultUpdateView(BaseView):
    model = PriceInquiryResult
    form_class = PriceInquiryResult2CreateForm
    template_name = 'inquiry/inquiry_result_update.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'form': self.form_class(instance=self.object, data={'sku': self.object.sku},
                                    initial={'user': self.request.user})
        })
        context['submit_copy'] = False
        sku = self.object.sku
        # TODO: filter by user type
        qry = f"select * from((select * from(SELECT distinct iw.*FROM public.extra_data_itemweight as iw left join public.auth_user_groups as ug on ug.user_id = iw.creator_user_id left join public.auth_group as g_ on g_.id = ug.group_id where g_.name = 'wh_user' order by iw.id desc) a1) union (select * from(SELECT distinct iw.*FROM public.extra_data_itemweight as iw left join public.auth_user_groups as ug on ug.user_id = iw.creator_user_id left join public.auth_group as g_ on g_.id = ug.group_id where not g_.name = 'wh_user' or g_.name is null order by iw.id desc) a2)) a3 where sku_id = {sku.pk}"
        try:
            context['pre_item_weight'] = ItemWeight.objects.raw(qry)[0]
        except Exception:
            context['pre_item_weight'] = []
        return context

    def get_success_url(self):
        path = reverse('inquiry:inquiry_result.list')
        return path

    def form_valid(self, form):
        from django.utils import timezone
        from extra_data.models import ItemWeight
        if form.cleaned_data['update_price']:
            obj = form.save(commit=False)
            obj.price_update_date = timezone.now()
            obj.extra_data.request = self.request
            obj.save()
        else:
            pass
        res = super().form_valid(form)
        sku = self.object.sku
        item_weight = self.object.item_weight
        if item_weight:
            ItemWeight.objects.create(sku=sku, weight=item_weight)

        return res


class InquiryResultDataTableView(AjaxDatatableView):
    model = PriceInquiryResult
    title = 'inquiry_list'
    initial_order = [["price_update_date", "des"], ]
    length_menu = [[15, 25, 50, 100, 1000], [15, 25, 50, 100, 1000]]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'

    def get_columns(self, fields):
        res = [AjaxDatatableView.render_row_tools_column_def()]
        for field in fields:
            col = dict()
            col['className'] = 'py-3'
            col['lookup_field'] = '__icontains'
            col['defaultContent'] = ''
            col['orderable'] = True
            col['searchable'] = True
            col['name'] = field if isinstance(field, str) else None
            col['visible'] = True
            if isinstance(field, dict):
                for key in field.keys():
                    col[key] = field[key]
            if not col.get('title'):
                col['title'] = _(col.get('name'))
            res.append(col)
        return res

    def get_column_defs(self, request):
        cols = [
            {'name': 'sku', 'lookup_field': '__sku__iexact', 'className': 'sku-search w-15px'},
            {'name': 'price_update_date', 'data': 'price_update_date', 'orderable': True, 'visible': True,
             'className': 'w-10px'},
            {'name': 'editor_user', 'lookup_field': '__username__icontains', 'className': 'w-10px'},
            {'name': 'part_number', 'searchable': True, 'orderable': True, 'lookup_field': '__icontains',
             'className': 'w-20'},
            {'name': 'sku_brand_title', 'title':'برند', 'searchable': True, 'orderable': True, 'lookup_field': '__icontains',
             'className': 'w-20'},
            {'name': 'lead_time', 'searchable': True, 'orderable': True, 'className': 'w-20px'},
            {'name': 'purchase_group', 'searchable': True, 'orderable': True, 'className': 'w-20px'},
            {'name': 'active', 'className': 'w-7px'},
            {'name': 'price', 'className': 'w-15px'},
            {'name': 'currency_type', 'lookup_field': '__title__icontains', 'className': 'w-10px'},
            {'name': 'weight', 'searchable': False, 'className': 'w-10px'},
            {'name': 'id', 'visible': False},
            {'name': 'inquiry_type', 'orderable': True, 'searchable': True, 'visible': True,
             'lookup_field': '__title__icontains', 'className': 'w-10px'},
            'variants_json',
            'description',
            {'name': 'supplier', 'lookup_field': '__title__icontains'},
            {'name': 'qi_count', 'title': 'تعداد در پیش فاکتور', 'searchable': False, 'orderable': False},
            {'name': 'delete', 'title': 'حذف', 'searchable': False, 'orderable': False}
        ]
        if request.user.is_superuser or 'total_admin' in request.user.groups.values_list('name', flat=True):
            cols.append({'name': 'rial_final_price_rendered', 'searchable': False, 'orderable': False})
            cols.append({'name': 'rmb_final_price_rendered', 'searchable': False, 'orderable': False})

        if request.user.base_group == 'trade' or request.user.is_superuser:
            cols.append('trade_transportation_method_json')
        return self.get_columns(cols)

    def get_initial_queryset(self, request=None):
        sku: str = self.request.POST.get('sku')
        try:
            if sku and sku.isdigit():
                sku = int(sku)
            else:
                sku = ''
        except TypeError as e:
            show_error(e, __file__)
        if sku:
            qs = self.model.inquiry_list_datatable(user=self.request.user, param={"sku": sku})
        else:
            qs = self.model.inquiry_list_datatable(user=self.request.user)
        qs = qs.annotate(part_number=F('sku__part_number'), purchase_group=F('sku__purchase_group__title'))
        return qs.order_by('last_update_date')

    def customize_row(self, row, obj):
        if obj.trade_transportation_method_json:
            v = ', '.join(obj.trade_transportation_method_json.keys())
            row['trade_transportation_method_json'] = f"{v}"
            # row['trade_transportation_method_json'] = f"{', '.join(TradeTransportationMethod.objects.filter(pk__in=v).values_list('title', flat=True))}"
        delete_url = reverse('core:delete.confirm')
        row['delete'] = f"""
        <a href="#" onclick="delete_inquiry(event)" target="_blank" class="delete-inquiry-result text-danger tooltip_ py-3" data-url="{delete_url}?model={obj.__class__.__name__}&object_id={obj.pk}&app_label=inquiry" data-bs-toggle="modal" data-bs-target="#id_kt_empty_modal_sm">
                            <span class="tooltiptext">حذف</span>
                            <i class="ki-duotone ki-trash fs-2 text-danger">
                                <span class="path1"></span>
                                <span class="path2"></span>
                                <span class="path3"></span>
                                <span class="path4"></span>
                                <span class="path5"></span>
                            </i>
                        </a>
                        """
        qi = obj.trade_quotation_rel.first() or obj.bazar_quotation_rel.first()
        row['qi_count'] = f"<span class='d-flex flex-column'><span>{qi.quantity} - {qi.quotation.pk}</span>" \
                          f"<hr class='text-muted'><span>تعداد - پیش</span></span>" if qi else '-'
        row['sku'] = '<a class="fw-bold" href="%s">%s</a>' % (
            f"/inquiry/inquiryresult/list/?pk={obj.id}", obj.sku if obj.sku else '_'
        )
        if self.request.user.is_superuser or 'total_admin' in self.request.user.groups.values_list('name', flat=True):
            row['rmb_final_price_rendered'] = obj.rmb_final_price_rendered()
            row['rial_final_price_rendered'] = obj.rial_final_price_rendered()
        if obj.active:
            row['active'] = """<b class="text-success">Yes</b>"""

        if obj.active:
            row['active'] = """<b class="text-success">Yes</b>"""

        html = '<div class="d-flex flex-column">'
        for k, v in obj.variants_json.items() if obj.variants_json else []:
            html += f'''<span class="d-flex justify-content-start">
                            <span class="me-1 px-1">{k}</span>
                            <span>{v}</span>
                        </span>'''
        else:
            html += '</div>'
        row['variants_json'] = html
        row['supplier'] = f'{obj.supplier} {obj.default_if_falsy(obj.supplier.country if obj.supplier else None, "")} {obj.default_if_falsy(obj.supplier.city if obj.supplier else None, "")}'
        row['sku_brand_title'] = obj.sku.brand.title if obj.sku and obj.sku.brand else ''


class InquiryResultSaleView(JsonTemplateResponseMixin, BaseView):
    model = SalesPriceInqueryLog
    form_class = SalesPriceInqueryLogForm
    template_name = 'inquiry/inquiry_result_for_sales.html'

    def get(self, *args, **kwargs):
        return super().get(*args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form'] = self.form_class(initial={'currency': 1, 'request':self.request})
        context['section_id'] = 'inquiry'
        return context


def inquiry_result_sale_ajax(request, *args, **kwargs):
    if not has_one_group(request.user,
                         ["sales_user", "sales_admin", "total_admin", "store_admin", "bazar_user", "bazar_admin",
                          "store_user"]):
        return
    load_sepidar = request.GET.get('load_sepidar')
    dict_ = request.GET or request.POST
    prev_value = dict_.get('prev_value')
    sku = dict_.get('sku_c').strip()
    party_code = dict_.get('party_code_c').strip()
    quantity = dict_.get('quantity') or 1
    price_setting = dict_.get('price_setting')
    currency = dict_.get('currency')
    payment_method = dict_.get('payment_method')
    grade = dict_.get('grade')
    if prev_value.isdigit():
        search_sku = True
    else:
        search_sku = False
    if request.GET.get('sku_c') == request.GET.get('sku'):
        target_trade_price = request.GET.get('all_trade_prices')
        target_bazar_price = request.GET.get('all_bazar_prices')
    else:
        target_trade_price = ''
        target_bazar_price = ''

    currency_obj = Currency.objects.filter(pk=currency).first()

    if load_sepidar:
        dl_obj = Dl.get_dl(party_code)
        party_id = dl_obj[0].PartyId if len(dl_obj) else None

    sku_or_partnumber_filter = Q(sku=sku) | Q(part_number=sku)
    item_sku = Item.objects.filter(sku_or_partnumber_filter).first()
    real_item_sku = item_sku
    parent = item_sku.parent
    if parent:
        item_sku = parent
    all_trade_active_prices = item_sku.all_trade_active_price_
    all_bazar_active_prices = item_sku.all_bazar_active_price_

    if not target_trade_price:
        price = item_sku.price if item_sku else None
    else:
        price = PriceInquiryResult.objects.filter(pk=target_trade_price).first()

    if not target_bazar_price:
        bazar_price = item_sku.bazar_price if item_sku else None
    else:
        bazar_price = PriceInquiryResult.objects.filter(pk=target_bazar_price).first()

    price_setting_obj = PriceSettings.objects.filter(pk=price_setting).first() if price_setting else None
    final_price_settings = price_setting_obj or price.price_settings if price else PriceSettings.setting()  # use default for price !?
    customer_name = Customer.objects.filter(sepidar_dl_code=party_code).first().name if party_code else ''

    form = SalesPriceInqueryLogForm(initial={'sku': sku, 'sku_c': sku, 'currency': currency or 1,
                                             'price_setting': price_setting_obj,
                                             'quantity': quantity or 1, 'party_code': party_code, 'party_code_c': party_code,
                                             'customer_name': customer_name,'payment_method': payment_method, 'grade': grade,
                                             'request': request, 'part_number': item_sku.part_number if item_sku else "",
                                             'trade_price': (price.pk, price.inquiry_type.title) if price else '',
                                             'bazar_price': (bazar_price.pk, bazar_price.inquiry_type.title) if bazar_price else '',
                                             'all_trade_active_prices': all_trade_active_prices,
                                             'all_bazar_active_prices': all_bazar_active_prices,
                                             'search_sku': search_sku
                                             })

    payment_methods = get_tuple_value_list(final_price_settings.discount_based_payment_method, 'title')
    grades = get_tuple_value_list(final_price_settings.discount_based_customer, 'title')
    form.fields['payment_method'] = get_choice_field(payment_methods, payment_method)
    form.fields['payment_method'].widget.attrs['onchange'] = "refresh_data(event)"
    form.fields['grade'] = get_choice_field(grades, grade)
    form.fields['grade'].widget.attrs['onchange'] = "refresh_data(event)"

    if item_sku and price is not None:
        price.set_discount_params(quantity=quantity, customer_grade=grade,
                                  payment_method=payment_method, currency=currency,
                                  price_setting=price_setting_obj)
    if item_sku and bazar_price is not None:
        bazar_price.set_discount_params(quantity=quantity, customer_grade=grade,
                                        payment_method=payment_method, currency=currency,
                                        price_setting=price_setting_obj)

    sepidar_inquiry_result = []
    if load_sepidar:
        sepidar_inquiry_result = SepidarItem.get_item(code=sku, party_id=party_id)
    if sepidar_inquiry_result:
        res = sepidar_inquiry_result[0]
        item = res.__dict__
        item['q_date_cust'] = res.quotation_date
        item['q_qty_cust'] = res.quotation_qty
        item['q_fee_cust'] = res.quotation_fee
        item['inway'] = item_sku.order_inway
    else:
        item = dict()
    if request.GET:
        html = render_to_string('inquiry/partial/partial_inquiry_result_for_sales.html', {'form': form,
                                                                                          "sku": item_sku,
                                                                                          "real_sku": real_item_sku,
                                                                                          'item': item,
                                                                                          'trade_price': price,
                                                                                          'bazar_price': bazar_price,
                                                                                          }, request)

        return JsonResponse({'res': html})
    if request.POST:
        inquiry_log_params = {
            'sku': item_sku, 'quantity': quantity, 'grade': grade, 'payment_method': payment_method,
            'currency': currency_obj, 'price_setting': price_setting_obj, 'party_code': party_code
        }
        inquiry_log_obj = SalesPriceInqueryLog.objects.create(**inquiry_log_params)
        inquiry_log_obj.extra_data.request = request
        inquiry_log_obj.save()

        inquiry_result_params = {
            #  استعلام از بازار
            "goods_price_market": item.get('m_price') or None,
            "goods_market_date": item.get('m_date') or None,
            #  قیمت ۶۰ روز اخیر
            "goods_avg_price": item.get('avg_price') or None,
            "goods_min_price": item.get('min_price') or None,
            "goods_max_price": item.get('max_price') or None,
            #  آخرین فروش به مشتری (فاکتور)
            "goods_last_sale": item.get('f_date_cust') or None,
            "goods_total_sales": item.get('f_qty_cust') or None,
            "goods_last_price": item.get('f_fee_cust') or None,
            #  آخرین فروش به مشتری (پیش فاکتور)
            "goods_q_last_sale": item.get('q_date_cust') or None,
            "goods_q_total_sales": item.get('q_qty_cust') or None,
            "goods_q_last_price": item.get('q_fee_cust') or None,
            #  موجودی انبار
            "stock_amount": item.get('stock_qty'),
            "stock_amount_res": item.get('stock_qty_res'),
            #  express - air - sea (1) => 7200
            #  ۹ تا از این ها نگه دار ۳ تا برای ۷۲۰۰ و ۳ تا برای ۷۴۰۰ و سه تا برای rmb_final_price همونی که ۳ تا قیمت برمیگردونه
            "express_transportation_cost_1": price.rial_final_price.get('express'),
            "air_transportation_cost_1": price.rial_final_price.get('air'),
            "sea_transportation_cost_1": price.rial_final_price.get('sea'),
            #  express - air - sea (2) => 7400
            "express_transportation_cost_2": price.rial_final_price_new_order.get('express'),
            "air_transportation_cost_2": price.rial_final_price_new_order.get('air'),
            "sea_transportation_cost_2": price.rial_final_price_new_order.get('sea'),
            #  express - air - sea (3) => transportations_cost
            "express_transportation_cost_3": price.rmb_final_price.get('express'),
            "air_transportation_cost_3": price.rmb_final_price.get('air'),
            "sea_transportation_cost_3": price.rmb_final_price.get('sea'),
            "quotation_item": None,
            "price_settings": final_price_settings or None,
            "sales_price_inquery_log_id": inquiry_log_obj.id or None
        }
        obj = InquiryResult.objects.create(**inquiry_result_params)
        obj.extra_data.request = request
        obj.save()

    html = render_to_string('inquiry/partial/partial_inquiry_result_for_sales.html',
                            {'form': form, 'item': item, "sku": item_sku}, request)
    # inquiry_result = render_to_string('inquiry/partial/partial_result_inquiry_result_for_sales.html', {'d': price, 'items': inquiry_result_params})

    return JsonResponse({'res': html})  # , 'inquiry_result': inquiry_result})
    # return render(request, 'inquiry/partial/partial_inquiry_result_for_sales.html', {'d': price})


def get_item(request):
    trade_price_code = request.GET.get('trade_price_code')
    bazar_price_code = request.GET.get('bazar_price_code')
    q = request.GET.get('q', None)
    party_id = request.GET.get('party_id', None)
    id_currency_ref = request.GET.get('id_currency_ref', None)
    id_payment_method = request.GET.get('id_payment_method', None)
    id_payment_method = id_payment_method.split(',')[-1] if id_payment_method else None
    id_market_grade = request.GET.get('id_market_grade', None)
    id_customer_grade = request.GET.get('id_customer_grade', None)
    id_customer_grade = id_customer_grade.split(',')[-1] if id_customer_grade else None
    id_price_setting = int(request.GET.get('price_setting')) if request.GET.get('price_setting') else -1
    quantity = request.GET.get('quantity', None)
    reps = [["ي", "ی"], ["ك", "ک"]]
    obj = {}
    count = 0
    if q:
        for rep in reps:
            q = q.replace(rep[1], rep[0])
        items = sepidar_item.get_item(q, party_id)
        obj['items'] = []
        for item_ in items:
            item = {}
            try:
                item['id'] = item_.code
                item['itemid'] = item_.itemid
                item['text'] = item_.title
                item['f_date_cust'] = to_jalali(item_.f_date_cust, "%Y-%m-%d")  # goods_last_sale
                item['f_fee_cust'] = round_price(item_.f_fee_cust)  # goods_last_price
                item['f_qty_cust'] = round_price(item_.f_qty_cust)  # goods_total_sales
                item['q_date_cust'] = to_jalali(item_.quotation_date, "%Y-%m-%d")  # goods_q_last_sale
                item['q_fee_cust'] = round_price(item_.quotation_fee)  # goods_q_last_price
                item['q_qty_cust'] = item_.quotation_qty  # goods_q_total_sales
                item['f_qty_all'] = item_.f_qty_all
                item['min_price'] = round_price(item_.min_price)
                item['avg_price'] = round_price(item_.avg_price)
                item['max_price'] = round_price(item_.max_price)
                item['stock_qty'] = item_.stock_qty
                item['stock_qty_res'] = item_.stock_res_qty
                item['price_list'] = []
                try:
                    item_obj = old_item_obj = Item.objects.filter(sku=q).first()
                    item['moq'] = item_obj.batch_count
                    item['moq_box'] = item_obj.count_in_box
                    item['moq_main_box'] = item_obj.count_in_main_box
                    if item_obj and item_obj.parent and item_obj.active_main_item:
                        item_obj = item_obj.parent

                    # if trade_price_code or bazar_price_code:
                    price_inquiry_result: PriceInquiryResult = PriceInquiryResult.objects.filter(
                        pk=trade_price_code).first() if (trade_price_code) else item_obj.price
                    price_inquiry_result_bazar: PriceInquiryResult = PriceInquiryResult.objects.filter(
                        pk=bazar_price_code).first() if (bazar_price_code) else old_item_obj.bazar_price
                    # price_inquiry_result: PriceInquiryResult = item_obj.price

                    if item['f_fee_cust']:
                        item['price_list'].append(
                            {
                                "ref": None,
                                "date": item['f_date_cust'],
                                "jdate": item['f_date_cust'],
                                "seen": None,
                                "type": 'فاکتور',
                                "iqref": None,
                                "title": 'فاکتور',
                                "value": item['f_fee_cust'],
                                "access_type": None,
                                "unique_title": 'goods_last_price',
                                "quantity": item['f_qty_cust'],
                            }
                        )
                    if item['q_fee_cust']:
                        item['price_list'].append(
                            {
                                "ref": None,
                                "date": item['q_date_cust'],
                                "jdate": item['q_date_cust'],
                                "seen": timezone.now(),
                                "type": 'پیش فاکتور',
                                "iqref": None,
                                "title": 'پیش فاکتور',
                                "value": item['q_fee_cust'],
                                "access_type": None,
                                "unique_title": 'goods_q_last_price',
                                "quantity": item['q_qty_cust'],
                            }
                        )

                    if price_inquiry_result:
                        price_setting = PriceSettings.objects.filter(pk=id_price_setting).first() if id_price_setting > 0 else price_inquiry_result.price_settings
                        # price_setting = price_inquiry_result.price_settings
                        price_inquiry_result.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        item["price_settings"] = price_setting.pk
                        trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                            pk__in=price_inquiry_result.trade_transportation_method_json.values()) if price_inquiry_result.trade_transportation_method_json else None
                        if trade_transportation_method_obj:
                            trade_transportation_method_obj |= TradeTransportationMethod.objects.filter(Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))
                        else:
                            trade_transportation_method_obj = TradeTransportationMethod.objects.filter(Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))

                        if str(id_currency_ref) == str(1):  # rial
                            item['price'] = price_inquiry_result.price
                            item['free_rmb_rate'] = price_inquiry_result.price_settings.free_rmb_rate
                            item['rate'] = price_inquiry_result.price_settings.dollar_rmb_rate
                            item['currency_type'] = price_inquiry_result.currency_type.pk
                            item["rial_final_price"] = price_inquiry_result.rial_final_price
                            item["rial_final_price_new_order"] = price_inquiry_result.rial_final_price_new_order
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'iqref': price_inquiry_result.pk,
                                            'value': item['rial_final_price'][ttm.title].get('price'),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': price_inquiry_result.last_update_date,  # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:
                                for k, v in item["rial_final_price"].items():
                                    price = v.get('price') if isinstance(v, dict) else v
                                    item['price_list'].append({
                                        'type': k.lower(),
                                        'ref': None,
                                        'iqref': price_inquiry_result.pk,
                                        'value': round(price, 3) if price > 1 else round(price, 5),
                                        'title': price_inquiry_result.select_title(k),
                                        'access_type': None,
                                        'unique_title': k,  # '*',
                                        'date': price_inquiry_result.last_update_date,  # when inquiry submit
                                        'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'seen': to_jalali(timezone.now()),  # when sales user see the price
                                        'lead_time': price_inquiry_result.lead_time,
                                        'variant_show': price_inquiry_result.variant_show,
                                    })

                        elif str(id_currency_ref) == str(2):  # rmb
                            item['price'] = price_inquiry_result.price
                            item['free_rmb_rate'] = price_inquiry_result.price_settings.free_rmb_rate
                            item['rate'] = price_inquiry_result.price_settings.dollar_rmb_rate
                            item['currency_type'] = price_inquiry_result.currency_type.pk
                            item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rmb_final_price']:
                                        v = item['rmb_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'iqref': price_inquiry_result.pk,
                                            'value': round(v, 3) if v > 1 else round(v, 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': price_inquiry_result.last_update_date,  # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:
                                for k, v in item["rmb_final_price"].items():
                                    price = item['rmb_final_price'][k].get('price')
                                    item['price_list'].append({
                                        'type': k.lower(),
                                        'ref': None,
                                        'iqref': price_inquiry_result.pk,
                                        'value': round(price, 3) if price > 1 else round(price, 5),
                                        'title': price_inquiry_result.select_title(k),
                                        'access_type': None,
                                        'unique_title': k,  #+ '*',
                                        'date': price_inquiry_result.last_update_date,  # when inquiry submit
                                        'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'seen': to_jalali(timezone.now()),  # when sales user see the price
                                        'lead_time': price_inquiry_result.lead_time,
                                        'variant_show': price_inquiry_result.variant_show,
                                    })

                        item["price_update_date"] = to_jalali(price_inquiry_result.price_update_date, "%Y-%m-%d")

                    if price_inquiry_result_bazar and price_inquiry_result_bazar.is_valid_time:
                        price_setting = price_inquiry_result_bazar.price_settings
                        price_inquiry_result_bazar.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        item["goods_price_market"] = price_inquiry_result_bazar.bazar_price
                        item["goods_market_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                        item["price_update_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                        item["market_expire_date"] = price_inquiry_result_bazar.bazar_expire_date.isoformat()
                        item['is_bazar'] = True
                        v = item["goods_price_market"]
                        item['price_list'].append({
                            'type': "bazar",
                            'ref': None,
                            'iqref': price_inquiry_result_bazar.pk,
                            'value': round(v, 3) if v > 1 else round(v, 5),
                            'title': "بازار",
                            'access_type': None,
                            'unique_title': "bazar",
                            'date': item["price_update_date"],  # when inquiry submit
                            'jdate': to_jalali_date(price_inquiry_result_bazar.price_update_date),  # when inquiry submit
                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                            "price_expire_date": price_inquiry_result_bazar.bazar_expire_date.isoformat(),
                            'lead_time': '',
                            'variant_show': price_inquiry_result_bazar.variant_show,
                        })
                    else:
                        item["goods_price_market"] = None
                        item["goods_market_date"] = None
                        item["market_expire_date"] = None
                except Exception as e:
                    show_error(e, __file__)
                obj['items'].append(item)
                count += 1
            except Exception as e:
                print(str(e))

        if not items:
            for item_ in Item.objects.filter(Q(sku__iexact=q) | Q(part_number__iexact=q), sepidar_id_0__isnull=True):
                item = {}
                item['price_list'] = []
                try:
                    item['id'] = item_.pk
                    item['itemid'] = item_.sepidar_id_0
                    item['text'] = item_.part_number
                    try:
                        item_obj: Item = item_
                        item['moq'] = item_obj.batch_count
                        item['moq_box'] = item_obj.count_in_box
                        item['moq_main_box'] = item_obj.count_in_main_box
                        price_inquiry_result: PriceInquiryResult = PriceInquiryResult.objects.filter(
                            pk=trade_price_code).first() if (trade_price_code) else item_obj.price
                        price_inquiry_result_bazar: PriceInquiryResult = PriceInquiryResult.objects.filter(
                            pk=bazar_price_code).first() if (bazar_price_code) else item_obj.bazar_price
                        if price_inquiry_result:
                            price_setting = price_inquiry_result.price_settings
                            price_inquiry_result.set_discount_params(
                                quantity=quantity,
                                customer_grade=id_customer_grade,
                                payment_method=id_payment_method,
                                currency=id_currency_ref,
                                price_setting=price_setting
                            )
                            item["price_settings"] = price_setting.pk
                            trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                                pk__in=price_inquiry_result.trade_transportation_method_json.values()) if price_inquiry_result.trade_transportation_method_json else None
                            if trade_transportation_method_obj:
                                trade_transportation_method_obj |= TradeTransportationMethod.objects.filter(
                                    Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))
                            else:
                                trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                                    Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))

                            if str(id_currency_ref) == str(1):  # rial
                                item['price'] = price_inquiry_result.price
                                item['free_rmb_rate'] = price_inquiry_result.price_settings.free_rmb_rate
                                item['rate'] = price_inquiry_result.price_settings.dollar_rmb_rate
                                item['currency_type'] = price_inquiry_result.currency_type.pk
                                item["rial_final_price"] = price_inquiry_result.rial_final_price
                                item["rial_final_price_new_order"] = price_inquiry_result.rial_final_price_new_order
                                if trade_transportation_method_obj:
                                    for ttm in trade_transportation_method_obj:
                                        if ttm.title in item['rial_final_price']:
                                            item['price_list'].append({
                                                'type': ttm.method.lower(),
                                                'ref': ttm.pk,
                                                'iqref': price_inquiry_result.pk,
                                                'value': item['rial_final_price'][ttm.title].get('price'),
                                                'title': price_inquiry_result.select_title(ttm.method),
                                                'access_type': ttm.access_type,
                                                'unique_title': ttm.title,
                                                'date': price_inquiry_result.last_update_date,  # when inquiry submit
                                                'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                                # when inquiry submit
                                                'seen': to_jalali(timezone.now()),  # when sales user see the price
                                                'lead_time': price_inquiry_result.lead_time,
                                                'variant_show': price_inquiry_result.variant_show,
                                            })
                                else:
                                    for k, v in item["rial_final_price"].items():
                                        price = v.get('price') if isinstance(v, dict) else v
                                        item['price_list'].append({
                                            'type': k.lower(),
                                            'ref': None,
                                            'iqref': price_inquiry_result.pk,
                                            'value': round(price, 3) if price > 1 else round(price, 5),
                                            'title': price_inquiry_result.select_title(k),
                                            'access_type': None,
                                            'unique_title': k,  # '*',
                                            'date': price_inquiry_result.last_update_date,  # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })

                            elif str(id_currency_ref) == str(2):  # rmb
                                item['price'] = price_inquiry_result.price
                                item['free_rmb_rate'] = price_inquiry_result.price_settings.free_rmb_rate
                                item['rate'] = price_inquiry_result.price_settings.dollar_rmb_rate
                                item['currency_type'] = price_inquiry_result.currency_type.pk
                                item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                                if trade_transportation_method_obj:
                                    for ttm in trade_transportation_method_obj:
                                        if ttm.title in item['rmb_final_price']:
                                            v = item['rmb_final_price'][ttm.title]
                                            item['price_list'].append({
                                                'type': ttm.method.lower(),
                                                'ref': ttm.pk,
                                                'iqref': price_inquiry_result.pk,
                                                'value': round(v, 3) if v > 1 else round(v, 5),
                                                'title': price_inquiry_result.select_title(ttm.method),
                                                'access_type': ttm.access_type,
                                                'unique_title': ttm.title,
                                                'date': price_inquiry_result.last_update_date,  # when inquiry submit
                                                'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                                # when inquiry submit
                                                'seen': to_jalali(timezone.now()),  # when sales user see the price
                                                'lead_time': price_inquiry_result.lead_time,
                                                'variant_show': price_inquiry_result.variant_show,
                                            })
                                else:
                                    for k, v in item["rmb_final_price"].items():
                                        price = v.get('price') if isinstance(v, dict) else v
                                        item['price_list'].append({
                                            'type': k.lower(),
                                            'ref': None,
                                            'iqref': price_inquiry_result.pk,
                                            'value': round(price, 3) if price > 1 else round(price, 5),
                                            'title': price_inquiry_result.select_title(k),
                                            'access_type': None,
                                            'unique_title': k,  # + '*',
                                            'date': price_inquiry_result.last_update_date,  # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })

                            item["price_update_date"] = to_jalali(price_inquiry_result.price_update_date, "%Y-%m-%d")



                            price_setting = price_inquiry_result.price_settings
                            price_inquiry_result.set_discount_params(
                                quantity=quantity,
                                customer_grade=id_customer_grade,
                                payment_method=id_payment_method,
                                currency=id_currency_ref,
                                price_setting=price_setting
                            )
                            item["price_settings"] = price_setting.pk
                            if str(id_currency_ref) == str(1):  # rial
                                item["rial_final_price"] = price_inquiry_result.rial_final_price
                                item["rial_final_price_new_order"] = price_inquiry_result.rial_final_price_new_order
                            elif str(id_currency_ref) == str(2):  # rmb
                                item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                            item["price_update_date"] = to_jalali(price_inquiry_result.price_update_date, "%Y-%m-%d")

                        if price_inquiry_result_bazar and price_inquiry_result_bazar.is_valid_time:
                            price_setting = price_inquiry_result_bazar.price_settings
                            price_inquiry_result_bazar.set_discount_params(
                                quantity=quantity,
                                customer_grade=id_customer_grade,
                                payment_method=id_payment_method,
                                currency=id_currency_ref,
                                price_setting=price_setting
                            )
                            item["goods_price_market"] = price_inquiry_result_bazar.bazar_price
                            item["goods_market_date"] = to_jalali(price_inquiry_result_bazar.price_update_date,
                                                                  "%Y-%m-%d")
                            item["price_update_date"] = to_jalali(price_inquiry_result_bazar.price_update_date,
                                                                  "%Y-%m-%d")
                            item["market_expire_date"] = price_inquiry_result_bazar.bazar_expire_date.isoformat()
                            item['is_bazar'] = True
                            v = item["goods_price_market"]
                            item['price_list'].append({
                                'type': "bazar",
                                'ref': None,
                                'iqref': price_inquiry_result_bazar.pk,
                                'value': round(v, 3) if v > 1 else round(v, 5),
                                'title': "بازار",
                                'access_type': None,
                                'unique_title': "bazar",
                                'date': item["price_update_date"],  # when inquiry submit
                                'jdate': to_jalali_date(price_inquiry_result_bazar.price_update_date),
                                # when inquiry submit
                                'seen': to_jalali(timezone.now()),  # when sales user see the price
                                "price_expire_date": price_inquiry_result_bazar.bazar_expire_date.isoformat(),
                                'lead_time': '',
                                'variant_show': price_inquiry_result_bazar.variant_show,
                            })
                            item['is_bazar'] = True
                        else:
                            item["goods_price_market"] = None
                            item["goods_market_date"] = None
                            item["market_expire_date"] = None

                    except Exception as e:
                        show_error(e, __file__)

                    obj['items'].append(item)
                    count += 1
                except Exception as e:
                    print(show_error(e, __file__))

    obj['total_count'] = count
    return JsonResponse(obj, safe=False)


def get_items(request):
    q = request.GET.get('q', None)
    party_id = request.GET.get('party_id', 0)
    id_currency_ref = request.GET.get('id_currency_ref', None)
    id_payment_method = request.GET.get('id_payment_method', None)
    id_payment_method = id_payment_method.split(',')[-1] if id_payment_method else None
    id_market_grade = request.GET.get('id_market_grade', None)
    id_customer_grade = request.GET.get('id_customer_grade', None)
    id_customer_grade = id_customer_grade.split(',')[-1] if id_customer_grade else None
    id_price_setting = int(request.GET.get('price_setting')) if request.GET.get('price_setting') else -1
    quantity = request.GET.get('quantity', None)
    reps = [["ي", "ی"], ["ك", "ک"]]
    obj = {}
    count = 0
    if q:
        for rep in reps:
            q = q.replace(rep[1], rep[0])
        items = sepidar_item.get_items(q, party_id)
        obj['items'] = []
        for item_ in items:
            item = {}
            try:
                item['id'] = item_.code
                item['itemid'] = item_.itemid
                item['text'] = item_.title
                item['f_date_cust'] = to_jalali(item_.f_date_cust, "%Y-%m-%d")  # goods_last_sale
                item['f_fee_cust'] = round_price(item_.f_fee_cust)  # goods_last_price
                item['f_qty_cust'] = round_price(item_.f_qty_cust)  # goods_total_sales
                item['q_date_cust'] = to_jalali(item_.quotation_date, "%Y-%m-%d")  # goods_q_last_sale
                item['q_fee_cust'] = round_price(item_.quotation_fee)  # goods_q_last_price
                item['q_qty_cust'] = item_.quotation_qty  # goods_q_total_sales
                item['f_qty_all'] = item_.f_qty_all
                item['min_price'] = round_price(item_.min_price)
                item['avg_price'] = round_price(item_.avg_price)
                item['max_price'] = round_price(item_.max_price)
                item['stock_qty'] = item_.stock_qty
                item['stock_qty_res'] = item_.stock_res_qty
                item['price_list'] = []
                try:
                    sku_item = old_sku_item = Item.objects.filter(sku=item_.code).first()
                    if sku_item:
                        item['moq'] = sku_item.batch_count
                        item['moq_box'] = sku_item.count_in_box
                        item['moq_main_box'] = sku_item.count_in_main_box
                    if sku_item and sku_item.parent and sku_item.active_main_item:
                        sku_item = sku_item.parent
                        item['parent_sku'] = sku_item.sku
                        item['parent_part_number'] = sku_item.part_number
                    price_inquiry_result: PriceInquiryResult = sku_item.price if sku_item else None
                    price_inquiry_result_bazar: PriceInquiryResult = old_sku_item.bazar_price if old_sku_item else None
                    if price_inquiry_result:
                        price_setting = PriceSettings.objects.filter(
                            pk=id_price_setting).first() if id_price_setting > 0 else price_inquiry_result.price_settings
                        # price_setting = price_inquiry_result.price_settings
                        price_inquiry_result.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        item["price_settings"] = price_setting.pk
                        trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                            pk__in=price_inquiry_result.trade_transportation_method_json.values()) if price_inquiry_result.trade_transportation_method_json else None
                        if trade_transportation_method_obj:
                            trade_transportation_method_obj |= TradeTransportationMethod.objects.filter(
                                Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))
                        else:
                            trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                                Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))

                        if str(id_currency_ref) == str(1):  # rial
                            item["rial_final_price"] = price_inquiry_result.rial_final_price
                            item["rial_final_price_new_order"] = price_inquiry_result.rial_final_price_new_order
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        v = item['rial_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'value': round(v.get('price'), 3) if v.get('price') > 1 else round(v.get('price'), 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:
                                for k, v in item["rial_final_price"].items():
                                    if isinstance(v, dict):
                                        v = v.get('price')
                                    item['price_list'].append({
                                        'type': k.lower(),
                                        'ref': None,
                                        'value': v,
                                        'title': price_inquiry_result.select_title(k),
                                        'access_type': None,
                                        'unique_title': k,  #+ '*',
                                        'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'seen': to_jalali(timezone.now()),  # when sales user see the price
                                        'lead_time': price_inquiry_result.lead_time,
                                        'variant_show': price_inquiry_result.variant_show,
                                    })
                        elif str(id_currency_ref) == str(2):  # rmb
                            item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        v = item['rmb_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'iqref': price_inquiry_result.pk,
                                            'value': round(v, 3) if v > 1 else round(v, 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:
                                for k, v in item["rmb_final_price"].items():
                                    price = item['rmb_final_price'][k].get('price')
                                    item['price_list'].append({
                                        'type': k.lower(),
                                        'ref': None,
                                        'iqref': price_inquiry_result.pk,
                                        'value': round(price, 3) if price > 1 else round(price, 5),
                                        'title': price_inquiry_result.select_title(k),
                                        'access_type': None,
                                        'unique_title': k,  # + '*',
                                        'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'seen': to_jalali(timezone.now()),  # when sales user see the price
                                        'lead_time': price_inquiry_result.lead_time,
                                        'variant_show': price_inquiry_result.variant_show,
                                    })
                        item["price_update_date"] = to_jalali(price_inquiry_result.price_update_date, "%Y-%m-%d")
                    else:
                        item["rial_final_price"] = {'express': None, 'air': None, 'sea': None}
                        item["rial_final_price_new_order"] = {'express': None, 'air': None, 'sea': None}

                    if price_inquiry_result_bazar and price_inquiry_result_bazar.is_valid_time:
                        price_setting = price_inquiry_result_bazar.price_settings
                        price_inquiry_result_bazar.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        item["goods_price_market"] = price_inquiry_result_bazar.bazar_price
                        item["goods_market_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                        item["price_update_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                        item["market_expire_date"] = price_inquiry_result_bazar.bazar_expire_date.isoformat()
                        item['is_bazar'] = True
                        item['price_list'].append({
                            'type': "bazar",
                            'ref': None,
                            'iqref': price_inquiry_result_bazar.pk,
                            'value': item["goods_price_market"],
                            'title': "بازار",
                            'access_type': None,
                            'unique_title': "bazar",
                            'date': item["price_update_date"],  # when inquiry submit
                            'jdate': to_jalali_date(price_inquiry_result_bazar.price_update_date),  # when inquiry submit
                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                            "price_expire_date": price_inquiry_result_bazar.bazar_expire_date.isoformat(),
                            'lead_time': '',
                            'variant_show': price_inquiry_result_bazar.variant_show,
                        })
                    else:
                        item["goods_price_market"] = None
                        item["goods_market_date"] = None
                        item["market_expire_date"] = None
                except Exception as e:
                    show_error(e, __file__)

                obj['items'].append(item)
                count += 1
            except Exception as e:
                print(show_error(e, __file__))

        # local items
        local_items = Item.objects.filter(Q(sku__icontains=q) | Q(part_number__icontains=q), sepidar_id_0__isnull=True)[:3] if len(q) > 2 else ''
        for item_ in local_items:
            item = {}
            try:
                item['id'] = item_.pk
                item['itemid'] = item_.sepidar_id_0
                item['text'] = item_.part_number
                item['moq'] = item_.batch_count
                item['moq_box'] = item_.count_in_box
                item['moq_main_box'] = item_.count_in_main_box
                item['price_list'] = []
                try:
                    sku_item: Item = item_
                    price_inquiry_result: PriceInquiryResult = sku_item.price if sku_item else None
                    price_inquiry_result_bazar: PriceInquiryResult = sku_item.bazar_price if sku_item else None
                    if price_inquiry_result:
                        price_setting = PriceSettings.objects.filter(
                            pk=id_price_setting).first() if id_price_setting > 0 else price_inquiry_result.price_settings
                        # price_setting = price_inquiry_result.price_settings
                        price_inquiry_result.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                            pk__in=price_inquiry_result.trade_transportation_method_json.values()) if price_inquiry_result.trade_transportation_method_json else None
                        if trade_transportation_method_obj:
                            trade_transportation_method_obj |= TradeTransportationMethod.objects.filter(
                                Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))
                        else:
                            trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                                Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))
                        item["price_settings"] = price_setting.pk
                        if str(id_currency_ref) == str(1):  # rial
                            item["rial_final_price"] = price_inquiry_result.rial_final_price
                            item["rial_final_price_new_order"] = price_inquiry_result.rial_final_price_new_order
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        v = item['rial_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'value': round(v.get('price'), 3) if v.get('price') > 1 else round(
                                                v.get('price'), 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': to_jalali(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:
                                for k, v in item["rial_final_price"].items():
                                    if isinstance(v, dict):
                                        v = v.get('price')
                                    item['price_list'].append({
                                        'type': k.lower(),
                                        'ref': None,
                                        'value': v,
                                        'title': price_inquiry_result.select_title(k),
                                        'access_type': None,
                                        'unique_title': k,  # + '*',
                                        'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                        # when inquiry submit
                                        'seen': to_jalali(timezone.now()),  # when sales user see the price
                                        'lead_time': price_inquiry_result.lead_time,
                                        'variant_show': price_inquiry_result.variant_show,
                                    })
                        elif str(id_currency_ref) == str(2):  # rmb
                            item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        v = item['rmb_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'iqref': price_inquiry_result.pk,
                                            'value': round(v, 3) if v > 1 else round(v, 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': to_jalali(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:
                                for k, v in item["rmb_final_price"].items():
                                    price = item['rmb_final_price'][k].get('price')
                                    item['price_list'].append({
                                        'type': k.lower(),
                                        'ref': None,
                                        'iqref': price_inquiry_result.pk,
                                        'value': round(price, 3) if price > 1 else round(price, 5),
                                        'title': price_inquiry_result.select_title(k),
                                        'access_type': None,
                                        'unique_title': k,  # + '*',
                                        'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                        # when inquiry submit
                                        'seen': to_jalali(timezone.now()),  # when sales user see the price
                                        'lead_time': price_inquiry_result.lead_time,
                                        'variant_show': price_inquiry_result.variant_show,
                                    })
                            item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                        item["price_update_date"] = to_jalali(price_inquiry_result.price_update_date, "%Y-%m-%d")
                    else:
                        item["rial_final_price"] = {'express': None, 'air': None, 'sea': None}
                        item["rial_final_price_new_order"] = {'express': None, 'air': None, 'sea': None}

                    if price_inquiry_result_bazar and price_inquiry_result_bazar.is_valid_time:
                        price_setting = price_inquiry_result_bazar.price_settings
                        price_inquiry_result_bazar.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        item["goods_price_market"] = price_inquiry_result_bazar.bazar_price
                        item["goods_market_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                        item["price_update_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                        item["market_expire_date"] = price_inquiry_result_bazar.bazar_expire_date.isoformat()
                        item['is_bazar'] = True
                    else:
                        item["goods_price_market"] = None
                        item["goods_market_date"] = None
                        item["market_expire_date"] = None
                except Exception as e:
                    show_error(e, __file__)

                obj['items'].append(item)
                count += 1
            except Exception as e:
                print(show_error(e, __file__))

    obj['total_count'] = count

    return JsonResponse(obj, safe=False)


class SupplierView(BaseView):
    safe_methods = {"get", "override_all_supplier_from_sepidar",
                    "create_supplier_from_sepidar", "update_supplier_from_sepidar",
                    "create_supplier_from_portal", "update_supplier_from_portal"}
    model = Supplier
    form_struct = {
        'form': SupplierModelForm,
        'childes': [
            {
                'childes': [{}]
            },
        ]
    }

    template_name = 'inquiry/supplier_list_or_create.html'
    supplier_key = ['partyid', 'name', 'dlref', 'maximumcredit', 'type', 'sepidar_name']

    def override_all_supplier_from_sepidar(self, request, *args, **kwargs):
        """ override (create new or update if exist) any GNR.party.isvendor=1 in portal """
        res = SepidarApiCall.get_all_supplier(request)
        for s in res:
            partyid, name, dlref, maximumcredit, type, sepidar_name = (s.get(k) for k in self.supplier_key)
            name = name.strip()
            base_group = 'bazar' if len(re.findall(r'[\u0600-\u06FF]', name)) >= 1 else 'trade'
            data = {'title': name,
                    'partyid': partyid,
                    'dlref': dlref,
                    'maximumcredit': maximumcredit,
                    'base_group': base_group,
                    'last_update_date': timezone.now(),
                    'type': type,
                    'sepidar_name': sepidar_name}
            try:
                if Supplier.objects.filter(Q(partyid=partyid) | Q(title__iexact=name)).exists():
                    """update exist record"""
                    obj = Supplier.objects.get(Q(partyid=partyid) | Q(title__iexact=name))
                    for att, value in data.items():
                        setattr(obj, att, value)
                    obj.extra_data.request = request
                    obj.save()
                else:
                    """create new record"""
                    obj = Supplier.objects.create(title=name, partyid=partyid, dlref=dlref, maximumcredit=maximumcredit,
                                                  base_group=base_group)
                    obj.extra_data.request = request
                    obj.save()
            except Exception as e:
                return e

    def create_supplier_from_sepidar(self, request, *args, **kwargs):
        """ any GNR.party.isvendor=1 that is not in portal => create it """
        try:
            res = SepidarApiCall.get_all_supplier(request)
            for s in res:
                partyid, name, dlref, maximumcredit, type, sepidar_name = (s.get(k) for k in self.supplier_key)
                name = name.strip()
                base_group = 'bazar' if len(re.findall(r'[\u0600-\u06FF]', name)) >= 1 else 'trade'

                if base_group == self.request.user.base_group or self.request.user.is_superuser:
                    if Supplier.objects.filter(Q(partyid=partyid) | Q(title__iexact=name)).filter(is_deleted=False).exists():
                        """ ignore update exist record """
                    else:
                        """create new record"""
                        obj = Supplier.objects.create(title=name, partyid=partyid, dlref=dlref, maximumcredit=maximumcredit,
                                                      base_group=base_group, sepidar_name=sepidar_name)
                        obj.extra_data.request = request
                        obj.save()
        except Exception as e:
            return JsonResponse({'res': str(e)})

        return JsonResponse({'res': 'ok'})

    def update_supplier_from_sepidar(self, request, *args, **kwargs):
        """ update specific supplier (base it partyid) which exist in portal """
        try:
            res = SepidarApiCall.get_supplier_by_partyid(request=request, partyid=self.object.partyid)
            for s in res:
                partyid, name, dlref, maximumcredit, type, sepidar_name = (s.get(k) for k in self.supplier_key)
                name = name.strip()
                base_group = 'bazar' if len(re.findall(r'[\u0600-\u06FF]', name)) >= 1 else 'trade'
                data = {'title': name,
                        'partyid': partyid,
                        'dlref': dlref,
                        'maximumcredit': maximumcredit,
                        'base_group': base_group,
                        'last_update_date': timezone.now(),
                        'type': type,
                        'sepidar_name': sepidar_name}

                if base_group == self.request.user.base_group or self.request.user.is_superuser:
                    """ update current supplier object """
                    obj = self.object
                    for att, value in data.items():
                        setattr(obj, att, value)
                    obj.extra_data.request = request
                    obj.save()
                    messages.success(self.request, f'تامین کننده "{self.object}" از سپیدار بروز شد')
        except Exception as e:
            return JsonResponse({'res': str(e)})

        return JsonResponse({'res': 'ok'})

    def create_supplier_from_portal(self, request, *args, **kwargs):
        try:
            """ if supplier does not have `partyid` => CREATE in sepidar """
            res = SepidarApiCall.supplier_to_sepidar(self.object, self.request)
            for item in res:
                self.object.dlref = item.get('dlref')
                self.object.partyid = item.get('partyid')
            self.object.extra_data.request = self.request
            self.object.save()
            messages.success(self.request, f'تامین کننده {self.object} به سپیدار ارسال شد.')
            return True
        except Exception as e:
            messages.error(self.request, f'Error...')
            return False

    def update_supplier_from_portal(self, request, *args, **kwargs):
        try:
            """ if supplier have `partyid` => UPDATE in sepidar """
            res = SepidarApiCall.supplier_to_sepidar(self.object, self.request, update=True)
            for item in res:
                self.object.dlref = item.get('dlref')
                self.object.partyid = item.get('partyid')
            self.object.extra_data.request = self.request
            self.object.save()
            messages.success(self.request, f'تامین کننده {self.object} به سپیدار ارسال شد.')
            return True
        except Exception as e:
            messages.error(self.request, f'Error...')
            return False

    def conflict_supplier(self, request, *args, **kwargs):
        """ همه تامین کننده هایی که پارتی آی دی مشترک دارن اما در یک یا چند فیلد دیگر متفاوت هستن """
        """ 
        all supplier with same partyid and differ on other fields

        output = [
            [{key: s_val, key2: s_val2}, {key: p_val, key2: p_val2}],
            [{key: s_val, key2: s_val2}, {key: p_val, key2: p_val2}]
        ]
        """
        pass

    def get_success_url(self):
        path = reverse_lazy('inquiry:supplier.view')
        # if self.object:
        #     path += f'?title={self.object.title}'
        self.success_url = path
        return path

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = 'inquiry'
        return context
    
    def form_valid(self, form):
        print('inja')
        x = super().form_valid(form)
        sepidar_action = self.request.POST.get('options', "nothing")
        if hasattr(self, sepidar_action):
            sepidar_res = getattr(self, sepidar_action)(self.request)
        return x



# class SupplierListView(BaseView):
#     model = Supplier
#     form_class = SupplierModelForm
#     template_name = 'inquiry/supplier_list_or_create.html'
#     success_url = '.'
#
#     def get_context_data(self, **kwargs):
#         context = super().get_context_data(**kwargs)
#
#         if cache.get(f'{self.request.user}__submit/copy'):
#             object_for_copy = self.model.objects.all().order_by('-last_update_date').first()
#             context.update({
#                 'form': self.form_class(initial=dict(map(lambda x: x, [('title', object_for_copy.name), ])))
#             })
#         else:
#             context.update({
#                 'form': self.form_class(initial=dict(map(lambda x: x, self.request.GET.items())))
#             })
#         context['submit_copy'] = True
#         return context


class SupplierDataTableView(AjaxDatatableView):
    model = Supplier
    title = 'supplier_list'
    initial_order = [["last_update_date", "des"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'inquiry/supplier_list_or_create.html'

    def get_columns(self, fields):
        res = [AjaxDatatableView.render_row_tools_column_def()]
        for field in fields:
            col = dict()
            col['className'] = ''
            col['lookup_field'] = '__icontains'
            col['defaultContent'] = ''
            col['orderable'] = True
            col['searchable'] = True
            col['name'] = field if isinstance(field, str) else None
            col['visible'] = True
            if isinstance(field, dict):
                for key in field.keys():
                    col[key] = field[key]
            res.append(col)
        return res

    def get_column_defs(self, request):
        cols = self.get_columns([
            'title', 'sepidar_name', 'country', 'city', 'partyid', 'dlref', 'trade_transportation_method_json', 'creator_user', 'editor_user', 'created_date', 'last_update_date'
        ])
        # cols['created_date']['searchable'] = False
        return cols

    def get_initial_queryset(self, request=None):
        if request.user.is_superuser:
            return self.model.objects.all()
        qs = self.model.objects.filter(base_group=self.request.user.base_group)
        # param: str = self.request.POST.get('title')
        # if param:
        #     qs = self.model.objects.filter(title=param)
        # else:
        #     qs = self.model.objects.all()
        return qs

    def customize_row(self, row, obj):
        row['title'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('inquiry:supplier.detail_update', args=(obj.id,)),
            obj.title if obj.title else '_'
        )


class AjaxInquiryResultListData(View):
    def get(self, request):
        sku = Item.objects.filter(sku=(request.GET.get('sku'))).first()
        part_number = '---'
        sku_id = 0
        if sku:
            try:
                parent = sku.parent
                username = sku.weight_obj
                username = username.editor_user.username if username else ''
                if parent:
                    return JsonResponse(
                        {'sku_name': sku.part_number, 'item_weight': f'{username} ({sku.weight})', 'item_id': sku.id,
                         'parent': f'{parent.sku} - {parent.part_number}'})
                else:
                    return JsonResponse(
                        {'sku_name': sku.part_number, 'item_weight': f'{username} ({sku.weight})', 'item_id': sku.id, 'parent': '-'})
                part_number = sku.part_number
                sku_id = sku.id
            except:
                pass
        return JsonResponse({'sku_name': part_number, 'item_weight': None, 'item_id': sku_id, 'parent': None})


# Todo ino yadet nare shanbe
# class InquiryResultUpdateFormView(View):
#     def get(self, request):
#         sku = request.GET.get('sku')
#         obj = PriceInquiryResult.objects.filter(sku=sku).first()
#         form = PriceInquiryResult2CreateForm(instance=obj)
#         form_html = render_to_string('inquiry/partial/inquiry_result_update_form.html', context={'form': form})


def update_components_view(request, *args, **kwargs):
    update_components()
    if cache.get('update_components'):
        print('task is running')
        return JsonResponse({'result': f'task_is running'})
    count = PriceInquiryResult.objects.raw('select 1 as id,count(*) as num from extra_data_item')[0].num
    update_time = datetime.datetime.now().strftime('%Y/%m/%d  %H:%M')
    sub_thread = threading.Thread(target=update_components.apply_async)
    sub_thread.start()
    return JsonResponse({'result': f'start updated at: {update_time}', 'Item\'s count': count,'celery task id': sub_thread.native_id})


def get_price_list(request, *args, **kwargs):
    update_price_list()
    if cache.get('task_is_running'):
        print('task is running')
        return JsonResponse({'result': f'task_is running'})
    count = PriceInquiryResult.objects.raw('select 1 as id,count(*) as num from inquiry_priceinquiryresult')[0].num
    update_time = datetime.datetime.now().strftime('%Y/%m/%d  %H:%M')
    sub_thread = threading.Thread(target=update_price_list.apply_async)
    sub_thread.start()
    # update_price_list.delay()
    # from tlg.task import add_new_order_receiver
    # add_new_order_receiver.delay()
    return JsonResponse({'result': f'start updated at: {update_time}', 'price_count': count,'celery task id': sub_thread.native_id})


class InquiryResultSaleListView(LoginRequiredMixin, generic.ListView):
    model = SalesPriceInqueryLog
    template_name = 'inquiry/partial/inquiry_result_sales_list.html'


class SalesPriceInqueryLogDataTableView(AjaxDatatableView):

    model = SalesPriceInqueryLog
    title = 'inquiry_result_sale_data'
    initial_order = [["sku", "des"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'inquiry_result_sales_list.html'

    def get_columns(self, fields):
        res = [AjaxDatatableView.render_row_tools_column_def()]
        for field in fields:
            col = dict()
            col['className'] = 'py-3'
            col['lookup_field'] = '__icontains'
            col['defaultContent'] = ''
            col['orderable'] = True
            col['searchable'] = True
            col['name'] = field if isinstance(field, str) else None
            col['visible'] = True
            if isinstance(field, dict):
                for key in field.keys():
                    col[key] = field[key]
            if not col.get('title'):
                col['title'] = _(col.get('name'))
            res.append(col)
        return res

    def get_column_defs(self, request):
        cols = [
            {'name': 'sku', 'lookup_field': '__sku__iexact', 'className': 'sku-search w-15px'},
            'party_code',
            'currency',
            'quantity',
            'grade',
            'payment_method',
        ]
        return self.get_columns(cols)

    # def get_initial_queryset(self, request=None):
    #     return self.model.objects.all()


def trade_all_prices(request):
    if request.method == 'GET':
        sku = request.GET.get('sku')
        if not sku.isdigit():
            return JsonResponse({'items': [{'invalid': 'item'}]})
        if q := request.GET.get('q'):
            try:
                trade_all_price = PriceInquiryResult.objects.filter(Q(inquiry_type__title__icontains='خارج'),
                                                                    Q(inquiry_type__title__icontains=q) | Q(pk__icontains=q),
                                                                    sku=sku,
                                                                    active=True,
                                                                    is_deleted=False)
            except Exception as e:
                trade_all_price = PriceInquiryResult.objects.filter(Q(inquiry_type__title__icontains='خارج'),
                                                                    sku=sku,
                                                                    active=True,
                                                                    is_deleted=False)
        else:
            trade_all_price = PriceInquiryResult.objects.filter(Q(inquiry_type__title__icontains='خارج'),
                                                                sku=sku,
                                                                active=True,
                                                                is_deleted=False)

        data = list()
        for item in trade_all_price:
            obj = dict()
            obj['id'] = item.pk
            obj['sku'] = item.sku.pk
            obj['last_update_date'] = item.jalali_last_update_date
            obj['inquiry_type'] = item.inquiry_type.title
            obj['variants_json'] = item.variants_json
            obj['editor_user'] = item.editor_user.username
            data.append(obj)
        return JsonResponse({'items': data})


def bazar_all_prices(request):
    if request.method == 'GET':
        sku = request.GET.get('sku')
        if not sku.isdigit():
            return JsonResponse({'items': [{'invalid': 'item'}]})
        if q := request.GET.get('q'):
            try:
                bazar_all_price = PriceInquiryResult.valid_bazar_inquiry().filter(Q(inquiry_type__title__icontains='داخل'),
                                                                    Q(inquiry_type__title__icontains=q) | Q(pk__icontains=q),
                                                                    sku=sku,
                                                                    active=True,
                                                                    is_deleted=False)
            except Exception as e:
                print('exception')
                bazar_all_price = PriceInquiryResult.valid_bazar_inquiry().filter(Q(inquiry_type__title__icontains='داخل'),
                                                                    sku=sku,
                                                                    active=True,
                                                                    is_deleted=False)
        else:
            bazar_all_price = PriceInquiryResult.valid_bazar_inquiry().filter(Q(inquiry_type__title__icontains='داخل'),
                                                                sku=sku,
                                                                active=True,
                                                                is_deleted=False)

        data = list()
        for item in bazar_all_price:
            obj = dict()
            obj['id'] = item.pk
            obj['sku'] = item.sku.pk
            obj['last_update_date'] = item.jalali_last_update_date
            obj['inquiry_type'] = item.inquiry_type.title
            obj['variants_json'] = item.variants_json
            obj['editor_user'] = item.editor_user.username
            data.append(obj)
        return JsonResponse({'items': data})


def all_prices(request):
    if request.method == 'GET':
        sku = request.GET.get('sku')
        if not sku.isdigit():
            return JsonResponse({'items': [{'invalid': 'item'}]})
        if q := request.GET.get('q'):
            try:
                bazar_all_price = PriceInquiryResult.valid_bazar_inquiry().filter(Q(inquiry_type__title__icontains=q) | Q(pk__icontains=q),
                                                                    sku=sku,
                                                                    active=True,
                                                                    is_deleted=False)
            except Exception as e:
                print('exception')
                bazar_all_price = PriceInquiryResult.valid_bazar_inquiry().filter(sku=sku,
                                                                    active=True,
                                                                    is_deleted=False)
        else:
            bazar_all_price = PriceInquiryResult.objects.filter(sku=sku,
                                                                active=True,
                                                                is_deleted=False,
                                                                inquiry_type__title__icontains='خارج')
            bazar_all_price |= PriceInquiryResult.valid_bazar_inquiry().filter(active=True, is_deleted=False, sku=sku)

        data = list()
        for item in bazar_all_price:
            obj = dict()
            obj['inquiry_type_detector'] = 1 if item.inquiry_type.title.lower().__contains__('خارج') else 2
            obj['id'] = item.pk
            obj['sku'] = item.sku.pk
            obj['last_update_date'] = item.jalali_last_update_date
            obj['inquiry_type'] = item.inquiry_type.title
            obj['variants_json'] = item.variants_json
            obj['editor_user'] = item.editor_user.username
            data.append(obj)
        return JsonResponse({'items': data})


def inquiry_count(request):
    count = 0
    if sku := request.GET.get('sku'):
        item = Item.objects.filter(pk=sku).first()
        count = item.inquiry_count
    return JsonResponse({'res': count})


def get_inquiry_title(request, *args, **kwargs):
    allowed_inquiry = AllowedInquiry.objects.all()
    res = dict()
    for idx, item in enumerate(allowed_inquiry):
        res[f'title_{idx}'] = item.title
    return JsonResponse(res)


def get_transportation_method_title(request, *args, **kwargs):
    allowed_transportation = TradeTransportationMethod.objects.all()
    res = dict()
    for idx, item in enumerate(allowed_transportation):
        res[f'title_{idx}'] = [item.pk, f'{item.title}']
    return JsonResponse(res)


def pg_backup(request, *args, **kwargs):
    import os
    if request.user.is_superuser:
        # dbs = ['portal', 'product_db', 'product', 'micmod_ir']
        # dbs = ['mojtaba', 'e_shop', 'rana']
        db_config_for_backup = {
            'micmod_ir': {
                'NAME': 'micmod_ir',
                'USER': os.environ.get('PG_USER'),
                'PASSWORD': os.environ.get('PG_PASSWORD'),
                'HOST': os.environ.get('PG_HOST'),
                'PORT': os.environ.get('PG_PORT'),
                'BACKUP_PATH': os.environ.get('BACKUP_PATH')
            },
            'portal': {
                'NAME': 'portal',
                'USER': os.environ.get('PG_USER'),
                'PASSWORD': os.environ.get('PG_PASSWORD'),
                'HOST': os.environ.get('PG_HOST'),
                'PORT': os.environ.get('PG_PORT'),
                'BACKUP_PATH': os.environ.get('BACKUP_PATH')
            },
            'product_db': {
                'NAME': 'product_db',
                'USER': os.environ.get('PG_USER'),
                'PASSWORD': os.environ.get('PG_PASSWORD'),
                'HOST': os.environ.get('PG_HOST'),
                'PORT': os.environ.get('PG_PORT'),
                'BACKUP_PATH': os.environ.get('BACKUP_PATH')
            },
            'product': {
                'NAME': 'product',
                'USER': os.environ.get('PG_USER'),
                'PASSWORD': os.environ.get('PG_PASSWORD'),
                'HOST': os.environ.get('PG_HOST'),
                'PORT': os.environ.get('PG_PORT'),
                'BACKUP_PATH': os.environ.get('BACKUP_PATH')
            },
            'shop_db245': {
                'NAME': 'shop_db',
                'USER': os.environ.get('PG_USER_245'),
                'PASSWORD': os.environ.get('PG_PASSWORD_245'),
                'HOST': os.environ.get('PG_HOST_245'),
                'PORT': os.environ.get('PG_PORT_245'),
                'BACKUP_PATH': os.environ.get('BACKUP_PATH')
            },
            'product_db245': {
                'NAME': 'product_db',
                'USER': os.environ.get('PG_USER_245'),
                'PASSWORD': os.environ.get('PG_PASSWORD_245'),
                'HOST': os.environ.get('PG_HOST_245'),
                'PORT': os.environ.get('PG_PORT_245'),
                'BACKUP_PATH': os.environ.get('BACKUP_PATH')
            },
        }
        for k, v in db_config_for_backup.items():
            res = db_backup(v)
        cleanup_filesystem()
        return HttpResponse(res)
    raise PermissionDenied


def get_supplier_region(request, *args, **kwargs):
    q = request.GET.get('q')
    if q:
        s = Supplier.objects.filter(title=q).first()
        if s:
            return JsonResponse({'res': f'{s.country or "-"} -- {s.city or "-"}'})
    return JsonResponse({'res': f'--'})


def get_trade_transportation_method_json(request, *args, **kwargs):
    sku = request.GET.get('sku')
    supplier = request.GET.get('supplier')
    if sku:
        price_inquiry_result = PriceInquiryResult.objects.filter(sku=sku, active=True, is_deleted=False).order_by('-last_update_date').first()
        if price_inquiry_result and price_inquiry_result.trade_transportation_method_json:
            res = {'res': price_inquiry_result.trade_transportation_method_json}
            return JsonResponse(res)

        item = Item.objects.filter(sku=sku).first()
        if item and item.trade_transportation_method_json:
            res = {'res': item.trade_transportation_method_json}
            return JsonResponse(res)

        supplier_obj = Supplier.objects.filter(title=supplier).first()
        if supplier_obj and supplier_obj.trade_transportation_method_json:
            res = {'res': supplier_obj.trade_transportation_method_json}
            return JsonResponse(res)

        if item and item.purchase_group and item.purchase_group.trade_transportation_method_json:
            res = {'res': item.purchase_group.trade_transportation_method_json}
            return JsonResponse(res)

    if supplier:
        # if sku:
        #     price_inquiry_result = PriceInquiryResult.objects.filter(sku=sku, active=True, is_deleted=False).order_by(
        #         '-created_date').first()
        #     if price_inquiry_result and price_inquiry_result.trade_transportation_method_json:
        #         res = {'res': price_inquiry_result.trade_transportation_method_json}
        #         return JsonResponse(res)
        #
        #     item = Item.objects.filter(sku=sku).first()
        #     if item and item.trade_transportation_method_json:
        #         res = {'res': item.trade_transportation_method_json}
        #         return JsonResponse(res)
        #
        #     if supplier and supplier.trade_transportation_method_json:
        #         res = {'res': supplier.trade_transportation_method_json}
        #         return JsonResponse(res)
        #
        #     if item and item.purchase_group and item.purchase_group.trade_transportation_method_json:
        #         res = {'res': item.purchase_group.trade_transportation_method_json}
        #         return JsonResponse(res)

        supplier_obj = Supplier.objects.filter(title=supplier).first()
        if supplier_obj and supplier_obj.trade_transportation_method_json:
            res = {'res': supplier_obj.trade_transportation_method_json}
            return JsonResponse(res)

    return JsonResponse({"res": None})


def get_last_receipt_from_sepidar(request, *args, **kwargs):
    sku = request.GET.get('sku')
    item = Item.objects.filter(sku=sku).first()
    if item:
        res = SepidarApiCall.get_receipt_item(item_ref=item.sepidar_id_0)
        receipt = SepidarApiCall.get_receipt(pk=res.get('inventoryreceiptref'))
        receipt_date = receipt.get('date')
        receipt_number = receipt.get('number')
        currencyrate = res.get('currencyrate') or 1

        try:
            fee = res.get('price') / res.get('quantity')
            fee_in_base_currency = (res.get('price') / currencyrate) / res.get('quantity')
            currency = Currency.objects.filter(sepidar_id=res.get('currencyref')).first() or 'ریال'
        except Exception as e:
            fee = 0
            fee_in_base_currency = 0
            currency = '-'
        if receipt_date:
            d = datetime.datetime.fromisoformat(receipt_date)
            res.update({'created_date': f'{d.day} - {d.month} - {d.year}', 'number': receipt_number,
                        'fee': fee, 'fee_in_base_currency': fee_in_base_currency, 'currency': str(currency)})
    else:
        res = dict()
    return JsonResponse(res)



class CurrencyAmountList(LoginRequiredMixin, BaseView):
    model = CurrencyAmount
    template_name = 'inquiry/currency_amount.html'
    success_message = 'ذخیره شد'
    form_struct = {
        'form': CurrencyAmountForm,
        'childes': [
            {
                'form': '',
                'childes': [{}]
            },
        ]
    }

    def get_success_url(self):
        url = reverse_lazy('inquiry:currency_amount.view')
        return url

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['app_name'] = self.request.resolver_match.app_name
        return context

    def form_valid(self, form):
        x = super().form_valid(form)
        self.object.created_date = self.object.created_date + datetime.timedelta(hours=4)
        self.object.save()
        return x


class CurrencyAmountDatatableView(CustomAjaxDatatableView):
    model = CurrencyAmount
    title = 'currency amount'
    initial_order = [["id", "desc"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'

    def get_column_defs(self, request):
        cols = [
            {'name': 'id', 'title': "<div class='px-3' style='max-width:20px;'>شناسه</div>", 'className': 'mxw-50px'},
            {'name': 'pk', 'visible': False,},
            {'name': 'currency', 'visible': True, 'title': _('نوع ارز'),  'orderable': False, 'lookup_field': '__title__icontains' },
            # {'name': 'customs',  'title': "<div class='px-3' style='width:40px;'>یو گمرکی</div>"},
            {'name': 'open_rate',  'title': _('rate')},
            {'name': 'created_date', 'title': "<div class='px-3' style='width:40px;'>تاریخ ایجاد</div>"},
            # {'name': 'talar', 'title': "<div class='px-3' style='width:40px;'>یو تالار</div>", "searchable": False},
        ]

        return cols # self.get_columns(cols)

    def get_initial_queryset(self, request=None):
        qs = CurrencyAmount.objects.all()
        return qs

    def customize_row(self, row, obj):
        x = super().customize_row(row, obj)
        row['currency'] = '<a class="fw-bold" href="%s">%s</a>' % (
            reverse('inquiry:currency_amount.update', args=(obj.id,)),
            obj.currency.title if obj.currency else '_'
        )
        row['open_rate'] = "{:,}".format(int(obj.open_rate))
        row['created_date'] = '%s' % to_jalali_date(obj.created_date)


class SupplierAutocomplete(autocomplete.Select2ListView):

    def get_list(self):
        import re
        data = SepidarApiCall.get_bazar_supplier(self.request)
        q = self.q

        filtered = {
            k: v for k, v in data.items()
            if len(re.findall(r'[\u0600-\u06FF]', v)) >= 0
        }

        if q:
            reps = [["ي", "ی"], ["ك", "ک"]]
            for rep in reps:
                filtered_ky = {k: v.replace('ي', 'ی')
                                    .replace('ك', 'ک')
                                    .strip() for k, v in filtered.items()}

            filtered = {
                k: v for k, v in filtered_ky.items()
                if q.lower() in v.lower() and k is not None
            }

        return [(k, v) for k, v in filtered.items()]


def get_items_by_list(request):
    import pandas as pd
    q = request.GET.get('q', None)
    party_id = request.GET.get('party_id', 0)
    id_currency_ref = 1 #request.GET.get('id_currency_ref', None)
    # id_payment_method = request.GET.get('id_payment_method', None)
    id_payment_method = 'Cash' #id_payment_method.split(',')[-1] if id_payment_method else None
    # id_market_grade = request.GET.get('id_market_grade', None)
    # id_customer_grade = request.GET.get('id_customer_grade', None)
    id_customer_grade = 'Special' #id_customer_grade.split(',')[-1] if id_customer_grade else None
    id_price_setting = 1 # old customer price   #int(request.GET.get('price_setting')) if request.GET.get('price_setting') else -1
    quantity = 10000 #request.GET.get('quantity', None)
    reps = [["ي", "ی"], ["ك", "ک"]]
    obj = {}
    count = 0
    sku = []
    air = []
    sea = []
    express = []
    purchase_group = []
    if not q:
        # for rep in reps:
        #     q = q.replace(rep[1], rep[0])
        items = []  #sepidar_item.get_items(q, party_id)
        obj['items'] = []
        for item_ in items:
            if item_.code == '827':
                print(item_.code)
            item = {}
            try:
                item['id'] = item_.code
                item['itemid'] = item_.itemid
                item['text'] = item_.title
                item['f_date_cust'] = to_jalali(item_.f_date_cust, "%Y-%m-%d")  # goods_last_sale
                item['f_fee_cust'] = round_price(item_.f_fee_cust)  # goods_last_price
                item['f_qty_cust'] = round_price(item_.f_qty_cust)  # goods_total_sales
                item['q_date_cust'] = to_jalali(item_.quotation_date, "%Y-%m-%d")  # goods_q_last_sale
                item['q_fee_cust'] = round_price(item_.quotation_fee)  # goods_q_last_price
                item['q_qty_cust'] = item_.quotation_qty  # goods_q_total_sales
                item['f_qty_all'] = item_.f_qty_all
                item['min_price'] = round_price(item_.min_price)
                item['avg_price'] = round_price(item_.avg_price)
                item['max_price'] = round_price(item_.max_price)
                item['stock_qty'] = item_.stock_qty
                item['stock_qty_res'] = item_.stock_res_qty
                item['price_list'] = []
                try:
                    sku_item = old_sku_item = Item.objects.filter(sku=item_.code).first()
                    if sku_item:
                        item['moq'] = sku_item.batch_count
                        item['moq_box'] = sku_item.count_in_box
                        item['moq_main_box'] = sku_item.count_in_main_box
                    if sku_item and sku_item.parent and sku_item.active_main_item:
                        sku_item = sku_item.parent
                        item['parent_sku'] = sku_item.sku
                        item['parent_part_number'] = sku_item.part_number
                    price_inquiry_result: PriceInquiryResult = sku_item.price if sku_item else None
                    price_inquiry_result_bazar: PriceInquiryResult = old_sku_item.bazar_price if old_sku_item else None
                    if price_inquiry_result:
                        price_setting = PriceSettings.objects.filter(
                            pk=id_price_setting).first() if id_price_setting > 0 else price_inquiry_result.price_settings
                        # price_setting = price_inquiry_result.price_settings
                        price_inquiry_result.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        item["price_settings"] = price_setting.pk
                        trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                            pk__in=price_inquiry_result.trade_transportation_method_json.values()) if price_inquiry_result.trade_transportation_method_json else None
                        if trade_transportation_method_obj:
                            trade_transportation_method_obj |= TradeTransportationMethod.objects.filter(
                                Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))
                        else:
                            trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                                Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))

                        if str(id_currency_ref) == str(1):  # rial
                            item["rial_final_price"] = price_inquiry_result.rial_final_price
                            item["rial_final_price_new_order"] = price_inquiry_result.rial_final_price_new_order
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        v = item['rial_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'value': round(v.get('price'), 3) if v.get('price') > 1 else round(v.get('price'), 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:
                                for k, v in item["rial_final_price"].items():
                                    if isinstance(v, dict):
                                        v = v.get('price')
                                    item['price_list'].append({
                                        'type': k.lower(),
                                        'ref': None,
                                        'value': v,
                                        'title': price_inquiry_result.select_title(k),
                                        'access_type': None,
                                        'unique_title': k,  #+ '*',
                                        'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'seen': to_jalali(timezone.now()),  # when sales user see the price
                                        'lead_time': price_inquiry_result.lead_time,
                                        'variant_show': price_inquiry_result.variant_show,
                                    })
                        elif str(id_currency_ref) == str(2):  # rmb
                            item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        v = item['rmb_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'iqref': price_inquiry_result.pk,
                                            'value': round(v, 3) if v > 1 else round(v, 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:
                                for k, v in item["rmb_final_price"].items():
                                    price = item['rmb_final_price'][k].get('price')
                                    item['price_list'].append({
                                        'type': k.lower(),
                                        'ref': None,
                                        'iqref': price_inquiry_result.pk,
                                        'value': round(price, 3) if price > 1 else round(price, 5),
                                        'title': price_inquiry_result.select_title(k),
                                        'access_type': None,
                                        'unique_title': k,  # + '*',
                                        'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'jdate': to_jalali_date(price_inquiry_result.last_update_date),  # when inquiry submit
                                        'seen': to_jalali(timezone.now()),  # when sales user see the price
                                        'lead_time': price_inquiry_result.lead_time,
                                        'variant_show': price_inquiry_result.variant_show,
                                    })
                        item["price_update_date"] = to_jalali(price_inquiry_result.price_update_date, "%Y-%m-%d")
                    else:
                        item["rial_final_price"] = {'express': None, 'air': None, 'sea': None}
                        item["rial_final_price_new_order"] = {'express': None, 'air': None, 'sea': None}

                    if price_inquiry_result_bazar and price_inquiry_result_bazar.is_valid_time:
                        price_setting = price_inquiry_result_bazar.price_settings
                        price_inquiry_result_bazar.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        item["goods_price_market"] = price_inquiry_result_bazar.bazar_price
                        item["goods_market_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                        item["price_update_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                        item["market_expire_date"] = price_inquiry_result_bazar.bazar_expire_date.isoformat()
                        item['is_bazar'] = True
                        item['price_list'].append({
                            'type': "bazar",
                            'ref': None,
                            'iqref': price_inquiry_result_bazar.pk,
                            'value': item["goods_price_market"],
                            'title': "بازار",
                            'access_type': None,
                            'unique_title': "bazar",
                            'date': item["price_update_date"],  # when inquiry submit
                            'jdate': to_jalali_date(price_inquiry_result_bazar.price_update_date),  # when inquiry submit
                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                            "price_expire_date": price_inquiry_result_bazar.bazar_expire_date.isoformat(),
                            'lead_time': '',
                            'variant_show': price_inquiry_result_bazar.variant_show,
                        })
                    else:
                        item["goods_price_market"] = None
                        item["goods_market_date"] = None
                        item["market_expire_date"] = None
                except Exception as e:
                    show_error(e, __file__)

                obj['items'].append(item)
                count += 1
            except Exception as e:
                print(show_error(e, __file__))

        # local items
        local_items = Item.objects.all()
        for idx, item_ in enumerate(local_items):
            if idx % 100 == 0:
                print(f'count {idx}')
            item = {}
            try:
                item['id'] = item_.pk
                item['itemid'] = item_.sepidar_id_0
                item['text'] = item_.part_number
                item['moq'] = item_.batch_count
                item['moq_box'] = item_.count_in_box
                item['moq_main_box'] = item_.count_in_main_box
                item['price_list'] = []
                try:
                    sku_item: Item = item_.parent or item_
                    price_inquiry_result: PriceInquiryResult = sku_item.price if sku_item else None
                    price_inquiry_result_bazar: PriceInquiryResult = sku_item.bazar_price if sku_item else None
                    if price_inquiry_result:
                        price_setting = PriceSettings.objects.filter(
                            pk=id_price_setting).first() if id_price_setting > 0 else price_inquiry_result.price_settings
                        # price_setting = price_inquiry_result.price_settings
                        price_inquiry_result.set_discount_params(
                            quantity=quantity,
                            customer_grade=id_customer_grade,
                            payment_method=id_payment_method,
                            currency=id_currency_ref,
                            price_setting=price_setting
                        )
                        trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                            pk__in=price_inquiry_result.trade_transportation_method_json.values()) if price_inquiry_result.trade_transportation_method_json else None
                        if trade_transportation_method_obj:
                            trade_transportation_method_obj |= TradeTransportationMethod.objects.filter(
                                Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))
                        else:
                            trade_transportation_method_obj = TradeTransportationMethod.objects.filter(
                                Q(access_type__isnull=False) | Q(title__in=['air', 'sea', 'express']))
                        item["price_settings"] = price_setting.pk
                        if str(id_currency_ref) == str(1):  # rial
                            item["rial_final_price"] = price_inquiry_result.rial_final_price
                            item["rial_final_price_new_order"] = price_inquiry_result.rial_final_price_new_order
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        v = item['rial_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'value': round(v.get('price'), 3) if v.get('price') > 1 else round(
                                                v.get('price'), 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': to_jalali(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })

                            else:
                                rial_price = item["rial_final_price"]
                                sku.append(item.get('id'))
                                air.append(rial_price.get('air', {}).get('price', '-'))
                                sea.append(rial_price.get('sea', {}).get('price', '-'))
                                express.append(rial_price.get('express', {}).get('price', '-'))
                                purchase_group.append(sku_item.purchase_group.title)

                                # for k, v in item["rial_final_price"].items():
                                #     if isinstance(v, dict):
                                #         v = v.get('price')
                                #     item['price_list'].append({
                                #         'type': k.lower(),
                                #         'ref': None,
                                #         'value': v,
                                #         'title': price_inquiry_result.select_title(k),
                                #         'access_type': None,
                                #         'unique_title': k,  # + '*',
                                #         'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                #         'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                #         # when inquiry submit
                                #         'seen': to_jalali(timezone.now()),  # when sales user see the price
                                #         'lead_time': price_inquiry_result.lead_time,
                                #         'variant_show': price_inquiry_result.variant_show,
                                #     })
                        elif str(id_currency_ref) == str(2):  # rmb
                            item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                            if trade_transportation_method_obj:
                                for ttm in trade_transportation_method_obj:
                                    if ttm.title in item['rial_final_price']:
                                        v = item['rmb_final_price'][ttm.title]
                                        item['price_list'].append({
                                            'type': ttm.method.lower(),
                                            'ref': ttm.pk,
                                            'iqref': price_inquiry_result.pk,
                                            'value': round(v, 3) if v > 1 else round(v, 5),
                                            'title': price_inquiry_result.select_title(ttm.method),
                                            'access_type': ttm.access_type,
                                            'unique_title': ttm.title,
                                            'date': to_jalali(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                            # when inquiry submit
                                            'seen': to_jalali(timezone.now()),  # when sales user see the price
                                            'lead_time': price_inquiry_result.lead_time,
                                            'variant_show': price_inquiry_result.variant_show,
                                        })
                            else:

                                rial_price = item["rmb_final_price"]

                                sku.append(item.get('id'))
                                air.append(rial_price.get('air', {}).get('price', '-'))
                                sea.append(rial_price.get('sea', {}).get('price', '-'))
                                express.append(rial_price.get('express', {}).get('price', '-'))
                                purchase_group.append(sku_item.purchase_group.title)

                                # for k, v in item["rmb_final_price"].items():
                                #     price = item['rmb_final_price'][k].get('price')
                                #     item['price_list'].append({
                                #         'type': k.lower(),
                                #         'ref': None,
                                #         'iqref': price_inquiry_result.pk,
                                #         'value': round(price, 3) if price > 1 else round(price, 5),
                                #         'title': price_inquiry_result.select_title(k),
                                #         'access_type': None,
                                #         'unique_title': k,  # + '*',
                                #         'date': to_jalali(price_inquiry_result.last_update_date),  # when inquiry submit
                                #         'jdate': to_jalali_date(price_inquiry_result.last_update_date),
                                #         # when inquiry submit
                                #         'seen': to_jalali(timezone.now()),  # when sales user see the price
                                #         'lead_time': price_inquiry_result.lead_time,
                                #         'variant_show': price_inquiry_result.variant_show,
                                #     })
                        #     item['rmb_final_price'] = price_inquiry_result.rmb_final_price
                        # item["price_update_date"] = to_jalali(price_inquiry_result.price_update_date, "%Y-%m-%d")
                    else:
                        item["rial_final_price"] = {'express': None, 'air': None, 'sea': None}
                        item["rial_final_price_new_order"] = {'express': None, 'air': None, 'sea': None}

                    # if price_inquiry_result_bazar and price_inquiry_result_bazar.is_valid_time:
                    #     price_setting = price_inquiry_result_bazar.price_settings
                    #     price_inquiry_result_bazar.set_discount_params(
                    #         quantity=quantity,
                    #         customer_grade=id_customer_grade,
                    #         payment_method=id_payment_method,
                    #         currency=id_currency_ref,
                    #         price_setting=price_setting
                    #     )
                    #     item["goods_price_market"] = price_inquiry_result_bazar.bazar_price
                    #     item["goods_market_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                    #     item["price_update_date"] = to_jalali(price_inquiry_result_bazar.price_update_date, "%Y-%m-%d")
                    #     item["market_expire_date"] = price_inquiry_result_bazar.bazar_expire_date.isoformat()
                    #     item['is_bazar'] = True
                    # else:
                    #     item["goods_price_market"] = None
                    #     item["goods_market_date"] = None
                    #     item["market_expire_date"] = None
                except Exception as e:
                    show_error(e, __file__)

                obj['items'].append(item)
                count += 1
            except Exception as e:
                print(show_error(e, __file__))

    obj['total_count'] = count

    df = pd.DataFrame({
        'sku': sku,
        'air': air,
        'sea': sea,
        'express': express,
        'purchase_group': purchase_group
    })

    df.to_excel('out.xlsx', index=False)
    print('export to ex')

    return JsonResponse(obj, safe=False)

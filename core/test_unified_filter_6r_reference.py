"""Test-only column contracts extracted from 3e845028f552c3c58c904d5310fa9b89cd5a3b5c.

Do not import this module in production or refresh it from the candidate.
The existing Order frozen reference is in order/test_order_legacy_reference.py.
"""
from ajax_datatable import AjaxDatatableView
from translator import get_text as _
from factor.models import Factor
from micmod_base.models import Quotation
from order.models import OrderBazar
from tools.datatable import CustomAjaxDatatableView


class LegacyBazarColumns(AjaxDatatableView):
    model = OrderBazar
    title = 'order_list'
    initial_order = [["id", "des"], ]
    length_menu = [[10, 25, 50, -1], [10, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'
    show_column_filters = True
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, "className": 'id'},
        {'name': 'item', 'orderable': True, 'title': 'کد کالا', 'visible': True, 'lookup_field': '__sku__icontains',
         'className': 'item'},
        {'name': 'item__sepidar_id_0', 'visible': True, 'className': 'itemref d-none'},
        {'name': 'item__part_number', 'orderable': True, 'title': 'نام کالا', 'visible': True,
         'lookup_field': '__icontains', 'className': 'partnumber'},
        {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد', 'className': 'quantity'},
        {'name': 'buy_factor_quantity_in_sepidar', 'orderable': True, 'visible': True, 'title': '<div class="px-0">تعداد در<br>فاکتور خرید</div>', 'className': 'buy_factor_quantity_in_sepidar'},
        {'name': 'order_bazar_fis__fi__factor__id', 'orderable': True, 'title': 'فاکتور', 'visible': True,
         'lookup_field': '__icontains'},
        {'name': 'creator_user', 'title': 'ایجاد کننده', 'visible': True, 'orderable': True,
         'lookup_field': '__username__icontains'},
        {'name': 'created_date', 'orderable': True, 'visible': True, 'searchable': False},
        {'name': 'description', 'orderable': True, 'visible': True, 'title': 'توضیحات'},
        {'name': 'is_over', 'orderable': True, 'visible': True, 'title': 'خاتمه یافته'},
    ]


class LegacyFactorColumns(AjaxDatatableView):
    model = Factor
    title = 'currency_list'
    initial_order = [["id", "desc"], ]
    length_menu = [[15, 25, 50, -1], [15, 25, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cols = self.base_cols()

    def get_column_defs(self, request):
        if self.request.user.is_superuser:
            self.wh_column_defs(request)
            self.sales_column_defs(request)

        if self.request.user.base_group == 'wh':
            self.wh_column_defs(request)
        elif self.request.user.base_group == 'sales':
            self.sales_column_defs(request)
        elif self.request.user.base_group == 'office':
            self.office_column_defs(request)
        elif self.request.user.base_group == 'accounting':
            self.accounting_column_defs(request)
        else:
            self.cols.append({'name': 'q', 'visible': True, 'title': _('quotation'), 'lookup_field': '__pk__icontains', 'searchable': True, 'className': 'border'})
            self.cols.append({'name': 'q__payment_method', 'visible': True, 'title': _('روش پرداخت'), 'lookup_field': '__icontains', 'className': 'border'})
            self.cols.append({'name': 'sale_type', 'title': _('sale_type'), 'visible': True, 'searchable': False, 'orderable': True, 'lookup_field': '__title__icontains', 'className': 'border'},)
            self.cols.append({'name': 'self_discount', 'title': 'تخفیف', 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},)
            self.cols.append({'name': 'delivery_time', 'visible': True, 'searchable': True, 'title': _('delivery_time'), 'orderable': True, 'lookup_field': '__icontains', 'className': 'border'},)
            self.cols.append({'name': 'is_official', 'title': _('is_official'), 'visible': True, 'searchable': True, 'orderable': True, 'className': 'border'},)
            self.cols.append({'name': 'official_value', 'title': _('official_value'), 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},)

        self.remove_duplicate_col()
        # factor-bulk-2026-v1: column added after role-specific definitions
        self.cols.insert(0, {
            'name': 'bulk_select',
            'title': 'چاپ',
            'visible': True,
            'orderable': False,
            'searchable': False,
            'className': 'text-center factor-bulk-column',
        })
        return self.cols

    def office_column_defs(self, request):
        for col in [
            {'name': 'q', 'visible': True, 'title': _('quotation'), 'lookup_field': '__pk__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'wh_user', 'visible': True, 'title': _('wh_user'), 'lookup_field': '__username__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'checker', 'visible': True, 'title': _('accounting_user'), 'lookup_field': '__username__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'creator_user', 'visible': True, 'title': _('کارشناس مربوطه'),
             'lookup_field': '__username__icontains', 'className': 'border'},
            {'name': 'last_work_flow', 'visible': True, 'searchable': True, 'title': "مرحله", 'orderable': True,
             'lookup_field': '__current_state_name__icontains', 'className': 'border'},
            {'name': 'cancel', 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},
            {'name': 'description', 'visible': True, 'orderable': True, 'searchable': True,
             'lookup_field': '__icontains', 'className': 'border'},
            {'name': 'is_official', 'title': _('is_official'), 'visible': True, 'searchable': True, 'orderable': True,
             'className': 'border'},
            {'name': 'accounting_confirm', 'visible': True, 'orderable': True, 'searchable': True,
             'className': 'border'},
            {'name': 'comments', 'orderable': True, 'title': '<div>شرح عدم تایید مالی</div>', 'visible': True,
             'lookup_field': '__comment_content__icontains', 'className': 'border'},

        ]:
            self.cols.append(col)
        return self.cols

    def wh_column_defs(self, request):
        for col in [
            {'name': 'q', 'visible': True, 'title': _('quotation'), 'lookup_field': '__pk__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'wh_user', 'visible': True, 'title': _('wh_user'), 'lookup_field': '__username__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'checker', 'visible': True, 'title': _('accounting_user'), 'lookup_field': '__username__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'accounting_confirm', 'visible': True, 'orderable': True, 'searchable': True,
             'className': 'border'},
            {'name': 'creator_user', 'visible': True, 'title': _('کارشناس مربوطه'),
             'lookup_field': '__username__icontains', 'className': 'border'},
            {'name': 'last_work_flow', 'visible': True, 'searchable': True, 'title': "مرحله", 'orderable': True,
             'lookup_field': '__current_state_name__icontains', 'className': 'border'},
            {'name': 'accounting_confirm', 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},
            {'name': 'sepidar_number', 'visible': True, 'orderable': True, 'title': 'شماره سپیدار', 'className': 'border'},
            {'name': 'sepidar_inventory_delivery_number', 'visible': True, 'orderable': True, 'title': 'حواله سپیدار', 'className': 'border'},
            {'name': 'cancel', 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},
            {'name': 'description', 'visible': True, 'title': '<div style="width:150px;">توضیحات</div>',
             'orderable': True, 'searchable': True,
             'lookup_field': '__icontains', 'className': 'border'},
        ]:
            self.cols.append(col)
        return self.cols

    def sales_column_defs(self, request):
        for col in [
            {'name': 'is_reserve', 'visible': True, 'title': _('is_reserve'), 'searchable': True, 'className': 'border'},
            {'name': 'wh_user', 'visible': True, 'title': _('wh_user'), 'lookup_field': '__username__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'checker', 'visible': True, 'title': _('accounting_user'), 'lookup_field': '__username__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'creator_user', 'visible': True, 'title': _('کارشناس مربوطه'),
             'lookup_field': '__username__icontains', 'className': 'border'},
            {'name': 'accounting_confirm', 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},
            {'name': 'comments', 'orderable': True, 'title': '<div>شرح عدم تایید مالی</div>', 'visible': True,
             'lookup_field': '__comment_content__icontains', 'className': 'border'},
            {'name': 'q__currency_ref', 'visible': True, 'searchable': True, 'title': "نوع ارز", 'orderable': True,
             'lookup_field': '__title__icontains', 'className': 'border'},
            {'name': 'last_work_flow', 'visible': True, 'searchable': True, 'title': "مرحله", 'orderable': True,
             'lookup_field': '__current_state_name__icontains', 'className': 'border'},
            {'name': 'sepidar_number', 'visible': True, 'orderable': True, 'title': 'شماره سپیدار', 'className': 'border'},
            {'name': 'cancel', 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},
            {'name': 'description', 'visible': True, 'orderable': True, 'searchable': True,
             'lookup_field': '__icontains', 'className': 'border'},
            {'name': 'q', 'visible': True, 'title': _('quotation'), 'lookup_field': '__pk__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'q__payment_method', 'visible': True, 'title': _('payment_method'), 'lookup_field': '__icontains',
             'className': 'border'},
            {'name': 'sale_type', 'title': _('sale_type'), 'visible': True, 'searchable': False, 'orderable': True,
             'lookup_field': '__title__icontains', 'className': 'border'},
            {'name': 'self_discount', 'title': 'تخفیف', 'visible': True, 'orderable': True, 'searchable': True,
             'className': 'border'},
            {'name': 'delivery_time', 'visible': True, 'searchable': True, 'title': _('delivery_time'),
             'orderable': True, 'lookup_field': '__icontains', 'className': 'border'},
            {'name': 'is_official', 'title': _('is_official'), 'visible': True, 'searchable': True, 'orderable': True,
             'className': 'border'},
            {'name': 'official_value', 'title': _('official_value'), 'visible': True, 'orderable': True,
             'searchable': True, 'className': 'border'},
            {'name': 'official_factor_for_this_factor', 'visible': True, 'orderable': True,
             'title': f"<div style='width:60px; text-wrap:auto;'>{_('official_factor_for_this_factor')}</div>",
             'className': 'border'},
            {'name': 'official_factor_send_with_this_factor', 'visible': True, 'orderable': True,
             'title': f"<div style='width:80px; text-wrap:auto;'>{_('official_factor_send_with_this_factor')}</div>",
             'className': 'border'},
        ]:
            self.cols.append(col)
        return self.cols

    def accounting_column_defs(self, request):
        for col in [
            {'name': 'total_price', 'visible': True, 'orderable': True,
             'title': f"<div style='width:80px; text-wrap:auto;'>جمع مبلغ </div>",
             'className': 'border'},
            {'name': 'wh_user', 'visible': True, 'title': _('wh_user'), 'lookup_field': '__username__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'checker', 'visible': True, 'title': _('accounting_user'), 'lookup_field': '__username__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'creator_user', 'visible': True, 'title': _('کارشناس مربوطه'),
             'lookup_field': '__username__icontains', 'className': 'border'},
            {'name': 'accounting_confirm', 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},
            {'name': 'comments', 'orderable': True, 'title': '<div>شرح عدم تایید مالی</div>', 'visible': True,
             'lookup_field': '__comment_content__icontains', 'className': 'border'},
            {'name': 'q__currency_ref', 'visible': True, 'searchable': True, 'title': "نوع ارز", 'orderable': True,
             'lookup_field': '__title__icontains', 'className': 'border'},
            {'name': 'last_work_flow', 'visible': True, 'searchable': True, 'title': "مرحله", 'orderable': True,
             'lookup_field': '__current_state_name__icontains', 'className': 'border'},
            {'name': 'sepidar_number', 'visible': True, 'orderable': True, 'title': 'شماره سپیدار', 'className': 'border'},
            {'name': 'cancel', 'visible': True, 'orderable': True, 'searchable': True, 'className': 'border'},
            {'name': 'description', 'visible': True, 'title': '<div style="width:150px;">توضیحات</div>',
             'orderable': True, 'searchable': True,
             'lookup_field': '__icontains', 'className': 'border'},
            {'name': 'q', 'visible': True, 'title': _('quotation'), 'lookup_field': '__pk__icontains',
             'searchable': True, 'className': 'border'},
            {'name': 'q__payment_method', 'visible': True, 'title': _('روش پرداخت'), 'lookup_field': '__icontains',
             'className': 'border'},
            {'name': 'sale_type', 'title': _('sale_type'), 'visible': True, 'searchable': True, 'orderable': True,
             'lookup_field': '__title__icontains', 'className': 'border'},
            {'name': 'self_discount', 'title': 'تخفیف', 'visible': True, 'orderable': True, 'searchable': True,
             'className': 'border'},
            {'name': 'is_official', 'title': _('is_official'), 'visible': True, 'searchable': True, 'orderable': True,
             'className': 'border'},
            {'name': 'official_value', 'title': _('official_value'), 'visible': True, 'orderable': True,
             'searchable': True, 'className': 'border'},
            {'name': 'official_factor_for_this_factor', 'visible': True, 'orderable': True,
             'title': f"<div style='width:60px; text-wrap:auto;'>{_('official_factor_for_this_factor')}</div>",
             'className': 'border'},
            {'name': 'official_factor_send_with_this_factor', 'visible': True, 'orderable': True,
             'title': f"<div style='width:80px; text-wrap:auto;'>{_('official_factor_send_with_this_factor')}</div>",
             'className': 'border'},
            {'name': 'total_price', 'visible': True, 'orderable': True,
             'title': f"<div style='width:80px; text-wrap:auto;'>جمع مبلغ </div>",
             'className': 'border'},
        ]:
            self.cols.append(col)
        return self.cols

    def base_cols(self):
        self.cols = [
            AjaxDatatableView.render_row_tools_column_def(),
            {'name': 'pk', 'visible': False, 'className': 'currency-search'},
            {'name': 'id', 'visible': True, 'orderable': True, 'title': _('code'), 'className': 'border'},
            {'name': 'created_date', 'visible': True, 'orderable': True, 'title': "<div style='min-width:60px'>تاریخ</div>", 'className': 'border'},
            {'name': 'q__customer_party_id', 'visible': True, 'title': _('customer'),
             'lookup_field': '__title__icontains', 'searchable': True, 'className': 'border'},
            {'name': 'last_work_flow__to_user', 'visible': True, 'searchable': True, 'title': "متعلق به",
             'orderable': True,
             'lookup_field': '__username__icontains', 'className': 'border'},
            {'name': 'request_cancel', 'visible': True, 'orderable': True, 'title': _('درخواست کنسل'), 'className': 'border'},
        ]
        return self.cols

    def remove_duplicate_col(self):
        seen = set()
        unique_cols = []
        for col in self.cols:
            name = col.get('name')
            if name not in seen:
                unique_cols.append(col)
                seen.add(name)
        self.cols = unique_cols


class LegacyQuotationColumns(CustomAjaxDatatableView):
    model = Quotation
    title = 'currency_list'
    initial_order = [["pk", "desc"], ]
    length_menu = [[6, 10, 15, 50, -1], [6, 10, 15, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'

    # def get_render_row_details_template_name(self, request, *args, **kwargs):
    #     return 'quotation_quik_edit.html'

    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'bulk_select', 'visible': True, 'orderable': False,
         'searchable': False, 'title': 'انتخاب چاپ',
         'className': 'quotation-bulk-column text-center'},
        {'name': 'factor_create', 'orderable': False, 'visible': True, 'searchable': False, 'title': '<div class="px-0">ایجاد فاکتور</div>', 'className': 'py-1 border currency-search'},
        {'name': 'pk', 'visible': True, 'title': _('code'), 'className': 'py-1 border currency-search'},
        {'name': 'id', 'visible': False, },
        {'name': 'title', 'visible': True, 'title': _('title'), 'className': 'py-1 border', 'lookup_field': '__icontains', 'searchable': False},
        {'name': 'customer_party_id', 'visible': True, 'title': _('customer_name'), 'className': 'py-1 border', 'orderable': False, 'lookup_field': '__title__icontains'},
        {'name': 'created_date', 'title': '<div class="px-2">تاریخ ایجاد</div>', 'visible': True, 'orderable': True, 'searchable': False},
        {'name': 'expiration_date', 'title': '<div class="px-2">تاریخ انقضا</div>', 'visible': True, 'orderable': True, 'searchable': False},
        {'name': 'creator_user', 'visible': True, 'orderable': True, 'lookup_field': '__profile__first_name__icontains'},
        {'name': 'last_work_flow__to_user', 'title': 'متعلق به', 'visible': True, 'orderable': True, 'lookup_field': '__profile__first_name__icontains'},
        {'name': 'description', 'visible': True, 'orderable': True, 'searchable': False, 'title': '<div style="width:100px;">توضیحات</div>'},
        {'name': 'inquiry_status', 'title': 'وضعیت استعلام', 'visible': True, 'orderable': False, 'searchable': False},
        {'name': 'not_over', 'title': 'وضعیت استهلاک','visible': True, 'orderable': False, 'searchable': False},
        {'name': 'last_work_flow','title': 'آخرین وضعیت', 'visible': True, 'orderable': True, 'lookup_field': '__current_state_name__icontains'},
        {'name': 'inquiry_duration', 'title': 'طول استعلام', 'visible': True, 'searchable': False, 'orderable': False, 'className': 'text-center text-nowrap px-1 py-0', 'width': '1%'},
        {'name': 'sepidar_number', 'title': "کد سپیدار", 'visible': True, 'orderable': True},
        {'name': 'cancel', 'visible': True, 'orderable': True},
        {'name': 'comment', 'visible': True, 'title': '<div class="px-10">نظرات</div>', 'searchable': False},
        {'name': 'description_sales', 'visible': True, 'title': '<div class="px-10">توضیحات فروش</div>', 'searchable': True},
        {'name': 'quotation__goods_code_fk', 'visible': True, 'title': '<div class="px-1">جستجوی کالا</div>', 'searchable': True, 'lookup_field': '__sku__iexact'},
        {'name': 'sales_admin_confirm', 'visible': True, 'orderable': True},
    ]

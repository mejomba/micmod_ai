"""Test-only reference from 3e845028f552c3c58c904d5310fa9b89cd5a3b5c.

Frozen pre-migration Order list predicates and column definitions. Comments
removed; class renamed, no mutation of production initial_order; scalar
forecast filter frozen below. The class is never routed or used by production.
Row rendering is also frozen, with the already corrected packing URL alias.
Keep baseline fixed: do not update this oracle to match a regression.
"""
import jdatetime
from ajax_datatable.views import AjaxDatatableView
from django.db.models import (
    Count, DurationField, ExpressionWrapper, F, FloatField, OuterRef,
    Prefetch, Q, Subquery, Sum, Value,
)
from django.db.models.functions import Coalesce, NullIf
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_date

from .models import Order, OrderPaymentItem, PackingItem
from .forecast_presentation import STATUSES
from .order_list_access import can_view_order_payments
from .trade_payment_filters import apply_payment_filter
from .trade_payment_schedule import render_payment_links, render_payment_schedule
from tools.utils import parse_number
from translator import get_text as _


def legacy_forecast_filter(qs, data):
    status = data.get('forecast_status')
    if status == 'missing':
        qs = qs.filter(forecast_status_code__isnull=True)
    elif status in STATUSES:
        qs = qs.filter(forecast_status_code=status)
    for key, lookup in [('forecast_from','estimated_arrive_date__date__gte'),('forecast_to','estimated_arrive_date__date__lte')]:
        raw = data.get(key)
        if raw:
            try:
                value = parse_date(raw)
            except (TypeError,ValueError):
                value = None
            if value:
                qs = qs.filter(**{lookup:value})
    return qs


class LegacyOrderListReference(AjaxDatatableView):
    model = Order
    title = 'order_list'
    initial_order = [["created_date", "des"], ]
    length_menu = [[10, 20, 50, -1], [10, 20, 50, 'همه (ممکن است کمی طول بکشد)']]
    search_values_separator = '+'
    render_row_details_template_name = 'sku_list_detail.html'
    show_column_filters = True
    column_defs = [
        AjaxDatatableView.render_row_tools_column_def(),
        {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, },
        {'name': 'order_number', 'orderable': True, 'title': 'Order No', 'visible': True},
        {'name': 'order_title', 'orderable': True, 'visible': True, },
        {'name': 'order_method', 'orderable': False, 'visible': True, 'searchable': False},
        {'name': 'last_work_flow', 'title': 'status', 'visible': True, 'orderable': True,
         'lookup_field': '__current_state_name__icontains'},
        {'name': 'estimated_arrive_date', 'orderable': False, 'searchable': False, 'title': 'Estimated Arrive Date', 'visible': True},
        {'name': 'creator_user', 'title': 'creator_user', 'visible': True, 'orderable': True, 'lookup_field': '__username__icontains'},
        {'name': 'trade_user', 'title': 'trade_user', 'visible': True, 'orderable': True, 'lookup_field': '__username__icontains'},
        {'name': 'item', 'orderable': True, 'title': '<span data-key="sku">SKU</span>', 'visible': True, 'lookup_field': '__sku__icontains'},
        {'name': 'item__part_number', 'orderable': True, 'title': 'Part Number(S)', 'visible': True, 'lookup_field': '__icontains'},
        {'name': 'customer_party_id', 'orderable': True, 'title': 'Customer', 'visible': True, 'lookup_field': '__title__icontains'},
        {'name': 'item_trade', 'orderable': True, 'title': 'SKU (T)', 'visible': True, 'lookup_field': '__sku__icontains'},
        {'name': 'item_trade__part_number', 'orderable': True, 'title': 'part number(T)', 'visible': True, 'lookup_field': '__icontains'},
        {'name': 'qi__quotation__id', 'orderable': True, 'title': 'Pre Invoice No', 'visible': True, 'lookup_field': '__icontains'},
        {'name': 'created_date', 'orderable': True, 'visible': True, },
        {'name': 'transportation_method', 'orderable': True, 'visible': True, 'title': 'Transportation Method'},
        {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'Request Qty', },
        {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'Sales Description'},
        {'name': 'quantity_trade', 'orderable': True, 'visible': True, 'title': 'Order Qty (T)', },
        {'name': 'co_conf', 'searchable': False, 'orderable': False, 'visible': True, 'title': 'زمان تایید مهندس', },
        {'name': 'commitment_date_difference', 'searchable': False, 'orderable': False, 'visible': True, 'title': 'اختلاف تاریخ تعهد', },
    ]

    def get_gio_annotated_qs(self, qs):
        return qs.annotate(
            final_quantity_db_annotate=Coalesce(
                NullIf(F('quantity_mac'), Value(0.0)),
                NullIf(F('quantity_trade'), Value(0.0)),
                F('quantity'),
                Value(0.0),
                output_field=FloatField()
            ),
            total_arrived_db=Coalesce(
                Sum('gio_items__quantity', filter=Q(gio_items__is_deleted=False)),
                Value(0.0),
                output_field=FloatField()
            ),
        )

    def _get_expressions(self):
        final_qty = Coalesce(
            NullIf(F('quantity_mac'), Value(0.0)),
            NullIf(F('quantity_trade'), Value(0.0)),
            NullIf(F('quantity'), Value(0.0)),
            Value(0.0),
            output_field=FloatField()
        )
        final_price = Coalesce(
            NullIf(F('price'), Value(0.0)),
            NullIf(F('price_mac'), Value(0.0)),
            NullIf(F('price_trade'), Value(0.0)),
            Value(0.0),
            output_field=FloatField()
        )
        payment_subquery = Subquery(
            OrderPaymentItem.objects.filter(
                order=OuterRef('pk'),
                is_deleted=False
            ).values('order').annotate(
                total=Sum('total_amount')
            ).values('total')[:1],
            output_field=FloatField()
        )
        packing_subquery = Subquery(
            PackingItem.objects.filter(
                order=OuterRef('pk'),
                is_deleted=False
            ).values('order').annotate(
                total=Sum('wh_receipt_quantity')
            ).values('total')[:1],
            output_field=FloatField()
        )
        return final_qty, final_price, payment_subquery, packing_subquery

    def get_packing_payment_annotated_qs(self, qs):
        final_qty, final_price, payment_subquery, packing_subquery = self._get_expressions()
        return qs.annotate(
            final_quantity_db_annotate=final_qty,
            total_price_db=ExpressionWrapper(final_price * final_qty, output_field=FloatField()),
            total_payment_db=Coalesce(payment_subquery, Value(0.0), output_field=FloatField()),
            total_packing_db=Coalesce(packing_subquery, Value(0.0), output_field=FloatField()),
        )

    def get_initial_queryset(self, request=None):

        duplicate_codes = Order.objects.values(
            'item'
        ).annotate(
            cnt=Count('id')
        ).filter(
            cnt__gt=1
        ).values_list('item', flat=True)

        q = request.POST.get('q')
        filter_value = request.POST.get('filter_value')
        filter_type = request.POST.get('filter_type')
        filter_stage = request.POST.get('filter_stage')
        user_group = request.user.base_group

        if self.request.user.is_superuser:
            qs = self.model.objects.all()
        elif user_group == 'sales':
            qs = self.model.objects.filter(is_deleted=False, cancel=False, is_bazar=False).filter(~Q(order_title__icontains='خودکار'))

        elif user_group == 'mac':
            mac_filter = Q(buy_operator='mac') | Q(pay_operator='mac') | Q(apply_mac=True)
            qs = self.model.objects.filter(mac_filter, is_deleted=False).distinct()

        elif user_group == 'trade':
            qs = self.model.objects.filter(is_deleted=False, cancel=False, is_bazar=False).filter(
                ~Q(order_title__icontains='خودکار')).filter(~Q(last_work_flow__current_state_name="پیش نویس"))

        elif user_group == 'bazar':
            qs = self.model.objects.filter(is_bazar=True)

        else:
            qs = self.model.objects.all()

        if q == 'all':
            pass
        elif q == 'active':
            qs = qs.filter(cancel=False, is_deleted=False, sales_admin_cancel=False)

        elif q == 'dependent':
            qs = qs.filter(
                cancel=True,
                last_work_flow__current_state_name='تایید مدیر فروش', sales_admin_cancel=False
            )

        elif q == 'need_sale_admin_confirmation':
            qs = qs.filter(
                cancel=False,
                last_work_flow__current_state_name='تایید مدیر فروش', sales_admin_cancel=False
            )

        elif q == 'bazar_user':
            qs = qs.filter(is_bazar=True)

        elif q == 'not_complete':

            not_complete_order = Q()

            orders = qs.filter(cancel=True, sales_admin_cancel=False)

            for order in orders:
                not_complete = 0

                for item in order.order_base_items.all():
                    not_complete += item.quantity

                res = not_complete - order.quantity

                if res < 0:
                    not_complete_order |= Q(id=order.id)

            if not_complete_order:
                qs = qs.filter(not_complete_order)
            else:
                qs = qs.none()

        elif q == 'is_wh':
            qs = qs.filter(is_wh=True, sales_admin_cancel=False)

        elif q == 'is_trade':
            qs = qs.filter(
                is_wh=False,
                is_bazar=False, sales_admin_cancel=False
            )

        elif q == 'quantity_difference':
            has_mac_diff = Q(quantity_mac__isnull=False) & ~Q(quantity_mac=F('quantity')) & ~Q(quantity_mac=0.0)
            has_trade_diff = Q(quantity_trade__isnull=False) & ~Q(quantity_trade=F('quantity')) & ~Q(quantity_trade=0.0)
            qs = qs.filter(has_mac_diff | has_trade_diff, is_deleted=False, sales_admin_cancel=False).distinct()


        elif q == 'has_delay':
            qs = qs.filter(delay_reason__isnull=False, is_deleted=False, sales_admin_cancel=False)

        elif q == 'has_error':
            if request.user.is_superuser or request.user.groups.filter(name='sales_user'):
                qs = qs.filter(
                    comments__comment_title='R', last_work_flow__current_state_name__in=['پیش نویس', 'تایید مدیر فروش']
                    , is_deleted=False, sales_admin_cancel=False
                ).distinct()

        elif q == 'pcb_item':
            qs = qs.filter(item__purchase_group__title='PCB', is_deleted=False, sales_admin_cancel=False).distinct()

        elif q == 'back':
            qs = qs.filter(
                last_work_flow__wf_status=2, is_deleted=False, sales_admin_cancel=False, last_work_flow__current_state_name__in=['تایید مدیر فروش']
            )

        elif q == 'is_sample':
            qs = qs.filter(
                is_sample=True, is_deleted=False, sales_admin_cancel=False
            )
        elif q == 'is_force_order':
            qs = qs.filter(
                is_force_order=True, is_deleted=False, sales_admin_cancel=False
            )
        elif q == 'cancel_request':
            qs = qs.filter(
                comments__comment_title='U', last_work_flow__current_state_name__in=['تایید بازرگانی', 'تایید مهندس', 'ارسال به تامین کننده']
                , sales_admin_cancel=False, is_deleted=False
            ).distinct()
        elif q == 'cancel':
            qs = qs.filter(sales_admin_cancel=True, cancel_check=False)
        elif q == 'cancel_denied':
            qs = qs.filter(
                comments__comment_title='V'
                , sales_admin_cancel=False, is_deleted=False
            ).distinct()
        elif q == 'gio_complete':
            qs = self.get_gio_annotated_qs(qs)
            qs = qs.filter(
                total_arrived_db__gte=F('final_quantity_db_annotate'),
                final_quantity_db_annotate__gt=0, last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'],
                is_deleted=False, sales_admin_cancel=False
            ).distinct()
        elif q == 'gio_incomplete':
            qs = self.get_gio_annotated_qs(qs)
            qs = qs.filter(
                final_quantity_db_annotate__gt=0,
                total_arrived_db__lt=F('final_quantity_db_annotate'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], is_deleted=False, sales_admin_cancel=False
            ).distinct()
        elif q == 'payment_complete':
            qs = self.get_packing_payment_annotated_qs(qs).filter(
                total_price_db__gt=0,
                total_payment_db__gte=F('total_price_db'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], sales_admin_cancel=False
            ).distinct()

        elif q == 'payment_incomplete':
            qs = self.get_packing_payment_annotated_qs(qs).filter(
                total_price_db__gt=0,
                total_payment_db__lt=F('total_price_db'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], sales_admin_cancel=False
            ).distinct()

        elif q == 'packing_complete':
            qs = self.get_packing_payment_annotated_qs(qs).filter(
                final_quantity_db_annotate__gt=0,
                total_packing_db__gte=F('final_quantity_db_annotate'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], sales_admin_cancel=False
            ).distinct()

        elif q == 'packing_incomplete':
            qs = self.get_packing_payment_annotated_qs(qs).filter(
                final_quantity_db_annotate__gt=0,
                total_packing_db__lt=F('final_quantity_db_annotate'),
                last_work_flow__current_state_name__in=['پرداخت / PACKING / GIO'], sales_admin_cancel=False
            ).distinct()
        elif q == 'has_customer_prepaid':
            qs = qs.filter(has_customer_prepaid=True)
        elif q == 'duplicated_codes':
            qs = qs.filter(last_work_flow__current_state_name__in=['پیش نویس', 'تایید مدیر فروش'],
                           item__in=duplicate_codes).order_by('item_id')

        elif q == 'commitment_date_difference':
            qs = qs.annotate(commitment_date_differences=ExpressionWrapper(
                F('trade_commitment_date') - F('commitment_date_to_customer'),
                output_field=DurationField()))
        elif q == 'my_orders':
            qs = qs.filter(creator_user=request.user)

        if filter_type == 'my_orders':
            qs = qs.filter(trade_user=request.user)
        if filter_type == 'specific_expert':
            if filter_stage:
                qs = qs.filter(trade_user_id=filter_value, last_work_flow__current_state_name=filter_stage)
            qs = qs.filter(trade_user_id=filter_value)



        if can_view_order_payments(request.user):
            self.payment_filter_mode = request.POST.get('payment_filter', '')
            self.payment_filter_error = ''
            self.payment_summary_date = timezone.localdate()
            try:
                qs = apply_payment_filter(
                    qs, self.payment_filter_mode,
                    request.POST.get('payment_start'), request.POST.get('payment_end'),
                    self.payment_summary_date,
                )
            except ValueError as exc:
                self.payment_filter_error = str(exc)
                qs = qs.none()
            qs = qs.annotate(list_order_currency_title=F('currency__title_en')).prefetch_related(
                Prefetch(
                    'order_payment_items',
                    queryset=OrderPaymentItem.objects.filter(is_deleted=False).select_related(
                        'payment__currency', 'currency'
                    ).order_by('pay_date', 'pk'),
                    to_attr='list_payment_items',
                )
            )
        from .forecast_presentation import annotate_order_forecasts
        return legacy_forecast_filter(annotate_order_forecasts(qs.distinct()), request.POST)

    def get_column_defs(self, request):
        if self.request.user.base_group == 'bazar':
            self.column_defs = [
                AjaxDatatableView.render_row_tools_column_def(),
                {'name': 'id', 'title': "شناسه", 'orderable': True, 'visible': True, },
                {'name': 'order_number', 'orderable': True, 'title': 'Order No', 'visible': True},
                {'name': 'order_title', 'orderable': True, 'visible': True, 'title': "عنوان سفارش"},
                {'name': 'last_work_flow', 'title': 'وضعیت', 'visible': True, 'orderable': True, 'lookup_field': '__current_state_name__icontains'},
                {'name': 'item', 'orderable': True, 'title': 'کد کالا', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item__part_number', 'orderable': True, 'title': 'پارت نامبر', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'qi__quotation__id', 'orderable': True, 'title': 'پیش فاکتور', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'created_date', 'orderable': True, 'visible': True, },
                {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد', },
                {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'توضیحات فروش'},
                {'name': 'trade_user', 'title': 'trade_user', 'visible': True, 'orderable': True,
                 'lookup_field': '__username__icontains'},
            ]
        elif self.request.user.base_group == 'sales':
            self.column_defs = [
                AjaxDatatableView.render_row_tools_column_def(),
                {'name': 'id', 'title': "id", 'orderable': True, 'visible': True, },
                {'name': 'order_status_icon', 'title': 'ایکون سفارش', 'visible': True, 'orderable': False,
                 'searchable': False},
                {'name': 'last_work_flow', 'title': '<div class="px-4">وضعیت</div>', 'visible': True, 'orderable': True,
                 'lookup_field': '__current_state_name__icontains'},
                {'name': 'order_number', 'orderable': True, 'title': 'شماره سفارش', 'visible': True},
                {'name': 'order_title', 'orderable': False, 'visible': True, },
                {'name': 'title', 'orderable': False, 'visible': True, },
                {'name': 'comments', 'orderable': True, 'title': '<div>خطای بازرگانی</div>', 'visible': True, 'lookup_field': '__comment_content__icontains'},
                {'name': 'item', 'orderable': True, 'title': 'کالا (فروش)', 'visible': True,
                 'lookup_field': '__sku__icontains'},
                {'name': 'item__part_number', 'orderable': True, 'title': 'پارت نامبر (فروش)', 'visible': True,
                 'lookup_field': '__icontains'},
                {'name': 'item_trade', 'orderable': True, 'title': 'کالا (بازرگانی)', 'visible': True,
                 'lookup_field': '__sku__icontains'},
                {'name': 'item_trade__part_number', 'orderable': True, 'title': 'پارت نامبر (بازرگانی)',
                 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'customer_party_id', 'orderable': True, 'title': '<div class="px-5">مشتری</div>',
                 'visible': True, 'lookup_field': '__title__icontains'},
                {'name': 'jalali_created_date', 'title': '<div class="px-2">تاریخ ایجاد</div>', 'orderable': False,
                 'visible': True, 'searchable': False},
                {'name': 'trade_commitment_date', 'title': 'تاریخ تعهد بازرگانی', 'visible': True, 'searchable': False, 'orderable': True, },
                {'name': 'commitment_date_to_customer', 'title': 'تاریخ تعهد به مشتری', 'orderable': True,
                 'visible': True, 'searchable': False,},
                {'name': 'commitment_date_difference', 'searchable': False, 'orderable': False, 'visible': True,
                 'title': 'اختلاف تاریخ تعهد', },
                {'name': 'estimated_arrive_date', 'title': 'تخمین زمان رسیدن', 'visible': True, 'searchable': False, 'orderable': False, },
                {'name': 'creator_user', 'title': 'ایجاد کننده', 'visible': True, 'orderable': True, 'lookup_field': '__username__icontains'},
                {'name': 'qi__quotation__id', 'orderable': True, 'title': 'پیش فاکتور', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'created_date', 'orderable': True, 'visible': False, },
                {'name': 'transportation_method', 'orderable': True, 'visible': True, 'title': 'روش حمل'},
                {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'تعداد (فروش)', },
                {'name': 'quantity_trade', 'orderable': True, 'visible': True, 'title': 'تعداد (بازرگانی)', },
                {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'توضیحات (فروش)'},
                {'name': 'packing', 'searchable': False, 'orderable': False, 'visible': True,
                 'title': '<div class="px4">پکینگ</div>', },
                {'name': 'trade_user', 'title': 'کارشناس بازرگانی', 'visible': True, 'orderable': True,
                 'lookup_field': '__username__icontains'},
                {'name': 'co_conf', 'searchable': False, 'orderable': False, 'visible': True, 'title': 'زمان تایید مهندس', },
                {'name': 'gio', 'searchable': False, 'orderable': False, 'visible': True, 'title': '<div class"px-4">GIO</div>', },

            ]
            _sales_priority = [
                ('order_status_icon', 'آیکون'),
                ('last_work_flow', 'وضعیت'),
                ('order_number', 'شماره سفارش'),
                ('item', 'کد کالا'),
                ('item__part_number', 'عنوان کالا'),
                ('customer_party_id', 'مشتری'),
                ('jalali_created_date', 'تاریخ درخواست'),
                ('commitment_date_to_customer', 'تاریخ تعهد'),
                ('estimated_arrive_date', 'تاریخ رسیدن بار'),
                ('qi__quotation__id', 'شماره پیش\u200cفاکتور'),
                ('transportation_method', 'روش حمل'),
                ('quantity', 'تعداد درخواست'),
                ('quantity_trade', 'تعداد خرید شده'),
                ('description_sale', 'توضیحات'),
                ('trade_user', 'کارشناس بازرگانی'),
            ]
            _sales_existing = self.column_defs
            _sales_details = _sales_existing[0]
            _sales_named = {col.get("name"): col for col in _sales_existing[1:]}
            for _sales_name, _sales_title in _sales_priority:
                _sales_named[_sales_name]["title"] = _sales_title
                _sales_named[_sales_name]["visible"] = True
            _sales_named["packing"]["title"] = "پکینگ"
            _sales_named["packing"]["visible"] = True
            _sales_selected = {"id", "packing"} | {name for name, _ in _sales_priority}
            self.column_defs = (
                [_sales_details, _sales_named["id"]]
                + [_sales_named[name] for name, _ in _sales_priority]
                + [col for col in _sales_existing[1:]
                   if col.get("name") not in _sales_selected]
                + [
                    {"name": "gio_quantity", "title": "تعداد GIO", "visible": True,
                     "orderable": False, "searchable": False},
                    {"name": "packing_quantity", "title": "تعداد پکینگ", "visible": True,
                     "orderable": False, "searchable": False},
                    _sales_named["packing"],
                ]
            )
        elif self.request.user.base_group == 'trade':
            self.column_defs = [
                AjaxDatatableView.render_row_tools_column_def(),
                {'name': 'id', 'title': "id", 'orderable': True, 'visible': False, },
                {'name': 'order_number', 'orderable': True, 'title': 'Order No', 'visible': True},
                {'name': 'order_title', 'orderable': False, 'visible': True, },
                {'name': 'po_number_trade', 'orderable': False, 'visible': True, },
                {'name': 'po_number_mac', 'orderable': False, 'visible': True, },
                {'name': 'comments', 'orderable': True, 'title': '<div>خطای بازرگانی</div>', 'visible': True, 'lookup_field': '__comment_content__icontains'},
                {'name': 'order_status_icon', 'title': 'ایکون سفارش', 'visible': True, 'orderable': False,
                 'searchable': False},
                {'name': 'last_work_flow', 'title': 'status', 'visible': True, 'orderable': True,
                 'lookup_field': '__current_state_name__icontains'},
                {'name': 'order_type', 'title': 'Order Type', 'visible': True, 'searchable': True, 'orderable': True,},
                {'name': 'estimated_arrive_date', 'title': 'Estimated Arrive Date', 'visible': True, 'searchable': False, 'orderable': False,},
                {'name': 'commitment_date_to_customer', 'title': 'Commitment Date To Customer', 'visible': True, 'searchable': False, 'orderable': False,},
                {'name': 'creator_user', 'title': 'creator_user', 'visible': True, 'orderable': True, 'lookup_field': '__username__icontains'},
                {'name': 'item', 'orderable': True, 'title': 'SKU', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item__part_number', 'orderable': True, 'title': 'Part Number(S)', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'item_brand', 'title': 'sale_item_brand', 'visible': True, 'orderable': False, 'searchable': False,
                 'lookup_field': '__title__icontains'},
                {'name': 'trade_item_brand', 'title': 'trade_item_brand', 'visible': True, 'orderable': False,
                 'searchable': False,
                 'lookup_field': '__title__icontains'},
                {'name': 'item_trade', 'orderable': True, 'title': 'SKU (T)', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item_trade__part_number', 'orderable': True, 'title': 'part number(T)', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'trade_state_time', 'title': 'مرحله بازرگانی', 'orderable': True, 'searchable': False, 'visible': True, },
                {'name': 'created_date', 'orderable': True, 'visible': True, },
                {'name': 'transportation_method', 'orderable': True, 'visible': True, 'title': 'Transport'},
                {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'Request Qty', },
                {'name': 'weight', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'weight total', },
                {'name': 'item__purchase_group', 'orderable': False, 'visible': True, 'title': 'purchase group', 'lookup_field': '__title__icontains' },
                {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'Sales Description'},
                {'name': 'quantity_trade', 'orderable': True, 'visible': True, 'title': 'Order Qty (T)', },
                {'name': 'trade_user', 'title': 'trade_user', 'visible': True, 'orderable': True,
                 'lookup_field': '__username__icontains'},
                {'name': 'payment', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'پرداخت', },
                {'name': 'future_payments', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'پرداخت‌های آینده', },
                {'name': 'past_payments', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'پرداخت‌های گذشته', },
                {'name': 'gio', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'GIO', },
                {'name': 'packing', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'پکینگ', },
                {'name': 'total_price', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'مبلغ کل', },
                {'name': 'is_kasri', 'orderable': True, 'searchable': True, 'visible': True, 'title': 'کسری انبار', },
                {'name': 'is_force_order', 'orderable': True, 'searchable': True, 'visible': True, 'title': 'force', },
                {'name': 'work_day', 'visible': True, 'title': 'روز کاری', },
                {'name': 'delay_reason__description', 'visible': True, 'title': 'دلیل تاخیر', 'lookup_field': '__icontains' },
            ]
        elif self.request.user.base_group == 'mac':
            self.column_defs = [
                AjaxDatatableView.render_row_tools_column_def(),
                {'name': 'id', 'title': _("id"), 'orderable': True, 'visible': True, },
                {'name': 'order_number', 'orderable': True, 'title': 'Order No', 'visible': True},
                {'name': 'transportation_method', 'orderable': True, 'visible': True, 'title': 'Transport'},
                {'name': 'order_title', 'orderable': True, 'visible': True, 'title': "title"},
                {'name': 'last_work_flow', 'title': 'status', 'visible': True, 'orderable': True, 'lookup_field': '__current_state_name__icontains'},
                {'name': 'order_status_icon', 'title': 'status icon', 'visible': True, 'orderable': False, 'searchable': False},
                {'name': 'item', 'orderable': True, 'title': 'SKU', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item__part_number', 'orderable': True, 'title': 'Part Number(S)', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'item_brand', 'title': 'sale_item_brand', 'visible': True, 'orderable': False, 'searchable': False, 'lookup_field': '__title__icontains'},
                {'name': 'item_trade', 'orderable': True, 'title': 'SKU (T)', 'visible': True, 'lookup_field': '__sku__icontains'},
                {'name': 'item_trade__part_number', 'orderable': True, 'title': 'part number(T)', 'visible': True, 'lookup_field': '__icontains'},
                {'name': 'quantity', 'orderable': True, 'visible': True, 'title': 'quantity', },
                {'name': 'trade_item_brand', 'title': 'trade_item_brand', 'visible': True, 'orderable': False, 'searchable': False, 'lookup_field': '__title__icontains'},
                {'name': 'quantity_trade', 'orderable': True, 'visible': True, 'title': 'quantity', },
                {'name': 'gio', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'GIO', },
                {'name': 'packing', 'orderable': False, 'searchable': False, 'visible': True, 'title': 'packing', },
                {'name': 'created_date', 'title': 'created date', 'orderable': True, 'visible': True, },
                {'name': 'description_sale', 'orderable': True, 'visible': True, 'title': 'sales description'},
                {'name': 'pay_operator_date', 'orderable': True, 'visible': False, 'title': 'pay_operator_date'},
                {'name': 'buy_operator_date', 'orderable': True, 'visible': False, 'title': 'buy_operator_date'},
            ]


        from .forecast_presentation import is_farsi
        fa = is_farsi(request)
        columns = []
        for column in self.column_defs:
            column = dict(column)
            if column.get('name') in ('forecast_source_code','forecast_status_code','forecast_delay'):
                continue
            if column.get('name') == 'estimated_arrive_date':
                column.update(title='پیش‌بینی رسید کامل' if fa else 'Complete arrival', orderable=True, searchable=False)
                columns.append(column)
                columns.extend([
                    {'name':'forecast_source_code','title':'منبع پیش‌بینی' if fa else 'Forecast source','visible':True,'orderable':True,'searchable':False},
                    {'name':'forecast_status_code','title':'وضعیت پیش‌بینی' if fa else 'Forecast status','visible':True,'orderable':True,'searchable':False},
                    {'name':'forecast_delay','title':'انحراف (روز)' if fa else 'Variance (days)','visible':True,'orderable':True,'searchable':False},
                ])
            else:
                columns.append(column)
        if request.user.base_group != 'bazar' and not any(c.get('name')=='estimated_arrive_date' for c in columns):
            columns.extend([
                {'name':'estimated_arrive_date','title':'پیش‌بینی رسید کامل' if fa else 'Complete arrival','visible':True,'orderable':True,'searchable':False},
                {'name':'forecast_source_code','title':'منبع پیش‌بینی' if fa else 'Forecast source','visible':True,'orderable':True,'searchable':False},
                {'name':'forecast_status_code','title':'وضعیت پیش‌بینی' if fa else 'Forecast status','visible':True,'orderable':True,'searchable':False},
                {'name':'forecast_delay','title':'انحراف (روز)' if fa else 'Variance (days)','visible':True,'orderable':True,'searchable':False},
            ])
        self.column_defs = columns
        if can_view_order_payments(request.user) and request.user.base_group != 'trade':
            existing_names = {column['name'] for column in self.column_defs}
            payment_columns = [
                dict(name='payment', orderable=False, searchable=False, visible=True, title='پرداخت'),
                dict(name='future_payments', orderable=False, searchable=False, visible=True, title='پرداخت‌های آینده'),
                dict(name='past_payments', orderable=False, searchable=False, visible=True, title='پرداخت‌های گذشته'),
            ]
            self.column_defs = list(self.column_defs) + [
                column for column in payment_columns if column['name'] not in existing_names
            ]

        return super().get_column_defs(request)


    def customize_row(self, row, obj):
        row['item__part_number'] = f'<span>{obj.item.part_number}</span>' if obj.item else ""
        try:
            row['customer_party_id'] = f'<span>{obj.qi.quotation.customer_party_id.title}</span>' if obj.qi else obj.customer_party_id.title
        except Exception as e:
            row['customer_party_id'] = ''
        row['qi__quotation__id'] = f'<span>{obj.qi.quotation.id}</span>' if obj.qi else ""
        row['item_trade__part_number'] = f'<span>{obj.item_trade.part_number}</span>' if obj.item_trade else ""
        o = obj.workflows.filter(current_state_name='تایید مهندس').first()
        row['co_conf'] = f'<span>{o.created_date.strftime("%Y-%b-%d %H:%m")}</span>' if o else ""

        if obj.cancel or obj.sales_admin_cancel:
            row['order_number'] = '<a class="fw-bold text-danger" target=_blank href="%s">%s</a>' % (
                reverse('order:order.view.safe', args=(obj.id,)),
                obj.order_number if obj.order_number else 'بدون عنوان'
            )
        else:
            row['order_number'] = '<a class="fw-bold" target=_blank href="%s">%s</a>' % (
                reverse('order:order.view.safe', args=(obj.id,)),
                obj.order_number if obj.order_number else 'بدون عنوان'
            )
        row['qi'] = f'<span>{obj.qi.quotation.customer_party_id.title}</span>' if obj.qi else ""
        row['total_price'] = f'<span>{parse_number(obj.total_price):,}</span>'
        row['is_kasri'] = f'<span class="badge badge-success">بله</span>' if obj.is_kasri else f'<span class="badge badge-danger">خیر</span>'
        row['is_force_order'] = f'<span class="badge badge-success">بله</span>' if obj.is_force_order else f'<span class="badge badge-danger">خیر</span>'
        row['qi__quotation'] = f'<span>{obj.qi.quotation.id}</span>' if obj.qi else ""
        from .forecast_presentation import order_forecast_cells, is_farsi
        row.update(order_forecast_cells(obj, is_farsi(self.request)))
        row['comments'] = '<hr>'.join([f"{x.comment_content} <br> ({x.elapsed_time})" for x in obj.comments.filter(comment_title='R')])  # "R" is order error from trade user
        if not can_view_order_payments(self.request.user):
            row['payment'] = '<hr>'.join([
                                (
                                    f"<a target='_blank' href='{reverse_lazy('order:order.payment.update', kwargs={'pk': x.payment.pk})}'>{x.total_amount} {x.payment.currency}</a>"
                                    if x.payment
                                    else "<span class='text-muted'>بدون پرداخت</span>"
                                )
                                for x in obj.order_payment_items.select_related('payment').all()
                            ])
        row['weight'] = f'{parse_number(obj.final_total_weight):,}'
        row['item__purchase_group'] = obj.final_purchase_group
        row['work_day'] = obj.trade_work_day

        row['item_brand'] = obj.item.brand.title if obj.item.brand else ''
        row['trade_item_brand'] = obj.item_trade.brand.title if obj.item_trade and obj.item_trade.brand else ''
        row['commitment_date_difference'] = obj.commitment_date_difference if obj.commitment_date_difference else '-'

        try:
            status_rules = [
                (obj.sales_admin_cancel, '❌'),
                (obj.last_work_flow.current_state_name == 'مرحله نهایی' if obj.last_work_flow else '-', '✅'),
                (obj.comments.filter(comment_title='R').exists(), '🚨'),
                (obj.is_all_arrival is True, '🟥'),
                (obj.is_partial_arrival, '🟧'),
                (obj.packing_item_order.exists(), '🚢'),
                (obj.gio_items.exists(), '🀄'),
                (obj.has_customer_prepaid, '💴'),
                (obj.last_work_flow.current_state_name == 'تایید نهایی بازرگانی' if obj.last_work_flow else '-', '🟩'),
                (obj.last_work_flow.current_state_name == 'تایید تامین کننده' if obj.last_work_flow else '-',  '🟦'),
                (obj.last_work_flow.current_state_name == 'ارسال به تامین کننده' if obj.last_work_flow else '-', '🤵'),
                (obj.last_work_flow.current_state_name == 'پیش‌نویس' if obj.last_work_flow else '-', '😁'),
            ]
        except Exception as e:
            status_rules = []



        row['order_status_icon'] = next(
            (f"<div class='font-size-20'>{icon}</div>" for condition, icon in status_rules if condition),
            ''
        )

        base_group = self.request.user.base_group
        if base_group == 'trade':
            self.customize_row_trade(row, obj)
        elif base_group == 'sales':
            self.customize_row_sales(row, obj)
        elif base_group == 'mac':
            self.customize_row_mac(row, obj)
        if base_group != 'trade' and can_view_order_payments(self.request.user):
            self.customize_payment_columns(row, obj)


    def customize_payment_columns(self, row, obj):
        items = obj.list_payment_items
        row['payment'] = render_payment_links(
            items, obj.list_order_currency_title,
            lambda pk: reverse('order:order.payment.update', kwargs={'pk': pk}),
        )
        row['future_payments'], row['past_payments'] = render_payment_schedule(items, obj.list_order_currency_title, timezone.localdate())

    def customize_row_trade(self, row, obj):
        self.customize_payment_columns(row, obj)
        row['delay_reason__description'] = [d.description for d in obj.delay_reason.all()]
        try:
            t = getattr(obj.workflows.filter(state='تایید مدیر فروش', wf_status=3).order_by('id').first(), 'created_date', None)
            row['trade_state_time'] = timezone.localtime(t).strftime('%m/%d/%Y \n%H:%M') if t else '-'
            row['gio'] = '<hr>'.join([
                f"<a target=_blank href='{reverse_lazy('''order:quick_gio''', kwargs={'''pk''': x.gio.pk})}'>{x.quantity} in {x.gio.pk}</a>"
                for x in obj.gio_items.select_related('gio').all()])

            row['packing'] = '<hr>'.join([
                f"<a target=_blank href='{reverse_lazy('''order:packing.update''', kwargs={'''pk''': x.packing.pk})}'>{x.quantity} in {x.packing.pk}</a>"
                for x in obj.packing_item_order.select_related('packing').all()])
        except Exception as e:
            pass

    def customize_row_sales(self, row, obj):
        quantity = obj.quantity
        total_gio = sum([x.sum_gio for x in obj.gio_items.annotate(sum_gio=Sum('quantity'))])
        total_packing = sum([x.sum_packing for x in obj.packing_item_order.annotate(sum_packing=Sum('quantity'))])
        row['gio'] = f'{round((total_gio / quantity) * 100, 1)}%' if quantity else '-' #f'{(total_gio/obj.quantity)}'
        row['packing'] = f'{round((total_packing / quantity) * 100, 1)}%' if quantity else '-'
        if obj.trade_commitment_date:
            row['trade_commitment_date'] = jdatetime.date.fromgregorian(
                date=obj.trade_commitment_date
            ).strftime('%Y/%m/%d')
        else:
            row['trade_commitment_date'] = '-'
        if obj.commitment_date_to_customer:
            row['commitment_date_to_customer'] = jdatetime.date.fromgregorian(
                date=obj.commitment_date_to_customer
            ).strftime('%Y/%m/%d')
        else:
            row['commitment_date_to_customer'] = '-'
        row['packing'] = self._sales_order_packing_numbers(obj)
        row['gio_quantity'] = total_gio
        row['packing_quantity'] = total_packing

    def _sales_order_packing_numbers(self, obj):
        """Unique packing numbers attached to this order, as safe links."""
        from django.utils.html import format_html_join
        packings = {}
        for packing_item in obj.packing_item_order.select_related('packing').all():
            packing = packing_item.packing
            if packing and packing.pk not in packings:
                packings[packing.pk] = packing
        if not packings:
            return '-'
        return format_html_join(
            '، ',
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
            ((reverse('order:packing.update', kwargs={'pk': packing.pk}),
              packing.packing_number or packing.pk) for packing in packings.values()),
        )

    def customize_row_mac(self, row, obj):
        order_wf_map = {
            'پیش نویس': 'draft',
            'تایید مدیر فروش': 'sale admin confirm',
            'تایید بازرگانی': 'trade confirm',
            'تایید مهندس': 'CEO conf',
            'ارسال به تامین کننده': 'send to supplier',
            'تایید تامین کننده': 'supplier confirm',
            'تایید نهایی بازرگانی': 'trade final confirm',
            'پرداخت / PACKING / GIO': 'pay/gio/pac',
            'مرحله نهایی': 'finish',
        }
        try:
            row['last_work_flow'] = order_wf_map.get(obj.last_work_flow.current_state_name)
            row['gio'] = '<hr>'.join([
                f"<a target=_blank href='{reverse_lazy('''order:quick_gio''', kwargs={'''pk''': x.gio.pk})}'>{x.quantity} in {x.gio.pk}</a>"
                for x in obj.gio_items.select_related('gio').all()])

            row['packing'] = '<hr>'.join([
                f"<a target=_blank href='{reverse_lazy('''order:packing.update''', kwargs={'''pk''': x.packing.pk})}'>{x.quantity} in {x.packing.pk}</a>"
                for x in obj.packing_item_order.select_related('packing').all()])
        except Exception as e:
            print(e)

"""Projection-aware row presentation for order exports.

Keeps the interactive table's methods unchanged. Uses the same formatting and
role rules, with cached relations and no work for unselected columns.
"""
import jdatetime
from django.db.models import Sum
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from tools.utils import parse_number
from .order_list_access import can_view_order_payments
from .trade_payment_schedule import render_payment_links, render_payment_schedule


class ExportRowMixin:
    def _row_wants(self, *names):
        # Projection is set only by the full-table export endpoint.
        selected = getattr(self, '_export_column_names', None)
        return selected is None or any(name in selected for name in names)

    @staticmethod
    def _row_related(obj, attr, query):
        # A lazy fallback preserves the normal interactive table behavior.
        if hasattr(obj, attr):
            return getattr(obj, attr)
        return query()

    def customize_row(self, row, obj):
        wants = self._row_wants
        if wants('item__part_number'):
            row['item__part_number'] = f'<span>{obj.item.part_number}</span>' if obj.item else ""
        if wants('customer_party_id'):
            try:
                row['customer_party_id'] = f'<span>{obj.qi.quotation.customer_party_id.title}</span>' if obj.qi else obj.customer_party_id.title
            except Exception:
                row['customer_party_id'] = ''
        if wants('qi__quotation__id'):
            row['qi__quotation__id'] = f'<span>{obj.qi.quotation.id}</span>' if obj.qi else ""
        if wants('item_trade__part_number'):
            row['item_trade__part_number'] = f'<span>{obj.item_trade.part_number}</span>' if obj.item_trade else ""
        if wants('co_conf'):
            at = getattr(obj, '_export_engineer_at', None)
            row['co_conf'] = f'<span>{at.strftime("%Y-%b-%d %H:%m")}</span>' if at else ""

        if wants('order_number'):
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
        if wants('qi'):
            row['qi'] = f'<span>{obj.qi.quotation.customer_party_id.title}</span>' if obj.qi else ""
        if wants('total_price'):
            row['total_price'] = f'<span>{parse_number(obj.total_price):,}</span>'
        if wants('is_kasri'):
            row['is_kasri'] = f'<span class="badge badge-success">بله</span>' if obj.is_kasri else f'<span class="badge badge-danger">خیر</span>'
        if wants('is_force_order'):
            row['is_force_order'] = f'<span class="badge badge-success">بله</span>' if obj.is_force_order else f'<span class="badge badge-danger">خیر</span>'
        if wants('qi__quotation'):
            row['qi__quotation'] = f'<span>{obj.qi.quotation.id}</span>' if obj.qi else ""
        if wants('estimated_arrive_date', 'forecast_source_code', 'forecast_status_code', 'forecast_delay'):
            from .forecast_presentation import order_forecast_cells, is_farsi
            row.update(order_forecast_cells(obj, is_farsi(self.request)))
        if wants('comments'):
            comments = self._row_related(obj, '_export_errors', lambda: obj.comments.filter(comment_title='R'))
            row['comments'] = '<hr>'.join([f"{x.comment_content} <br> ({x.elapsed_time})" for x in comments])
        if wants('payment') and not can_view_order_payments(self.request.user):
            row['payment'] = '<hr>'.join([
                                (
                                    f"<a target='_blank' href='{reverse_lazy('order:order.payment.update', kwargs={'pk': x.payment.pk})}'>{x.total_amount} {x.payment.currency}</a>"
                                    if x.payment
                                    else "<span class='text-muted'>بدون پرداخت</span>"
                                )
                                for x in obj.order_payment_items.select_related('payment').all()
                            ])
        if wants('weight'):
            row['weight'] = f'{parse_number(obj.final_total_weight):,}'
        if wants('item__purchase_group'):
            row['item__purchase_group'] = obj.final_purchase_group
        if wants('work_day'):
            row['work_day'] = obj.trade_work_day
        if wants('item_brand'):
            row['item_brand'] = obj.item.brand.title if obj.item and obj.item.brand else ''
        if wants('trade_item_brand'):
            row['trade_item_brand'] = obj.item_trade.brand.title if obj.item_trade and obj.item_trade.brand else ''
        if wants('commitment_date_difference'):
            row['commitment_date_difference'] = obj.commitment_date_difference if obj.commitment_date_difference else '-'

        if wants('order_status_icon'):
            try:
                # The export batch has the same receipt total as packing_info
                # for ordinary orders; exceptional/dependent orders fall back.
                if hasattr(obj, '_export_receipt_info'):
                    in_wh, final_quantity = obj._export_receipt_info
                    all_arrival = in_wh == final_quantity
                    partial_arrival = 0 < in_wh < final_quantity
                elif getattr(self, '_export_column_names', None) is not None:
                    _, in_wh, final_quantity = obj.packing_info
                    all_arrival = in_wh == final_quantity
                    partial_arrival = 0 < in_wh < final_quantity
                else:
                    all_arrival = obj.is_all_arrival is True
                    partial_arrival = obj.is_partial_arrival
                status_rules = [
                    (obj.sales_admin_cancel, '❌'),
                    (obj.last_work_flow.current_state_name == 'مرحله نهایی' if obj.last_work_flow else '-', '✅'),
                    (self._row_related(obj, '_export_errors', lambda: obj.comments.filter(comment_title='R').exists()), '🚨'),
                    (all_arrival, '🟥'),
                    (partial_arrival, '🟧'),
                    (self._row_related(obj, '_export_packing', lambda: obj.packing_item_order.exists()), '🚢'),
                    (self._row_related(obj, '_export_gio', lambda: obj.gio_items.exists()), '🀄'),
                    (obj.has_customer_prepaid, '💴'),
                    (obj.last_work_flow.current_state_name == 'تایید نهایی بازرگانی' if obj.last_work_flow else '-', '🟩'),
                    (obj.last_work_flow.current_state_name == 'تایید تامین کننده' if obj.last_work_flow else '-',  '🟦'),
                    (obj.last_work_flow.current_state_name == 'ارسال به تامین کننده' if obj.last_work_flow else '-', '🤵'),
                    (obj.last_work_flow.current_state_name == 'پیش‌نویس' if obj.last_work_flow else '-', '😁'),
                ]
            except Exception:
                status_rules = []
            row['order_status_icon'] = next(
                (f"<div class='font-size-20'>{icon}</div>" for condition, icon in status_rules if condition), ''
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
        if not self._row_wants('payment', 'future_payments', 'past_payments'):
            return
        items = obj.list_payment_items
        if self._row_wants('payment'):
            row['payment'] = render_payment_links(
                items, obj.list_order_currency_title,
                lambda pk: reverse('order:order.payment.update', kwargs={'pk': pk}),
            )
        if self._row_wants('future_payments', 'past_payments'):
            row['future_payments'], row['past_payments'] = render_payment_schedule(items, obj.list_order_currency_title, timezone.localdate())

    def customize_row_trade(self, row, obj):
        self.customize_payment_columns(row, obj)
        if self._row_wants('delay_reason__description'):
            row['delay_reason__description'] = [d.description for d in obj.delay_reason.all()]
        if self._row_wants('item__batch_count'):
            row['item__batch_count'] = obj.final_item.batch_count if obj.final_item else ''
        try:
            if self._row_wants('trade_state_time'):
                t = getattr(obj, '_export_trade_at', None)
                row['trade_state_time'] = timezone.localtime(t).strftime('%m/%d/%Y \n%H:%M') if t else '-'
            if self._row_wants('gio'):
                row['gio'] = '<hr>'.join([
                    f"<a target=_blank href='{reverse_lazy('''order:quick_gio''', kwargs={'''pk''': x.gio.pk})}'>{x.quantity} in {x.gio.pk}</a>"
                    for x in self._row_related(obj, '_export_gio', lambda: obj.gio_items.select_related('gio').all())])
            if self._row_wants('packing'):
                row['packing'] = '<hr>'.join([
                    f"<a target=_blank href='{reverse_lazy('''order:order.packing.update''', kwargs={'''pk''': x.packing.pk})}'>{x.quantity} in {x.packing.pk}</a>"
                    for x in self._row_related(obj, '_export_packing', lambda: obj.packing_item_order.select_related('packing').all())])
        except Exception:
            pass

    def customize_row_sales(self, row, obj):
        quantity = obj.quantity
        # The annotated per-row SUM in the old path is a single-row sum.
        # Keep its null/error semantics by not substituting zero for nulls.
        if self._row_wants('gio', 'gio_quantity'):
            if hasattr(obj, '_export_gio'):
                total_gio = sum(x.quantity for x in obj._export_gio)
            else:
                total_gio = sum([x.sum_gio for x in obj.gio_items.annotate(sum_gio=Sum('quantity'))])
            if self._row_wants('gio'):
                row['gio'] = f'{round((total_gio / quantity) * 100, 1)}%' if quantity else '-'
            row['gio_quantity'] = total_gio
        if self._row_wants('packing_quantity'):
            if hasattr(obj, '_export_packing'):
                total_packing = sum(x.quantity for x in obj._export_packing)
            else:
                total_packing = sum([x.sum_packing for x in obj.packing_item_order.annotate(sum_packing=Sum('quantity'))])
            row['packing_quantity'] = total_packing
        if self._row_wants('trade_commitment_date'):
            row['trade_commitment_date'] = jdatetime.date.fromgregorian(date=obj.trade_commitment_date).strftime('%Y/%m/%d') if obj.trade_commitment_date else '-'
        if self._row_wants('commitment_date_to_customer'):
            row['commitment_date_to_customer'] = jdatetime.date.fromgregorian(date=obj.commitment_date_to_customer).strftime('%Y/%m/%d') if obj.commitment_date_to_customer else '-'
        if self._row_wants('packing'):
            row['packing'] = self._sales_order_packing_numbers(obj)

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
            # Historically MAC leaves the base values untouched when workflow is absent.
            if self._row_wants('last_work_flow', 'gio', 'packing'):
                state = obj.last_work_flow.current_state_name
                if self._row_wants('last_work_flow'):
                    row['last_work_flow'] = order_wf_map.get(state)
            if self._row_wants('gio'):
                row['gio'] = '<hr>'.join([
                    f"<a target=_blank href='{reverse_lazy('''order:quick_gio''', kwargs={'''pk''': x.gio.pk})}'>{x.quantity} in {x.gio.pk}</a>"
                    for x in self._row_related(obj, '_export_gio', lambda: obj.gio_items.select_related('gio').all())])
            if self._row_wants('packing'):
                row['packing'] = '<hr>'.join([
                    f"<a target=_blank href='{reverse_lazy('''order:order.packing.update''', kwargs={'''pk''': x.packing.pk})}'>{x.quantity} in {x.packing.pk}</a>"
                    for x in self._row_related(obj, '_export_packing', lambda: obj.packing_item_order.select_related('packing').all())])
        except Exception as e:
            if getattr(self, '_export_column_names', None) is None:
                print(e)

    def _sales_order_packing_numbers(self, obj):
        """Unique packing numbers attached to this order, as safe links."""
        from django.utils.html import format_html_join
        packings = {}
        for packing_item in self._row_related(obj, '_export_packing', lambda: obj.packing_item_order.select_related('packing').all()):
            packing = packing_item.packing
            if packing and packing.pk not in packings:
                packings[packing.pk] = packing
        if not packings:
            return '-'
        return format_html_join(
            '، ',
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
            ((reverse('order:order.packing.update', kwargs={'pk': packing.pk}),
              packing.packing_number or packing.pk) for packing in packings.values()),
        )


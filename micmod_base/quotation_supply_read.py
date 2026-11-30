"""Read-only quotation supply view: confirmed allocations vs hypothetical dates."""
from collections import defaultdict

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from extra_data.models import ItemStockSummary
from factor.models import FactorItem, FactorItemSupplyLocation
from factor.services.supply_schedule import ZERO, quantity
from factor.services.supply_schedule_read import (
    load_supply_lines, stored_completion, _day, FOREIGN_ORIGINS,
)
from micmod_base.models import QuotationItem
from order.models import Order
from order.forecast_presentation import current_queryset
from order.scheduling_rules import ORDER_KEYS, POLICY_CODE, TARGET, transport_method
from transportation.models import TradeTransportationMethod
from workflow.scheduling.configuration import calculate
from workflow.scheduling.engine import SchedulingError
from workflow.scheduling.models import WorkflowForecastRefresh
from workflow.scheduling.policies import select_policy
from workflow.scheduling.registry import registry, StageState
from workflow.scheduling.scheduler import compile_policy
from .quotation_supply_math import compose_quote, lead_days


def _method_ids(inquiry):
    if not inquiry:
        return set()
    if inquiry.trade_transportation_method_id:
        return {inquiry.trade_transportation_method_id}
    raw = inquiry.trade_transportation_method_json
    return {int(v) for v in raw.values()
            if isinstance(v, (int, str)) and not isinstance(v, bool)
            and str(v).isascii() and str(v).isdecimal() and len(str(v)) <= 18} if isinstance(raw, dict) else set()


def _inquiry(line):
    # A selected price is authoritative; never replace a selected local price
    # with a foreign one. An unselected trade inquiry is a scenario only.
    return line.selected_price_code or line.trade_price_code


def scenario_inputs(line, methods, as_of):
    inquiry = _inquiry(line)
    if (not inquiry or inquiry.is_deleted or not inquiry.active
            or inquiry.sku_id != line.goods_code_fk_id
            or inquiry.inquiry_type.is_deleted or inquiry.inquiry_type.base_group != 'trade'):
        return None, 'missing_inquiry'
    if inquiry.price_expire_date is not None:
        if (inquiry.price_expire_date < 0 or not inquiry.price_update_date
                or (timezone.localdate(as_of) - timezone.localdate(inquiry.price_update_date)).days
                   > inquiry.price_expire_date):
            return None, 'expired_inquiry'
    days = lead_days(inquiry.lead_time)
    if days is None:
        return None, 'missing_lead'
    ids = _method_ids(inquiry)
    # A single distinct recognized transport mode is required. Multiple
    # methods with the same mode are harmless; an unknown option is not.
    modes = {methods.get(pk) for pk in ids}
    if len(modes) != 1 or None in modes:
        return None, 'missing_method'
    return (days, modes.pop()), None


class QuotationPreview:
    """Compile the currently published policy once per batch; no ORM writes."""
    def __init__(self, as_of):
        self.as_of = as_of
        self.policy = self.binding = self.compiled = None
        self.loaded = False
        self.cache = {}

    def run(self, days, mode):
        key = (days, mode)
        if key in self.cache:
            return self.cache[key]
        try:
            if not self.loaded:
                self.loaded = True
                self.policy = select_policy('order', POLICY_CODE, as_of=self.as_of)
                if self.policy:
                    self.binding = registry.by_key('order')
                    self.compiled = compile_policy(self.policy, self.binding)
            if self.compiled is None:
                return None
            context = {'has_price_inquiry': True, 'production_lead_time': days,
                       'shipment_type': mode, 'gio_weight_kg': None}
            result = calculate(self.compiled, self.binding, StageState(ORDER_KEYS[0], self.as_of),
                               context, TARGET, 'exit', self.as_of)
            if result.estimated_at is None or len(result.scenarios) != 1:
                return None
            day = _day(result.estimated_at)
            if day is None or day < timezone.localdate(self.as_of):
                return None
            value = {'date': day, 'lead': days, 'method': mode, 'policy': self.policy.version,
                     'assumptions': result.scenarios[0].assumptions}
            self.cache[key] = value
            return value
        except (SchedulingError, ValidationError, ValueError, TypeError, KeyError, OverflowError):
            return None


def linked_forecast(order, forecast, queued, today):
    """Informational stored order ETA, not an allocation to this quotation.

    The snapshot's receipt quantity is not credited to the quotation. The
    invoice adapter independently reconciles actual receipt evidence for
    explicit allocations.
    """
    if not forecast or queued or order.receipt_in_wh or order.is_over:
        return None
    try:
        received = quantity((forecast.context_snapshot or {})['result']['received_quantity'])
        day, _ = stored_completion(forecast, quantity(order.final_quantity), received, today)
        return day
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def load_quotation_supply(quotation, user, row_ids, *, as_of=None):
    as_of = as_of or timezone.now()
    today = timezone.localdate(as_of)
    lines = list(QuotationItem.objects.filter(quotation_id=quotation.pk, pk__in=row_ids,
        is_deleted=False).select_related('goods_code_fk', 'selected_price_code__inquiry_type',
        'trade_price_code__inquiry_type').order_by('pk'))
    entries = {line.pk: {'result': None, 'reason': None, 'stock': None,
                         'direct_orders': [], 'scenario': None, 'scenario_reason': None}
               for line in lines}
    if not lines:
        return entries
    if quotation.cancel:
        for entry in entries.values():
            entry['reason'] = 'cancelled_quotation'
        return entries

    config = getattr(settings, 'SEPIDAR_CONST_DATA', {}) or {}
    stocks = {}
    if config.get('central_wh_id') and config.get('fiscalyearref') is not None:
        stocks = {s.item_id: s for s in ItemStockSummary.objects.filter(
            item_id__in={line.goods_code_fk_id for line in lines if line.goods_code_fk_id},
            stockref=config['central_wh_id'], fiscalyearref=config['fiscalyearref'])}

    # The FK from invoice row to quotation row is the only allocation path.
    # An unrelated invoice or item is never treated as belonging to this customer.
    by_line = defaultdict(list)
    mismatched = set()
    eligible = []
    by_id = {line.pk: line for line in lines}
    for fi in FactorItem.objects.filter(qi_id__in=entries, is_deleted=False,
            factor__is_deleted=False, factor__cancel=False).select_related('factor__q').order_by('pk'):
        customer_id = fi.factor.customer_party_id_id
        if customer_id is None and fi.factor.q_id:
            customer_id = fi.factor.q.customer_party_id_id
        if (fi.goods_code_id != by_id[fi.qi_id].goods_code_fk_id
                or customer_id != quotation.customer_party_id_id):
            mismatched.add(fi.qi_id)
            continue
        eligible.append(fi)
        by_line[fi.qi_id].append(fi)
    projected = load_supply_lines(eligible, user, today=today)
    # Exclude direct links already represented by a modern allocation or its
    # converted origin. Also prevent a new scenario if any order exists.
    represented = defaultdict(set)
    has_order = set()
    fi_to_qi = {fi.pk: fi.qi_id for fi in eligible}
    for fi_id, order_id, market_id, origin_type, origin_id in FactorItemSupplyLocation.objects.filter(
            fi_id__in=fi_to_qi, is_deleted=False).values_list('fi_id', 'order_id', 'order_bazar_id',
            'original_source_type', 'original_source_id'):
        qid = fi_to_qi[fi_id]
        if order_id or market_id or origin_type in ('order', 'foreign', 'order_bazar', 'bazar_order', 'bazar', 'market'):
            has_order.add(qid)
        if order_id:
            represented[qid].add(order_id)
        if origin_type in FOREIGN_ORIGINS and origin_id:
            represented[qid].add(origin_id)
    for fi in eligible:
        if fi.supply_locations_id:
            has_order.add(fi.qi_id)
            represented[fi.qi_id].add(fi.supply_locations_id)

    direct = list(Order.objects.filter(qi_id__in=entries, is_deleted=False,
        cancel=False, sales_admin_cancel=False).order_by('pk'))
    direct_ids = {order.pk for order in direct}
    forecasts = {f.object_id: f for f in current_queryset(Order).filter(object_id__in=direct_ids)}
    queued = set(WorkflowForecastRefresh.objects.filter(workflow_key='order',
        object_id__in=direct_ids).values_list('object_id', flat=True))
    for order in direct:
        qid = order.qi_id
        has_order.add(qid)
        if order.pk in represented[qid] or order.is_wh or order.is_bazar:
            continue
        if (order.item_trade_id or order.item_id) != by_id[qid].goods_code_fk_id:
            mismatched.add(qid)
            continue
        try:
            amount = quantity(order.final_quantity)
        except ValueError:
            mismatched.add(qid)
            continue
        entries[qid]['direct_orders'].append({'quantity': amount, 'date': linked_forecast(
            order, forecasts.get(order.pk), order.pk in queued, today)})

    method_ids = set().union(*(_method_ids(_inquiry(line)) for line in lines))
    methods = {m.pk: transport_method((m.method or '').lower()) for m in
               TradeTransportationMethod.objects.filter(pk__in=method_ids, is_deleted=False)}
    preview = QuotationPreview(as_of)
    for line in lines:
        entry = entries[line.pk]
        if not line.goods_code_fk_id or line.goods_code_fk.is_deleted:
            entry['reason'] = 'invalid_item'
            continue
        stock = stocks.get(line.goods_code_fk_id)
        if stock:
            try:
                entry['stock'] = {'quantity': quantity(stock.quantity), 'at': stock.last_update_date}
            except ValueError:
                pass
        if line.pk in mismatched:
            entry['reason'] = 'unverified_invoice'
            entry['direct_orders'] = []
            continue
        try:
            result, reason = compose_quote(line.quantity, [(fi.quantity, projected[fi.pk])
                for fi in by_line[line.pk]], today)
        except ValueError:
            result, reason = None, 'invalid_quantity'
        entry.update(result=result, reason=reason)
        if reason or not result or result.status == 'discrepancy' or not result.unallocated:
            continue
        if line.pk in has_order:
            entry['scenario_reason'] = 'existing_order'
            continue
        inputs, issue = scenario_inputs(line, methods, as_of)
        if not inputs:
            entry['scenario_reason'] = issue
            continue
        value = preview.run(*inputs)
        if value is None:
            entry['scenario_reason'] = 'preview_unavailable'
            continue
        entry['scenario'] = {**value, 'quantity': result.unallocated}
    return entries

"""Batched, side-effect-free supply projection for saved invoice rows.

Only modern explicit allocations are evidence. The legacy OrderOrder graph
is not interchangeable with FactorItemSupplyLocation; unknown is safer than
guessing. Never call SupplyLocationService (which may refresh Sepidar stock).
"""
from collections import defaultdict
from datetime import date, datetime

from django.conf import settings
from django.db.models import Q, F
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.urls import reverse

from extra_data.models import Item, ItemStockSummary
from factor.models import FactorItem, FactorItemSupplyLocation
from order.models import Order, OrderBazar, OrderOrder, PackingSepidarTransferItem
from order.forecast_presentation import current_queryset
from order.gio_planning import scoped_orders
from workflow.scheduling.models import WorkflowForecastRefresh
from .supply_schedule import Allocation, ZERO, quantity, project_line, order_completion_portion

FOREIGN_ORIGINS = ('order', 'foreign')
MARKET_ORIGINS = ('order_bazar', 'bazar_order', 'bazar', 'market')
VALID_FORECASTS = ('estimated', 'declared', 'provisional')


def _number(value):
    return quantity(value if value is not None else ZERO)


def _day(value):
    if isinstance(value, str):
        try:
            value = parse_datetime(value) or parse_date(value)
        except (ValueError, TypeError):
            return None
    if isinstance(value, datetime):
        return timezone.localdate(value) if timezone.is_aware(value) else value.date()
    return value if isinstance(value, date) else None


def _active_claims():
    return FactorItemSupplyLocation.objects.filter(
        is_deleted=False, fi__isnull=False, fi__is_deleted=False,
        fi__factor__is_deleted=False, fi__factor__cancel=False,
    ).select_related('fi__factor', 'wh_reserve', 'order', 'order_bazar').order_by('pk')


def _links(row):
    return sum(value is not None for value in (row.wh_reserve_id, row.order_id, row.order_bazar_id))


def _origin(row):
    if row.wh_reserve_id and row.original_source_id:
        if row.original_source_type in FOREIGN_ORIGINS:
            return 'foreign', row.original_source_id
        if row.original_source_type in MARKET_ORIGINS:
            return 'market', row.original_source_id
    return None


def _pool(row):
    wh = row.wh_reserve
    return (wh.item_id, wh.sepidar_wh_code) if wh else None


def _valid_reserve(row):
    wh = row.wh_reserve
    return bool(wh and not wh.is_deleted and not wh.cancel and
                row.fi.goods_code_id and wh.item_id == row.fi.goods_code_id and
                wh.sepidar_wh_code and (row.wh_code is None or row.wh_code == wh.sepidar_wh_code)
                and _links(row) == 1)


def warehouse_evidence(row, claims, stock, *, legacy_reserved=ZERO):
    """Return readiness, diagnostic, conflict. No stock refresh or FIFO guess."""
    qty = quantity(row.quantity)
    if not _valid_reserve(row):
        return ZERO, 'invalid_reservation', True
    if not claims:
        return ZERO, 'invalid_reservation', True
    wh = row.wh_reserve
    try:
        if quantity(wh.quantity) != qty:
            return ZERO, 'reservation_quantity_mismatch', True
        # A WhReserve is created per claim by SupplyLocationService. Duplicate
        # links, invalid quantities and overbooked local stock are not resolved
        # by allocating the available stock to whichever customer is queried.
        seen = set()
        # Legacy claims consume physical stock without proving this customer's readiness.
        total = quantity(legacy_reserved)
        for claim in claims:
            if not _valid_reserve(claim) or claim.wh_reserve_id in seen:
                return ZERO, 'reservation_pool_conflict', True
            seen.add(claim.wh_reserve_id)
            claim_qty = quantity(claim.quantity)
            if claim_qty != quantity(claim.wh_reserve.quantity):
                return ZERO, 'reservation_pool_conflict', True
            cap = claim_qty if claim.wh_receipt_quantity is None else quantity(claim.wh_receipt_quantity)
            if cap > claim_qty:
                return ZERO, 'reservation_pool_conflict', True
            total += cap
        if stock is None:
            return ZERO, 'stock_snapshot_missing', False
        if quantity(stock.quantity) < total:
            return ZERO, 'reservation_pool_conflict', True
        # A conversion may preserve the requested quantity in WhReserve even
        # when only a smaller receipt was attributed to this invoice row.
        actual = qty if row.wh_receipt_quantity is None else quantity(row.wh_receipt_quantity)
        if actual > qty:
            return ZERO, 'receipt_quantity_mismatch', True
        return actual, 'portal_reservation' if actual == qty else 'partial_attributed_receipt', False
    except ValueError:
        return ZERO, 'invalid_quantity', True


def _order_valid(order, kind):
    return bool(order and not order.is_deleted and not order.cancel and
                (kind != 'foreign' or not (order.sales_admin_cancel or order.is_wh or order.is_bazar)))


def _order_item_id(order, kind):
    return (order.item_trade_id or order.item_id) if kind == 'foreign' else order.item_id


def order_evidence(order, kind, claims, received, legacy=False, stockref=None):
    """Check all active and already posted claims, including converted origins.
    Converted claims consume coverage but never create a second readiness row.
    """
    if not _order_valid(order, kind):
        return None, ZERO, ZERO, 'invalid_order'
    try:
        required = quantity(order.final_quantity if kind == 'foreign' else order.quantity)
        allocated = attributed = pending = ZERO
        item_id = _order_item_id(order, kind)
        if not item_id or legacy:
            return required, ZERO, ZERO, 'legacy_or_unreconciled_order'
        for claim in claims:
            if _links(claim) != 1 or claim.fi.goods_code_id != item_id:
                return required, ZERO, ZERO, 'order_claim_conflict'
            amount = quantity(claim.quantity)
            allocated += amount
            if _origin(claim) == (kind, order.pk):
                if not _valid_reserve(claim):
                    return required, ZERO, ZERO, 'order_claim_conflict'
                # Conservative charge against receipts, even where an earlier
                # conversion did not preserve the attributed receipt field.
                actual = amount if claim.wh_receipt_quantity is None else quantity(claim.wh_receipt_quantity)
            else:
                actual = _number(claim.wh_receipt_quantity)
                if actual and (not stockref or claim.wh_code != stockref):
                    return required, ZERO, ZERO, 'receipt_quantity_mismatch'
            if actual > amount:
                return required, ZERO, ZERO, 'receipt_quantity_mismatch'
            attributed += actual
            pending += amount - actual
        if allocated > required or attributed > received or received > required:
            return required, allocated, pending, 'order_claim_conflict'
        # If some arrivals cannot be attributed, the remaining unreceived
        # amount must cover every still-pending claim before offering a bound.
        if pending > required - received:
            return required, allocated, pending, 'order_coverage_unknown'
        return required, allocated, pending, None
    except ValueError:
        return None, ZERO, ZERO, 'invalid_quantity'


def stored_completion(forecast, required, received, today, queued=False):
    """Use only the current complete-receipt forecast with quantity coverage."""
    if queued:
        return None, 'forecast_refresh_pending'
    if not forecast or forecast.forecast_status not in VALID_FORECASTS or forecast.actual_at:
        return None, 'forecast_unavailable'
    day = _day(forecast.effective_estimated_at)
    if day is None:
        return None, 'forecast_unavailable'
    if day < today:
        return None, 'overdue_forecast'
    result = (forecast.context_snapshot or {}).get('result') or {}
    try:
        if (result.get('allocation_discrepancy') is not False or
                quantity(result.get('received_quantity')) != received or
                quantity(result.get('remaining_quantity')) != required - received):
            return None, 'forecast_coverage_unknown'
        covered = actual = ZERO
        dates = []
        for part in result.get('shipments', []):
            amount = quantity(part['quantity'])
            covered += amount
            if part.get('actual'):
                actual += amount
                actual_day = _day(part['actual'])
                if not actual_day or actual_day > today:
                    return None, 'forecast_coverage_unknown'
                if amount:
                    dates.append(actual_day)
            elif amount:
                when = _day(part.get('declared') or part.get('calculated'))
                if not when or part.get('status') in ('incomplete', 'cancelled'):
                    return None, 'forecast_coverage_unknown'
                if when < today:
                    return None, 'overdue_forecast'
                dates.append(when)
        if covered != required or actual != received or not dates or max(dates) != day:
            return None, 'forecast_coverage_unknown'
    except (ValueError, KeyError, TypeError, AttributeError):
        return None, 'forecast_coverage_unknown'
    return day, 'order_complete_receipt'


def load_invoice_supply(factor, user, line_ids, *, today=None):
    """Return one batch of the permitted invoice's saved rows."""
    lines = list(FactorItem.objects.filter(factor_id=factor.pk, pk__in=line_ids,
                                         is_deleted=False).select_related('factor').order_by('pk'))
    return load_supply_lines(lines, user, today=today)


def load_supply_lines(lines, user, *, today=None, evidence_only=False):
    """Internal batch projection for already-authorized saved invoice rows.

    evidence_only skips forecasts and staff links for the Shop read path.
    The caller must enforce object scope. Cross-invoice evidence is used only
    for reconciliation. Never expose related invoice identities to quotations.
    """
    today = today or timezone.localdate()
    rows = {line.pk: {'line_id': line.pk, 'result': None, 'details': [],
                     'reason': None} for line in lines}
    active = []
    for line in lines:
        if line.factor.cancel or line.factor.sepidar_id is not None or line.factor.is_deleted:
            rows[line.pk]['reason'] = ('cancelled_invoice' if line.factor.cancel or line.factor.is_deleted
                                       else 'posted_invoice')
        else:
            active.append(line)
    lines = active
    if not lines:
        return rows
    own = _active_claims().filter(fi_id__in=[line.pk for line in lines])
    if evidence_only:
        own = own.select_related("order__last_work_flow", "order__item", "order__item_trade",
                                 "order_bazar__item", "wh_reserve__item")
    own = list(own)
    by_line = defaultdict(list)
    foreign_ids, market_ids, pools = set(), set(), set()
    for claim in own:
        by_line[claim.fi_id].append(claim)
        if evidence_only:
            # Use these same records for Shop attribution, without a later
            # second read that might pair a receipt with a changed allocation.
            rows[claim.fi_id].setdefault("claims", []).append(claim)
        if claim.order_id:
            foreign_ids.add(claim.order_id)
        if claim.order_bazar_id:
            market_ids.add(claim.order_bazar_id)
        if claim.wh_reserve_id:
            pools.add(_pool(claim))
        origin = _origin(claim)
        if origin:
            (foreign_ids if origin[0] == 'foreign' else market_ids).add(origin[1])
    relevant = Q(pk__in=[])
    if foreign_ids:
        relevant |= Q(order_id__in=foreign_ids) | Q(original_source_type__in=FOREIGN_ORIGINS,
                                                     original_source_id__in=foreign_ids)
    if market_ids:
        relevant |= Q(order_bazar_id__in=market_ids) | Q(original_source_type__in=MARKET_ORIGINS,
                                                         original_source_id__in=market_ids)
    if pools:
        relevant |= Q(wh_reserve__item_id__in={p[0] for p in pools},
                      wh_reserve__sepidar_wh_code__in={p[1] for p in pools})
    competing = list(_active_claims().filter(relevant))
    # A saved allocation changed between the two reads: withhold the batch.
    # Use the same allocation facts for own and competing rows.
    def facts(c):
        return (c.fi_id,c.quantity,c.wh_receipt_quantity,c.wh_code,c.order_id,
                c.order_bazar_id,c.wh_reserve_id,c.original_source_type,c.original_source_id,
                c.fi.goods_code_id,c.fi.factor.sepidar_id)
    observed = {c.pk: facts(c) for c in competing}
    if any(_links(c) and observed.get(c.pk) != facts(c) for c in own):
        for line in lines:
            rows[line.pk]['reason'] = 'concurrent_change'
        return rows
    orders = {o.pk: o for o in Order._base_manager.filter(pk__in=foreign_ids)}
    markets = {o.pk: o for o in OrderBazar._base_manager.filter(pk__in=market_ids)}
    order_claims, pool_claims = defaultdict(list), defaultdict(list)
    for claim in competing:
        keys = set()
        if claim.order_id in foreign_ids:
            keys.add(('foreign', claim.order_id))
        if claim.order_bazar_id in market_ids:
            keys.add(('market', claim.order_bazar_id))
        origin = _origin(claim)
        if origin and origin[1] in (foreign_ids if origin[0] == 'foreign' else market_ids):
            keys.add(origin)
        for key in keys:
            order_claims[key].append(claim)
        if claim.wh_reserve_id and claim.fi.factor.sepidar_id is None and _pool(claim) in pools:
            pool_claims[_pool(claim)].append(claim)

    config = getattr(settings, 'SEPIDAR_CONST_DATA', {}) or {}
    stocks = {}
    legacy_reserved = {}
    if pools and config.get('fiscalyearref') is not None:
        legacy_reserved = Item.reserved_quantities_in_portal(
            {p[0] for p in pools}, {p[1] for p in pools if p[1]}, include_modern=False)
        stocks = {(s.item_id, s.stockref): s for s in ItemStockSummary.objects.filter(
            fiscalyearref=config['fiscalyearref'], item_id__in={p[0] for p in pools},
            stockref__in={p[1] for p in pools}) if (s.item_id, s.stockref) in pools}

    # Actual receipt evidence uses the same successful central transfer
    # criteria as order.scheduling_adapters._received_lines.
    receipts = defaultdict(lambda: ZERO)
    invalid_receipts = set()
    central = config.get('central_wh_id')
    if foreign_ids and central:
        transfer_rows = PackingSepidarTransferItem.objects.filter(
            packing_item__order_id__in=foreign_ids, packing_item__is_deleted=False,
            packing_item__packing__is_deleted=False, transfer__packing_id=F('packing_item__packing_id'),
            transfer__status='success', transfer__transfer_type='normal',
            transfer__destination_stock_ref=central, transfer__receipt_id__gt=0,
            transfer__sent_at__lte=timezone.now()).values_list('packing_item__order_id', 'packing_item_id',
                'packing_item__quantity', 'item_ref', 'quantity',
                'packing_item__order__item__sepidar_id_0',
                'packing_item__order__item_trade__sepidar_id_0')
        packing_received = defaultdict(lambda: ZERO)
        for oid, packing_row, planned, item_ref, amount, item_code, trade_code in transfer_rows:
            try:
                order = orders[oid]
                expected_item = trade_code if order.item_trade_id else item_code
                if not expected_item or item_ref != expected_item:
                    raise ValueError('Receipt item does not match the final order item')
                received = quantity(amount)
                packing_received[packing_row] += received
                if packing_received[packing_row] > quantity(planned):
                    raise ValueError('Receipt exceeds the packing allocation')
                receipts[oid] += received
            except (ValueError, KeyError):
                invalid_receipts.add(oid)

    legacy = set()
    if foreign_ids:
        for a,b in OrderOrder.objects.filter(Q(order_base_id__in=foreign_ids) |
                Q(order_rel_id__in=foreign_ids)).order_by().values_list('order_base_id','order_rel_id'):
            legacy.update((a,b))
        legacy.update(FactorItem.objects.filter(supply_locations_id__in=foreign_ids,
            factor__is_deleted=False, factor__cancel=False).order_by().values_list('supply_locations_id',flat=True))
    forecasts = {} if evidence_only else {f.object_id: f for f in current_queryset(Order).filter(object_id__in=foreign_ids)}
    queued = set() if evidence_only else set(WorkflowForecastRefresh.objects.filter(workflow_key='order',
                 object_id__in=foreign_ids).values_list('object_id',flat=True))
    allowed_orders = set(scoped_orders(user).filter(pk__in=foreign_ids).order_by().values_list('pk',flat=True)) if (
        not evidence_only and foreign_ids and (user.has_perm('order.view_order') or user.has_perm('order.change_order'))) else set()
    allowed_markets = set(OrderBazar.objects.get_access_object(user,lst=False).filter(pk__in=market_ids,
        cancel=False).order_by().values_list('pk',flat=True)) if (
        not evidence_only and market_ids and (user.has_perm('order.view_orderbazar') or user.has_perm('order.change_orderbazar'))) else set()
    valid_items = set(Item.objects.filter(pk__in={line.goods_code_id for line in lines if line.goods_code_id},
                                        is_deleted=False).order_by().values_list('pk',flat=True))
    coverage = {}
    for kind, sources in (('foreign', orders), ('market', markets)):
        for oid, order in sources.items():
            try:
                if kind == 'foreign' and oid in invalid_receipts:
                    raise ValueError('invalid receipt quantity')
                received = receipts[oid] if kind == 'foreign' else (
                    _number(order.buy_factor_quantity_in_sepidar) if order.receipt_in_wh else ZERO)
                coverage[kind,oid] = order_evidence(order,kind,order_claims[kind,oid],received,
                    legacy=(kind=='foreign' and oid in legacy),
                    stockref=central if kind=='foreign' else order.sepidar_wh_code)
            except ValueError:
                coverage[kind,oid] = (None,ZERO,ZERO,'invalid_quantity')
    for line in lines:
        entry = rows[line.pk]
        if line.goods_code_id not in valid_items:
            entry['reason'] = 'invalid_item'
            continue
        if not by_line[line.pk] and (line.supply_locations_id or line.supply_location or line.reserve_count):
            entry['reason'] = 'legacy_line'
            continue
        allocations = []
        try:
            required = quantity(line.quantity)
            for claim in by_line[line.pk]:
                qty = quantity(claim.quantity)
                source = claim.source_type if _links(claim) == 1 else 'unverified'
                actual, expected, issue, conflict = ZERO, (), None, False
                ref, url, snapshot = None, None, None
                if source == 'warehouse':
                    stock = stocks.get(_pool(claim))
                    actual, issue, conflict = warehouse_evidence(
                        claim, pool_claims[_pool(claim)], stock,
                        legacy_reserved=legacy_reserved.get(_pool(claim), ZERO))
                    snapshot = stock.last_update_date if stock else None
                    if evidence_only and _origin(claim):
                        kind, oid = _origin(claim)
                        origin_order = (orders if kind == 'foreign' else markets).get(oid)
                        if (not _order_valid(origin_order, kind) or
                                _order_item_id(origin_order, kind) != line.goods_code_id):
                            actual, issue, conflict = ZERO, 'invalid_conversion', True
                elif source in ('foreign','market'):
                    oid = claim.order_id if source=='foreign' else claim.order_bazar_id
                    order = (orders if source=='foreign' else markets).get(oid)
                    required_order, allocated, pending, issue = coverage.get((source,oid),(None,ZERO,ZERO,'invalid_order'))
                    conflict = issue in ('invalid_order','order_claim_conflict','invalid_quantity','receipt_quantity_mismatch')
                    if issue in (None, 'order_coverage_unknown'):
                        coverage_issue = issue
                        attributed = _number(claim.wh_receipt_quantity)
                        if attributed:
                            code = central if source=='foreign' else order.sepidar_wh_code
                            if not code or claim.wh_code != code or (source=='market' and not order.receipt_in_wh):
                                issue, conflict = 'receipt_quantity_mismatch', True
                            else:
                                actual = attributed
                        if not evidence_only and not conflict and qty > actual and coverage_issue is None:
                            if source=='foreign' and central and not order.receipt_in_wh and not order.is_over:
                                day, issue = stored_completion(forecasts.get(oid),required_order,receipts[oid],
                                                               today,queued=oid in queued)
                                expected = order_completion_portion(qty-actual,allocated,required_order,day,
                                                                    coverage_verified=day is not None)
                            else:
                                issue = 'forecast_unavailable'
                        if not issue and actual:
                            issue = 'attributed_receipt'
                else:
                    source, issue, conflict = 'unverified','invalid_source',True
                related = _origin(claim) if source=='warehouse' else (
                    (source,claim.order_id if source=='foreign' else claim.order_bazar_id)
                    if source in ('foreign','market') else None)
                if related:
                    kind,oid = related
                    permitted = oid in (allowed_orders if kind=='foreign' else allowed_markets)
                    obj = (orders if kind=='foreign' else markets).get(oid)
                    if permitted and _order_valid(obj,kind) and _order_item_id(obj,kind)==line.goods_code_id:
                        ref = obj.order_number or str(oid)
                        url = reverse('order:order.view.safe' if kind=='foreign' else 'order:bazar.order.view',args=[oid])
                alloc = Allocation(str(claim.pk),source,qty,actual,expected,ref,conflict)
                allocations.append(alloc)
                entry['details'].append({'allocation':alloc,'issue':issue,'ref':ref,'url':url,
                                         'stock_at':snapshot})
            entry['result'] = project_line(required,allocations,today)
        except ValueError:
            entry['details'] = []
            entry['reason'] = 'invalid_quantity'
    return rows

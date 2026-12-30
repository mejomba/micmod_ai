"""Aggregate Order coverage from recorded evidence. No scheduling or repair."""
from collections import Counter, defaultdict
from datetime import datetime
from itertools import groupby, islice
from operator import attrgetter

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db.models import Count, Exists, Max, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone

from extra_data.models import ItemWeight
from workflow.models import WorkFlow
from workflow.scheduling.coverage_values import calendar_versions, shipment_forecast
from workflow.scheduling.engine import SchedulingError
from workflow.scheduling.history import policy_snapshot
from workflow.scheduling.history_values import arrival_dates, json_value
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from workflow.scheduling.policy_calendars import validate_linked_calendars
from workflow.scheduling.registry import registry
from workflow.scheduling.scheduler import compile_policy
from .allocation_milestones import ALLOCATION_TARGETS
from .gio_weight import summarize_weights
from .models import GIOItem, Order, OrderAllocationEvent, Packing, PackingItem, PackingSepidarTransferItem
from .scheduling_adapters import _local_date, order_context
from .scheduling_milestones import ORDER_HISTORY_STAGES, allocation_quantities
from .scheduling_rules import (
    ORDER_DONE, PACKING_STAGES, POLICY_CODE, TARGET, Shipment, normalize_label,
    quantity, residual_gio_allocations, stage_state, transport_method, origin_evidence,
)

BATCH_SIZE = 250
LIFECYCLE = ('deleted', 'cancelled', 'closed', 'active')
ACTIVE = ('warehouse_or_bazaar', 'unknown_workflow', 'received', 'eligible')
COVERAGE = ('missing', 'contradictory', 'incomplete', 'stale', 'pending',
            'provisional', 'unverifiable', 'verified_current')
DIAGNOSTICS = (
    'stored_arrival', 'complete_dated', 'pending', 'confirmed_stale', 'unverifiable_freshness',
    'incomplete_inputs', 'missing_quantity', 'missing_transport', 'missing_lead_time',
    'allocation_discrepancy', 'noncentral_receipt', 'missing_weight', 'overdue',
    'provisional', 'assumptions', 'calendar_warnings', 'calendar_unknown', 'calendar_partial',
    'legacy_calendar', 'terminal_packing',
    'invalid_policy_pin', 'contradictory', 'later_allocation', 'receipt_disagreement',
    'verified_calculated', 'verified_declared', 'verified_mixed',
)
QUEUE = ('ready_first', 'ready_retry', 'delayed_first', 'delayed_retry')


def _queue(now):
    jobs = WorkflowForecastRefresh.objects.all()
    for key, model in (('order', Order), ('packing', Packing), ('other', None)):
        rows = jobs.filter(workflow_key=key) if model else jobs.exclude(workflow_key__in=('order', 'packing'))
        orphan = ~Exists(model._base_manager.filter(pk=OuterRef('object_id'))) if model else Q()
        yield key, rows.aggregate(
            total=Count('pk'),
            ready_first=Count('pk', filter=Q(available_at__lte=now, attempts=0)),
            ready_retry=Count('pk', filter=Q(available_at__lte=now, attempts__gt=0)),
            delayed_first=Count('pk', filter=Q(available_at__gt=now, attempts=0)),
            delayed_retry=Count('pk', filter=Q(available_at__gt=now, attempts__gt=0)),
            orphan=Count('pk', filter=orphan),
            latest_policy=Count('pk', filter=Q(latest_policy=True)),
        )


def _order_states(content_type, now):
    # One ordered scan of the generic workflow table, even without an object_id index.
    events = WorkFlow.objects.filter(content_type=content_type, created_date__lte=now).only(
        'object_id', 'wf_status', 'state', 'current_state_name', 'created_date',
    ).order_by('object_id', 'created_date', 'pk').iterator(chunk_size=BATCH_SIZE)
    for pk, history in groupby(events, key=attrgetter('object_id')):
        yield pk, stage_state(history, ORDER_HISTORY_STAGES, 'order')


def _group(rows, field):
    grouped = defaultdict(list)
    for row in rows:
        grouped[getattr(row, field)].append(row)
    return grouped


def _evidence(ids, content_type, now):
    forecasts = WorkflowForecast.objects.filter(
        content_type=content_type, object_id__in=ids, is_current=True,
    )
    arrivals = {f.object_id: f for f in forecasts.filter(
        target_stage=TARGET, target_event='exit',
    ).select_related('policy')}
    milestones = defaultdict(set)
    for pk, stage, event in forecasts.filter(
        target_stage__in=[stage for stage, _ in ALLOCATION_TARGETS.values()],
    ).values_list('object_id', 'target_stage', 'target_event'):
        milestones[pk].add((stage, event))
    queued = set(WorkflowForecastRefresh.objects.filter(
        workflow_key='order', object_id__in=ids,
    ).values_list('object_id', flat=True))
    changes = OrderAllocationEvent.objects.filter(Q(old_order_id__in=ids) | Q(new_order_id__in=ids))
    latest = {}
    for old, new, recorded in changes.order_by().values_list(
        'old_order_id', 'new_order_id',
    ).annotate(latest=Max('recorded_at')):
        for pk in (old, new):
            if pk in ids and (pk not in latest or recorded > latest[pk]):
                latest[pk] = recorded
    gios = _group(GIOItem._base_manager.filter(order_id__in=ids).select_related('gio').only(
        'order_id', 'quantity', 'is_deleted', 'gio_id', 'gio__is_deleted',
        'gio__gio_date', 'gio__last_update_date',
    ).order_by('gio__gio_date', 'gio_id', 'pk'), 'order_id')
    items = _group(PackingItem._base_manager.filter(order_id__in=ids).select_related('packing').only(
        'order_id', 'quantity', 'is_deleted', 'packing_id', 'packing__is_deleted',
        'packing__shipment_type', 'packing__estimated_arrive_to_wh_date', 'packing__last_update_date',
        'packing__created_date', 'packing__origin',
    ).order_by('packing_id', 'pk'), 'order_id')
    transfers = _group(PackingSepidarTransferItem.objects.filter(
        packing_item__order_id__in=ids, transfer__status='success', transfer__receipt_id__gt=0,
        transfer__sent_at__lte=now,
    ).select_related('transfer').only(
        'packing_item_id', 'quantity', 'transfer_id', 'transfer__packing_id',
        'transfer__transfer_type', 'transfer__destination_stock_ref', 'transfer__sent_at',
    ).order_by('transfer__sent_at', 'pk'), 'packing_item_id')
    packings = {row.packing_id: row.packing for rows in items.values() for row in rows
                if not row.is_deleted and not row.packing.is_deleted}
    packing_states = _packing_states(packings, now)
    weights = _weights(gios, packings)
    return arrivals, milestones, queued, latest, gios, items, transfers, weights, packing_states


def _packing_states(packings, now):
    if not packings:
        return {}
    content_type = ContentType.objects.get(app_label='order', model='packing')
    events = _group(WorkFlow.objects.filter(
        content_type=content_type, object_id__in=packings, created_date__lte=now,
    ).only('object_id', 'wf_status', 'state', 'current_state_name', 'created_date')
        .order_by('object_id', 'created_date', 'pk'), 'object_id')

    def normalize(value):
        return normalize_label(Packing.normalize_workflow_state_name(value))

    return {pk: stage_state(events[pk], PACKING_STAGES, 'packing', normalize, created_at=packing.created_date)
            for pk, packing in packings.items()}


def _weights(gios, packings):
    # A Packing can include other orders. Resolve candidate GIOs across the
    # whole Packing, then sum each GIO's complete active weight basis once.
    candidates = defaultdict(set)
    links = PackingItem.objects.filter(
        packing_id__in=packings, order__is_deleted=False,
        order__gio_items__is_deleted=False, order__gio_items__gio__is_deleted=False,
    ).order_by().values_list('packing_id', 'order__gio_items__gio_id').distinct()
    for packing_id, gio_id in links:
        candidates[packing_id].add(gio_id)
    gio_ids = {row.gio_id for rows in gios.values() for row in rows if not row.is_deleted}
    gio_ids.update(pk for group in candidates.values() for pk in group)
    unit = ItemWeight.objects.filter(
        sku_id=Coalesce(OuterRef('order__item_trade_id'), OuterRef('order__item_id')),
        creator_user__isnull=False,
    ).order_by('-editor_user__groups__name', '-created_date').values('weight')[:1]
    rows = GIOItem.objects.filter(gio_id__in=gio_ids).annotate(unit_weight=Subquery(unit)).values_list(
        'gio_id', 'pk', 'quantity', 'unit_weight', 'gio__manual_weight_kg', 'order__is_deleted',
        'order__item_trade_id', 'order__item_trade__is_deleted', 'order__item__is_deleted',
    ).order_by('gio_id', 'pk')
    weights = {}
    for pk, group in groupby(rows, key=lambda row: row[0]):
        parts = []
        for _, line_id, amount, weight, manual, deleted, trade_id, trade_deleted, item_deleted in group:
            if deleted or (trade_deleted if trade_id else item_deleted):
                weight = None
            parts.append((line_id, amount, weight))
        weights[pk] = summarize_weights(parts, manual).effective_weight_kg
    return weights, candidates


def _portions(order, gios, items, transfers, weight_data, packing_states, flags):
    """Match stored portions to live quantities and receipts without computing dates."""
    required = quantity(order.final_quantity)
    allocation = allocation_quantities(
        required, [(r.quantity, r.is_deleted, r.gio.is_deleted) for r in gios],
        [(r.quantity, r.is_deleted, r.packing.is_deleted) for r in items], at_gio_stage=False,
    )
    if allocation['allocation_discrepancy'] or allocation['selection_discrepancy']:
        flags.add('allocation_discrepancy')
    if not required:
        flags.add('missing_quantity')
    central = settings.SEPIDAR_CONST_DATA.get('central_wh_id')
    weights, candidates = weight_data
    portions, contexts = {}, {}
    for item in items:
        packing = item.packing
        if item.is_deleted or packing.is_deleted:
            continue
        remaining = quantity(item.quantity)
        declared = _local_date(packing.estimated_arrive_to_wh_date)
        noncentral = False
        for line in transfers[item.pk]:
            transfer = line.transfer
            if (not central or transfer.destination_stock_ref != central or
                    transfer.transfer_type != 'normal' or transfer.packing_id != packing.pk):
                noncentral = True
                continue
            amount = min(remaining, quantity(line.quantity))
            if amount:
                portions[f'receipt:{line.pk}'] = (amount, transfer.sent_at, declared)
                remaining -= amount
        if remaining:
            key = f'packing:{item.pk}'
            state = packing_states[packing.pk]
            if noncentral:
                flags.add('noncentral_receipt')
            if state.stage == 'packing.done':
                flags.add('terminal_packing')
            if not state.stage:
                flags.add('unverifiable_freshness')
            portions[key] = (remaining, None, None if noncentral or state.stage == 'packing.done' else declared)
            group = candidates[packing.pk]
            weight = weights.get(next(iter(group))) if len(group) == 1 else None
            if group and weight is None:
                flags.add('missing_weight')
            contexts[key] = (transport_method(packing.shipment_type), weight, state, origin_evidence(packing.origin))
    groups = defaultdict(int)
    for row in gios:
        if not row.is_deleted and not row.gio.is_deleted:
            groups[row.gio_id] += quantity(row.quantity)
    residual = residual_gio_allocations(
        [(pk, amount, weights.get(pk), None) for pk, amount in groups.items()],
        allocation['packing_registered_quantity'], required,
    )
    for pk, amount, weight, _ in residual:
        key = f'gio:{pk}' if pk is not None else 'unallocated'
        portions[key] = (amount, None, None)
        contexts[key] = (transport_method(order.transportation_method), weight, None, None)
        if pk is not None and weight is None:
            flags.add('missing_weight')
    if 'unallocated' in portions and order.production_lead_time is None:
        flags.add('missing_lead_time')
    if any(method is None for method, _, _, _ in contexts.values()):
        flags.add('missing_transport')
    return portions, contexts


def _date(value):
    if value is None:
        return None
    parsed = datetime.fromisoformat(value)
    if timezone.is_naive(parsed):
        raise ValueError('Naive date')
    return parsed


def _validate_pin(row, policies, flags):
    policy = row.policy
    if policy.pk not in policies:
        try:
            compiled = compile_policy(policy, registry.by_key('order'))
            validate_linked_calendars(list(policy.calendars.prefetch_related('exceptions')))
            policies[policy.pk] = json_value(policy_snapshot(policy)), calendar_versions(compiled)
        except (ValidationError, SchedulingError, ValueError, TypeError, KeyError, AttributeError):
            policies[policy.pk] = None
    pin = policies[policy.pk]
    if (not pin or policy.workflow_key != 'order' or policy.code != POLICY_CODE or
            policy.status != 'published' or row.policy_version != policy.version or
            row.policy_snapshot != pin[0] or
            (policy.effective_from and policy.effective_from > row.as_of)):
        flags.add('invalid_policy_pin')
        return
    metadata = row.context_snapshot['result'].get('calendar_coverage')
    if pin[1]:
        if (not metadata or metadata['schema'] != 1 or metadata['versions'] != pin[1] or
                not isinstance(metadata['warnings'], list) or row.calculation_version != '3'):
            flags.add('invalid_policy_pin')
        elif metadata['warnings']:
            flags.add('calendar_warnings')
            for warning in metadata['warnings']:
                if warning['coverage_status'] in ('unknown', 'partial'):
                    flags.add('calendar_' + warning['coverage_status'])
    elif metadata or row.calculation_version != '2':
        flags.add('invalid_policy_pin')
    else:
        flags.add('legacy_calendar')


def check_shipment_route(row, part, shipment, contexts, flags):
    """Compare one saved route to batched live inputs without recalculating it."""
    route = shipment_forecast(part)
    if route and shipment.key in contexts:
        method, weight, packing_state, origin = contexts[shipment.key]
        if packing_state:
            if not packing_state.stage:
                flags.add('unverifiable_freshness')
            elif route['source_stage'] != packing_state.stage:
                flags.add('confirmed_stale')
            elif packing_state.entered_at and packing_state.entered_at > row.as_of:
                flags.add('unverifiable_freshness')
        if shipment.calculated != _date(route['estimated_at']) or route['target_stage'] != TARGET:
            flags.add('contradictory')
        for scenario in route['scenarios']:
            context = scenario['context']
            if packing_state and 'packing_origin' in row.policy.unknown_policies:
                country, supported = origin
                policy = row.policy.unknown_policies
                if 'packing_origin_supported' in policy and context.get('packing_origin_supported') != supported:
                    flags.add('confirmed_stale')
                default = policy['packing_origin']
                if (country is None and supported and default.get('mode') == 'USE_DEFAULT'
                        and any(note.get('field') == 'packing_origin' and note.get('mode') == 'USE_DEFAULT'
                                and note.get('value') == default['value'] for note in scenario['assumptions'])):
                    country = default['value']
                if context.get('packing_origin') != country:
                    flags.add('confirmed_stale')
            if method and context.get('shipment_type') != method:
                flags.add('confirmed_stale')
            if weight is not None and context.get('gio_weight_kg') != json_value(weight):
                flags.add('confirmed_stale')
    elif shipment.source == 'calculated':
        flags.add('unverifiable_freshness')


def _check_arrival(row, order, state, portions, contexts, policies, now, flags):
    snapshot = row.context_snapshot
    result = snapshot['result']
    _validate_pin(row, policies, flags)
    if row.assumptions:
        flags.add('assumptions')
    if result.get('policy_id') != row.policy_id:
        flags.add('invalid_policy_pin')
    if row.forecast_status == 'provisional':
        flags.add('provisional')
    if row.as_of > now or row.forecast_status == 'cancelled':
        flags.add('contradictory')
    if (row.source_stage != state.stage or _date(snapshot['entered_at']) != state.entered_at or
            snapshot['document'] != order_context(order, row.policy.unknown_policies)):
        flags.add('confirmed_stale')

    shipments = []
    saved = {}
    for part in result['shipments']:
        shipment = Shipment(part['key'], quantity(part['quantity']), _date(part['calculated']),
                            _date(part['declared']), _date(part['actual']), part['status'])
        if (not shipment.quantity or shipment.key in saved or
                shipment.status not in ('actual', 'incomplete', 'provisional', 'estimated', 'declared') or
                bool(shipment.actual) != (shipment.status == 'actual')):
            flags.add('contradictory')
        shipments.append(shipment)
        saved[shipment.key] = (shipment.quantity, shipment.actual, shipment.declared)
        check_shipment_route(row, part, shipment, contexts, flags)

    if saved != portions:
        flags.add('confirmed_stale')
    if any(fact[1] and portions.get(key, ())[:2] != fact[:2] for key, fact in saved.items()):
        flags.update(('receipt_disagreement', 'contradictory'))
    complete = _date(result['complete_arrival'])
    if complete:
        if result['status'] in ('incomplete', 'cancelled'):
            flags.add('contradictory')
        if not shipments or any(not part.effective for part in shipments):
            flags.add('contradictory')
        elif complete != max(part.effective for part in shipments):
            flags.add('contradictory')
    elif result['status'] != 'incomplete':
        flags.add('contradictory')
    dates = arrival_dates(dict(result, shipments=shipments, complete_arrival=complete))
    if (row.forecast_status != dates['forecast_status'] or row.effective_estimated_at != complete or
            row.actual_at != dates['actual_at'] or
            (not row.actual_at and (row.calculated_estimated_at != dates['calculated_estimated_at'] or
                                   row.declared_at != dates['declared_at']))):
        flags.add('contradictory')
    source = 'actual' if row.actual_at else 'declared' if row.declared_at else (
        'calculated' if row.calculated_estimated_at else 'none')
    if source != row.forecast_source or (complete is None and source != 'none'):
        flags.add('contradictory')
    if complete and row.forecast_status in ('estimated', 'declared', 'provisional'):
        if (row.forecast_status == 'estimated' and 'calendar_warnings' in flags and
                any(part.source == 'calculated' for part in shipments)):
            flags.add('contradictory')
        flags.add('complete_dated')
        if timezone.localdate(complete) < timezone.localdate(now):
            flags.add('overdue')
    return {part.source for part in shipments if not part.actual}


def _category(row, flags):
    if not row:
        return 'missing'
    if 'contradictory' in flags:
        return 'contradictory'
    if row.forecast_status == 'incomplete':
        return 'incomplete'
    if 'confirmed_stale' in flags:
        return 'stale'
    if 'pending' in flags:
        return 'pending'
    if 'provisional' in flags:
        return 'provisional'
    if flags.intersection({'invalid_policy_pin', 'unverifiable_freshness', 'incomplete_inputs'}):
        return 'unverifiable'
    return 'verified_current'


def _counts(keys, counter):
    return ' '.join(f'{key}={counter[key]}' for key in keys)


def _active_orders(content_type, now, lifecycle, active):
    states = _order_states(content_type, now)
    current = next(states, None)
    orders = Order._base_manager.select_related('supplier_mac', 'supplier_trade').only(
        'supplier_mac_id', 'supplier_trade_id', 'supplier_mac__country', 'supplier_trade__country',
        'supplier_mac__is_deleted', 'supplier_trade__is_deleted',
        'is_deleted', 'cancel', 'sales_admin_cancel', 'is_over', 'is_wh', 'is_bazar',
        'quantity', 'quantity_mac', 'quantity_trade', 'price_inquiry_result_id',
        'production_lead_time', 'transportation_method', 'last_update_date',
    ).order_by('pk').iterator(chunk_size=BATCH_SIZE)
    for order in orders:
        while current and current[0] < order.pk:
            current = next(states, None)
        state = current[1] if current and current[0] == order.pk else None
        if order.is_deleted:
            lifecycle['deleted'] += 1
        elif order.cancel or order.sales_admin_cancel:
            lifecycle['cancelled'] += 1
        elif order.is_over or (state and state.stage == ORDER_DONE):
            lifecycle['closed'] += 1
        else:
            lifecycle['active'] += 1
            if order.is_wh or order.is_bazar:
                active['warehouse_or_bazaar'] += 1
            elif not state or not state.stage:
                active['unknown_workflow'] += 1
            else:
                yield order, state


def _check_stored(row, order, state, portions, contexts, policies, now, flags):
    flags.add('stored_arrival')
    if row.actual_at or row.forecast_status == 'actual':
        # The live receipt check has already ruled out complete central receipt.
        flags.update(('receipt_disagreement', 'contradictory'))
    try:
        return _check_arrival(row, order, state, portions, contexts, policies, now, flags)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        flags.add('contradictory')
        return set()


def report_order_coverage(now, write):
    content_type = ContentType.objects.get(app_label='order', model='order')
    lifecycle, active, coverage, diagnostics, missing = (Counter() for _ in range(5))
    policies = {}
    orders = _active_orders(content_type, now, lifecycle, active)
    while batch := list(islice(orders, BATCH_SIZE)):
        ids = {order.pk for order, _ in batch}
        arrivals, milestones, queued, changes, gios, items, transfers, weights, packing_states = _evidence(
            ids, content_type, now,
        )
        for order, state in batch:
            pk = order.pk
            flags = set()
            portions, contexts = _portions(
                order, gios[pk], items[pk], transfers, weights, packing_states, flags,
            )
            row = arrivals.get(pk)
            received = sum(amount for amount, actual, _ in portions.values() if actual)
            if received and received == quantity(order.final_quantity) and not contexts:
                active['received'] += 1
                if not row or row.forecast_status != 'actual' or row.forecast_source != 'actual' or (
                    row.actual_at != max(actual for _, actual, _ in portions.values() if actual)
                    or row.effective_estimated_at != row.actual_at
                ):
                    active['receipt_disagreement'] += 1
                continue

            active['eligible'] += 1
            if pk in queued:
                flags.add('pending')
            if row:
                if pk in changes and changes[pk] > row.as_of:
                    flags.add('later_allocation')
                if ('later_allocation' in flags or order.last_update_date > row.as_of or
                        any(item.packing.last_update_date > row.as_of for item in items[pk]) or
                        any(item.gio.last_update_date > row.as_of for item in gios[pk])):
                    flags.add('unverifiable_freshness')
                sources = _check_stored(row, order, state, portions, contexts, policies, now, flags)
            if flags.intersection({'missing_quantity', 'missing_transport', 'missing_lead_time',
                                   'missing_weight', 'allocation_discrepancy', 'noncentral_receipt',
                                   'terminal_packing'}):
                flags.add('incomplete_inputs')
            category = _category(row, flags)
            coverage[category] += 1
            if category == 'verified_current':
                source = next(iter(sources)) if len(sources) == 1 else 'mixed'
                flags.add('verified_' + source)
            diagnostics.update(flags)
            gaps = [name for name, target in ALLOCATION_TARGETS.items() if target not in milestones[pk]]
            if gaps:
                missing['any'] += 1
                missing.update(gaps)

    eligible = active['eligible']
    write(f'Order coverage as_of={now.isoformat()} target={TARGET}/exit')
    write(f'Inventory total={sum(lifecycle.values())} ' + _counts(LIFECYCLE, lifecycle))
    write(f'Active total={lifecycle["active"]} trade={lifecycle["active"] - active["warehouse_or_bazaar"]} '
          + _counts(ACTIVE, active))
    write(f'Received review total={active["received"]} receipt_disagreement={active["receipt_disagreement"]}')
    write(f'Coverage eligible={eligible} ' + _counts(COVERAGE, coverage))
    write(f'Diagnostics overlapping eligible={eligible} ' + _counts(DIAGNOSTICS, diagnostics))
    required = eligible * len(ALLOCATION_TARGETS)
    absent = sum(missing[name] for name in ALLOCATION_TARGETS)
    write(f'Allocation milestones eligible={eligible} required={required} present={required - absent} '
          f'missing={absent} orders_missing_any={missing["any"]} ' + _counts(ALLOCATION_TARGETS, missing))
    for key, counts in _queue(now):
        write(f'Queue workflow={key} total={counts["total"]} ' + _counts(QUEUE, counts)
              + f' orphan={counts["orphan"]} latest_policy={counts["latest_policy"]}')

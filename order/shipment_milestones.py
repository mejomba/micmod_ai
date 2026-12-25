"""Phase 9B: first central receipt and first/full shipping-entry milestones.

An actual receipt is supported by a successful central transfer. An actual
shipping-entry date belongs to a packing workflow, not to an allocation edit.
Virtual routes are explicitly provisional, never registration evidence.
"""
from dataclasses import replace
from decimal import Decimal
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from workflow.scheduling.configuration import context_for_target
from workflow.scheduling.coverage_values import (calendar_versions, calculated_status,
    restore_details, with_calendar_coverage)
from workflow.scheduling.engine import SchedulingError
from workflow.scheduling.history import record_forecast
from workflow.scheduling.models import WorkflowForecast
from workflow.scheduling.policies import select_policy
from workflow.scheduling.registry import registry, StageState
from workflow.scheduling.scheduler import compile_policy
from .scheduling_adapters import (_events, _forecast, _local_date, order_context,
    order_state, packing_state, packing_weight)
from .scheduling_rules import (ORDER_DONE, ORDER_KEYS, PACKING_KEYS, PACKING_STAGES,
    POLICY_CODE, Shipment, normalize_label, quantity, stage_state, transport_method,
    residual_gio_allocations, summarize_shipments)

FIRST_RECEIPT = ('packing.first_receipt', 'exit')
SHIPPING_ENTRY = ('packing.shipping', 'entry')
FIRST_SHIPPING = ('packing.first_shipping', 'entry')
ZERO = Decimal(0)


def _date(value):
    return parse_datetime(value) if isinstance(value, str) else value


def _shipment(value, *, preserve_details=False):
    if isinstance(value, Shipment):
        return value
    return Shipment(value['key'], quantity(value['quantity']),
        _date(value.get('calculated')), _date(value.get('declared')),
        _date(value.get('actual')), value.get('status', 'incomplete'),
        value.get('details') if preserve_details else None)


def first_event_result(key, result):
    """An actual first event takes precedence over any overdue prediction.

    Without actual evidence, the earliest known candidate is provisional if
    other quantities are undated. It is not a complete-order prediction.
    """
    coverage = result.get('calendar_coverage') or {}
    versions = coverage.get('versions', {})
    def finalize(event):
        # Candidate warnings remain available even if a different portion was
        # selected (or no date is available). Actual/cancelled never inherit them.
        return with_calendar_coverage(event, versions, candidate_warnings=coverage.get('warnings', ()))
    portions = [_shipment(row, preserve_details=bool(versions)) for row in result.get('shipments', [])]
    portions = [row for row in portions if row.quantity > 0]
    status = result.get('status', 'incomplete')
    if status == 'cancelled':
        return finalize(dict(milestone_key=key, unit='event', status='cancelled',
                    first_arrival=None, complete_arrival=None, shipments=[], assumptions=[]))
    actual = [row for row in portions if row.actual is not None]
    candidates = actual or [row for row in portions if row.effective is not None]
    if not candidates:
        return finalize(dict(milestone_key=key, unit='event', status='incomplete',
                    first_arrival=None, complete_arrival=None, shipments=[], assumptions=[]))
    selected = min(candidates, key=lambda row: (row.actual if actual else row.effective, row.key))
    notes = []
    provisional = not actual and (
        status in ('incomplete', 'provisional') or any(row.effective is None for row in portions)
        or selected.status in ('incomplete', 'provisional'))
    if provisional:
        notes.append('Earliest known candidate; other portions or route assumptions may change the first date.')
    event_status = 'actual' if actual else 'provisional' if provisional else 'estimated'
    # Do not include the selected receipt's obsolete forecast steps after an
    # actual event; preserve the receipt/packing identifier and actual time.
    detail = selected.details if not actual else None
    if versions:
        detail = restore_details(detail)
    event = Shipment(selected.key, Decimal(1), calculated=None if actual else selected.calculated,
        declared=None if actual else selected.declared, actual=selected.actual,
        status=event_status, details=detail)
    return finalize(dict(milestone_key=key, unit='event', status=event_status,
        first_arrival=event.effective, complete_arrival=event.effective, shipments=[event],
        candidate_quantity=selected.quantity, earliest_candidate_uncertain=provisional, assumptions=notes))


def shipping_entry_evidence(events, packing):
    """Latest verified forward entry in the current shipping pass."""
    actual = None
    normalize = lambda value: normalize_label(packing.normalize_workflow_state_name(value))
    for event in events:
        if event.wf_status not in (1, 2, 3, 5):
            continue
        state = stage_state([event], PACKING_STAGES, 'packing', normalize)
        if state.stage in PACKING_KEYS[:2] or not state.stage:
            actual = None
        elif state.stage == SHIPPING_ENTRY[0] and event.wf_status == 3:
            actual = state.entered_at
    return actual


def _route(compiled, binding, state, context, as_of, actual_gio=False):
    if not state.stage or state.stage in (ORDER_DONE, 'packing.done'):
        return None
    try:
        scoped = context_for_target(compiled, context, state.stage, SHIPPING_ENTRY[0], 'entry')
        return _forecast(compiled, binding, state, scoped, as_of, actual_gio,
                         target=SHIPPING_ENTRY[0], target_event='entry')
    except SchedulingError:
        # The endpoint may be unreachable in a customized route. Do not
        # prevent independent receipt and earlier milestone calculations.
        return None


def _packing_shipping(packing, compiled, binding, as_of):
    state = packing_state(packing, as_of)
    if state.cancelled or not state.stage:
        return Shipment('packing:%s' % packing.pk, Decimal(1))
    actual = shipping_entry_evidence(_events(packing, as_of), packing)
    if state.stage in PACKING_KEYS[2:]:
        # Reaching a later stage alone does not prove a shipping-entry date.
        return Shipment('packing:%s' % packing.pk, Decimal(1), actual=actual,
                        status='actual' if actual else 'incomplete')
    weight, candidate = packing_weight(packing)
    context = dict.fromkeys(binding.fields)
    context.update(shipment_type=transport_method(packing.shipment_type), gio_weight_kg=weight)
    route = _route(compiled, binding, state, context, as_of, candidate)
    declared = _local_date(packing.estimated_shipping_start_date)
    return Shipment('packing:%s' % packing.pk, Decimal(1),
        calculated=route.estimated_at if route else None, declared=declared,
        status=calculated_status(route, declared=declared), details=route)


def shipping_result(instance, workflow_key, *, policy, as_of):
    """First/full shipping forecasts using current allocations exactly once.

    For an order, actual dates describe the linked packing's shipping entry;
    the current quantity is not proof of its amount at that historical time.
    A row created after the entry cannot inherit that actual date.
    """
    binding = registry.by_key(workflow_key)
    compiled = compile_policy(policy, binding)
    versions = calendar_versions(compiled)
    state = order_state(instance, as_of) if workflow_key == 'order' else packing_state(instance, as_of)
    excluded = workflow_key == 'order' and (instance.is_wh or instance.is_bazar)
    required = quantity(instance.final_quantity) if workflow_key == 'order' else Decimal(1)
    if excluded or state.cancelled or not state.stage:
        return with_calendar_coverage(dict(summarize_shipments(required, []), shipments=[], assumptions=[],
                    status='cancelled' if excluded or state.cancelled else 'incomplete'), versions)
    notes, portions = [], []
    if workflow_key == 'packing':
        portions.append(_packing_shipping(instance, compiled, binding, as_of))
    else:
        cached, packed = {}, ZERO
        rows = instance.packing_item_order.filter(is_deleted=False, packing__is_deleted=False).select_related('packing').order_by('pk')
        for row in rows:
            amount = quantity(row.quantity)
            if not amount:
                continue
            if row.packing_id not in cached:
                cached[row.packing_id] = _packing_shipping(row.packing, compiled, binding, as_of)
            shipment = cached[row.packing_id]
            # A row edited after shipping entry may have a different amount
            # or order link. Without an allocation ledger, do not backdate
            # that quantity (even when the edit might be unrelated).
            if shipment.actual and (
                    not row.created_date or row.created_date > shipment.actual
                    or not row.last_update_date or row.last_update_date > shipment.actual):
                shipment = Shipment(shipment.key, amount)
                notes.append('Packing item %s was created or edited after shipping entry; actual allocation date is unknown.' % row.pk)
            portions.append(replace(shipment, key='packing_item:%s' % row.pk, quantity=amount))
            packed += amount
        groups = {}
        for row in instance.gio_items.filter(is_deleted=False, gio__is_deleted=False).select_related('gio').order_by('gio__gio_date', 'gio_id', 'pk'):
            if row.gio_id not in groups:
                groups[row.gio_id] = [ZERO, row.gio]
            groups[row.gio_id][0] += quantity(row.quantity)
        gios = [(pk, amount, gio.effective_weight_kg, None) for pk, (amount, gio) in groups.items()]
        if packed and len(gios) > 1:
            notes.append('Residual GIO allocation assumes FIFO; no direct GIO/Packing link.')
        for key, amount, weight, _ in residual_gio_allocations(gios, packed, required):
            source = StageState('packing.draft') if key is not None and state.stage != ORDER_DONE else state
            context = order_context(instance)
            context['gio_weight_kg'] = weight
            route = _route(compiled, binding, source, context, as_of, key is not None)
            portions.append(Shipment('gio:%s' % key if key else 'unallocated', amount,
                calculated=route.estimated_at if route else None,
                status='provisional' if route and route.estimated_at else 'incomplete', details=route))
            notes.append('Virtual packing route is conditional on future operational GIO/Packing registration.')
        if packed > required or sum((g[1] for g in gios), ZERO) > required:
            notes.append('Order allocation exceeds required quantity.')
        if packed > sum((g[1] for g in gios), ZERO):
            notes.append('Packed quantity exceeds linked GIO quantity; reconcile allocation.')
    result = summarize_shipments(required, portions)
    result.update(milestone_key='shipping_entry', unit='event' if workflow_key == 'packing' else 'quantity',
                  shipments=portions, assumptions=notes)
    if workflow_key == 'order':
        if packed > required or sum((g[1] for g in gios), ZERO) > required:
            result.update(complete_arrival=None, status='incomplete', allocation_discrepancy=True)
        elif result['status'] == 'actual':
            # This is a shipment-level event applied to current allocations.
            # Do not assert a historical full order quantity from mutable rows.
            result['allocation_dates_are_shipment_dates'] = True
        elif notes and result['status'] == 'estimated':
            result['status'] = 'provisional'
    return with_calendar_coverage(result, versions)


@transaction.atomic
def refresh_shipment_milestones(instance, workflow_key, arrival, *, reason,
                                latest_policy=False, dry_run=False):
    """Same lock/history/queue; no separate operational state or seed."""
    as_of = timezone.now()
    ct = ContentType.objects.get_for_model(instance)
    keys = [('first_receipt', FIRST_RECEIPT), ('shipping_entry', SHIPPING_ENTRY)]
    if workflow_key == 'order':
        keys.append(('first_shipping', FIRST_SHIPPING))
    previous = {(row.target_stage, row.target_event): row for row in WorkflowForecast.objects.filter(
        content_type=ct, object_id=instance.pk, is_current=True,
        target_stage__in=[target[0] for _, target in keys]).select_related('policy')}
    if dry_run:
        arrival_result = arrival
        arrival_policy = select_policy(workflow_key, POLICY_CODE, as_of=as_of)
        # The dry-run arrival may be pinned to an older policy.
        from .scheduling_rules import TARGET
        prior_arrival = WorkflowForecast.objects.filter(content_type=ct, object_id=instance.pk,
            target_stage=TARGET, target_event='exit', is_current=True).select_related('policy').first()
        if prior_arrival and (not latest_policy or prior_arrival.forecast_status == 'actual'):
            arrival_policy = prior_arrival.policy
    else:
        arrival_result = arrival.context_snapshot.get('result', {})
        arrival_policy = arrival.policy
    if arrival_policy is None:
        raise SchedulingError('No eligible policy for shipment milestones')
    state = order_state(instance, as_of) if workflow_key == 'order' else packing_state(instance, as_of)
    cancelled = state.cancelled or (workflow_key == 'order' and (instance.is_wh or instance.is_bazar))
    results, changed, shipping_cache = {}, False, {}
    for key, target in keys:
        prior = previous.get(target)
        # Actual receipts are frozen. Shipping can be returned to handover;
        # its prior revision remains immutable but current readiness can change.
        if key == 'first_receipt' and prior and prior.forecast_status == 'actual' and not dry_run:
            results[key] = prior
            continue
        policy = arrival_policy if key == 'first_receipt' else (
            prior.policy if prior and not latest_policy else arrival_policy)
        if key == 'first_receipt':
            # Match the complete receipt service's pinned policy and evidence.
            result = first_event_result(key, arrival_result)
        else:
            if policy.pk not in shipping_cache:
                shipping_cache[policy.pk] = shipping_result(instance, workflow_key, policy=policy, as_of=as_of)
            shipping = shipping_cache[policy.pk]
            result = shipping if key == 'shipping_entry' else first_event_result(key, shipping)
        if cancelled and result['status'] != 'actual':
            result = dict(milestone_key=key, status='cancelled', shipments=[], assumptions=[],
                          first_arrival=None, complete_arrival=None)
        if dry_run:
            results[key] = result
            continue
        # The first receipt is a selection of arrival evidence, not an
        # independent route calculation. Its source follows the arrival row.
        source = arrival.source_stage if key == 'first_receipt' else state.stage
        # Avoid spurious revisions on unrelated downstream stage changes
        # after a verified shipping entry.
        if result['status'] == 'actual':
            source = target[0]
        initial_backfill = not (reason == 'trade_entry' and state.stage == ORDER_KEYS[0]
            and state.entered_at and timezone.localdate(state.entered_at) == timezone.localdate(as_of))
        row, created = record_forecast(instance, policy=policy, target=target[0],
            target_event=target[1], source=source, entered_at=None, result=result,
            context={}, as_of=as_of, reason=reason, initial_backfill=initial_backfill)
        results[key] = row
        changed |= created
    return results, changed

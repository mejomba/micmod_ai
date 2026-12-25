"""Phase 9A: independent order stage-entry milestones and allocation facts.

No operational dates are written. A stage entry is not a GIO registration.
The event result uses a single event (not a unit of inventory) to reuse the
existing append-only history serialization.
"""
from decimal import Decimal
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from workflow.scheduling.configuration import calculate, context_for_target
from workflow.scheduling.coverage_values import calendar_versions, with_calendar_coverage
from workflow.scheduling.engine import SchedulingError
from workflow.scheduling.history import record_forecast
from workflow.scheduling.models import WorkflowForecast
from workflow.scheduling.policies import select_policy
from workflow.scheduling.registry import registry
from workflow.scheduling.scheduler import compile_policy
from .scheduling_adapters import _events, order_context
from .scheduling_rules import (ORDER_KEYS, ORDER_DONE, ORDER_STAGES, POLICY_CODE,
    TARGET, Shipment, quantity, stage_state)

TRADE_START = 'order.trade_approval'
GIO_ENTRY = 'order.payment_gio'
STAGE_MILESTONES = {'trade_start': TRADE_START, 'gio_stage_entry': GIO_ENTRY}
ORDER_HISTORY_STAGES = ORDER_STAGES + (('done', 'مرحله نهایی', 0),)
ZERO = Decimal(0)


def entry_evidence(events):
    """First trade entry and latest GIO entry in the current workflow pass.

    Returning to an earlier stage invalidates current GIO readiness, but the
    earlier actual revision remains immutable in history. Reassignment does
    not create a stage entry. Never infer entry from an order creation date.
    """
    trade, gio = None, None
    for event in events:
        if event.wf_status not in (1, 2, 3, 5):
            continue
        state = stage_state([event], ORDER_HISTORY_STAGES, 'order')
        if state.stage == TRADE_START and trade is None:
            trade = state.entered_at
        if state.stage == GIO_ENTRY:
            gio = state.entered_at
        elif state.stage != ORDER_DONE:
            gio = None
    return {TRADE_START: trade, GIO_ENTRY: gio}


def _event_result(key, *, actual=None, forecast=None, status=None, assumptions=()):
    estimated = forecast.estimated_at if forecast else None
    date = actual or estimated
    status = status or ('actual' if actual else forecast.status if forecast else 'incomplete')
    return dict(milestone_key=key, unit='event', status=status,
                first_arrival=date, complete_arrival=date,
                assumptions=list(assumptions), shipments=[
                    Shipment('unallocated', Decimal(1), calculated=estimated,
                             actual=actual, status=status, details=forecast)
                ] if date or forecast else [])


def forecast_stage_milestone(key, target, *, state, evidence, policy, binding,
                             context, as_of, excluded=False):
    """Calculate only the route up to entry, never the downstream durations."""
    if excluded:
        return _event_result(key, status='cancelled'), {}
    actual = evidence.get(target)
    if target == TRADE_START:
        return _event_result(key, actual=actual), {}
    if state.cancelled:
        return _event_result(key, status='cancelled'), {}
    if actual and state.stage in (GIO_ENTRY, ORDER_DONE):
        return _event_result(key, actual=actual), {}
    if state.stage not in ORDER_KEYS[:-1]:
        return _event_result(key, assumptions=('No verified entry or reachable earlier stage.',)), {}
    try:
        scoped = context_for_target(policy, context, state.stage, target, 'entry')
        result = calculate(policy, binding, state, scoped, target, 'entry', as_of)
    except SchedulingError as exc:
        # One unreachable or incomplete milestone must not hide other valid
        # results; surface the calculation error explicitly in its history.
        return _event_result(key, assumptions=(str(exc),)), {}
    return _event_result(key, forecast=result), scoped


def allocation_quantities(required, gio_rows, packing_rows, *, at_gio_stage, excluded=False,
                          gio_registration_eligible=None):
    """Current active quantities; rows are (quantity, row_deleted, parent_deleted).

    Report raw active totals and a discrepancy separately. Selection capacities
    are conservative: legacy GIO validation counts deleted rows too; Packing
    validation counts active rows even when their parent was deleted. Never
    advertise capacity that the existing validator would reject on quantities.
    """
    required = quantity(required)
    gio_rows, packing_rows = tuple(gio_rows), tuple(packing_rows)
    def active(rows):
        return sum((quantity(n) for n, deleted, parent_deleted in rows
                    if not deleted and not parent_deleted), ZERO)
    gio, packed = active(gio_rows), active(packing_rows)
    legacy_gio = sum((quantity(n) for n, _, _ in gio_rows), ZERO)
    validator_packed = sum((quantity(n) for n, deleted, _ in packing_rows if not deleted), ZERO)
    validator_gio = sum((quantity(n) for n, deleted, _ in gio_rows if not deleted), ZERO)
    remaining_gio = max(ZERO, required - gio)
    unpacked_gio = max(ZERO, min(required, gio) - packed)
    discrepancy = packed > gio or gio > required or packed > required
    selection_discrepancy = legacy_gio != gio or validator_packed != packed or validator_gio != gio
    # Backward-compatible default for existing forecast callers. Operational
    # GIO callers explicitly pass their independent registration-stage gate.
    if gio_registration_eligible is None:
        gio_registration_eligible = at_gio_stage
    can_register_gio = gio_registration_eligible and not excluded and not discrepancy
    can_select_packing = at_gio_stage and not excluded and not discrepancy
    return dict(required_quantity=required, gio_registered_quantity=gio,
                packing_registered_quantity=packed, remaining_gio_quantity=remaining_gio,
                unpacked_gio_quantity=unpacked_gio,
                ready_gio_quantity=min(remaining_gio, max(ZERO, required-legacy_gio)) if can_register_gio else ZERO,
                ready_packing_quantity=min(unpacked_gio, max(ZERO, min(required, validator_gio)-validator_packed)) if can_select_packing else ZERO,
                allocation_discrepancy=discrepancy, selection_discrepancy=selection_discrepancy)


def order_allocation_snapshot(order, *, state=None, as_of=None):
    """Current facts, not historical replay of quantities edited after creation."""
    from .scheduling_adapters import order_state
    state = state or order_state(order, as_of)
    gio_rows = order.gio_items.values_list('quantity', 'is_deleted', 'gio__is_deleted')
    packing_rows = order.packing_item_order.values_list('quantity', 'is_deleted', 'packing__is_deleted')
    excluded = bool(state.cancelled or order.is_wh or order.is_bazar)
    return allocation_quantities(order.final_quantity, gio_rows, packing_rows,
        at_gio_stage=state.stage == GIO_ENTRY, excluded=excluded)


@transaction.atomic
def refresh_stage_milestones(order, *, reason='manual', latest_policy=False, dry_run=False):
    """Share the operational order lock, policy version and existing history."""
    order = type(order)._base_manager.select_for_update().get(pk=order.pk)
    as_of = timezone.now()
    events = _events(order, as_of)
    state = stage_state(events, ORDER_HISTORY_STAGES, 'order',
                        cancelled=bool(order.cancel or order.sales_admin_cancel or order.is_deleted))
    evidence = entry_evidence(events)
    excluded = bool(order.is_wh or order.is_bazar)
    ct = ContentType.objects.get_for_model(order)
    current = WorkflowForecast.objects.filter(content_type=ct, object_id=order.pk, is_current=True)
    arrival = current.filter(target_stage=TARGET, target_event='exit').select_related('policy').first()
    previous = {row.target_stage: row for row in current.filter(
        target_event='entry', target_stage__in=STAGE_MILESTONES.values()).select_related('policy')}
    binding = registry.by_key('order')
    initial_backfill = not (
        reason == 'trade_entry' and state.stage == TRADE_START
        and evidence[TRADE_START] == state.entered_at and state.entered_at
        and timezone.localdate(state.entered_at) == timezone.localdate(as_of)
    )
    results, changed = {}, False
    compiled = {}
    for key, target in STAGE_MILESTONES.items():
        prior = previous.get(target)
        if not prior and (excluded or state.cancelled or not state.stage):
            continue
        # The first recorded trade entry is an immutable business fact.
        # GIO entry may recur after a genuine return; preserve its old revision.
        if prior and prior.forecast_status == 'actual' and not dry_run:
            if target == TRADE_START or (
                not excluded and not state.cancelled
                and state.stage in (GIO_ENTRY, ORDER_DONE)
                and prior.actual_at == evidence[target]
            ):
                results[key] = prior
                continue
        pinned = prior or arrival
        policy = pinned.policy if pinned and not latest_policy else select_policy(
            'order', POLICY_CODE, as_of=as_of)
        if policy is None:
            raise SchedulingError('No eligible order policy for stage milestones')
        if policy.pk not in compiled:
            compiled[policy.pk] = compile_policy(policy, binding)
        result, context = forecast_stage_milestone(key, target, state=state,
            evidence=evidence, policy=compiled[policy.pk], binding=binding,
            context=order_context(order, compiled[policy.pk].unknown), as_of=as_of, excluded=excluded)
        result = with_calendar_coverage(result, calendar_versions(compiled[policy.pk]))
        if dry_run:
            results[key] = result
            continue
        actual = evidence.get(target) if result['status'] == 'actual' else None
        row, created = record_forecast(order, policy=policy, target=target,
            target_event='entry', source=target if actual else state.stage,
            entered_at=actual or state.entered_at, result=result, context=context,
            as_of=as_of, reason=reason, initial_backfill=initial_backfill)
        results[key] = row
        changed |= created
    return results, changed

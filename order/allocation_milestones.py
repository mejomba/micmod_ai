"""Independent registration and packing-readiness forecasts for orders.

Registration dates come only from reconciled transactional evidence.
Readiness is a current capacity or a provisional planning prediction,
never a synthetic historical registration date.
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
from .allocation_history import registration_evidence
from .scheduling_adapters import _events, order_context, order_state
from .scheduling_milestones import GIO_ENTRY, TRADE_START, entry_evidence, order_allocation_snapshot
from .scheduling_rules import ORDER_KEYS, POLICY_CODE, TARGET, Shipment

REGISTRATION_TARGETS = {
    'first_gio_registration': ('order.first_gio_registration', 'exit'),
    'full_gio_registration': ('order.full_gio_registration', 'exit'),
    'first_packing_registration': ('order.first_packing_registration', 'exit'),
    'full_packing_registration': ('order.full_packing_registration', 'exit'),
}
READINESS_TARGETS = {
    'first_packing_readiness': ('order.first_packing_readiness', 'entry'),
    'full_packing_readiness': ('order.full_packing_readiness', 'entry'),
}
ALLOCATION_TARGETS = {**REGISTRATION_TARGETS, **READINESS_TARGETS}
ZERO = Decimal(0)


def _result(key, *, actual=None, estimated=None, route=None, status=None, notes=(),
            retain_route=False, **facts):
    status = status or ('actual' if actual else 'provisional' if estimated else 'incomplete')
    date = actual or estimated
    return dict(milestone_key=key, unit='event', status=status,
        first_arrival=date, complete_arrival=date, assumptions=list(notes),
        shipments=[Shipment('unallocated', Decimal(1), calculated=estimated,
            actual=actual, status=status, details=route)] if date or (retain_route and route) else [], **facts)


def registration_result(key, allocation, evidence, *, cancelled=False):
    kind = 'gio' if 'gio' in key else 'packing'
    registered = allocation[kind + '_registered_quantity']
    required = allocation['required_quantity']
    actual = evidence['dates'].get(key) if evidence['reconciled'] else None
    first = key.startswith('first_')
    notes = []
    if not evidence['reconciled']:
        notes.append(evidence['reason'])
    elif first and not evidence['origin_known']:
        notes.append('First-ever registration predates complete allocation evidence or cannot be verified.')
    elif not actual and registered:
        notes.append('Current registration quantity is known; historical threshold date is not verified.')
    if not first and (required <= 0 or registered != required):
        actual = None
    if actual:
        notes.append('Date of last relevant database write in a reconciled transaction, not a commit timestamp.')
    return _result(key, actual=actual, status='actual' if actual else 'cancelled' if cancelled else 'incomplete',
        notes=notes, registered_quantity=registered, required_quantity=required,
        evidence_reconciled=evidence['reconciled'], origin_known=evidence['origin_known'])


def _route_to_gio(policy, binding, state, context, event, as_of):
    if state.stage not in ORDER_KEYS:
        return None
    try:
        scoped = context_for_target(policy, context, state.stage, GIO_ENTRY, event)
        return calculate(policy, binding, state, scoped, GIO_ENTRY, event, as_of)
    except SchedulingError:
        return None


def packing_readiness_result(key, *, allocation, state, compiled, binding, context,
                             as_of, observed_at=None, cancelled=False):
    """Forecast capacity for the still-unpacked quantity, without double count.

    Existing GIO quantity is available at the authorized stage; unregistered
    quantity uses GIO stage exit solely as a conditional planning proxy.
    """
    required = allocation['required_quantity']
    packed = allocation['packing_registered_quantity']
    remaining = max(ZERO, required - packed)
    ready = allocation['ready_packing_quantity']
    facts = dict(required_quantity=required, remaining_packing_quantity=remaining,
                 ready_now_quantity=ready, ready_now=False,
                 pending_gio_quantity=allocation['remaining_gio_quantity'])
    if cancelled:
        return _result(key, status='cancelled', **facts)
    if not remaining:
        return _result(key, notes=('No remaining quantity requires packing.',), **facts)
    if allocation['allocation_discrepancy'] or allocation['selection_discrepancy']:
        return _result(key, notes=('Allocation or selection discrepancy; reconcile before forecasting readiness.',), **facts)
    first = key.startswith('first_')
    if ready > 0 and (first or ready == remaining):
        facts['ready_now'] = True
        return _result(key, estimated=observed_at or as_of, status='estimated',
            notes=('Currently selectable capacity; date is the first retained observation, not a registration event.',), **facts)
    if state.stage not in ORDER_KEYS:
        return _result(key, notes=('No reachable authorized packing selection stage.',), **facts)
    pending_gio = allocation['remaining_gio_quantity']
    unpacked_gio = allocation['unpacked_gio_quantity']
    # If GIO is already recorded but the order has not entered the authorized
    # stage, selection can become possible at entry. For the unregistered
    # remainder, use exit only as an explicitly provisional planning proxy.
    event = 'entry' if (first and unpacked_gio > 0) or pending_gio == 0 else 'exit'
    route = _route_to_gio(compiled, binding, state, context, event, as_of)
    estimated = route.estimated_at if route else None
    if event == 'exit':
        note = 'GIO stage exit is a provisional planning proxy; actual GIO registration is required.'
    else:
        note = 'Existing GIO quantity is conditional on entry into the authorized selection stage.'
    if not estimated:
        note += ' No usable route date.'
    return _result(key, estimated=estimated, route=route, notes=(note,),
                   retain_route=bool(calendar_versions(compiled)), **facts)


@transaction.atomic
def refresh_allocation_milestones(order, *, reason='manual', latest_policy=False, dry_run=False):
    order = type(order)._base_manager.select_for_update().get(pk=order.pk)
    as_of = timezone.now()
    state = order_state(order, as_of)
    cancelled = bool(state.cancelled or order.is_wh or order.is_bazar)
    allocation = order_allocation_snapshot(order, state=state, as_of=as_of)
    ct = ContentType.objects.get_for_model(order)
    current = WorkflowForecast.objects.filter(content_type=ct, object_id=order.pk, is_current=True)
    previous = {(row.target_stage, row.target_event): row for row in current.filter(
        target_stage__in=[target[0] for target in ALLOCATION_TARGETS.values()]).select_related('policy')}
    if not previous and (cancelled or not state.stage):
        return {}, False
    arrival = current.filter(target_stage=TARGET, target_event='exit').select_related('policy').first()
    evidence = registration_evidence(order, as_of=as_of)
    initial_backfill = not (reason == 'trade_entry' and state.stage == TRADE_START
        and state.entered_at and timezone.localdate(state.entered_at) == timezone.localdate(as_of)
        and entry_evidence(_events(order, as_of))[TRADE_START] == state.entered_at)
    binding = registry.by_key('order')
    compiled = {}
    latest = None
    results, changed = {}, False
    for key, target in ALLOCATION_TARGETS.items():
        prior = previous.get(target)
        if key.startswith('first_') and key in REGISTRATION_TARGETS and prior and prior.forecast_status == 'actual' and not dry_run:
            # First-ever actual is a historical fact, not a mutable balance.
            results[key] = prior
            continue
        if prior and prior.forecast_status == 'actual':
            policy = prior.policy
        elif not latest_policy and (prior or arrival):
            policy = (prior or arrival).policy
        else:
            if latest is None:
                latest = select_policy('order', POLICY_CODE, as_of=as_of)
            policy = latest
        if policy is None:
            raise SchedulingError('No eligible allocation milestone policy')
        if key in REGISTRATION_TARGETS:
            result = registration_result(key, allocation, evidence, cancelled=cancelled)
        else:
            if policy.pk not in compiled:
                compiled[policy.pk] = compile_policy(policy, binding)
            observed = None
            if prior and prior.context_snapshot.get('result', {}).get('ready_now'):
                observed = prior.calculated_estimated_at
            result = packing_readiness_result(key, allocation=allocation, state=state,
                compiled=compiled[policy.pk], binding=binding,
                context=order_context(order, compiled[policy.pk].unknown),
                as_of=as_of, observed_at=observed, cancelled=cancelled)
            result = with_calendar_coverage(result, calendar_versions(compiled[policy.pk]))
        if dry_run:
            results[key] = result
            continue
        # Stable source and no clock-only snapshot fields: unrelated downstream
        # movements must not churn registration or observed-readiness history.
        row, created = record_forecast(order, policy=policy, target=target[0],
            target_event=target[1], source=target[0], entered_at=None, result=result,
            context={}, as_of=as_of, reason=reason, initial_backfill=initial_backfill)
        results[key] = row
        changed |= created
    return results, changed

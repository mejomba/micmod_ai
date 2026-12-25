"""Read-only, compact order scheduling presentation.

Live allocation/status is distinct from persisted forecasts. No GET request
calculates a forecast, queues a job, or writes operational data.
"""
from collections import defaultdict
from decimal import Decimal
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from workflow.scheduling.models import WorkflowForecast, WorkflowForecastStep
from .allocation_milestones import ALLOCATION_TARGETS
from .scheduling_milestones import GIO_ENTRY, STAGE_MILESTONES, order_allocation_snapshot
from .scheduling_rules import ORDER_STAGES, ORDER_KEYS, ORDER_DONE, TARGET, stage_state
from .shipment_milestones import FIRST_RECEIPT, FIRST_SHIPPING, SHIPPING_ENTRY
from .forecast_presentation import display_date, display_datetime, _date_delta

ORDER_LABELS = {
    'trade_approval': 'Trade approval', 'engineering_approval': 'Engineering approval',
    'supplier_dispatch': 'Send to supplier', 'supplier_approval': 'Supplier approval',
    'final_trade_approval': 'Final trade approval', 'payment_gio': 'Payment / GIO / Packing',
    'done': 'Final stage',
}
MILESTONES = (
    ('trade_start', (STAGE_MILESTONES['trade_start'], 'entry'), 'شروع بازرگانی', 'Trade start'),
    ('gio_stage_entry', (GIO_ENTRY, 'entry'), 'ورود به مرحله GIO', 'GIO stage entry'),
    ('first_gio_registration', ALLOCATION_TARGETS['first_gio_registration'], 'اولین ثبت GIO', 'First GIO registration'),
    ('full_gio_registration', ALLOCATION_TARGETS['full_gio_registration'], 'ثبت کامل GIO', 'Full GIO registration'),
    ('first_packing_readiness', ALLOCATION_TARGETS['first_packing_readiness'], 'آمادگی اولین بخش برای پکینگ', 'First packing readiness'),
    ('full_packing_readiness', ALLOCATION_TARGETS['full_packing_readiness'], 'آمادگی تمام مقدار باقی‌مانده برای پکینگ', 'Full remaining packing readiness'),
    ('first_packing_registration', ALLOCATION_TARGETS['first_packing_registration'], 'اولین ثبت پکینگ', 'First packing registration'),
    ('full_packing_registration', ALLOCATION_TARGETS['full_packing_registration'], 'ثبت کامل پکینگ', 'Full packing registration'),
    ('first_shipping', FIRST_SHIPPING, 'ورود اولین محموله به حمل', 'First shipping entry'),
    ('shipping_entry', SHIPPING_ENTRY, 'ورود تمام مقدار به حمل', 'Full shipping entry'),
    ('first_receipt', FIRST_RECEIPT, 'اولین رسید انبار مرکزی', 'First central receipt'),
    ('complete_receipt', (TARGET, 'exit'), 'رسید کامل انبار مرکزی', 'Complete central receipt'),
)
STATUS = {
    'actual': ('واقعی', 'Actual'), 'estimated': ('محاسباتی', 'Calculated'),
    'provisional': ('مشروط', 'Provisional'), 'declared': ('اعلامی', 'Declared'),
    'incomplete': ('نامشخص', 'Unknown'), 'cancelled': ('لغوشده', 'Cancelled'),
    'missing': ('هنوز محاسبه نشده', 'Not calculated'),
    'ready': ('آماده اکنون', 'Ready now'), 'not_needed': ('بدون مقدار باقی‌مانده', 'No remaining quantity'),
    'stale': ('نیازمند به‌روزرسانی', 'Refresh needed'),
}
SOURCE = {'actual': ('رخداد واقعی', 'Actual event'), 'declared': ('اعلامی کاربر', 'User declaration'),
          'calculated': ('محاسباتی سیستم', 'System calculation'), 'none': ('—', '—')}
TONE = {'actual': 'success', 'ready': 'success', 'provisional': 'warning',
        'stale': 'warning', 'cancelled': 'secondary', 'missing': 'secondary',
        'incomplete': 'secondary', 'not_needed': 'secondary', 'declared': 'info',
        'estimated': 'primary'}


def _lang(pair, fa):
    return pair[0 if fa else 1]


def _stage_label(key, fa):
    if fa:
        return dict(('order.' + code, name) for code, name, _ in ORDER_STAGES).get(key, 'مرحله نهایی' if key == ORDER_DONE else '—')
    return ORDER_LABELS.get(key.split('.')[-1], '—') if key else '—'


def distance_label(value, *, actual, today, fa):
    if value is None or actual:
        return '—'
    days = (timezone.localdate(value) - today).days
    if days == 0:
        return 'امروز' if fa else 'Today'
    if days > 0:
        return ('%s روز دیگر' if fa else 'In %s days') % days
    return ('%s روز از موعد گذشته' if fa else '%s days overdue') % abs(days)


def milestone_card(key, target, title, row, *, today, fa, state, allocation, cancelled):
    status = row.forecast_status if row else 'missing'
    actual = row.actual_at if row else None
    effective = row.effective_estimated_at if row else None
    source = row.forecast_source if row else 'none'
    snapshot = row.context_snapshot.get('result', {}) if row else {}
    required = allocation['required_quantity']
    remaining_packing = max(Decimal(0), required - allocation['packing_registered_quantity'])
    ready = allocation['ready_packing_quantity']
    remaining_gio = allocation['remaining_gio_quantity']
    invalid = allocation['allocation_discrepancy'] or allocation['selection_discrepancy']
    if key in ('first_packing_readiness', 'full_packing_readiness'):
        if not remaining_packing:
            status = 'not_needed'
            effective = None
        elif not cancelled and not invalid and ready > 0 and (key.startswith('first_') or ready == remaining_packing):
            status = 'ready'
            effective = None
        elif snapshot.get('ready_now') or invalid:
            status = 'stale' if snapshot.get('ready_now') else 'incomplete'
            effective = None
    elif key in ('full_gio_registration', 'full_packing_registration') and actual:
        registered = allocation['gio_registered_quantity' if key == 'full_gio_registration' else 'packing_registered_quantity']
        # A historical completion remains in history but cannot describe the
        # current completion if quantity has changed since that revision.
        if registered != required or required != Decimal(str(snapshot.get('required_quantity') or 0)):
            status, effective, actual = 'stale', None, None
    elif key == 'gio_stage_entry':
        if not cancelled and not remaining_gio and not invalid and state.stage in (GIO_ENTRY, ORDER_DONE):
            # Keep the verified stage entry in the milestone table; operational
            # capacity is displayed separately in the summary.
            pass
        elif actual and state.stage in ORDER_KEYS[:-1]:
            status, effective, actual = 'stale', None, None
    if cancelled and not actual:
        status, effective = 'cancelled', None
    if status in ('ready', 'not_needed', 'stale', 'cancelled', 'incomplete', 'missing'):
        if status != 'incomplete' or effective is None:
            source = 'none'
    late = bool(effective and not actual and timezone.localdate(effective) < today)
    return dict(key=key, target=target[0], event=target[1], title=title,
        date=display_date(today if status == 'ready' else effective, fa), distance=distance_label(effective, actual=actual, today=today, fa=fa),
        status=_lang(STATUS.get(status, STATUS['incomplete']), fa), status_code=status,
        tone='danger' if late else TONE.get(status, 'secondary'), late=late,
        source=_lang(SOURCE.get(source, SOURCE['none']), fa),
        initial=display_date(row.initial_estimated_at if row else None, fa),
        calculated=display_date(row.calculated_estimated_at if row else None, fa),
        declared=display_date(row.declared_at if row else None, fa),
        actual=display_date(actual, fa), revision=row.revision if row else None,
        version=row.policy_version if row else None,
        updated=display_datetime(row.calculated_at, fa) if row else '—',
        assumption_count=len(row.assumptions) if row else 0,
        delta=_date_delta(effective, row.initial_estimated_at) if row else None,
        backfill=bool(row and row.initial_is_backfill))


def _visits(events, now, fa):
    visits = []
    stages = ORDER_STAGES + (('done', 'مرحله نهایی', 0),)
    for event in events:
        if event.wf_status not in (1, 2, 3, 5):
            continue
        state = stage_state([event], stages, 'order')
        if not state.stage or not state.entered_at:
            if visits and visits[-1]['exit_at'] is None:
                visits[-1]['exit_at'] = event.created_date
            continue
        if visits and visits[-1]['key'] == state.stage and visits[-1]['exit_at'] is None:
            if event.wf_status not in (2, 3, 5):
                continue
        if visits and visits[-1]['exit_at'] is None:
            visits[-1]['exit_at'] = state.entered_at
        visits.append(dict(key=state.stage, title=_stage_label(state.stage, fa),
                           entry_at=state.entered_at, exit_at=None))
    for v in visits:
        v['entry'] = display_date(v['entry_at'], fa)
        v['exit'] = display_date(v['exit_at'], fa)
        v['days'] = 0 if v['key'] == ORDER_DONE else _date_delta(v['exit_at'] or now, v['entry_at'])
    return visits


def _range(values, display=lambda value: str(value)):
    values = sorted(set(value for value in values if value is not None))
    if not values:
        return '—'
    return display(values[0]) if len(values) == 1 else '%s – %s' % (display(values[0]), display(values[-1]))


def _stage_plans(rows, state, fa):
    """Prefer independent early targets over arrival, even when ETA is unknown.

    Keep all alternatives in a chosen revision as ranges, never silently
    choose one shipment/scenario. Only stage-level aggregates are exposed.
    """
    if not state.stage or state.stage == ORDER_DONE:
        return {}
    priority = ((GIO_ENTRY, 'entry'), ALLOCATION_TARGETS['full_packing_readiness'],
        ALLOCATION_TARGETS['first_packing_readiness'], SHIPPING_ENTRY, (TARGET, 'exit'))
    candidates = [rows[t] for t in priority if t in rows and
        (not state.entered_at or rows[t].as_of >= state.entered_at) and
        rows[t].forecast_status not in ('actual', 'cancelled')]
    if not candidates:
        return {}
    by_forecast = defaultdict(lambda: defaultdict(list))
    steps = WorkflowForecastStep.objects.filter(forecast_id__in=[r.pk for r in candidates],
        workflow_key='order').order_by('sequence')
    for step in steps:
        by_forecast[step.forecast_id]['order.' + step.stage_key].append(step)
    plans = {}
    for row in candidates:
        for stage, items in by_forecast[row.pk].items():
            if stage in plans:
                continue
            plans[stage] = dict(
                standard=_range(s.standard_duration for s in items),
                elapsed=_range(s.elapsed_duration for s in items),
                remaining=_range(s.remaining_duration for s in items),
                start=_range((s.estimated_start_at for s in items), lambda value: display_date(value, fa)),
                end=_range((s.estimated_end_at for s in items), lambda value: display_date(value, fa)),
                overdue=any(s.status == 'overdue' for s in items),
                updated=display_datetime(row.calculated_at, fa),
                provisional=row.forecast_status in ('incomplete', 'provisional') or bool(row.assumptions),
            )
    return plans


def build_order_overview(order, arrival, job, fa):
    now = timezone.now()
    today = timezone.localdate(now)
    # One workflow query including current assignment. Reassignment does not
    # reset the stage clock; use the same stage-state logic as the engine.
    events = list(order.get_flow().filter(created_date__lte=now).select_related('to_user').order_by('created_date', 'pk'))
    state = stage_state(events, ORDER_STAGES + (('done', 'مرحله نهایی', 0),), 'order',
        cancelled=bool(order.cancel or order.sales_admin_cancel or order.is_deleted))
    assignee = next((event.to_user for event in reversed(events)
        if event.wf_status in (1, 2, 3, 4, 5) and event.to_user_id), None)
    allocation = order_allocation_snapshot(order, state=state, as_of=now)
    ct = ContentType.objects.get_for_model(order)
    rows = {(row.target_stage, row.target_event): row for row in WorkflowForecast.objects.filter(
        content_type=ct, object_id=order.pk, is_current=True).exclude(target_stage=TARGET, target_event='exit')}
    if arrival:
        rows[(TARGET, 'exit')] = arrival
    cards = {key: milestone_card(key, target, fa_title if fa else en_title, rows.get(target),
        today=today, fa=fa, state=state, allocation=allocation, cancelled=state.cancelled)
        for key, target, fa_title, en_title in MILESTONES}
    summary = [dict(cards[key]) for key in ('gio_stage_entry', 'first_packing_readiness', 'first_receipt', 'complete_receipt')]
    summary[0]['title'] = 'آمادگی GIO' if fa else 'GIO readiness'
    summary[1]['title'] = 'آمادگی پکینگ' if fa else 'Packing readiness'
    if not state.cancelled and allocation['ready_gio_quantity'] > 0:
        summary[0].update(status=_lang(STATUS['ready'],fa), status_code='ready', tone='success',
                          date=display_date(today, fa), distance='—', late=False)
    elif not state.cancelled and allocation['required_quantity'] > 0 and not allocation['remaining_gio_quantity'] and not allocation['allocation_discrepancy']:
        summary[0].update(status=_lang(STATUS['not_needed'],fa), status_code='not_needed',
                          tone='secondary', distance='—', late=False, date='—')
    elif not state.cancelled and (allocation['allocation_discrepancy'] or allocation['selection_discrepancy']):
        summary[0].update(status=_lang(STATUS['incomplete'],fa), status_code='incomplete',
                          tone='warning', distance='—', late=False, date='—')
    snapshot = arrival.context_snapshot.get('result', {}) if arrival else {}
    quantities = [
        ('تعداد کل سفارش', 'Order quantity', allocation['required_quantity'], False),
        ('ثبت‌شده در GIO', 'Registered in GIO', allocation['gio_registered_quantity'], False),
        ('باقی‌مانده برای GIO', 'Remaining for GIO', allocation['remaining_gio_quantity'], False),
        ('آماده پکینگ', 'Ready for packing', allocation['ready_packing_quantity'], False),
        ('ثبت‌شده در پکینگ', 'Registered in packing', allocation['packing_registered_quantity'], False),
        ('در مسیر', 'In transit', snapshot.get('in_transit_quantity'), True),
        ('رسیده به انبار مرکزی', 'Received at central warehouse', snapshot.get('received_quantity'), True),
        ('باقی‌مانده تا رسید', 'Remaining to receive', snapshot.get('remaining_quantity'), True),
    ]
    plans = {} if state.cancelled else _stage_plans(rows, state, fa)
    visits = _visits(events, now, fa)
    timeline = []
    for visit in visits:
        active = visit is visits[-1] and visit['key'] == state.stage and visit['exit_at'] is None
        item = dict(visit, phase='current' if active else 'past',
                    plan=plans.get(visit['key']) if active else None)
        timeline.append(item)
    if not state.cancelled and state.stage in ORDER_KEYS:
        for key in ORDER_KEYS[ORDER_KEYS.index(state.stage)+1:]:
            # A previously visited stage can be ahead after an actual return.
            timeline.append(dict(key=key, title=_stage_label(key, fa), phase='future',
                entry='—', exit='—', days=None, plan=plans.get(key)))
    current_plan = plans.get(state.stage)
    if state.cancelled:
        time_status = ('لغوشده', 'Cancelled')
        time_tone = 'secondary'
    elif current_plan and current_plan['overdue']:
        time_status = ('مرحله جاری دارای تأخیر', 'Current stage overdue')
        time_tone = 'danger'
    elif summary[-1]['late'] or (summary[-1]['delta'] is not None and summary[-1]['delta'] > 0):
        time_status = ('تأخیر در پیش‌بینی رسید', 'Arrival forecast delayed')
        time_tone = 'warning'
    elif arrival and arrival.forecast_status == 'actual':
        time_status = ('رسید کامل ثبت شده', 'Complete receipt recorded')
        time_tone = 'success'
    elif job or not arrival:
        time_status = ('در انتظار محاسبه', 'Awaiting calculation')
        time_tone = 'warning'
    elif arrival.forecast_status == 'incomplete' or not current_plan:
        time_status = ('وضعیت زمانی نامشخص', 'Timing unknown')
        time_tone = 'secondary'
    else:
        time_status = ('بدون تأخیر ثبت‌شده', 'No recorded delay')
        time_tone = 'success'
    return dict(stage=_stage_label(state.stage, fa), assignee=str(assignee) if assignee else '—',
        entered=display_date(state.entered_at, fa), stage_days=_date_delta(now,state.entered_at),
        time_status=_lang(time_status, fa), time_tone=time_tone, summary=summary,
        milestones=list(cards.values()), timeline=timeline, current_plan=current_plan,
        quantities=[dict(title=fa_name if fa else en_name, value=value, stored=stored)
                    for fa_name,en_name,value,stored in quantities],
        discrepancy=allocation['allocation_discrepancy'] or allocation['selection_discrepancy'],
        arrival_updated=display_datetime(arrival.calculated_at,fa) if arrival else '—',
        latest_updated=display_datetime(max(row.calculated_at for row in rows.values()),fa) if rows else '—',
        pending=bool(job), retrying=bool(job and job.attempts), cancelled=state.cancelled,
        no_forecasts=not bool(rows), delta=summary[-1]['delta'])

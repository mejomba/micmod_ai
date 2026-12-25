"""Read-only history for a single whitelisted milestone family.

A revision number is unique only within its (document, target, event) family.
Historical detail uses the saved revision and its immediate predecessor,
never live inputs or the current policy. Queue diagnostics are separate.
"""
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .forecast_presentation import display_date, display_datetime, _date_delta, stage_label
from .order_schedule_overview import MILESTONES, STATUS, SOURCE
from .scheduling_rules import TARGET
from .shipment_milestones import FIRST_RECEIPT, SHIPPING_ENTRY

DEFAULT_KEY = 'complete_receipt'


def choices(kind, fa):
    if kind == 'order':
        entries = MILESTONES
    elif kind == 'packing':
        entries = (
            ('shipping_entry', SHIPPING_ENTRY, 'ورود به حمل', 'Shipping entry'),
            ('first_receipt', FIRST_RECEIPT, 'اولین رسید انبار مرکزی', 'First central receipt'),
            (DEFAULT_KEY, (TARGET, 'exit'), 'رسید کامل انبار مرکزی', 'Complete central receipt'),
        )
    else:
        entries = ()
    return {key: dict(key=key, target=target, title=fa_title if fa else en_title)
            for key, target, fa_title, en_title in entries}


def history_queryset(instance, target):
    return WorkflowForecast.objects.filter(
        content_type=ContentType.objects.get_for_model(instance),
        object_id=instance.pk, target_stage=target[0], target_event=target[1],
    ).order_by('-revision')


def _label(mapping, key, fa):
    return mapping.get(key, (key, key))[0 if fa else 1]


def history_row(row, fa):
    return dict(revision=row.revision, version=row.policy_version,
        recorded=display_datetime(row.calculated_at, fa),
        effective=display_date(row.effective_estimated_at, fa),
        calculated=display_date(row.calculated_estimated_at, fa),
        declared=display_date(row.declared_at, fa),
        actual=display_date(row.actual_at, fa),
        initial=display_date(row.initial_estimated_at, fa),
        status=_label(STATUS, row.forecast_status, fa),
        source=_label(SOURCE, row.forecast_source, fa),
        reason=row.calculation_reason, current=row.is_current,
        backfill=row.initial_is_backfill,
        delta=_date_delta(row.effective_estimated_at, row.initial_estimated_at))


def _date_changes(row, previous, fa):
    if previous is None:
        return []
    fields = (
        ('calculated_estimated_at', 'تاریخ محاسباتی', 'Calculated date'),
        ('declared_at', 'تاریخ اعلامی', 'Declared date'),
        ('effective_estimated_at', 'تاریخ مؤثر', 'Effective date'),
        ('actual_at', 'تاریخ واقعی', 'Actual date'),
    )
    return [dict(title=fa_title if fa else en_title,
                 before=display_date(getattr(previous, field), fa),
                 after=display_date(getattr(row, field), fa),
                 days=_date_delta(getattr(row, field), getattr(previous, field)))
            for field, fa_title, en_title in fields
            if getattr(previous, field) != getattr(row, field)]


def _shipment_changes(row, previous, fa):
    if previous is None:
        return []
    def declarations(revision):
        snapshot = revision.context_snapshot.get('result', {}) or {}
        return {part['key']: part.get('declared') for part in snapshot.get('shipments', [])
                if part.get('key') and part.get('declared')}
    old, new = declarations(previous), declarations(row)
    return [dict(key=key, before=display_date(old.get(key), fa),
                 after=display_date(new.get(key), fa))
            for key in sorted(old.keys() | new.keys()) if old.get(key) != new.get(key)]


FACT_LABELS = {
    'required_quantity': ('تعداد موردنیاز','Required quantity'),
    'registered_quantity': ('تعداد ثبت‌شده','Registered quantity'),
    'remaining_packing_quantity': ('تعداد باقی‌مانده پکینگ','Remaining packing quantity'),
    'ready_now_quantity': ('تعداد آماده اکنون','Ready quantity'),
    'pending_gio_quantity': ('تعداد منتظر GIO','Pending GIO quantity'),
    'received_quantity': ('تعداد دریافت‌شده','Received quantity'),
    'remaining_quantity': ('تعداد باقی‌مانده','Remaining quantity'),
    'in_transit_quantity': ('تعداد در حمل','In-transit quantity'),
    'evidence_reconciled': ('تطبیق شواهد','Evidence reconciled'),
    'origin_known': ('ابتدای تاریخچه مشخص','History origin known'),
    'ready_now': ('آماده اکنون','Ready now'),
}
def fact_title(key,fa):
    return _label(FACT_LABELS,key,fa)


def revision_diagnostics(row, previous, fa):
    """Evidence only: distinguish delay indicators from causal explanations."""
    snapshot = row.context_snapshot.get('result', {}) or {}
    notes = []
    def note(farsi, english):
        notes.append(farsi if fa else english)
    delta = _date_delta(row.effective_estimated_at, row.initial_estimated_at)
    if delta is not None and delta > 0:
        note('تاریخ مؤثر نسبت به پیش‌بینی اولیه دیرتر است.',
             'The effective date is later than the initial forecast.')
    if not row.actual_at and row.effective_estimated_at and row.forecast_status not in ('cancelled', 'incomplete'):
        overdue = _date_delta(row.as_of, row.effective_estimated_at)
        if overdue is not None and overdue > 0:
            note('موعد در زمان همین محاسبه گذشته بود.', 'The target date had passed at this calculation.')
    if row.forecast_status == 'incomplete':
        note('تاریخ یا شواهد کافی برای این نقطه عطف وجود ندارد.',
             'This milestone has insufficient date or event evidence.')
    if row.forecast_status == 'provisional':
        note('نتیجه مشروط است؛ فرضیات را بررسی کنید.', 'The result is conditional; review the assumptions.')
    coverage = snapshot.get('calendar_coverage') or {}
    if coverage.get('schema') == 1 and coverage.get('warnings'):
        count = len(coverage['warnings'])
        note('پوشش تقویم برای مسیرهای محاسباتی ناقص یا نامشخص است (%s هشدار). این هشدارها تاریخ واقعی یا اعلامی را نامعتبر نمی‌کنند.' % count,
             'Calendar coverage for calculated routes is partial or unknown (%s warnings). Actual or declared dates are not invalidated.' % count)
    if snapshot.get('ready_now'):
        note('آمادگی مشاهده شده، تاریخ واقعی ثبت نیست.', 'Observed readiness is not an actual registration date.')
    if snapshot.get('evidence_reconciled') is False:
        note('تاریخچه تخصیص با وضعیت فعلی تطبیق ندارد.', 'Allocation evidence does not reconcile.')
    if snapshot.get('allocation_discrepancy'):
        note('پوشش مقادیر با تعداد مورد انتظار تطبیق ندارد.', 'Allocated quantities do not match expected coverage.')
    if row.steps.filter(status='overdue').exists():
        note('حداقل یک مرحله در محاسبه ذخیره‌شده از مدت استاندارد عبور کرده است.',
             'At least one stored stage calculation is overdue.')
    if previous and previous.policy_id != row.policy_id:
        note('نسخه سیاست تغییر کرده است؛ تغییر تاریخ به تنهایی علت تأخیر را اثبات نمی‌کند.',
             'The policy version changed; the date difference alone does not prove causation.')
    return dict(notes=notes, changes=_date_changes(row, previous, fa),
        shipment_changes=_shipment_changes(row, previous, fa),
        previous_revision=previous.revision if previous else None,
        previous_version=previous.policy_version if previous else None,
        as_of=display_datetime(row.as_of, fa),
        anchors=[dict(stage=stage_label(a.stage_key,fa), event=('ورود' if fa else 'Entry') if a.target_event=='entry' else ('خروج' if fa else 'Exit'),
                      type=_label(SOURCE, a.anchor_type, fa),
                      date=display_datetime(a.anchor_datetime, fa), description=a.description)
                 for a in row.anchors.order_by('pk')],
        unit=snapshot.get('unit', 'quantity'),
        candidate_quantity=snapshot.get('candidate_quantity'),
        facts=[dict(key=key, title=fact_title(key,fa), value=snapshot[key],
                    display=('بله' if fa else 'Yes') if snapshot[key] is True else
                            ('خیر' if fa else 'No') if snapshot[key] is False else snapshot[key]) for key in (
            'required_quantity', 'registered_quantity', 'remaining_packing_quantity',
            'ready_now_quantity', 'pending_gio_quantity', 'received_quantity',
            'remaining_quantity', 'in_transit_quantity', 'evidence_reconciled',
            'origin_known', 'ready_now') if key in snapshot])


def queue_summary(kind, object_id, fa, *, job=None, fetch=True):
    if job is None and fetch:
        job = WorkflowForecastRefresh.objects.filter(workflow_key=kind, object_id=object_id).first()
    if job is None:
        return dict(pending=False)
    return dict(pending=True, retrying=bool(job.attempts),
        delayed=job.available_at > timezone.now(),
        requested=display_datetime(job.requested_at, fa),
        available=display_datetime(job.available_at, fa),
        attempts=job.attempts, reason=job.reason,
        latest_policy=job.latest_policy)

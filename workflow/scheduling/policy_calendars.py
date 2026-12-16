"""A1.3a: explicit published central version -> independent draft policy calendar.

The policy-family lock serializes linking, cloning and publication. Published
registry content is immutable under 0014/0015; no registry lock is needed to
read it. Only version.name and immutable definition.code are copied, not the
mutable definition label. No operational forecast or queue writes.
"""
from copy import deepcopy
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Prefetch

from .calendar_days import MAX_RANGE_DAYS, MAX_ROWS, _batch_meta, _content_digest, _digest
from .calendar_models import CalendarImportBatch, CalendarHoliday, CalendarOverride, CalendarVersion
from .calendars import _require
from .models import WorkflowCalendar, WorkflowCalendarException, WorkflowSchedulePolicy
from .write_scope import scheduling_write_scope

SNAPSHOT_SCHEMA = 1


def _invalid():
    raise ValidationError('Invalid or inconsistent central calendar materialization.')


def _load_versions(ids):
    """Fixed number of queries for the selected immutable versions, not per day."""
    if not ids:
        return {}
    rows = CalendarVersion.objects.filter(pk__in=ids).select_related('definition').prefetch_related(
        Prefetch('holiday_batches', queryset=CalendarImportBatch.objects.filter(active=True)
                 .order_by('start_date', 'pk').prefetch_related(
                     Prefetch('holidays', queryset=CalendarHoliday.objects.order_by('date'),
                              to_attr='snapshot_holidays')),
                 to_attr='snapshot_batches'),
        Prefetch('day_overrides', queryset=CalendarOverride.objects.order_by('date'),
                 to_attr='snapshot_overrides'),
    )
    return {row.pk: row for row in rows}


def _snapshot(version):
    if version.status != CalendarVersion.Status.PUBLISHED:
        raise ValidationError('Only an explicit published central calendar version may be linked.')
    version.clean()
    batches = []
    previous_end = None
    if version.holiday_mode not in ('official', 'none') or (
            version.holiday_mode == 'none' and version.snapshot_batches):
        _invalid()
    for batch in version.snapshot_batches:
        rows = {row.date: (row.is_working_day, row.description) for row in batch.snapshot_holidays}
        # Verify the original digest and provenance in memory, using the
        # exact A1.2 digest contract. A historical published version without
        # batches remains valid but does not acquire invented coverage.
        if (previous_end is not None and batch.start_date <= previous_end or
                batch.start_date > batch.end_date or (batch.end_date - batch.start_date).days + 1 > MAX_RANGE_DAYS or
                batch.completeness not in ('complete', 'partial') or
                not batch.source.strip() or not batch.reference.strip() or
                len(rows) != batch.row_count or len(rows) > MAX_ROWS or
                any(not batch.start_date <= day <= batch.end_date or not description.strip()
                    for day, (_, description) in rows.items()) or
                batch.digest != _content_digest(_batch_meta(batch), rows)):
            _invalid()
        previous_end = batch.end_date
        batches.append(dict(
            batch_id=batch.pk, start_date=batch.start_date.isoformat(), end_date=batch.end_date.isoformat(),
            completeness=batch.completeness, source=batch.source, reference=batch.reference,
            digest=batch.digest, row_count=batch.row_count,
            imported_at=batch.imported_at.isoformat(), imported_by_id=batch.imported_by_id,
            holidays=[dict(date=row.date.isoformat(), is_working_day=row.is_working_day,
                           description=row.description) for row in batch.snapshot_holidays],
        ))
    if any(not row.reason.strip() for row in version.snapshot_overrides):
        _invalid()
    overrides = [
        dict(date=row.date.isoformat(), is_working_day=row.is_working_day, reason=row.reason,
             created_at=row.created_at.isoformat(), created_by_id=row.created_by_id,
             updated_at=row.updated_at.isoformat(), updated_by_id=row.updated_by_id)
        for row in version.snapshot_overrides
    ]
    snapshot = dict(schema=SNAPSHOT_SCHEMA, version_id=version.pk, version=version.version,
                    definition_id=version.definition_id, code=version.definition.code, name=version.name,
                    timezone=version.timezone, working_weekdays=deepcopy(version.working_weekdays),
                    holiday_mode=version.holiday_mode, description=version.description,
                    created_at=version.created_at.isoformat(), created_by_id=version.created_by_id,
                    published_at=version.published_at.isoformat(),
                    published_by_id=version.published_by_id, batches=batches, overrides=overrides)
    # Coverage is represented by the explicit batch ranges/completeness. Outside
    # those ranges it is unknown (or not_required for holiday_mode=none).
    # In particular, do not manufacture coverage for A1.1 published versions.
    snapshot['digest'] = _digest(snapshot)
    return snapshot


def validate_calendar_header(calendar):
    """Local validation; deliberately no registry query in model.clean/compile."""
    snapshot = calendar.central_calendar_snapshot
    if calendar.central_calendar_version_id is None:
        if snapshot is not None:
            _invalid()
        return
    if (not isinstance(snapshot, dict) or snapshot.get('schema') != SNAPSHOT_SCHEMA or
            snapshot.get('version_id') != calendar.central_calendar_version_id or
            snapshot.get('timezone') != calendar.timezone or
            snapshot.get('working_weekdays') != calendar.working_weekdays):
        _invalid()


def _effective_rows(snapshot):
    """Manual override > official event > weekly pattern (including make-up days)."""
    effective = {}
    try:
        for batch in snapshot['batches']:
            for row in batch['holidays']:
                day = date.fromisoformat(row['date'])
                if day in effective or type(row['is_working_day']) is not bool:
                    _invalid()
                effective[day] = (row['is_working_day'], row['description'])
        manual_days = set()
        for row in snapshot['overrides']:
            day = date.fromisoformat(row['date'])
            if day in manual_days or type(row['is_working_day']) is not bool:
                _invalid()
            manual_days.add(day)
            effective[day] = (row['is_working_day'], row['reason'])
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ValidationError('Invalid central calendar snapshot data.') from exc
    return effective


def validate_materialized_calendar(calendar):
    """Verify local snapshot and effective exception rows, without registry access."""
    validate_calendar_header(calendar)
    if calendar.central_calendar_version_id is None:
        return
    snapshot = calendar.central_calendar_snapshot
    if snapshot.get('digest') != _digest({k: v for k, v in snapshot.items() if k != 'digest'}):
        _invalid()
    actual = {row.date: (row.is_working_day, row.description) for row in calendar.exceptions.all()}
    if actual != _effective_rows(snapshot):
        _invalid()


def validate_linked_calendars(calendars):
    """At clone/publication, also verify exact immutable source in bulk."""
    ids = {c.central_calendar_version_id for c in calendars if c.central_calendar_version_id is not None}
    snapshots = {pk: _snapshot(version) for pk, version in _load_versions(ids).items()}
    for calendar in calendars:
        validate_materialized_calendar(calendar)
        if calendar.central_calendar_version_id is not None:
            if calendar.central_calendar_snapshot != snapshots.get(calendar.central_calendar_version_id):
                _invalid()


@transaction.atomic
def attach_central_calendar(calendar_id, version_id, *, user):
    """Attach or repin one existing draft calendar to an exact published version.

    The caller explicitly selects the local calendar and central version IDs.
    Local code/name/active flag and all stage/rule references remain unchanged.
    Existing local exceptions are replaced atomically, never merged. Repeating
    the same coherent link is a no-op. No implicit latest version or detach API.
    """
    for permission in ('change_workflowschedulepolicy', 'change_workflowcalendar', 'view_calendarversion'):
        _require(user, permission)
    if any(type(pk) is not int or pk <= 0 for pk in (calendar_id, version_id)):
        raise ValidationError('Explicit positive calendar and version IDs are required.')
    from .policies import _locked_family
    policy_id = WorkflowCalendar.objects.values_list('policy_id', flat=True).get(pk=calendar_id)
    policy, _ = _locked_family(policy_id)
    if policy.status != WorkflowSchedulePolicy.Status.DRAFT:
        raise ValidationError('Only draft policy calendars may be linked.')
    calendar = WorkflowCalendar.objects.select_for_update().get(pk=calendar_id, policy=policy)
    version = _load_versions({version_id}).get(version_id)
    if version is None:
        raise ValidationError('Central calendar version does not exist.')
    snapshot = _snapshot(version)
    if calendar.central_calendar_version_id == version.pk:
        validate_materialized_calendar(calendar)
        if calendar.central_calendar_snapshot != snapshot:
            _invalid()
        return calendar
    effective = _effective_rows(snapshot)
    calendar.central_calendar_version_id = version.pk
    calendar.central_calendar_snapshot = snapshot
    calendar.timezone = version.timezone
    calendar.working_weekdays = deepcopy(version.working_weekdays)
    calendar.full_clean(exclude=['central_calendar_version'])
    with scheduling_write_scope('calendar_link', policy.pk):
        calendar.save(update_fields=['central_calendar_version', 'central_calendar_snapshot',
                                     'timezone', 'working_weekdays'])
        calendar.exceptions.all().delete()
        WorkflowCalendarException.objects.bulk_create([
            WorkflowCalendarException(calendar=calendar, date=day, is_working_day=working,
                                      description=description)
            for day, (working, description) in sorted(effective.items())
        ], batch_size=500)
    validate_materialized_calendar(calendar)
    return calendar

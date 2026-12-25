"""Version-local calendar data. Offline, permission checked, no operational writes."""
import csv
import hashlib
import io
import json
import re
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .calendar_models import CalendarImportBatch, CalendarHoliday, CalendarOverride
from .calendars import _draft, _lock_version, _require, _write_scope

MAX_BYTES = 1024 * 1024
MAX_ROWS = 5000
MAX_RANGE_DAYS = 3660
COLUMNS = ('date', 'is_working_day', 'description')


def _fail(message):
    raise ValidationError(message)


def _text(value, label, maximum):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum or '\x00' in value:
        _fail('Invalid ' + label)
    return value.strip()


def _date(value):
    if type(value) is date:
        return value
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        _fail('Expected Gregorian YYYY-MM-DD date.')
    try:
        return date.fromisoformat(value)
    except ValueError:
        _fail('Invalid calendar date.')


def _bool(value, csv_input=False):
    if type(value) is bool:
        return value
    if csv_input and value in ('true', 'false'):
        return value == 'true'
    _fail('Expected true or false.')


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail('Duplicate JSON key.')
        result[key] = value
    return result


def parse_holidays(payload, file_format):
    """Parse only the approved exact schema. No network or file paths here."""
    if not isinstance(payload, bytes) or len(payload) > MAX_BYTES:
        _fail('Expected a file of at most 1 MiB.')
    try:
        decoded = payload.decode('utf-8-sig')
        if file_format == 'csv':
            reader = csv.DictReader(io.StringIO(decoded, newline=''), strict=True)
            if reader.fieldnames != list(COLUMNS):
                _fail('CSV columns must be date,is_working_day,description.')
            rows = []
            for row in reader:
                if len(rows) >= MAX_ROWS:
                    _fail('Too many holiday rows.')
                rows.append(row)
        elif file_format == 'json':
            rows = json.loads(decoded, object_pairs_hook=_object)
        else:
            _fail('Only CSV and JSON are supported.')
    except (UnicodeError, csv.Error, ValueError, RecursionError) as exc:
        raise ValidationError('Invalid holiday file.') from exc
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        _fail('Expected a list of at most 5000 holiday rows.')
    clean = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(COLUMNS):
            _fail('Invalid holiday row schema.')
        day = _date(row['date'])
        if day in clean:
            _fail('Duplicate holiday date: ' + day.isoformat())
        clean[day] = (_bool(row['is_working_day'], file_format == 'csv'),
                      _text(row['description'], 'holiday description', 255))
    return dict(sorted(clean.items()))


def _digest(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':'), default=str).encode('utf-8')).hexdigest()


def _content_digest(meta, rows):
    return _digest({'metadata': meta, 'rows': [(d.isoformat(), *v) for d, v in sorted(rows.items())]})


def _prepare(payload, file_format, *, source, reference, start_date, end_date, completeness):
    start, end = _date(start_date), _date(end_date)
    if start > end or (end - start).days + 1 > MAX_RANGE_DAYS:
        _fail('Invalid coverage range (maximum 3660 days).')
    if completeness not in ('complete', 'partial'):
        _fail('Explicit complete or partial coverage required.')
    meta = dict(source=_text(source, 'source', 250), reference=_text(reference, 'reference', 1000),
                start_date=start, end_date=end, completeness=completeness)
    rows = parse_holidays(payload, file_format)
    if any(not start <= day <= end for day in rows):
        _fail('Holiday outside coverage range.')
    return meta, rows, _content_digest(meta, rows)


def _batch_rows(batch):
    return {day: (working, description) for day, working, description in
            batch.holidays.values_list('date', 'is_working_day', 'description')}


def _batch_meta(batch):
    return {key: getattr(batch, key) for key in
            ('source', 'reference', 'start_date', 'end_date', 'completeness')}


def _gaps(ranges):
    # Gaps inside the overall supplied horizon, not arbitrary future dates.
    gaps = []
    end = None
    for start, finish in sorted(ranges):
        if end is not None and (start - end).days > 1:
            gaps.append([(end + timedelta(days=1)).isoformat(),
                         (start - timedelta(days=1)).isoformat()])
        end = finish if end is None else max(end, finish)
    return gaps


def _plan(version, meta, rows, digest, replace, reason):
    _draft(version)
    if version.holiday_mode != 'official':
        _fail('This calendar does not use official holiday datasets.')
    active = list(version.holiday_batches.filter(active=True).order_by('start_date', 'pk'))
    overlap = [b for b in active if b.start_date <= meta['end_date'] and b.end_date >= meta['start_date']]
    old = overlap[0] if len(overlap) == 1 else None
    same_range = old is not None and (old.start_date, old.end_date) == (meta['start_date'], meta['end_date'])
    noop = bool(same_range and old.digest == digest)
    if overlap and not noop and (not same_range or not replace):
        _fail('Overlapping dataset; only explicit replacement of the same range is supported.')
    if overlap and not noop:
        reason = _text(reason, 'replacement reason', 1000)
    elif reason:
        reason = _text(reason, 'replacement reason', 1000)
    previous = _batch_rows(old) if same_range else {}
    new = sorted(rows.keys() - previous.keys())
    removed = sorted(previous.keys() - rows.keys())
    changed = sorted(d for d in rows.keys() & previous.keys() if rows[d] != previous[d])
    # Include mutable version settings and override state to reject stale previews.
    state = {
        'version': version.pk, 'status': version.status, 'name': version.name,
        'timezone': version.timezone, 'weekdays': version.working_weekdays,
        'mode': version.holiday_mode, 'description': version.description,
        'batches': [(b.pk, b.digest, b.active) for b in active],
        'overrides': list(version.day_overrides.order_by('date').values_list(
            'date', 'is_working_day', 'reason', 'updated_at', 'updated_by_id')),
    }
    token = _digest({'state': state, 'input': digest, 'replace': replace, 'reason': reason or ''})
    complete = [(b.start_date, b.end_date) for b in active
                if b.completeness == 'complete' and (not same_range or b.pk != old.pk)]
    if meta['completeness'] == 'complete':
        complete.append((meta['start_date'], meta['end_date']))
    return {'token': token, 'digest': digest, 'row_count': len(rows), 'noop': noop,
            'replace_batch_id': old.pk if same_range and not noop else None,
            'new': [d.isoformat() for d in new], 'changed': [d.isoformat() for d in changed],
            'removed': [d.isoformat() for d in removed], 'complete_gaps': _gaps(complete),
            'coverage': meta['completeness'], 'reason': reason or ''}


def _import_permission(user):
    _require(user, 'change_calendarversion')
    _require(user, 'import_calendar_holidays')


@transaction.atomic
def preview_holiday_import(version_id, *, user, payload, file_format, replace=False, reason='', **metadata):
    _import_permission(user)
    if type(replace) is not bool:
        _fail('Invalid replace flag.')
    prepared = _prepare(payload, file_format, **metadata)
    _, version = _lock_version(version_id)
    return _plan(version, *prepared, replace, reason)


@transaction.atomic
def apply_holiday_import(version_id, *, user, payload, file_format, preview_token,
                         replace=False, reason='', **metadata):
    _import_permission(user)
    if type(replace) is not bool:
        _fail('Invalid replace flag.')
    meta, rows, digest = _prepare(payload, file_format, **metadata)
    _, version = _lock_version(version_id)
    plan = _plan(version, meta, rows, digest, replace, reason)
    if preview_token != plan['token']:
        _fail('Stale or invalid preview; preview the import again.')
    if plan['noop']:
        return plan
    with _write_scope('children', version.pk):
        if plan['replace_batch_id']:
            version.holiday_batches.filter(pk=plan['replace_batch_id']).update(
                active=False, replacement_reason=plan['reason'])
        batch = CalendarImportBatch.objects.create(
            version=version, **meta, digest=digest, row_count=len(rows), imported_by=user)
        CalendarHoliday.objects.bulk_create([
            CalendarHoliday(batch=batch, date=day, is_working_day=working, description=description)
            for day, (working, description) in rows.items()], batch_size=500)
    return {**plan, 'batch_id': batch.pk}


@transaction.atomic
def set_calendar_override(version_id, *, user, day, is_working_day, reason):
    _require(user, 'change_calendarversion')
    _require(user, 'manage_calendar_overrides')
    day, working, reason = _date(day), _bool(is_working_day), _text(reason, 'override reason', 255)
    _, version = _lock_version(version_id)
    _draft(version)
    with _write_scope('children', version.pk):
        old = version.day_overrides.filter(date=day).first()
        if old is not None:
            if (old.is_working_day, old.reason) == (working, reason):
                return old
            old.is_working_day, old.reason, old.updated_by, old.updated_at = working, reason, user, timezone.now()
            old.save(update_fields=['is_working_day', 'reason', 'updated_by', 'updated_at'])
            return old
        return CalendarOverride.objects.create(version=version, date=day, is_working_day=working,
                                               reason=reason, created_by=user, updated_by=user)


@transaction.atomic
def remove_calendar_override(version_id, *, user, day):
    _require(user, 'change_calendarversion')
    _require(user, 'manage_calendar_overrides')
    _, version = _lock_version(version_id)
    _draft(version)
    with _write_scope('children', version.pk):
        count, _ = version.day_overrides.filter(date=_date(day)).delete()
    return bool(count)


def validate_calendar_data(version):
    """Called under the version lock at publication."""
    batches = list(version.holiday_batches.filter(active=True).order_by('start_date'))
    if version.holiday_mode == 'none' and batches:
        _fail('No-dataset calendar has official data.')
    if version.holiday_mode == 'official' and not any(b.completeness == 'complete' for b in batches):
        _fail('Official calendar needs at least one complete coverage range.')
    previous_end = None
    for batch in batches:
        rows = _batch_rows(batch)
        if (previous_end is not None and batch.start_date <= previous_end or
                batch.start_date > batch.end_date or (batch.end_date - batch.start_date).days + 1 > MAX_RANGE_DAYS or
                not batch.source.strip() or not batch.reference.strip() or
                len(rows) != batch.row_count or len(rows) > MAX_ROWS or
                any(not batch.start_date <= d <= batch.end_date or not desc.strip()
                    for d, (_, desc) in rows.items()) or
                batch.digest != _content_digest(_batch_meta(batch), rows)):
            _fail('Invalid official calendar dataset or provenance.')
        previous_end = batch.end_date
    if any(not reason.strip() for reason in version.day_overrides.values_list('reason', flat=True)):
        _fail('Invalid manual override reason.')


def clone_calendar_data(source, target):
    """Internal: both versions protected by the service's family lock."""
    with _write_scope('children', target.pk):
        for old in source.holiday_batches.filter(active=True).prefetch_related('holidays'):
            batch = CalendarImportBatch.objects.create(
                version=target, **_batch_meta(old), digest=old.digest, row_count=old.row_count,
                imported_at=old.imported_at, imported_by_id=old.imported_by_id)
            CalendarHoliday.objects.bulk_create([
                CalendarHoliday(batch=batch, date=row.date, is_working_day=row.is_working_day,
                                description=row.description) for row in old.holidays.all()], batch_size=500)
        CalendarOverride.objects.bulk_create([
            CalendarOverride(version=target, date=row.date, is_working_day=row.is_working_day,
                             reason=row.reason, created_by_id=row.created_by_id, created_at=row.created_at,
                             updated_by_id=row.updated_by_id, updated_at=row.updated_at)
            for row in source.day_overrides.all()], batch_size=500)


@transaction.atomic
def resolve_calendar_day(version_id, *, user, day):
    """Read-only day explanation. Coverage is independent of the winning rule."""
    _require(user, 'view_calendarversion')
    day = _date(day)
    definition, version = _lock_version(version_id)
    version.full_clean()
    batch = version.holiday_batches.filter(active=True, start_date__lte=day, end_date__gte=day).first()
    holiday = batch.holidays.filter(date=day).first() if batch else None
    override = version.day_overrides.filter(date=day).first()
    coverage = 'not_required' if version.holiday_mode == 'none' else (
        batch.completeness if batch else 'unknown')
    working = day.weekday() in version.working_weekdays
    kind, description = 'weekly', ''
    if holiday:
        working, kind, description = holiday.is_working_day, 'official', holiday.description
    if override:
        working, kind, description = override.is_working_day, 'manual', override.reason
    return dict(date=day.isoformat(), calendar_code=definition.code, version_id=version.pk,
                version=version.version, timezone=version.timezone, is_working_day=working,
                source_kind=kind, description=description, coverage_status=coverage,
                warning='incomplete_holiday_coverage' if coverage in ('partial', 'unknown') else None,
                batch_id=batch.pk if batch else None, source=batch.source if batch else None,
                reference=batch.reference if batch else None,
                official_event=dict(is_working_day=holiday.is_working_day, description=holiday.description) if holiday else None,
                manual_override=dict(is_working_day=override.is_working_day, reason=override.reason,
                                     updated_by_id=override.updated_by_id) if override else None)

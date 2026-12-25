"""Central calendar registry services. No Policy/Forecast/queue writes.

Lock the stable definition before reading or mutating a version. PostgreSQL
guards protect published rows and restrict allocation/publication to narrow
transaction-local scopes. These are accidental-write guards, not a DB ACL.
"""
from contextlib import contextmanager
from copy import deepcopy

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.utils import timezone

from .calendar_models import CalendarDefinition, CalendarVersion

DRAFT = CalendarVersion.Status.DRAFT
PUBLISHED = CalendarVersion.Status.PUBLISHED
EDITABLE_FIELDS = frozenset(('name', 'timezone', 'working_weekdays', 'holiday_mode', 'description'))


def _require(user, permission):
    if (user is None or not user.is_authenticated or not user.is_active or
            not user.has_perm('workflow.' + permission)):
        raise PermissionDenied


@contextmanager
def _write_scope(operation, object_id):
    if operation not in ('allocate', 'publish', 'children') or type(object_id) is not int or object_id <= 0:
        raise ValueError('Invalid calendar write scope.')
    key = 'portal.calendar_' + operation
    with transaction.atomic():
        if connection.vendor != 'postgresql':
            yield
            return
        with connection.cursor() as cursor:
            cursor.execute('SELECT current_setting(%s, true)', [key])
            previous = cursor.fetchone()[0] or ''
            cursor.execute('SELECT set_config(%s, %s, true)', [key, str(object_id)])
        yield
        with connection.cursor() as cursor:
            cursor.execute('SELECT set_config(%s, %s, true)', [key, previous])


def _lock_definition(definition_id):
    return CalendarDefinition.objects.select_for_update().get(pk=definition_id)


def _lock_version(version_id):
    definition_id = CalendarVersion.objects.values_list('definition_id', flat=True).get(pk=version_id)
    definition = _lock_definition(definition_id)
    version = CalendarVersion.objects.select_for_update().get(pk=version_id, definition=definition)
    return definition, version


def _draft(version):
    if version.status != DRAFT:
        raise ValidationError('Only draft calendar versions may be modified.')


def _allocate(definition, *, user, name, timezone_name, weekdays, holiday_mode, description):
    definition.full_clean()
    number = definition.last_version + 1
    version = CalendarVersion(
        definition=definition, version=number, name=name, timezone=timezone_name,
        working_weekdays=deepcopy(weekdays), holiday_mode=holiday_mode,
        description=description, created_by=user,
    )
    version.full_clean()
    with _write_scope('allocate', definition.pk):
        definition.last_version = number
        definition.save(update_fields=['last_version'])
        version.save(force_insert=True)
    return version


@transaction.atomic
def create_calendar_definition(*, user, code, name, description=''):
    _require(user, 'add_calendardefinition')
    definition = CalendarDefinition(code=code, name=name, description=description)
    definition.full_clean()
    definition.save(force_insert=True)
    return definition


@transaction.atomic
def update_calendar_definition(definition_id, *, user, name, description):
    _require(user, 'change_calendardefinition')
    definition = _lock_definition(definition_id)
    definition.name, definition.description = name, description
    definition.full_clean()
    definition.save(update_fields=['name', 'description'])
    return definition


@transaction.atomic
def delete_calendar_definition(definition_id, *, user):
    _require(user, 'delete_calendardefinition')
    definition = _lock_definition(definition_id)
    if definition.last_version or definition.versions.exists():
        raise ValidationError('A versioned calendar identity cannot be deleted.')
    definition.delete()


@transaction.atomic
def create_initial_calendar_version(definition_id, *, user, weekdays, timezone_name='Asia/Tehran',
                                    holiday_mode=CalendarVersion.HolidayMode.OFFICIAL,
                                    name=None, description=''):
    _require(user, 'add_calendarversion')
    definition = _lock_definition(definition_id)
    if definition.versions.exists():
        raise ValidationError('Clone an explicit existing version instead.')
    # If all previous drafts were deleted, use the next number, never reuse it.
    return _allocate(definition, user=user, name=definition.name if name is None else name,
                     timezone_name=timezone_name, weekdays=weekdays,
                     holiday_mode=holiday_mode, description=description)


@transaction.atomic
def clone_calendar_version(version_id, *, user):
    _require(user, 'add_calendarversion')
    definition, source = _lock_version(version_id)
    draft = _allocate(definition, user=user, name=source.name, timezone_name=source.timezone,
                      weekdays=source.working_weekdays, holiday_mode=source.holiday_mode,
                      description=source.description)
    from .calendar_days import clone_calendar_data
    clone_calendar_data(source, draft)
    return draft


def get_calendar_version(version_id, *, user):
    _require(user, 'view_calendarversion')
    return CalendarVersion.objects.get(pk=version_id)


@transaction.atomic
def update_calendar_version(version_id, *, user, **changes):
    _require(user, 'change_calendarversion')
    if not changes or changes.keys() - EDITABLE_FIELDS:
        raise ValidationError('Only draft calendar configuration fields can be edited.')
    _, version = _lock_version(version_id)
    _draft(version)
    if any(field in changes and changes[field] != getattr(version, field)
           for field in ('timezone', 'holiday_mode')) and (
            version.holiday_batches.exists() or version.day_overrides.exists()):
        raise ValidationError('Calendar with day data cannot change timezone or holiday mode.')
    for field, value in changes.items():
        setattr(version, field, deepcopy(value))
    version.full_clean()
    version.save(update_fields=list(changes))
    return version


@transaction.atomic
def delete_calendar_version(version_id, *, user):
    _require(user, 'delete_calendarversion')
    _, version = _lock_version(version_id)
    _draft(version)
    with _write_scope('children', version.pk):
        version.delete()


@transaction.atomic
def publish_calendar_version(version_id, *, user):
    """Publish the validated structure and version-local holiday data."""
    _require(user, 'publish_schedule_calendar')
    definition, version = _lock_version(version_id)
    _draft(version)
    if definition.versions.filter(status=PUBLISHED, version__gt=version.version).exists():
        raise ValidationError('A newer calendar version has already been published.')
    definition.full_clean()
    from .calendar_days import validate_calendar_data
    validate_calendar_data(version)
    version.status = PUBLISHED
    version.published_at = timezone.now()
    version.published_by = user
    version.full_clean()
    with _write_scope('publish', version.pk):
        version.save(update_fields=['status', 'published_at', 'published_by'])
    return version

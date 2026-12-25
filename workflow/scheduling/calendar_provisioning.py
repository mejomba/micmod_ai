"""Explicit initial registry provisioning. Never publishes or overwrites."""
from django.core.exceptions import ValidationError
from django.db import transaction

from .calendar_models import CalendarDefinition
from .calendars import _require, create_calendar_definition, create_initial_calendar_version

DEFAULTS = {
    'iran_working': ('Iran working calendar', 'Asia/Tehran', [0, 1, 2, 3, 5, 6], 'official'),
    'china_working': ('China working calendar', 'Asia/Shanghai', [0, 1, 2, 3, 4], 'official'),
    'customs_working': ('Customs working calendar', 'Asia/Tehran', [0, 1, 2, 5, 6], 'official'),
    'continuous': ('Continuous calendar', 'Asia/Tehran', list(range(7)), 'none'),
}


def calendar_defaults(*, include_hong_kong=False):
    definitions = dict(DEFAULTS)
    if include_hong_kong:
        definitions['hong_kong_working'] = ('Hong Kong general holidays', 'Asia/Hong_Kong',
                                             [0, 1, 2, 3, 4, 5], 'official')
    return definitions


@transaction.atomic
def provision_calendars(*, user, apply=False, include_hong_kong=False):
    _require(user, 'add_calendardefinition')
    _require(user, 'add_calendarversion')
    if type(apply) is not bool:
        raise ValidationError('Invalid apply flag.')
    definitions = calendar_defaults(include_hong_kong=include_hong_kong)
    rows = CalendarDefinition.objects.filter(code__in=definitions).order_by('code')
    if apply:
        rows = rows.select_for_update()
    existing = {d.code: d for d in rows}
    plan = []
    for code, (name, tz, weekdays, mode) in sorted(definitions.items()):
        definition = existing.get(code)
        version = definition.versions.order_by('-version').first() if definition else None
        action = 'create' if definition is None else 'create_version' if version is None else 'unchanged'
        if definition and not version and definition.last_version:
            action = 'conflict'
        if version and (version.timezone != tz or sorted(version.working_weekdays) != weekdays
                        or version.holiday_mode != mode):
            action = 'conflict'
        plan.append(dict(code=code, action=action, definition_id=definition.pk if definition else None,
                         version_id=version.pk if version else None, timezone=tz, weekdays=weekdays,
                         holiday_mode=mode))
    if not apply:
        return plan
    if any(row['action'] == 'conflict' for row in plan):
        raise ValidationError('Existing calendar settings differ; review the preview. No changes applied.')
    for row in plan:
        if row['action'] == 'unchanged':
            continue
        code = row['code']
        name, tz, weekdays, mode = definitions[code]
        definition = existing.get(code)
        if definition is None:
            definition = create_calendar_definition(user=user, code=code, name=name)
        version = create_initial_calendar_version(definition.pk, user=user, weekdays=weekdays,
                                                  timezone_name=tz, holiday_mode=mode)
        row.update(definition_id=definition.pk, version_id=version.pk, action='created')
    return plan

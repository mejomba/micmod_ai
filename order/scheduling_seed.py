"""Persist the approved initial configuration without overwriting edits."""
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from workflow.scheduling.engine import Rule
from workflow.scheduling.models import (WorkflowSchedulePolicy, WorkflowCalendar, WorkflowStageTiming,
    WorkflowTimingRule, WorkflowScheduleTransition)
from workflow.scheduling.scheduler import compile_policy, publish_configured_policy
from workflow.scheduling.registry import registry
from workflow.scheduling.calendar_models import CalendarVersion
from workflow.scheduling.policy_calendars import attach_central_calendar
from .scheduling_rules import initial_policy, POLICY_CODE


POLICY_NAME = 'Central warehouse arrival'


@transaction.atomic
def seed_policy(workflow_key, *, user=None, publish=False):
    if workflow_key not in ('order', 'packing'):
        raise ValueError('Unsupported initial policy')
    existing = WorkflowSchedulePolicy.objects.filter(workflow_key=workflow_key, code=POLICY_CODE).order_by('version').first()
    if existing is not None:
        # Never publish or mutate an existing draft automatically.
        return existing, False
    config = initial_policy(workflow_key, settings.TIME_ZONE)
    policy = WorkflowSchedulePolicy.objects.create(
        workflow_key=workflow_key, code=POLICY_CODE, name=POLICY_NAME,
        version=1, created_by=user, unknown_policies=config.unknown, route_mode=config.route_mode)
    calendars = {}
    for code, calendar in config.calendars.items():
        calendars[code] = WorkflowCalendar.objects.create(policy=policy, code=code, name=code,
            timezone=calendar.timezone, working_weekdays=sorted(calendar.weekdays))
    for key, timing in config.timings.items():
        workflow, stage = key.split('.', 1)
        saved = WorkflowStageTiming.objects.create(policy=policy, workflow_key=workflow, stage_key=stage,
            calendar=calendars[timing.base.calendar], default_duration=timing.base.duration,
            remaining_time_strategy=timing.strategy, overdue_duration=timing.overdue)
        for rule in timing.rules:
            WorkflowTimingRule.objects.create(stage_timing=saved, name=rule.key, condition_json=rule.condition,
                effect_json=rule.effect, priority=rule.priority, is_active=rule.active)
    for edge in config.edges:
        sw, ss = edge.source.split('.', 1)
        tw, ts = edge.target.split('.', 1)
        WorkflowScheduleTransition.objects.create(policy=policy, source_workflow=sw, source_stage=ss,
            target_workflow=tw, target_stage=ts, condition_json=edge.condition, priority=edge.priority, is_active=edge.active)
    compile_policy(policy, registry.by_key(workflow_key))
    if publish:
        policy = publish_configured_policy(policy.pk, user=user)
    return policy, True


# The local names already used by the initial policy preserve rule references.
ARRIVAL_CALENDARS = {
    'working': 'iran_working', 'calendar': 'continuous',
    'china_working': 'china_working', 'hong_kong_working': 'hong_kong_working',
    'customs_working': 'customs_working',
}
CUSTOMS_STAGES = {'warehouse_bill', 'documents', 'declaration', 'guarantee', 'clearance'}


def arrival_assignments(initial, *, provisional_origins=True):
    """Return the stage changes and unknown-value settings shared by linking and inspection."""
    assignments, unknown = {}, {}
    for key in initial.timings:
        workflow, stage = key.split('.', 1)
        if key == 'order.supplier_approval':
            field = 'supplier_country'
        elif workflow == 'packing' and stage in ('draft', 'handover'):
            field = 'packing_origin'
        elif workflow == 'packing' and stage in CUSTOMS_STAGES:
            assignments[key] = ('customs_working', None)
            continue
        else:
            continue
        condition = {'field': field, 'operator': 'eq', 'value': 'HKG'}
        if provisional_origins:
            # Missing values can use CHN. Unsupported explicit evidence blocks
            # only the stage that needs this country.
            guard = field + '_supported'
            unknown[guard] = {'mode': 'MARK_INCOMPLETE'}
            unknown[field] = {'mode': 'USE_DEFAULT', 'value': 'CHN'}
            condition = {'and': [condition, {'field': guard, 'operator': 'eq', 'value': True}]}
        else:
            unknown[field] = {'mode': 'MARK_INCOMPLETE'}
        rule = Rule('Hong Kong working calendar', condition,
                    {'operation': 'set_calendar', 'calendar': 'hong_kong_working'})
        assignments[key] = ('china_working', rule)
    return assignments, unknown


@transaction.atomic
def configure_arrival_calendars(policy_id, versions, *, user, provisional_origins=True):
    """Link an initial or cloned legacy draft to five explicit published versions.

    Only the draft is edited. The caller previews and publishes separately.
    The strict option reproduces the earlier missing-origin policy for history tests.
    """
    permissions = ('change_workflowschedulepolicy', 'add_workflowcalendar', 'change_workflowcalendar',
                   'change_workflowstagetiming', 'add_workflowtimingrule', 'view_calendarversion')
    if not user or not user.is_authenticated or not user.is_active or not user.has_perms(['workflow.' + p for p in permissions]):
        raise PermissionDenied
    if set(versions) != set(ARRIVAL_CALENDARS.values()) or any(
            type(pk) is not int or pk < 1 for pk in versions.values()):
        raise ValidationError('Supply all five exact calendar version IDs.')
    draft = WorkflowSchedulePolicy.objects.select_for_update().get(
        pk=policy_id, code=POLICY_CODE, status='draft', workflow_key__in=('order', 'packing'))
    local = {c.code: c for c in draft.calendars.all()}
    if set(local) != {'working', 'calendar'} or any(
            c.central_calendar_version_id or c.exceptions.exists() for c in local.values()):
        raise ValidationError('Expected an unlinked initial draft without local exceptions.')
    timings = list(draft.stage_timings.select_related('calendar').prefetch_related('rules'))
    expected = initial_policy(draft.workflow_key, settings.TIME_ZONE)
    if {t.workflow_key + '.' + t.stage_key for t in timings} != set(expected.timings):
        raise ValidationError('Review the draft stage map before linking.')
    for timing in timings:
        key = timing.workflow_key + '.' + timing.stage_key
        base = expected.timings[key].base
        if timing.calendar.code != base.calendar or any(
                rule.effect_json.get('operation') == 'set_calendar' for rule in timing.rules.all()):
            raise ValidationError('Review existing calendar assignments before linking.')
    for code, definition in ARRIVAL_CALENDARS.items():
        version = CalendarVersion.objects.get(pk=versions[definition], definition__code=definition,
                                              status='published')
        if code not in local:
            local[code] = WorkflowCalendar.objects.create(
                policy=draft, name=version.name, code=code, timezone=version.timezone,
                working_weekdays=version.working_weekdays)
        local[code] = attach_central_calendar(local[code].pk, version.pk, user=user)
    assignments, unknown = arrival_assignments(expected, provisional_origins=provisional_origins)
    for timing in timings:
        key = timing.workflow_key + '.' + timing.stage_key
        if key not in assignments:
            continue
        calendar, rule = assignments[key]
        timing.calendar = local[calendar]
        if rule is not None:
            WorkflowTimingRule.objects.create(stage_timing=timing, name=rule.key,
                condition_json=rule.condition, effect_json=rule.effect)
        timing.save(update_fields=['calendar'])
    unknown = {**draft.unknown_policies, **unknown}
    draft.unknown_policies = unknown
    draft.save(update_fields=['unknown_policies'])
    compile_policy(draft, registry.by_key(draft.workflow_key))
    return draft

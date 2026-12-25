"""Bootstrap the reviewed central-arrival configuration from local files."""
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone

from workflow.scheduling import calendar_days, calendar_provisioning
from workflow.scheduling.calendar_models import CalendarDefinition, CalendarVersion
from workflow.scheduling.calendars import publish_calendar_version
from workflow.scheduling.history import policy_snapshot
from workflow.scheduling.models import WorkflowSchedulePolicy
from workflow.scheduling.policy_calendars import validate_linked_calendars
from workflow.scheduling.registry import registry
from workflow.scheduling.scheduler import compile_policy, publish_configured_policy

from .scheduling_rules import POLICY_CODE, initial_policy
from .scheduling_seed import (
    ARRIVAL_CALENDARS, POLICY_NAME, arrival_assignments, configure_arrival_calendars, seed_policy,
)

FAMILIES = ('order', 'packing')
DATA = Path(calendar_days.__file__).with_name('calendar_data')
# These checksums identify the reviewed files, including China's working weekends.
# The Iranian national files are used twice with independent import records.
FILES = (
    ('china_working', 'china_2026', '2026-01-01', '2026-12-31', 39,
     'f0975360ec014b74a8b208020451ec236ffa5ddb74874e9141ba06abeb600d62',
     'State Council General Office 2025 No. 7',
     'https://www.beijing.gov.cn/cs/gncs/zcwj/202603/t20260327_4568275.html'),
    ('china_working', 'china_2027', '2027-01-01', '2027-12-31', 34,
     '39e9057f468bb77d34a7b5d3d57f99d4208b9ff4dd98608b7e8d83f58b76cac0',
     'State Council General Office 2026 No. 10',
     'https://www.shache.gov.cn/scx/c118335/202611/6dbd74b2ceba40f886c7decc9a81e527.shtml'),
    ('hong_kong_working', 'hong_kong_2026', '2026-01-01', '2026-12-31', 17,
     'fa8865659637b8a42ac06b13b5c8e105359b77059a6aa672f7ee62cd87405e8e',
     'Hong Kong Government general holidays 2026',
     'https://www.info.gov.hk/gia/general/202505/16/P2025051300353p.htm'),
    ('hong_kong_working', 'hong_kong_2027', '2027-01-01', '2027-12-31', 17,
     'ffe1db278cca228f00b7e3f4cfae562aff408570a5c28b304f16ef367e860580',
     'Hong Kong Government general holidays 2027',
     'https://www.info.gov.hk/gia/general/202605/15/P2026051400300.htm'),
    ('iran_working', 'iran_1405', '2026-03-21', '2027-03-20', 26,
     '650ef1aede5f5c4343dba8a426319417b4be55b17ff50ac96b791efcd024177f',
     'University of Tehran Calendar Center 1405',
     'https://www.avazehgostar.com/file/pdf/calendar_1405'),
    ('iran_working', 'iran_1406', '2027-03-21', '2028-03-19', 27,
     '227ecc52d38495763d55bcd9395b34a56bfc13b022283c7e73006e1f07092f15',
     'University of Tehran Calendar Center 1406',
     'https://roozane.app/fa/holidays/1406/'),
)


def reviewed_imports():
    """Validate all inputs before creating any rows, including on a plan-only run."""
    datasets = defaultdict(dict)
    for code, name, start, end, count, checksum, source, reference in FILES:
        path = DATA / (name + '.csv')
        with path.open('rb') as stream:
            raw = stream.read(calendar_days.MAX_BYTES + 1)
        # Git may have checked out the reviewed LF files with Windows line endings.
        payload = raw.replace(b'\r\n', b'\n')
        if len(raw) > calendar_days.MAX_BYTES or sha256(payload).hexdigest() != checksum:
            raise ValidationError(f'{path.name} differs from the reviewed file.')
        rows = calendar_days.parse_holidays(payload, 'csv')
        first, last = date.fromisoformat(start), date.fromisoformat(end)
        if len(rows) != count or any(not first <= day <= last for day in rows):
            raise ValidationError(f'{path.name} has unexpected dates or row count.')
        options = dict(payload=payload, file_format='csv', start_date=first, end_date=last,
                       source=source, reference=reference, completeness='complete')
        datasets[code][first, last] = (options, rows)
        if code == 'iran_working':
            customs = dict(options, source=f'Iran national baseline for customs {name[-4:]}')
            datasets['customs_working'][first, last] = (customs, rows)
    for code, ranges in datasets.items():
        ordered = sorted(ranges)
        if (ordered[0][0] > date(2026, 3, 21) or ordered[-1][1] < date(2027, 9, 20)
                or any(a[1] + timedelta(days=1) != b[0] for a, b in zip(ordered, ordered[1:]))):
            raise ValidationError(f'{code} does not cover the approved horizon.')
    return datasets


def existing_imports(version, expected):
    """Match the actual rows, not just the range or stored digest."""
    code = version.definition.code
    if version.day_overrides.exists():
        raise ValidationError(f'{code} has manual overrides. Review separately.')
    found = set()
    for batch in version.holiday_batches.all():
        interval = (batch.start_date, batch.end_date)
        if (not batch.active or batch.completeness != 'complete' or interval not in expected
                or interval in found or calendar_days._batch_rows(batch) != expected[interval][1]):
            raise ValidationError(f'{code} has an incompatible import for {batch.start_date}.')
        found.add(interval)
    if found or version.status == 'published':
        calendar_days.validate_calendar_data(version)
    if version.status == 'published' and found != expected.keys():
        raise ValidationError(f'{code} is published with incomplete coverage.')
    return found


def calendar_inventory(user, datasets, *, apply, publish, write):
    defaults = calendar_provisioning.calendar_defaults(include_hong_kong=True)
    definitions = CalendarDefinition.objects.filter(code__in=defaults).order_by('code')
    if apply:
        definitions = definitions.select_for_update()
    definitions = {d.code: d for d in definitions}
    plan = calendar_provisioning.provision_calendars(user=user, apply=False, include_hong_kong=True)
    versions = {}
    pending = {}
    for item in plan:
        code = item['code']
        definition = definitions.get(code)
        if item['action'] == 'conflict' or (definition and (
                definition.name != defaults[code][0] or definition.description or definition.last_version > 1)):
            raise ValidationError(f'{code} has incompatible registry settings or version history.')
        version = definition.versions.first() if definition else None
        found = set()
        if version:
            if (version.version != 1 or definition.last_version != 1 or version.name != definition.name
                    or version.description or version.working_weekdays != item['weekdays']):
                raise ValidationError(f'{code} has a customized calendar version.')
            found = existing_imports(version, datasets[code])
            versions[code] = version
        pending[code] = [opts for interval, (opts, _) in datasets[code].items() if interval not in found]
        coverage = 'not_required' if not datasets[code] else (
            f'{min(datasets[code])[0]}..{max(datasets[code])[1]} complete')
        action = item['action'] if item['action'] != 'unchanged' else 'reuse'
        if publish and (not version or version.status == 'draft'):
            action += ' then publish'
        status = version.status if version else 'new'
        write(f'Calendar {code} v1 {status} {action} imports={len(found)} add={len(pending[code])} '
              f'holidays={sum(len(rows) for _, rows in datasets[code].values())} coverage={coverage}')
    if not apply:
        return versions

    provisioned = calendar_provisioning.provision_calendars(user=user, apply=True, include_hong_kong=True)
    for item in provisioned:
        code = item['code']
        version = CalendarVersion.objects.select_related('definition').get(pk=item['version_id'])
        for opts in pending[code]:
            preview = calendar_days.preview_holiday_import(version.pk, user=user, **opts)
            if preview['noop'] or preview['complete_gaps'] or preview['replace_batch_id']:
                raise ValidationError(f'Unexpected import preview for {code}.')
            calendar_days.apply_holiday_import(version.pk, user=user, preview_token=preview['token'], **opts)
        if existing_imports(version, datasets[code]) != datasets[code].keys():
            raise ValidationError(f'{code} is missing reviewed dates.')
        if publish and version.status == 'draft':
            version = publish_calendar_version(version.pk, user=user)
        versions[code] = version
    return versions


def validate_policy_layout(policy, versions):
    """Compare every persisted stage, rule and transition with the shared seed."""
    family = policy.workflow_key
    initial = initial_policy(family, settings.TIME_ZONE)
    calendars = {c.code: c for c in policy.calendars.all()}
    linked = any(c.central_calendar_version_id for c in calendars.values())
    assignments, unknown = arrival_assignments(initial) if linked else ({}, {})
    expected_codes = set(ARRIVAL_CALENDARS if linked else initial.calendars)
    if (policy.name != POLICY_NAME or policy.description or policy.route_mode != initial.route_mode
            or policy.unknown_policies != {**initial.unknown, **unknown} or calendars.keys() != expected_codes):
        raise ValidationError(f'{family} policy has customized settings or calendars.')
    validate_linked_calendars(calendars.values())
    for code, calendar in calendars.items():
        if linked:
            version = versions.get(ARRIVAL_CALENDARS[code])
            if not version or calendar.central_calendar_version_id != version.pk:
                raise ValidationError(f'{family} policy has a different {code} link.')
            name = code if code in initial.calendars else version.name
        else:
            name = code
            base = initial.calendars[code]
            if (calendar.timezone != base.timezone or calendar.working_weekdays != sorted(base.weekdays)
                    or calendar.exceptions.exists()):
                raise ValidationError(f'{family} policy has a customized {code} calendar.')
        if not calendar.is_active or calendar.name != name:
            raise ValidationError(f'{family} policy has a customized {code} calendar.')
    snapshot = policy_snapshot(policy)
    stages = {s['workflow'] + '.' + s['stage']: s for s in snapshot['stages']}
    if stages.keys() != initial.timings.keys():
        raise ValidationError(f'{family} policy stage inventory differs.')
    for key, timing in initial.timings.items():
        stage = stages[key]
        code, extra = assignments.get(key, (timing.base.calendar, None))
        rules = (*timing.rules, extra) if extra else timing.rules
        expected = [(r.key, r.condition, r.effect, r.priority, r.active) for r in rules]
        actual = [(r['name'], r['condition'], r['effect'], r['priority'], r['active']) for r in stage['rules']]
        if (stage['calendar'] != code or stage['duration'] != timing.base.duration
                or stage['strategy'] != timing.strategy or stage['overdue'] != timing.overdue
                or not stage['active'] or expected != actual):
            raise ValidationError(f'{family} policy differs at {key}.')
    transitions = [(r['source_workflow'] + '.' + r['source_stage'], r['target_workflow'] + '.' + r['target_stage'],
                    r['condition_json'], r['priority'], r['is_active']) for r in snapshot['transitions']]
    if transitions != [(e.source, e.target, e.condition, e.priority, e.active) for e in initial.edges]:
        raise ValidationError(f'{family} policy transitions differ.')
    compile_policy(policy, registry.by_key(family))
    if policy.status == 'draft' and (policy.effective_from or policy.published_by_id or policy.published_at):
        raise ValidationError(f'{family} draft has custom publication settings.')
    if policy.status == 'published' and (not linked or not policy.is_active or
            not policy.effective_from or policy.effective_from > timezone.now()):
        raise ValidationError(f'{family} published policy is legacy or inactive. Review separately.')
    return linked


def initialize_policies(user, versions, *, apply, publish, write):
    rows = WorkflowSchedulePolicy.objects.filter(code=POLICY_CODE, workflow_key__in=FAMILIES)
    if apply:
        rows = rows.select_for_update()
    families = defaultdict(list)
    for policy in rows.order_by('workflow_key', 'version'):
        families[policy.workflow_key].append(policy)
    selected = {}
    for family in FAMILIES:
        history = families[family]
        policy = history[-1] if history else None
        if policy and (policy.status not in ('published', 'draft') or
                       any(row.status == 'draft' for row in history[:-1]) or
                       (policy.status == 'draft' and (policy.version != 1 or policy.forecasts.exists()))):
            raise ValidationError(f'{family} policy history needs review before bootstrap.')
        linked = validate_policy_layout(policy, versions) if policy else False
        state = f'v{policy.version} {policy.status}' if policy else 'new v1'
        action = 'reuse' if policy else 'create'
        if not linked:
            action += ' then link after calendar publication'
        if publish and (not policy or policy.status == 'draft'):
            action += ' and publish'
        write(f'Policy {family} {POLICY_CODE} {state} linked={linked} compatible=yes action={action}')
        selected[family] = (policy, linked)
    if not apply:
        return False

    ready = all(version.status == 'published' for version in versions.values())
    ids = {code: version.pk for code, version in versions.items()}
    for family, (policy, linked) in selected.items():
        changed = not policy or (ready and not linked) or (publish and policy.status == 'draft')
        if policy is None:
            policy, created = seed_policy(family, user=user)
            if not created:
                raise ValidationError(f'{family} policy appeared during bootstrap. Retry the plan.')
        if ready and not linked:
            policy = configure_arrival_calendars(policy.pk, ids, user=user)
        if publish and policy.status == 'draft':
            policy = publish_configured_policy(policy.pk, user=user)
        if changed and validate_policy_layout(policy, versions) != ready:
            raise ValidationError(f'{family} policy has unexpected calendar links.')
        write(f'Policy {family} v{policy.version} {policy.status} linked={ready} compatible=yes')
        selected[family] = (policy, ready)
    if not ready:
        write('Drafts staged. Linking requires published calendars. Run with --apply --publish to finish.')
    return all(policy.status == 'published' for policy, _ in selected.values())


def bootstrap(user, *, apply, publish, write):
    if apply:
        # Serialize first installs too, when there are no rows to lock yet.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ['portal.workflow.bootstrap'])
    datasets = reviewed_imports()
    versions = calendar_inventory(user, datasets, apply=apply, publish=publish, write=write)
    published = initialize_policies(user, versions, apply=apply, publish=publish, write=write)
    if apply:
        for code, version in sorted(versions.items()):
            write(f'Calendar {code} v{version.version} {version.status} imports={version.holiday_batches.count()} '
                  f'holidays={sum(b.row_count for b in version.holiday_batches.all())}')
    write('Approved configuration: 5 definitions, 5 versions, 8 imports, 213 holiday rows, 2 policies.')
    write('Target origin policy: provisional CHN for missing country or origin, HKG for confirmed Hong Kong.')
    return published

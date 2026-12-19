"""A1.3a: exact links, materialization, compatibility and PostgreSQL guards."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import date, datetime, timezone as utc
from threading import Barrier

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, close_old_connections, connection, connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext

from .scheduling.calendars import (clone_calendar_version, publish_calendar_version,
                                   update_calendar_definition, update_calendar_version)
from .scheduling.calendar_days import _digest, set_calendar_override
from .scheduling.configuration import calculate
from .scheduling.engine import Calendar, Edge, LinkedCalendar
from .scheduling.history import policy_snapshot
from .scheduling.history_values import fingerprint
from .scheduling.models import (WorkflowCalendar, WorkflowCalendarException, WorkflowSchedulePolicy,
                                WorkflowStageTiming, WorkflowForecast, WorkflowForecastRefresh)
from .scheduling.policies import clone_policy, publish_policy
from .scheduling.policy_calendars import attach_central_calendar, validate_materialized_calendar
from .scheduling.registry import Binding, ContextRegistry, StageState
from .scheduling.scheduler import Scheduler, compile_policy, publish_configured_policy
from .scheduling.write_scope import scheduling_write_scope
from .test_calendar_days import create_version, load


class Document:
    pass


def fixture(user):
    version = create_version(user)
    load(version, user)
    set_calendar_override(version.pk, user=user, day='2027-01-01',
                          is_working_day=True, reason='Manual work')
    set_calendar_override(version.pk, user=user, day='2027-01-04',
                          is_working_day=False, reason='Manual closure')
    published = publish_calendar_version(version.pk, user=user)
    policy = WorkflowSchedulePolicy.objects.create(name='Link test', code='standard', workflow_key='demo')
    local = WorkflowCalendar.objects.create(policy=policy, code='local', name='Local label',
                                            timezone='UTC', working_weekdays=[0, 1, 2, 5, 6])
    legacy = WorkflowCalendar.objects.create(policy=policy, code='legacy', name='Legacy',
                                             timezone='UTC', working_weekdays=list(range(7)))
    WorkflowCalendarException.objects.create(calendar=local, date=date(2027, 1, 9), description='Old local')
    WorkflowStageTiming.objects.create(policy=policy, workflow_key='demo', stage_key='start',
                                       calendar=local, default_duration=1)
    WorkflowStageTiming.objects.create(policy=policy, workflow_key='demo', stage_key='end',
                                       calendar=legacy, default_duration=1)
    return published, policy, local, legacy


def registry_fixture():
    now = datetime(2026, 12, 31, 9, tzinfo=utc.utc)
    registry = ContextRegistry()
    registry.register(Binding('demo', Document, lambda obj: StageState('demo.start', now),
        lambda obj: {}, {}, frozenset(('demo.start', 'demo.end')),
        (Edge('demo.start', 'demo.end'),), frozenset(('demo.start',)), frozenset(('demo.end',))))
    return registry, now


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PolicyCalendarLinkTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(username='link_admin', password=None)
        self.version, self.policy, self.local, self.legacy = fixture(self.user)

    def attach(self, version=None):
        return attach_central_calendar(self.local.pk, (version or self.version).pk, user=self.user)

    def test_exact_materialization_provenance_and_idempotence(self):
        before_counts = WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count()
        legacy_before = list(self.legacy.exceptions.values()), self.legacy.working_weekdays
        local = self.attach()
        self.assertEqual(local.central_calendar_version_id, self.version.pk)
        self.assertEqual((local.code, local.name, local.timezone), ('local', 'Local label', 'Asia/Shanghai'))
        self.assertEqual(local.working_weekdays, [0, 1, 2, 3, 4])
        self.assertEqual(list(local.exceptions.order_by('date').values_list(
            'date', 'is_working_day', 'description')), [
            (date(2027, 1, 1), True, 'Manual work'),
            (date(2027, 1, 2), True, 'Example makeup'),
            (date(2027, 1, 4), False, 'Manual closure'),
        ])
        snap = local.central_calendar_snapshot
        self.assertEqual((snap['schema'], snap['version_id'], snap['name']), (1, self.version.pk, self.version.name))
        self.assertEqual(snap['batches'][0]['completeness'], 'complete')
        self.assertEqual(snap['batches'][0]['source'], 'Fixture authority')
        self.assertEqual(snap['batches'][0]['reference'], 'Fixture reference')
        self.assertFalse(snap['batches'][0]['holidays'][0]['is_working_day'])
        self.assertTrue(snap['overrides'][0]['is_working_day'])
        self.assertEqual(len(snap['digest']), 64)
        ids = list(local.exceptions.order_by('pk').values_list('pk', flat=True))
        self.assertEqual(self.attach().central_calendar_snapshot, snap)
        self.assertEqual(ids, list(local.exceptions.order_by('pk').values_list('pk', flat=True)))
        self.legacy.refresh_from_db()
        self.assertIsNone(self.legacy.central_calendar_version_id)
        self.assertEqual(legacy_before, (list(self.legacy.exceptions.values()), self.legacy.working_weekdays))
        self.assertEqual(before_counts, (WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count()))

    def test_clone_and_repin_do_not_follow_latest(self):
        old = self.attach()
        old_snapshot = deepcopy(old.central_calendar_snapshot)
        update_calendar_definition(self.version.definition_id, user=self.user,
                                   name='Renamed definition', description='Mutable label')
        next_version = clone_calendar_version(self.version.pk, user=self.user)
        update_calendar_version(next_version.pk, user=self.user, name='New version', working_weekdays=[0, 1])
        next_version = publish_calendar_version(next_version.pk, user=self.user)
        registry, now = registry_fixture()
        publish_configured_policy(self.policy.pk, user=self.user, effective_from=now, context_registry=registry)
        draft = clone_policy(self.policy.pk, user=self.user)
        cloned = draft.calendars.get(code='local')
        self.assertEqual(cloned.central_calendar_version_id, self.version.pk)
        self.assertEqual(cloned.central_calendar_snapshot, old_snapshot)
        self.assertEqual(draft.stage_timings.get(stage_key='start').calendar_id, cloned.pk)
        self.assertEqual(list(cloned.exceptions.order_by('date').values_list('date', 'is_working_day', 'description')),
                         list(old.exceptions.order_by('date').values_list('date', 'is_working_day', 'description')))
        repinned = attach_central_calendar(cloned.pk, next_version.pk, user=self.user)
        self.assertEqual(repinned.central_calendar_version_id, next_version.pk)
        self.assertEqual(repinned.working_weekdays, [0, 1])
        old.refresh_from_db()
        self.assertEqual(old.central_calendar_snapshot, old_snapshot)
        self.assertEqual(old.central_calendar_version_id, self.version.pk)
        self.assertIsNone(draft.calendars.get(code='legacy').central_calendar_snapshot)
        with self.assertRaises(ValidationError):
            self.attach(next_version)

    def test_permissions_and_draft_rejected_without_writes(self):
        viewer = get_user_model().objects.create_user(username='link_viewer', password=None)
        for codename in ('change_workflowschedulepolicy', 'change_workflowcalendar'):
            viewer.user_permissions.add(Permission.objects.get(content_type__app_label='workflow', codename=codename))
        with self.assertRaises(PermissionDenied):
            attach_central_calendar(self.local.pk, self.version.pk, user=viewer)
        viewer.user_permissions.add(Permission.objects.get(content_type__app_label='workflow', codename='view_calendarversion'))
        viewer = get_user_model().objects.get(pk=viewer.pk)
        draft = clone_calendar_version(self.version.pk, user=self.user)
        with self.assertRaises(ValidationError):
            attach_central_calendar(self.local.pk, draft.pk, user=viewer)
        self.local.refresh_from_db()
        self.assertIsNone(self.local.central_calendar_snapshot)
        self.assertEqual(self.local.exceptions.get().description, 'Old local')
        self.assertEqual(attach_central_calendar(self.local.pk, self.version.pk, user=viewer)
                         .central_calendar_version_id, self.version.pk)
        for version_id in (None, True, 0, '1'):
            with self.assertRaises(ValidationError):
                attach_central_calendar(self.local.pk, version_id, user=self.user)
        cloner = get_user_model().objects.create_user(username='link_cloner', password=None)
        cloner.user_permissions.add(Permission.objects.get(content_type__app_label='workflow',
                                                          codename='add_workflowschedulepolicy'))
        with self.assertRaises(PermissionDenied):
            clone_policy(self.policy.pk, user=cloner)
        self.assertEqual(WorkflowSchedulePolicy.objects.filter(code=self.policy.code).count(), 1)

    def test_partial_and_no_dataset_preserve_coverage_and_exclude_superseded_batches(self):
        draft = clone_calendar_version(self.version.pk, user=self.user)
        load(draft, self.user, payload=b'date,is_working_day,description\n2027-01-03,false,Replacement\n',
             replace=True, reason='Fixture replacement')
        load(draft, self.user, payload=b'date,is_working_day,description\n2027-02-01,false,Partial holiday\n',
             start_date='2027-02-01', end_date='2027-02-28', completeness='partial')
        published = publish_calendar_version(draft.pk, user=self.user)
        local = self.attach(published)
        batches = local.central_calendar_snapshot['batches']
        self.assertEqual([(b['start_date'], b['completeness']) for b in batches],
                         [('2027-01-01', 'complete'), ('2027-02-01', 'partial')])
        self.assertEqual(batches[0]['holidays'][0]['description'], 'Replacement')
        self.assertFalse(local.exceptions.filter(date=date(2027, 1, 2)).exists())
        continuous = create_version(self.user, code='continuous_fixture', mode='none',
                                    weekdays=list(range(7)))
        continuous = publish_calendar_version(continuous.pk, user=self.user)
        local = self.attach(continuous)
        self.assertEqual(local.central_calendar_snapshot['holiday_mode'], 'none')
        self.assertEqual(local.central_calendar_snapshot['batches'], [])
        self.assertFalse(local.exceptions.exists())
        self.assertEqual(local.working_weekdays, list(range(7)))

    def test_forged_but_locally_consistent_snapshot_cannot_clone_or_publish(self):
        local = self.attach()
        forged = deepcopy(local.central_calendar_snapshot)
        forged['name'] = 'Forged central version name'
        forged['digest'] = _digest({key: value for key, value in forged.items() if key != 'digest'})
        with scheduling_write_scope('calendar_link', self.policy.pk):
            WorkflowCalendar.objects.filter(pk=local.pk).update(central_calendar_snapshot=forged)
        local.refresh_from_db()
        # A local digest protects consistency, but is not proof of authenticity.
        validate_materialized_calendar(local)
        with self.assertRaises(ValidationError):
            clone_policy(self.policy.pk, user=self.user)
        self.assertEqual(WorkflowSchedulePolicy.objects.filter(code=self.policy.code).count(), 1)
        with self.assertRaises(ValidationError):
            publish_policy(self.policy.pk, user=self.user, validate=lambda p: None)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, 'draft')

    def test_compile_uses_materialized_mixed_calendars_and_no_registry_queries(self):
        self.attach()
        registry, now = registry_fixture()
        with CaptureQueriesContext(connection) as queries:
            compiled = compile_policy(self.policy, registry.by_key('demo'))
        for query in queries:
            sql = query['sql'].lower()
            self.assertNotIn('workflow_calendarversion', sql)
            self.assertNotIn('workflow_calendarholiday', sql)
            self.assertNotIn('workflow_calendarimportbatch', sql)
            self.assertNotIn('workflow_calendaroverride', sql)
        self.assertTrue(compiled.calendars['local'].is_working_day(date(2027, 1, 1)))
        self.assertTrue(compiled.calendars['local'].is_working_day(date(2027, 1, 2)))
        self.assertFalse(compiled.calendars['local'].is_working_day(date(2027, 1, 4)))
        result = Scheduler(registry).preview(Document(), policy=self.policy, target='demo.end', as_of=now)
        self.assertEqual(result.estimated_at.date(), date(2027, 1, 2))
        publish_configured_policy(self.policy.pk, user=self.user, effective_from=now, context_registry=registry)
        self.assertEqual(Scheduler(registry).forecast(Document(), policy_code='standard',
                         target='demo.end', as_of=now).estimated_at, result.estimated_at)

    def test_compiled_coverage_provisional_and_read_only_without_registry_or_daily_queries(self):
        draft = clone_calendar_version(self.version.pk, user=self.user)
        load(draft, self.user, payload=b'date,is_working_day,description\n2027-02-01,false,Partial holiday\n',
             start_date='2027-02-01', end_date='2027-02-28', completeness='partial')
        published = publish_calendar_version(draft.pk, user=self.user)
        self.attach(published)
        registry, now = registry_fixture()
        binding = registry.by_key('demo')
        before = WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count()
        with CaptureQueriesContext(connection) as queries:
            compiled = compile_policy(self.policy, binding)
        for query in queries:
            for table in ('workflow_calendarversion', 'workflow_calendarholiday',
                          'workflow_calendarimportbatch', 'workflow_calendaroverride'):
                self.assertNotIn(table, query['sql'].lower())
        self.assertIs(type(compiled.calendars['legacy']), Calendar)
        self.assertIsInstance(compiled.calendars['local'], LinkedCalendar)
        self.assertEqual(compiled.calendars['local'].coverage.version_id, published.pk)
        full = calculate(compiled, binding, StageState('demo.start', now), {}, 'demo.end', 'exit', now)
        self.assertEqual(full.status, 'estimated')
        self.assertEqual(full.coverage_warnings, ())

        # Local Feb 1 is a closure from the partial batch; Feb 2 is working.
        as_of = datetime(2027, 1, 31, 9, tzinfo=utc.utc)
        outside = datetime(2027, 3, 1, 9, tzinfo=utc.utc)
        with CaptureQueriesContext(connection) as queries:
            partial = calculate(compiled, binding, StageState('demo.start', as_of), {},
                                'demo.end', 'exit', as_of)
            unknown = calculate(compiled, binding, StageState('demo.start', outside), {},
                                'demo.end', 'exit', outside)
        self.assertEqual(len(queries), 0)
        self.assertEqual(partial.estimated_at.date(), date(2027, 2, 3))
        self.assertEqual(partial.status, 'provisional')
        self.assertTrue(partial.coverage_warnings)
        for warning in partial.coverage_warnings:
            self.assertEqual((warning['calendar'], warning['version_id'], warning['coverage_status'],
                              warning['range_start'], warning['range_end'], warning['affected_days']),
                             ('local', published.pk, 'partial', date(2027, 2, 1), date(2027, 2, 2), 2))
        self.assertEqual(unknown.status, 'provisional')
        self.assertEqual({w['coverage_status'] for w in unknown.coverage_warnings}, {'unknown'})
        self.assertEqual(before, (WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count()))

    def test_compiled_continuous_calendar_has_no_holiday_dependency(self):
        continuous = create_version(self.user, code='continuous_coverage', mode='none',
                                    weekdays=list(range(7)))
        continuous = publish_calendar_version(continuous.pk, user=self.user)
        self.attach(continuous)
        registry, now = registry_fixture()
        result = Scheduler(registry).preview(Document(), policy=self.policy, target='demo.end', as_of=now)
        self.assertEqual(result.status, 'estimated')
        self.assertEqual(result.estimated_at.date(), date(2027, 1, 2))
        self.assertEqual(result.coverage_warnings, ())

    def test_legacy_full_clean_accepts_unlinked_pair_without_weakening_validation(self):
        # Regression for Django 4.2.0 JSONField/NULL CheckConstraint validation.
        self.local.full_clean()
        new = WorkflowCalendar(policy=self.policy, name='New legacy calendar',
                               code='new_legacy', timezone='UTC',
                               working_weekdays=[0, 1, 2, 3, 4])
        new.full_clean()
        new.save()
        self.assertIsNone(new.central_calendar_version_id)
        self.assertIsNone(new.central_calendar_snapshot)

        duplicate = WorkflowCalendar(policy=self.policy, name='Duplicate',
                                     code='new_legacy', timezone='UTC',
                                     working_weekdays=[0, 1, 2, 3, 4])
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

        # Both malformed halves of the pair must still be rejected.
        new.central_calendar_snapshot = {}
        with self.assertRaises(ValidationError):
            new.full_clean()
        new.central_calendar_snapshot = None
        new.central_calendar_version_id = self.version.pk
        with self.assertRaises(ValidationError):
            new.full_clean()

        # Full validation of an attached published version is unchanged.
        self.attach().full_clean()

    def test_legacy_snapshot_and_fingerprint_shape(self):
        self.assertIsNone(self.local.central_calendar_version_id)
        self.assertIsNone(self.local.central_calendar_snapshot)
        snapshot = policy_snapshot(self.policy)
        expected = dict(id=self.policy.pk, workflow='demo', code='standard', version=1,
            unknown={}, route_mode='alternatives', calendars=[
                dict(code='legacy', timezone='UTC', weekdays=list(range(7)), active=True, exceptions=[]),
                dict(code='local', timezone='UTC', weekdays=[0, 1, 2, 5, 6], active=True,
                     exceptions=[dict(date=date(2027, 1, 9), working=False, description='Old local')])],
            stages=[
                dict(workflow='demo', stage='end', duration=1, unit='day', calendar='legacy',
                     strategy='elapsed', overdue=0, active=True, rules=[]),
                dict(workflow='demo', stage='start', duration=1, unit='day', calendar='local',
                     strategy='elapsed', overdue=0, active=True, rules=[])], transitions=[])
        self.assertEqual(snapshot, expected)
        self.assertEqual(fingerprint(snapshot, utc.utc), fingerprint(expected, utc.utc))
        registry, now = registry_fixture()
        self.assertEqual(Scheduler(registry).preview(Document(), policy=self.policy,
                         target='demo.end', as_of=now).estimated_at.date(), date(2027, 1, 3))

    def test_validation_fails_closed_even_with_internal_write_scope(self):
        self.assertEqual(connection.vendor, 'postgresql', 'PostgreSQL required for A1.3a acceptance')
        local = self.attach()
        with scheduling_write_scope('calendar_link', self.policy.pk):
            local.exceptions.filter(date=date(2027, 1, 1)).update(is_working_day=False)
        with self.assertRaises(ValidationError):
            validate_materialized_calendar(local)
        registry, _ = registry_fixture()
        with self.assertRaises(ValidationError):
            compile_policy(self.policy, registry.by_key('demo'))
        with self.assertRaises(ValidationError):
            publish_policy(self.policy.pk, user=self.user, validate=lambda p: None)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.status, 'draft')

    def test_postgresql_guards_and_scope_restoration(self):
        self.assertEqual(connection.vendor, 'postgresql', 'PostgreSQL required for A1.3a acceptance')
        draft = clone_calendar_version(self.version.pk, user=self.user)
        def rejected(operation):
            with self.assertRaises(IntegrityError), transaction.atomic():
                operation()
        rejected(lambda: WorkflowCalendar.objects.filter(pk=self.local.pk).update(
            central_calendar_version_id=self.version.pk, central_calendar_snapshot={}))
        local = self.attach()
        with scheduling_write_scope('calendar_link', self.policy.pk):
            rejected(lambda: WorkflowCalendar.objects.filter(pk=local.pk).update(
                central_calendar_version_id=draft.pk))
        for operation in (
            lambda: WorkflowCalendar.objects.filter(pk=local.pk).update(timezone='UTC'),
            lambda: WorkflowCalendar.objects.filter(pk=local.pk).update(working_weekdays=[0]),
            lambda: WorkflowCalendar.objects.filter(pk=local.pk).update(central_calendar_snapshot={}),
            lambda: WorkflowCalendar.objects.filter(pk=local.pk).update(
                central_calendar_version=None, central_calendar_snapshot=None),
            lambda: local.exceptions.all().delete(),
            lambda: local.exceptions.all().update(is_working_day=False),
            lambda: local.exceptions.all().update(calendar=self.legacy),
            lambda: WorkflowCalendarException.objects.bulk_create([
                WorkflowCalendarException(calendar=local, date=date(2027, 1, 10))]),
        ):
            rejected(operation)
        with connection.cursor() as cursor:
            rejected(lambda: cursor.execute('UPDATE workflow_workflowcalendar SET timezone=%s WHERE id=%s',
                                            ['UTC', local.pk]))
        publish_policy(self.policy.pk, user=self.user, validate=lambda p: None)
        with scheduling_write_scope('calendar_link', self.policy.pk):
            rejected(lambda: WorkflowCalendar.objects.filter(pk=local.pk).update(timezone='UTC'))
        local.refresh_from_db()
        validate_materialized_calendar(local)


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class PolicyCalendarLinkTransactionTests(TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql', 'PostgreSQL required for A1.3a acceptance')
        self.user = get_user_model().objects.create_superuser(username='link_tx_admin', password=None)
        self.version, self.policy, self.local, self.legacy = fixture(self.user)

    def test_concurrent_attach_and_publish_are_serialized(self):
        barrier = Barrier(2, timeout=10)
        user_id, policy_id, calendar_id, version_id = self.user.pk, self.policy.pk, self.local.pk, self.version.pk
        def worker(kind):
            close_old_connections()
            try:
                with connections['default'].cursor() as cursor:
                    cursor.execute("SET lock_timeout = '10s'")
                user = get_user_model().objects.get(pk=user_id)
                barrier.wait()
                if kind == 'publish':
                    publish_policy(policy_id, user=user, validate=lambda p: None)
                    return 'published'
                try:
                    attach_central_calendar(calendar_id, version_id, user=user)
                    return 'linked'
                except ValidationError:
                    return 'rejected'
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(worker, kind) for kind in ('attach', 'publish')]
            attached, published = [future.result(timeout=30) for future in futures]
        self.assertEqual(published, 'published')
        self.policy.refresh_from_db()
        self.local.refresh_from_db()
        self.assertEqual(self.policy.status, 'published')
        if attached == 'linked':
            self.assertEqual(self.local.central_calendar_version_id, version_id)
            validate_materialized_calendar(self.local)
        else:
            self.assertEqual(attached, 'rejected')
            self.assertIsNone(self.local.central_calendar_version_id)
            self.assertEqual(self.local.exceptions.get().description, 'Old local')

    def test_schema_roundtrip_preserves_legacy_and_rejects_lossy_reverse(self):
        before = policy_snapshot(self.policy)
        prior = [('workflow', '0015_calendar_day_data')]
        target = [('workflow', '0016_policy_calendar_link')]
        try:
            MigrationExecutor(connection).migrate(prior)
            MigrationExecutor(connection).migrate(target)
            self.assertEqual(policy_snapshot(self.policy), before)
            self.local.refresh_from_db()
            self.assertIsNone(self.local.central_calendar_version_id)
            self.assertIsNone(self.local.central_calendar_snapshot)
        finally:
            MigrationExecutor(connection).migrate(target)
        attach_central_calendar(self.local.pk, self.version.pk, user=self.user)
        with self.assertRaisesRegex(RuntimeError, 'while linked calendars exist'):
            MigrationExecutor(connection).migrate(prior)
        self.local.refresh_from_db()
        self.assertEqual(self.local.central_calendar_version_id, self.version.pk)
        validate_materialized_calendar(self.local)

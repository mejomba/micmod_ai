"""A1.1 calendar registry acceptance and PostgreSQL regression tests."""
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, close_old_connections, connection, connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from workflow.models import CalendarDefinition, CalendarVersion
from workflow.scheduling.calendars import (
    clone_calendar_version, create_calendar_definition, create_initial_calendar_version,
    delete_calendar_definition, delete_calendar_version, get_calendar_version,
    publish_calendar_version, update_calendar_definition, update_calendar_version,
)
from workflow.scheduling.models import WorkflowCalendar, WorkflowSchedulePolicy, WorkflowForecast, WorkflowForecastRefresh


def fixture(user):
    definition = create_calendar_definition(user=user, code='registry_test', name='Test calendar')
    # A1.2 requires full coverage for official calendars; this fixture tests structural versioning.
    draft = create_initial_calendar_version(definition.pk, user=user, weekdays=[0, 1, 2, 5, 6], holiday_mode='none')
    return definition, draft


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class CalendarRegistryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='cal_registry_admin', password=None)
        self.viewer = User.objects.create_user(username='cal_registry_viewer', password=None)
        self.definition, self.draft = fixture(self.admin)

    def test_identity_validation_and_uniqueness(self):
        for code in ('registry_test', 'Invalid code', '1invalid', ''):
            with self.subTest(code=code), self.assertRaises(ValidationError):
                create_calendar_definition(user=self.admin, code=code, name='Invalid')
        with self.assertRaises(IntegrityError), transaction.atomic():
            CalendarDefinition.objects.create(code=self.definition.code, name='Duplicate')
        with self.assertRaises(ValidationError):
            create_initial_calendar_version(self.definition.pk, user=self.admin, weekdays=[0])
        updated = update_calendar_definition(self.definition.pk, user=self.admin, name='New label', description='Rename')
        self.assertEqual(updated.code, 'registry_test')
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.name, 'Test calendar')

    def test_bad_weekdays_timezone_mode_and_immutable_fields(self):
        for days in ([], [True, 1], [1, 1], [-1], [7], ['1'], 'Monday', None):
            with self.subTest(days=days), self.assertRaises(ValidationError):
                update_calendar_version(self.draft.pk, user=self.admin, working_weekdays=days)
        for changes in ({'timezone': 'Not/A_Timezone'}, {'holiday_mode': 'bad'},
                        {'version': 9}, {'status': 'published'}, {'definition_id': 1},
                        {'created_by': self.viewer}, {}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                update_calendar_version(self.draft.pk, user=self.admin, **changes)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.working_weekdays, [0, 1, 2, 5, 6])
        self.assertEqual(self.draft.status, 'draft')

    def test_invalid_initial_version_rolls_back_counter(self):
        other = create_calendar_definition(user=self.admin, code='other', name='Other')
        with self.assertRaises(ValidationError):
            create_initial_calendar_version(other.pk, user=self.admin, weekdays=[])
        other.refresh_from_db()
        self.assertEqual(other.last_version, 0)
        self.assertFalse(other.versions.exists())
        version = create_initial_calendar_version(other.pk, user=self.admin, weekdays=[0])
        self.assertEqual(version.version, 1)

    def test_clone_publish_preserves_previous_and_no_operational_writes(self):
        # A1.1 may not seed or alter existing policies, forecasts or queue rows.
        old = WorkflowSchedulePolicy.objects.create(name='Existing', code='example', workflow_key='test')
        cal = WorkflowCalendar.objects.create(policy=old, name='Working', code='work', working_weekdays=[0])
        before = list(WorkflowSchedulePolicy.objects.values()), list(WorkflowCalendar.objects.values())
        counts = WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count()
        published = publish_calendar_version(self.draft.pk, user=self.admin)
        self.assertEqual(published.published_by_id, self.admin.pk)
        self.assertIsNotNone(published.published_at)
        draft2 = clone_calendar_version(published.pk, user=self.admin)
        self.assertEqual((draft2.version, draft2.status, draft2.published_at), (2, 'draft', None))
        self.assertIsNone(draft2.published_by_id)
        update_calendar_version(draft2.pk, user=self.admin, working_weekdays=[0], timezone='Asia/Shanghai')
        second = publish_calendar_version(draft2.pk, user=self.admin)
        published.refresh_from_db()
        self.assertEqual(published.working_weekdays, [0, 1, 2, 5, 6])
        self.assertEqual(published.timezone, 'Asia/Tehran')
        self.assertEqual(published.status, 'published')
        self.assertEqual(second.working_weekdays, [0])
        self.assertEqual(before, (list(WorkflowSchedulePolicy.objects.values()), list(WorkflowCalendar.objects.values())))
        self.assertEqual(counts, (WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count()))
        cal.refresh_from_db()
        self.assertEqual(cal.working_weekdays, [0])

    def test_draft_deletion_does_not_reuse_number(self):
        draft2 = clone_calendar_version(self.draft.pk, user=self.admin)
        delete_calendar_version(draft2.pk, user=self.admin)
        draft3 = clone_calendar_version(self.draft.pk, user=self.admin)
        self.assertEqual(draft3.version, 3)
        publish_calendar_version(draft3.pk, user=self.admin)
        with self.assertRaises(ValidationError):
            publish_calendar_version(self.draft.pk, user=self.admin)
        for operation in (lambda: delete_calendar_version(draft3.pk, user=self.admin),
                          lambda: update_calendar_version(draft3.pk, user=self.admin, name='No'),
                          lambda: publish_calendar_version(draft3.pk, user=self.admin),
                          lambda: delete_calendar_definition(self.definition.pk, user=self.admin)):
            with self.assertRaises(ValidationError):
                operation()

    def test_deleted_only_draft_does_not_reuse_number(self):
        delete_calendar_version(self.draft.pk, user=self.admin)
        new = create_initial_calendar_version(self.definition.pk, user=self.admin, weekdays=[1])
        self.assertEqual(new.version, 2)
        with self.assertRaises(ValidationError):
            delete_calendar_definition(self.definition.pk, user=self.admin)
        empty = create_calendar_definition(user=self.admin, code='unused', name='Unused')
        delete_calendar_definition(empty.pk, user=self.admin)
        self.assertFalse(CalendarDefinition.objects.filter(code='unused').exists())

    def test_permissions_are_independent(self):
        for operation in (
            lambda: get_calendar_version(self.draft.pk, user=self.viewer),
            lambda: create_calendar_definition(user=self.viewer, code='forbidden', name='No'),
            lambda: create_initial_calendar_version(self.definition.pk, user=self.viewer, weekdays=[1]),
            lambda: clone_calendar_version(self.draft.pk, user=self.viewer),
            lambda: update_calendar_version(self.draft.pk, user=self.viewer, name='No'),
            lambda: delete_calendar_version(self.draft.pk, user=self.viewer),
            lambda: publish_calendar_version(self.draft.pk, user=self.viewer),
            lambda: update_calendar_definition(self.definition.pk, user=self.viewer, name='No', description=''),
            lambda: delete_calendar_definition(self.definition.pk, user=self.viewer),
        ):
            with self.assertRaises(PermissionDenied):
                operation()
        self.viewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='workflow',
            codename__in=['view_calendarversion', 'add_calendarversion', 'change_calendarversion']))
        editor = get_user_model().objects.get(pk=self.viewer.pk)
        self.assertEqual(get_calendar_version(self.draft.pk, user=editor).pk, self.draft.pk)
        draft = clone_calendar_version(self.draft.pk, user=editor)
        update_calendar_version(draft.pk, user=editor, name='Edited')
        with self.assertRaises(PermissionDenied):
            publish_calendar_version(draft.pk, user=editor)
        editor.user_permissions.add(Permission.objects.get(content_type__app_label='workflow', codename='publish_schedule_calendar'))
        editor = get_user_model().objects.get(pk=editor.pk)
        self.assertEqual(publish_calendar_version(draft.pk, user=editor).status, 'published')
        editor.is_active = False
        with self.assertRaises(PermissionDenied):
            clone_calendar_version(draft.pk, user=editor)


@skipUnless(connection.vendor == 'postgresql', 'PostgreSQL trigger protection required')
@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class CalendarRegistryProtectionTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='cal_guard_admin', password=None)
        self.definition, self.draft = fixture(self.admin)
        self.published = publish_calendar_version(self.draft.pk, user=self.admin)
        self.next = clone_calendar_version(self.published.pk, user=self.admin)

    def rejected(self, operation):
        with self.assertRaises(IntegrityError), transaction.atomic():
            operation()

    def test_published_orm_bulk_and_raw_sql_immutable(self):
        qs = CalendarVersion.objects.filter(pk=self.published.pk)
        self.rejected(lambda: qs.update(name='changed'))
        self.rejected(lambda: qs.update(status='draft', published_at=None, published_by=None))
        self.rejected(lambda: qs.delete())
        self.published.name = 'changed'
        self.rejected(lambda: self.published.save(update_fields=['name']))
        self.rejected(lambda: CalendarVersion.objects.bulk_update([self.published], ['name']))
        def raw():
            with connection.cursor() as cursor:
                cursor.execute('UPDATE workflow_calendarversion SET name=%s WHERE id=%s', ['bad', self.published.pk])
        self.rejected(raw)
        def raw_delete():
            with connection.cursor() as cursor:
                cursor.execute('DELETE FROM workflow_calendarversion WHERE id=%s', [self.published.pk])
        self.rejected(raw_delete)
        self.published.refresh_from_db()
        self.assertEqual(self.published.name, 'Test calendar')

    def test_identity_allocation_and_publication_guards(self):
        other = create_calendar_definition(user=self.admin, code='other', name='Other')
        qs = CalendarVersion.objects.filter(pk=self.next.pk)
        self.rejected(lambda: qs.update(definition=other))
        self.rejected(lambda: qs.update(version=99))
        self.rejected(lambda: qs.update(created_at=timezone.now()))
        self.rejected(lambda: qs.update(status='published', published_at=timezone.now(), published_by=self.admin))
        self.rejected(lambda: CalendarVersion.objects.bulk_create([CalendarVersion(
            definition=self.definition, version=3, name='Direct', working_weekdays=[0], created_by=self.admin)]))
        self.rejected(lambda: CalendarDefinition.objects.filter(pk=self.definition.pk).update(code='other_code'))
        self.rejected(lambda: CalendarDefinition.objects.filter(pk=self.definition.pk).update(last_version=99))
        self.assertEqual(qs.update(name='Valid draft edit'), 1)
        self.assertEqual(publish_calendar_version(self.next.pk, user=self.admin).name, 'Valid draft edit')
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('portal.calendar_publish', true), current_setting('portal.calendar_allocate', true)")
            self.assertTrue(all(not value for value in cursor.fetchone()))

    def test_database_publication_metadata_constraint(self):
        self.rejected(lambda: CalendarVersion.objects.filter(pk=self.next.pk).update(published_at=timezone.now()))
        self.rejected(lambda: CalendarVersion.objects.filter(pk=self.next.pk).update(holiday_mode='bad'))


@skipUnless(connection.vendor == 'postgresql', 'PostgreSQL locking and DDL required')
@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class CalendarRegistryConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='cal_concurrent_admin', password=None)
        self.definition, self.draft = fixture(self.admin)

    def concurrently(self, operations):
        barrier = Barrier(len(operations), timeout=10)
        user_id = self.admin.pk
        def worker(operation):
            close_old_connections()
            try:
                with connections['default'].cursor() as cursor:
                    cursor.execute("SET lock_timeout = '10s'")
                user = get_user_model().objects.get(pk=user_id)
                barrier.wait()
                return operation(user)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=len(operations)) as pool:
            futures = [pool.submit(worker, op) for op in operations]
            return [future.result(timeout=30) for future in futures]

    def test_concurrent_clones_receive_distinct_versions(self):
        source_id = self.draft.pk
        def clone(user):
            return clone_calendar_version(source_id, user=user).version
        self.assertEqual(sorted(self.concurrently([clone, clone])), [2, 3])
        self.definition.refresh_from_db()
        self.assertEqual(self.definition.last_version, 3)

    def test_concurrent_publish_and_edit_never_change_published_row(self):
        pk = self.draft.pk
        def publish(user):
            return publish_calendar_version(pk, user=user).name
        def edit(user):
            try:
                return update_calendar_version(pk, user=user, name='Edited').name
            except ValidationError:
                return 'rejected'
        published_name, edit_result = self.concurrently([publish, edit])
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, 'published')
        self.assertEqual(self.draft.name, published_name)
        self.assertEqual(published_name, 'Edited' if edit_result == 'Edited' else 'Test calendar')

    def test_concurrent_publications_cannot_publish_older_after_newer(self):
        older_id = self.draft.pk
        newer_id = clone_calendar_version(older_id, user=self.admin).pk
        def publish(pk):
            def op(user):
                try:
                    return publish_calendar_version(pk, user=user).status
                except ValidationError:
                    return 'rejected'
            return op
        older, newer = self.concurrently([publish(older_id), publish(newer_id)])
        self.assertEqual(newer, 'published')
        self.assertIn(older, ('published', 'rejected'))
        self.assertEqual(CalendarVersion.objects.get(pk=newer_id).status, 'published')
        if older == 'published':
            self.assertLessEqual(CalendarVersion.objects.get(pk=older_id).published_at,
                                 CalendarVersion.objects.get(pk=newer_id).published_at)
        else:
            self.assertEqual(CalendarVersion.objects.get(pk=older_id).status, 'draft')

    def test_guard_roundtrip_keeps_data_and_old_guards(self):
        migration = import_module('workflow.migrations.0014_calendar_registry')
        published = publish_calendar_version(self.draft.pk, user=self.admin)
        before = list(CalendarVersion.objects.values())
        def installed(name):
            with connection.cursor() as cursor:
                cursor.execute("SELECT count(*) FROM pg_trigger WHERE tgname=%s AND NOT tgisinternal AND tgenabled IN ('O','A')", [name])
                return cursor.fetchone()[0]
        self.assertEqual(installed('wf_cal_registry_guard'), 2)
        old_guards = installed('wf_sched_guard')
        self.assertEqual(old_guards, 9)
        with connection.schema_editor(atomic=True) as editor:
            migration.uninstall(None, editor)
            self.assertEqual(installed('wf_cal_registry_guard'), 0)
            self.assertEqual(installed('wf_sched_guard'), old_guards)
            migration.install(None, editor)
            self.assertEqual(installed('wf_cal_registry_guard'), 2)
        self.assertEqual(list(CalendarVersion.objects.values()), before)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CalendarVersion.objects.filter(pk=published.pk).update(name='bad')

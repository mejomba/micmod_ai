"""A1.2 tests. PostgreSQL cases require a disposable real PostgreSQL database."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from importlib import import_module
from pathlib import Path
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, close_old_connections, connection, connections, transaction
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from workflow.models import CalendarDefinition, CalendarVersion, CalendarImportBatch, CalendarHoliday, CalendarOverride
from workflow.scheduling.calendars import (
    create_calendar_definition, create_initial_calendar_version, clone_calendar_version,
    publish_calendar_version, delete_calendar_version, update_calendar_version,
)
from workflow.scheduling.calendar_days import (
    parse_holidays, preview_holiday_import, apply_holiday_import, resolve_calendar_day,
    set_calendar_override, remove_calendar_override, MAX_BYTES,
)
from workflow.scheduling.calendar_provisioning import provision_calendars
from workflow.scheduling.models import WorkflowCalendar, WorkflowSchedulePolicy, WorkflowForecast, WorkflowForecastRefresh

PAYLOAD = b'date,is_working_day,description\n2027-01-01,false,Example holiday\n2027-01-02,true,Example makeup\n'
META = dict(source='Fixture authority', reference='Fixture reference', start_date='2027-01-01',
            end_date='2027-01-31', completeness='complete')


def create_version(user, code='china_fixture', mode='official', weekdays=None):
    definition = create_calendar_definition(user=user, code=code, name='Fixture')
    return create_initial_calendar_version(definition.pk, user=user, timezone_name='Asia/Shanghai',
                                           weekdays=[0, 1, 2, 3, 4] if weekdays is None else weekdays,
                                           holiday_mode=mode)


def arguments(user, payload=PAYLOAD, **changes):
    values = dict(META, user=user, payload=payload, file_format='csv')
    values.update(changes)
    return values


def load(version, user, payload=PAYLOAD, **changes):
    kwargs = arguments(user, payload, **changes)
    preview = preview_holiday_import(version.pk, **kwargs)
    return apply_holiday_import(version.pk, preview_token=preview['token'], **kwargs)


class HolidayParserTests(SimpleTestCase):
    def test_strict_csv_json_and_bom(self):
        csv_rows = parse_holidays(b'\xef\xbb\xbf' + PAYLOAD, 'csv')
        json_rows = parse_holidays(json.dumps([
            dict(date='2027-01-02', is_working_day=True, description='Example makeup'),
            dict(date='2027-01-01', is_working_day=False, description='Example holiday'),
        ]).encode(), 'json')
        self.assertEqual(csv_rows, json_rows)
        self.assertEqual(len(csv_rows), 2)
        self.assertEqual(parse_holidays(b'[]', 'json'), {})

    def test_invalid_inputs(self):
        for payload, fmt in [
            (b'date,is_working_day,description\n2027-02-29,true,Invalid\n', 'csv'),
            (b'date,is_working_day,description\n2027-01-01,yes,Invalid\n', 'csv'),
            (PAYLOAD + b'2027-01-01,true,Duplicate\n', 'csv'),
            (b'date,is_working_day,description,extra\n', 'csv'),
            (b'date,is_working_day,description\n2027-01-01,true,Too,many\n', 'csv'),
            (b'[{"date":"2027-01-01","date":"2027-01-02","is_working_day":true,"description":"x"}]', 'json'),
            (b'[{"date":"2027-01-01","is_working_day":1,"description":"x"}]', 'json'),
            (b'[{"date":"2027-01-01","is_working_day":true,"description":" "}]', 'json'),
            (b'\xff', 'csv'), (b'x' * (MAX_BYTES + 1), 'csv'), (b'[]', 'xml'),
        ]:
            with self.subTest(fmt=fmt, length=len(payload)), self.assertRaises(ValidationError):
                parse_holidays(payload, fmt)

    def test_iran_national_dates_and_calendar_boundaries(self):
        path = Path(__file__).parent / 'scheduling' / 'calendar_data'
        for year, start, end, count, fridays in [
            (1405, '2026-03-21', '2027-03-20', 26, 3),
            (1406, '2027-03-21', '2028-03-19', 27, 4),
        ]:
            rows = parse_holidays((path / f'iran_{year}.csv').read_bytes(), 'csv')
            self.assertEqual(len(rows), count)
            self.assertEqual(sum(day.weekday() == 4 for day in rows), fridays)
            self.assertEqual((min(rows).isoformat(), max(rows).isoformat()), (start, end))
            self.assertFalse(any(value[0] for value in rows.values()))
            self.assertIn(date.fromisoformat('2026-04-14' if year == 1405 else '2027-11-02'), rows)

    def test_hong_kong_general_holidays(self):
        path = Path(__file__).parent / 'scheduling' / 'calendar_data'
        for year in (2026, 2027):
            rows = parse_holidays((path / f'hong_kong_{year}.csv').read_bytes(), 'csv')
            self.assertEqual(len(rows), 17)
            self.assertTrue(all(day.year == year and day.weekday() != 6 for day in rows))
            self.assertFalse(any(value[0] for value in rows.values()))
        self.assertIn(date(2027, 2, 9), rows)
        self.assertIn(date(2027, 12, 27), rows)

    def test_bundled_china_files(self):
        path = Path(__file__).parent / 'scheduling' / 'calendar_data'
        for year, count, makeup in [(2026, 39, 6), (2027, 34, 5)]:
            rows = parse_holidays((path / f'china_{year}.csv').read_bytes(), 'csv')
            self.assertEqual(len(rows), count)
            self.assertEqual(sum(value[0] for value in rows.values()), makeup)
            self.assertTrue(all(day.year == year for day in rows))
            self.assertTrue(all(day.weekday() in (5, 6) for day, value in rows.items() if value[0]))


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class CalendarDayTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='calendar_days_admin', password=None)
        self.version = create_version(self.admin)

    def resolve(self, day, version=None):
        return resolve_calendar_day((version or self.version).pk, user=self.admin, day=day)

    def test_provision_is_preview_first_and_idempotent(self):
        before = CalendarDefinition.objects.count()
        self.assertTrue(all(x['action'] == 'create' for x in provision_calendars(user=self.admin)))
        self.assertEqual(CalendarDefinition.objects.count(), before)
        plan = provision_calendars(user=self.admin, apply=True)
        self.assertEqual(len(plan), 4)
        ids = {x['code']: x['version_id'] for x in plan}
        self.assertEqual(CalendarVersion.objects.get(pk=ids['iran_working']).working_weekdays, [0, 1, 2, 3, 5, 6])
        self.assertEqual(CalendarVersion.objects.get(pk=ids['customs_working']).working_weekdays, [0, 1, 2, 5, 6])
        self.assertEqual(CalendarVersion.objects.get(pk=ids['china_working']).timezone, 'Asia/Shanghai')
        self.assertEqual(CalendarVersion.objects.get(pk=ids['continuous']).holiday_mode, 'none')
        self.assertEqual(CalendarVersion.objects.filter(pk__in=ids.values(), status='draft').count(), 4)
        second = provision_calendars(user=self.admin, apply=True)
        self.assertEqual(ids, {x['code']: x['version_id'] for x in second})
        update_calendar_version(ids['iran_working'], user=self.admin, working_weekdays=[0])
        with self.assertRaises(ValidationError):
            provision_calendars(user=self.admin, apply=True)
        self.assertEqual(CalendarVersion.objects.get(pk=ids['iran_working']).working_weekdays, [0])

    def test_hong_kong_opt_in_preserves_existing_registry(self):
        original = provision_calendars(user=self.admin, apply=True)
        preview = provision_calendars(user=self.admin, include_hong_kong=True)
        self.assertEqual([x['code'] for x in preview if x['action'] == 'create'], ['hong_kong_working'])
        self.assertEqual(len(original), 4)
        plan = provision_calendars(user=self.admin, apply=True, include_hong_kong=True)
        version = CalendarVersion.objects.get(definition__code='hong_kong_working')
        self.assertEqual(version.timezone, 'Asia/Hong_Kong')
        self.assertEqual(version.working_weekdays, [0, 1, 2, 3, 4, 5])
        self.assertEqual(len(plan), 5)
        self.assertTrue(all(r['action'] == 'unchanged' for r in provision_calendars(
            user=self.admin, apply=True, include_hong_kong=True)))

    def test_precedence_coverage_and_no_writes(self):
        before = (WorkflowCalendar.objects.count(), WorkflowSchedulePolicy.objects.count(),
                  WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count())
        self.assertEqual(self.resolve('2027-01-01')['coverage_status'], 'unknown')
        load(self.version, self.admin)
        self.assertFalse(self.resolve('2027-01-01')['is_working_day'])
        self.assertTrue(self.resolve('2027-01-02')['is_working_day'])
        self.assertEqual(self.resolve('2027-01-02')['source_kind'], 'official')
        self.assertEqual(self.resolve('2027-01-03')['source_kind'], 'weekly')
        self.assertEqual(self.resolve('2027-01-03')['coverage_status'], 'complete')
        set_calendar_override(self.version.pk, user=self.admin, day='2027-01-01', is_working_day=True, reason='Manual')
        value = self.resolve('2027-01-01')
        self.assertTrue(value['is_working_day'])
        self.assertEqual(value['source_kind'], 'manual')
        self.assertFalse(value['official_event']['is_working_day'])
        self.assertTrue(remove_calendar_override(self.version.pk, user=self.admin, day='2027-01-01'))
        self.assertFalse(self.resolve('2027-01-01')['is_working_day'])
        self.assertEqual(self.resolve('2027-02-01')['warning'], 'incomplete_holiday_coverage')
        self.assertEqual(before, (WorkflowCalendar.objects.count(), WorkflowSchedulePolicy.objects.count(),
                                  WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count()))

    def test_partial_gap_complete_and_none(self):
        load(self.version, self.admin, completeness='partial')
        self.assertEqual(self.resolve('2027-01-01')['coverage_status'], 'partial')
        self.assertEqual(self.resolve('2027-01-01')['source_kind'], 'official')
        with self.assertRaises(ValidationError):
            publish_calendar_version(self.version.pk, user=self.admin)
        load(self.version, self.admin, b'[]', file_format='json', start_date='2027-03-01', end_date='2027-03-31')
        self.assertEqual(self.resolve('2027-03-01')['coverage_status'], 'complete')
        self.assertEqual(self.resolve('2027-02-28')['coverage_status'], 'unknown')
        publish_calendar_version(self.version.pk, user=self.admin)
        other = create_version(self.admin, code='continuous_fixture', mode='none', weekdays=list(range(7)))
        self.assertEqual(self.resolve('2028-02-29', other)['coverage_status'], 'not_required')
        self.assertTrue(self.resolve('2028-02-29', other)['is_working_day'])
        with self.assertRaises(ValidationError):
            load(other, self.admin)
        set_calendar_override(other.pk, user=self.admin, day='2028-02-29', is_working_day=False, reason='Manual')
        self.assertFalse(self.resolve('2028-02-29', other)['is_working_day'])
        publish_calendar_version(other.pk, user=self.admin)

    def test_preview_stale_noop_and_explicit_replacement(self):
        kwargs = arguments(self.admin)
        preview = preview_holiday_import(self.version.pk, **kwargs)
        self.assertEqual(CalendarImportBatch.objects.count(), 0)
        self.assertEqual(len(preview['new']), 2)
        set_calendar_override(self.version.pk, user=self.admin, day='2027-01-03', is_working_day=True, reason='Manual')
        with self.assertRaises(ValidationError):
            apply_holiday_import(self.version.pk, preview_token=preview['token'], **kwargs)
        result = load(self.version, self.admin)
        self.assertTrue(load(self.version, self.admin)['noop'])
        self.assertEqual(CalendarImportBatch.objects.count(), 1)
        with self.assertRaises(ValidationError):
            load(self.version, self.admin, start_date='2027-01-02', replace=True, reason='Overlap')
        replacement = b'date,is_working_day,description\n2027-01-03,false,New\n'
        with self.assertRaises(ValidationError):
            load(self.version, self.admin, replacement)
        changed = load(self.version, self.admin, replacement, replace=True, reason='Correction')
        self.assertEqual(changed['removed'], ['2027-01-01', '2027-01-02'])
        self.assertEqual(changed['new'], ['2027-01-03'])
        old = CalendarImportBatch.objects.get(pk=result['batch_id'])
        self.assertFalse(old.active)
        self.assertEqual(old.replacement_reason, 'Correction')
        self.assertEqual(old.holidays.count(), 2)
        self.assertEqual(CalendarImportBatch.objects.filter(active=True).count(), 1)

    def test_invalid_and_atomic_rollback(self):
        for changes in (dict(end_date='2027-01-01'), dict(end_date='2040-01-01'),
                        dict(source=''), dict(completeness='unknown')):
            with self.assertRaises(ValidationError):
                load(self.version, self.admin, **changes)
        self.assertFalse(self.version.holiday_batches.exists())
        result = load(self.version, self.admin)
        replacement = b'date,is_working_day,description\n2027-01-03,false,New\n'
        kwargs = arguments(self.admin, replacement, replace=True, reason='Correction')
        preview = preview_holiday_import(self.version.pk, **kwargs)
        with patch.object(CalendarHoliday.objects, 'bulk_create', side_effect=RuntimeError('test rollback')):
            with self.assertRaises(RuntimeError):
                apply_holiday_import(self.version.pk, preview_token=preview['token'], **kwargs)
        self.assertTrue(CalendarImportBatch.objects.get(pk=result['batch_id']).active)
        self.assertEqual(self.version.holiday_batches.count(), 1)

    def test_clone_provenance_and_protection_and_delete_draft(self):
        load(self.version, self.admin)
        set_calendar_override(self.version.pk, user=self.admin, day='2027-01-01', is_working_day=True, reason='Manual')
        publish_calendar_version(self.version.pk, user=self.admin)
        draft = clone_calendar_version(self.version.pk, user=self.admin)
        first = self.version.holiday_batches.get()
        second = draft.holiday_batches.get()
        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual((first.digest, first.imported_at, first.imported_by_id),
                         (second.digest, second.imported_at, second.imported_by_id))
        self.assertEqual(draft.day_overrides.get().created_by_id, self.admin.pk)
        remove_calendar_override(draft.pk, user=self.admin, day='2027-01-01')
        self.assertTrue(self.resolve('2027-01-01')['is_working_day'])
        self.assertFalse(self.resolve('2027-01-01', draft)['is_working_day'])
        with self.assertRaises(ValidationError):
            update_calendar_version(draft.pk, user=self.admin, timezone='Asia/Tehran')
        with self.assertRaises(ValidationError):
            update_calendar_version(draft.pk, user=self.admin, holiday_mode='none')
        delete_calendar_version(draft.pk, user=self.admin)
        self.assertFalse(CalendarImportBatch.objects.filter(pk=second.pk).exists())
        self.assertTrue(CalendarImportBatch.objects.filter(pk=first.pk).exists())

    def test_permissions(self):
        viewer = get_user_model().objects.create_user(username='calendar_days_viewer', password=None)
        for operation in (lambda: preview_holiday_import(self.version.pk, **arguments(viewer)),
                          lambda: resolve_calendar_day(self.version.pk, user=viewer, day='2027-01-01'),
                          lambda: set_calendar_override(self.version.pk, user=viewer, day='2027-01-01', is_working_day=True, reason='No'),
                          lambda: provision_calendars(user=viewer, apply=True)):
            with self.assertRaises(PermissionDenied):
                operation()
        viewer.user_permissions.add(*Permission.objects.filter(content_type__app_label='workflow',
            codename__in=['change_calendarversion', 'import_calendar_holidays']))
        importer = get_user_model().objects.get(pk=viewer.pk)
        load(self.version, importer)
        with self.assertRaises(PermissionDenied):
            set_calendar_override(self.version.pk, user=importer, day='2027-01-01', is_working_day=True, reason='No')
        with self.assertRaises(PermissionDenied):
            publish_calendar_version(self.version.pk, user=importer)


@skipUnless(connection.vendor == 'postgresql', 'PostgreSQL guards required')
@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class CalendarDayGuardTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='calendar_day_guard', password=None)
        self.version = create_version(self.admin)
        load(self.version, self.admin)
        self.override = set_calendar_override(self.version.pk, user=self.admin, day='2027-01-01', is_working_day=True, reason='Manual')

    def rejected(self, operation):
        with self.assertRaises(IntegrityError), transaction.atomic():
            operation()

    def test_draft_direct_writes_and_mode_changes_blocked(self):
        batch = self.version.holiday_batches.get()
        self.rejected(lambda: CalendarImportBatch.objects.filter(pk=batch.pk).update(active=False))
        self.rejected(lambda: batch.holidays.update(description='Bad'))
        self.rejected(lambda: CalendarOverride.objects.filter(pk=self.override.pk).update(reason='Bad'))
        self.rejected(lambda: CalendarVersion.objects.filter(pk=self.version.pk).update(holiday_mode='none'))
        self.rejected(lambda: CalendarVersion.objects.filter(pk=self.version.pk).update(timezone='Asia/Tehran'))

    def test_published_children_immutable(self):
        batch = self.version.holiday_batches.get()
        holiday = batch.holidays.first()
        publish_calendar_version(self.version.pk, user=self.admin)
        self.rejected(lambda: batch.holidays.all().delete())
        self.rejected(lambda: CalendarImportBatch.objects.filter(pk=batch.pk).delete())
        self.rejected(lambda: CalendarOverride.objects.filter(pk=self.override.pk).delete())
        holiday.description = 'Bad'
        self.rejected(lambda: CalendarHoliday.objects.bulk_update([holiday], ['description']))
        self.rejected(lambda: CalendarHoliday.objects.bulk_create([CalendarHoliday(
            batch=batch, date='2027-01-04', is_working_day=False, description='Bad')]))
        def raw():
            with connection.cursor() as cursor:
                cursor.execute('UPDATE workflow_calendaroverride SET reason=%s WHERE id=%s', ['bad', self.override.pk])
        self.rejected(raw)
        self.override.refresh_from_db()
        self.assertEqual(self.override.reason, 'Manual')


@skipUnless(connection.vendor == 'postgresql', 'PostgreSQL locking and DDL required')
@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class CalendarDayConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='calendar_day_race', password=None)
        self.version = create_version(self.admin)
        load(self.version, self.admin)

    def test_override_and_publish_race(self):
        barrier = Barrier(2, timeout=10)
        user_id, pk = self.admin.pk, self.version.pk
        def worker(publish):
            close_old_connections()
            try:
                with connections['default'].cursor() as cursor:
                    cursor.execute("SET lock_timeout = '10s'")
                user = get_user_model().objects.get(pk=user_id)
                barrier.wait()
                if publish:
                    return publish_calendar_version(pk, user=user).status
                try:
                    set_calendar_override(pk, user=user, day='2027-01-01', is_working_day=True, reason='Race')
                    return 'written'
                except ValidationError:
                    return 'rejected'
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            p, e = pool.submit(worker, True), pool.submit(worker, False)
            self.assertEqual(p.result(timeout=30), 'published')
            edited = e.result(timeout=30)
        self.version.refresh_from_db()
        self.assertEqual(self.version.status, 'published')
        self.assertEqual(self.version.day_overrides.exists(), edited == 'written')

    def test_guard_roundtrip_preserves_old_guards(self):
        migration = import_module('workflow.migrations.0015_calendar_day_data')
        publish_calendar_version(self.version.pk, user=self.admin)
        before = list(CalendarImportBatch.objects.values())
        def installed(name):
            with connection.cursor() as cursor:
                cursor.execute("SELECT count(*) FROM pg_trigger WHERE tgname=%s AND NOT tgisinternal AND tgenabled IN ('O','A')", [name])
                return cursor.fetchone()[0]
        self.assertEqual(installed('wf_cal_data_guard'), 4)
        self.assertEqual(installed('wf_cal_registry_guard'), 2)
        self.assertEqual(installed('wf_sched_guard'), 9)
        with connection.schema_editor(atomic=True) as editor:
            migration.uninstall(None, editor)
            self.assertEqual(installed('wf_cal_data_guard'), 0)
            self.assertEqual(installed('wf_cal_registry_guard'), 2)
            self.assertEqual(installed('wf_sched_guard'), 9)
            migration.install(None, editor)
            self.assertEqual(installed('wf_cal_data_guard'), 4)
        self.assertEqual(list(CalendarImportBatch.objects.values()), before)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.version.holiday_batches.update(active=False)

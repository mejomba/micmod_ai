"""Focused owner-run checks on the migrated, isolated PostgreSQL test database."""
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TransactionTestCase, override_settings

from order.forecast_service import recalculate
from order.models import Order
from order.scheduling_bootstrap import DATA, reviewed_imports
from order.scheduling_seed import seed_policy
from workflow.models import WorkFlow
from workflow.scheduling import calendar_days
from workflow.scheduling.calendar_models import (
    CalendarDefinition, CalendarHoliday, CalendarImportBatch, CalendarVersion,
)
from workflow.scheduling.calendar_provisioning import provision_calendars
from workflow.scheduling.calendars import publish_calendar_version
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh, WorkflowSchedulePolicy
from workflow.scheduling.policies import select_policy


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingBootstrapTests(TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.user = get_user_model().objects.create_superuser(username='bootstrap_qa', password=None)

    def bootstrap(self, **flags):
        stdout = StringIO()
        call_command('bootstrap_workflow_scheduling', username=self.user.username, stdout=stdout, **flags)
        return stdout.getvalue()

    def counts(self):
        return tuple(model.objects.count() for model in (
            CalendarDefinition, CalendarVersion, CalendarImportBatch, CalendarHoliday,
            WorkflowSchedulePolicy, WorkflowForecast, WorkflowForecastRefresh,
        ))

    def test_empty_plan_is_read_only_even_with_publish(self):
        for flags in ({}, {'publish': True}):
            output = self.bootstrap(**flags)
            self.assertIn('Plan only', output)
            self.assertIn('5 definitions, 5 versions, 8 imports, 213 holiday rows, 2 policies', output)
            self.assertIn('2026-03-21..2028-03-19 complete', output)
            self.assertIn('coverage=not_required', output)
            self.assertEqual(self.counts(), (0, 0, 0, 0, 0, 0, 0))

    def test_complete_installation_and_both_audits(self):
        output = self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (5, 5, 8, 213, 2, 0, 0))
        self.assertEqual(CalendarVersion.objects.filter(status='published', version=1).count(), 5)
        self.assertEqual(output.count('Scheduling deployment checks passed'), 2)
        self.assertIn('Coverage eligible=', output)
        self.assertIn('Pending jobs: 0', output)
        self.assertIn('Policy order v1 published', output)
        self.assertIn('Policy packing v1 published', output)
        for family in ('order', 'packing'):
            policy = select_policy(family, 'central-arrival')
            self.assertEqual(policy.version, 1)
            self.assertEqual(policy.calendars.filter(central_calendar_version__isnull=False).count(), 5)
            self.assertEqual(policy.unknown_policies['packing_origin'], {'mode': 'USE_DEFAULT', 'value': 'CHN'})
            expected = {'draft': 'china_working', 'handover': 'china_working', 'shipping': 'calendar',
                        'declaration': 'customs_working', 'clearance': 'customs_working', 'warehouse': 'working'}
            for stage, calendar in expected.items():
                timing = policy.stage_timings.get(workflow_key='packing', stage_key=stage)
                self.assertEqual(timing.calendar.code, calendar)
            handover = policy.stage_timings.get(workflow_key='packing', stage_key='handover')
            self.assertEqual(handover.rules.filter(effect_json__operation='set_duration').count(), 4)
            self.assertEqual(handover.rules.get(effect_json__operation='set_calendar').effect_json['calendar'],
                             'hong_kong_working')
        order = select_policy('order', 'central-arrival')
        self.assertEqual(order.unknown_policies['supplier_country'], {'mode': 'USE_DEFAULT', 'value': 'CHN'})
        self.assertEqual(order.stage_timings.get(stage_key='supplier_approval').calendar.code, 'china_working')
        for code, count in [('china_working', 73), ('hong_kong_working', 34), ('iran_working', 53),
                            ('customs_working', 53), ('continuous', 0)]:
            self.assertEqual(CalendarHoliday.objects.filter(batch__version__definition__code=code).count(), count)

    def test_draft_only_then_publish_without_duplicates(self):
        output = self.bootstrap(apply=True)
        self.assertIn('Linking requires published calendars', output)
        self.assertEqual(self.counts(), (5, 5, 8, 213, 2, 0, 0))
        self.assertEqual(CalendarVersion.objects.filter(status='draft').count(), 5)
        self.assertEqual(WorkflowSchedulePolicy.objects.filter(status='draft').count(), 2)
        self.assertFalse(select_policy('order', 'central-arrival'))
        self.bootstrap(apply=True)
        self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (5, 5, 8, 213, 2, 0, 0))
        self.assertEqual(WorkflowSchedulePolicy.objects.filter(status='published').count(), 2)

    def test_identical_published_configuration_and_forecast_are_reused(self):
        self.bootstrap(apply=True, publish=True)
        order = Order.objects.create(quantity=10, transportation_method='air', production_lead_time=0)
        WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(Order), object_id=order.pk,
                                wf_status=3, current_state_name='تایید بازرگانی', to_user=self.user)
        row, _ = recalculate('order', order.pk)
        self.assertEqual(row.forecast_status, 'provisional')
        before = (self.counts(), list(WorkflowSchedulePolicy.objects.values()),
                  list(CalendarVersion.objects.values()), list(CalendarImportBatch.objects.values()),
                  list(WorkflowForecast.objects.values()), list(Order._base_manager.filter(pk=order.pk).values()))
        self.bootstrap(apply=True, publish=True)
        self.assertEqual(before, (self.counts(), list(WorkflowSchedulePolicy.objects.values()),
                                  list(CalendarVersion.objects.values()), list(CalendarImportBatch.objects.values()),
                                  list(WorkflowForecast.objects.values()), list(Order._base_manager.filter(pk=order.pk).values())))

    def copy_reviewed_files(self, directory):
        canonical = {}
        for path in DATA.glob('*.csv'):
            payload = path.read_bytes().replace(b'\r\n', b'\n')
            (directory / path.name).write_bytes(payload)
            canonical[path.name] = payload
        return canonical

    def test_lf_and_crlf_use_identical_imports_and_reuse_stored_digests(self):
        with TemporaryDirectory() as directory:
            files = Path(directory)
            canonical = self.copy_reviewed_files(files)
            with patch('order.scheduling_bootstrap.DATA', files):
                reviewed = reviewed_imports()
                for name, payload in canonical.items():
                    (files / name).write_bytes(payload.replace(b'\n', b'\r\n'))
                self.assertEqual(reviewed_imports(), reviewed)
                with patch.object(calendar_days, 'apply_holiday_import',
                                  wraps=calendar_days.apply_holiday_import) as apply:
                    self.bootstrap(apply=True)
                self.assertEqual(apply.call_count, 8)
                for call in apply.call_args_list:
                    self.assertIn(call.kwargs['payload'], canonical.values())
                batches = CalendarImportBatch.objects.order_by('pk').values_list('pk', 'digest')
                before = list(batches)
                for name, payload in canonical.items():
                    (files / name).write_bytes(payload)
                self.bootstrap(apply=True, publish=True)
                self.assertEqual(list(batches.all()), before)
                self.assertEqual(self.counts(), (5, 5, 8, 213, 2, 0, 0))

    def test_modified_reviewed_content_is_rejected_before_writes(self):
        with TemporaryDirectory() as directory:
            files = Path(directory)
            self.copy_reviewed_files(files)
            china = files / 'china_2026.csv'
            edited = china.read_bytes().replace(b'New Year', b'Changed', 1)
            china.write_bytes(edited.replace(b'\n', b'\r\n'))
            with patch('order.scheduling_bootstrap.DATA', files):
                with self.assertRaisesMessage(CommandError, 'china_2026.csv differs from the reviewed file'):
                    self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (0, 0, 0, 0, 0, 0, 0))

    def test_partial_registry_import_and_policy_resume(self):
        provision_calendars(user=self.user, apply=True)
        version = CalendarVersion.objects.get(definition__code='china_working')
        opts, _ = next(iter(reviewed_imports()['china_working'].values()))
        preview = calendar_days.preview_holiday_import(version.pk, user=self.user, **opts)
        batch = calendar_days.apply_holiday_import(version.pk, user=self.user, preview_token=preview['token'], **opts)
        policy, _ = seed_policy('order', user=self.user)
        self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (5, 5, 8, 213, 2, 0, 0))
        self.assertEqual(select_policy('order', 'central-arrival').pk, policy.pk)
        self.assertTrue(CalendarImportBatch.objects.filter(pk=batch['batch_id'], active=True).exists())

    def test_legacy_published_policy_blocks_install(self):
        policy, _ = seed_policy('order', user=self.user, publish=True)
        with self.assertRaisesMessage(CommandError, 'legacy or inactive'):
            self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (0, 0, 0, 0, 1, 0, 0))
        self.assertEqual(select_policy('order', 'central-arrival').pk, policy.pk)

    def test_custom_rule_blocks_publication_and_rolls_back_calendar_writes(self):
        policy, _ = seed_policy('order', user=self.user)
        rule = policy.stage_timings.get(stage_key='handover').rules.get(name='handover-air')
        rule.effect_json = {'operation': 'set_duration', 'value': 9}
        rule.save(update_fields=['effect_json'])
        with self.assertRaisesMessage(CommandError, 'packing.handover'):
            self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (0, 0, 0, 0, 1, 0, 0))
        rule.refresh_from_db()
        self.assertEqual(rule.effect_json['value'], 9)

    def test_conflicting_import_is_never_replaced(self):
        provision_calendars(user=self.user, apply=True)
        version = CalendarVersion.objects.get(definition__code='china_working')
        opts, _ = next(iter(reviewed_imports()['china_working'].values()))
        opts = dict(opts, payload=b'date,is_working_day,description\n2026-01-01,false,Other\n')
        preview = calendar_days.preview_holiday_import(version.pk, user=self.user, **opts)
        calendar_days.apply_holiday_import(version.pk, user=self.user, preview_token=preview['token'], **opts)
        with self.assertRaisesMessage(CommandError, 'incompatible import'):
            self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (4, 4, 1, 1, 0, 0, 0))

    def test_existing_override_is_never_replaced(self):
        self.bootstrap(apply=True)
        version = CalendarVersion.objects.get(definition__code='iran_working')
        calendar_days.set_calendar_override(version.pk, user=self.user, day='2027-01-03',
                                            is_working_day=False, reason='Company closure')
        with self.assertRaisesMessage(CommandError, 'manual overrides'):
            self.bootstrap(apply=True, publish=True)
        self.assertEqual(version.day_overrides.count(), 1)
        self.assertFalse(CalendarVersion.objects.filter(status='published').exists())

    def test_unknown_inactive_and_unprivileged_users_are_rejected(self):
        with self.assertRaisesMessage(CommandError, 'active scheduling user'):
            call_command('bootstrap_workflow_scheduling', username='missing', apply=True, publish=True)
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])
        with self.assertRaisesMessage(CommandError, 'active scheduling user'):
            self.bootstrap(apply=True)
        self.user = get_user_model().objects.create_user(username='limited_qa', password=None)
        self.user.user_permissions.add(*Permission.objects.filter(content_type__app_label='workflow')
                                       .exclude(codename__startswith='publish_'))
        with self.assertRaisesMessage(CommandError, 'publish_schedule_policy'):
            self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (0, 0, 0, 0, 0, 0, 0))

    def test_published_calendars_allow_linked_drafts_without_publishing_policies(self):
        self.bootstrap(apply=True)
        for version in CalendarVersion.objects.all():
            publish_calendar_version(version.pk, user=self.user)
        self.bootstrap(apply=True)
        for policy in WorkflowSchedulePolicy.objects.all():
            self.assertEqual(policy.status, 'draft')
            self.assertEqual(policy.calendars.filter(central_calendar_version__isnull=False).count(), 5)
        self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (5, 5, 8, 213, 2, 0, 0))

    def test_failed_deployment_audit_rolls_back_initialization(self):
        with patch('order.management.commands.bootstrap_workflow_scheduling.call_command',
                   side_effect=CommandError('Guard check failed')):
            with self.assertRaisesMessage(CommandError, 'before commit'):
                self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (0, 0, 0, 0, 0, 0, 0))

    def test_second_publication_failure_rolls_back_entire_installation(self):
        from workflow.scheduling.scheduler import publish_configured_policy

        def publish(pk, *, user):
            policy = publish_configured_policy(pk, user=user)
            if policy.workflow_key == 'packing':
                raise ValidationError('Simulated second publication failure')
            return policy

        with patch('order.scheduling_bootstrap.publish_configured_policy', side_effect=publish):
            with self.assertRaisesMessage(CommandError, 'second publication failure'):
                self.bootstrap(apply=True, publish=True)
        self.assertEqual(self.counts(), (0, 0, 0, 0, 0, 0, 0))

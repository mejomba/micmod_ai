from datetime import date
from contextlib import redirect_stdout
from io import StringIO
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from order.forecast_service import recalculate
from order.models import Order, GIO, GIOItem, Packing
from order.scheduling_queue import enqueue, drain, sweep_candidates
from order.tasks import daily_workflow_forecasts, drain_workflow_forecasts
from order.scheduling_seed import seed_policy
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from workflow.scheduling.policies import clone_policy
from workflow.scheduling.scheduler import publish_configured_policy


class ForecastHistoryTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(username='forecast_history_admin', password=None)
        self.policy, _ = seed_policy('order', user=self.user, publish=True)
        self.order = Order.objects.create(quantity=1000, production_lead_time=0, transportation_method='air')
        self.ct = ContentType.objects.get_for_model(Order)
        WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk, state='تایید مدیر فروش',
                                current_state_name='تایید بازرگانی', wf_status=3, to_user=self.user)

    def records(self):
        return WorkflowForecast.objects.filter(content_type=self.ct, object_id=self.order.pk,
            target_stage='packing.warehouse', target_event='exit').order_by('revision')

    def test_first_order_number_without_missing_order_message(self):
        # Remove existing numbers without deleting the fixture or its workflow.
        Order.objects.all().update(number=None)
        output = StringIO()
        with redirect_stdout(output):
            first = Order.objects.create(quantity=1, transportation_method='air')
            second = Order.objects.create(quantity=1, transportation_method='air')
        self.assertEqual(first.number, 1)
        self.assertEqual(second.number, 2)
        self.assertNotIn('Order matching query does not exist', output.getvalue())

    def test_initial_and_idempotent_history(self):
        first, changed = recalculate('order', self.order.pk, reason='backfill')
        self.assertTrue(changed)
        self.assertTrue(first.initial_is_backfill)
        self.assertIsNotNone(first.initial_estimated_at)
        self.assertTrue(first.steps.exists())
        self.assertTrue(first.anchors.exists())
        second, changed = recalculate('order', self.order.pk)
        self.assertFalse(changed)
        self.assertEqual(first.pk, second.pk)
        Order.objects.filter(pk=self.order.pk).update(production_lead_time=10)
        third, changed = recalculate('order', self.order.pk)
        self.assertTrue(changed)
        self.assertEqual(third.initial_estimated_at, first.initial_estimated_at)
        self.assertEqual(third.revision, 2)
        self.assertEqual(self.records().filter(is_current=True).count(), 1)
        first.refresh_from_db()
        self.assertFalse(first.is_current)
        self.assertIsNotNone(third.policy_snapshot['calendars'])
        self.order.refresh_from_db()
        self.assertIsNone(self.order.trade_commitment_date)

    def test_cancelled_and_dry_run(self):
        result, changed = recalculate('order', self.order.pk, dry_run=True)
        self.assertFalse(changed)
        self.assertIsNotNone(result['complete_arrival'])
        self.assertFalse(self.records().exists())
        first, _ = recalculate('order', self.order.pk, reason='trade_entry')
        self.assertFalse(first.initial_is_backfill)
        Order.objects.filter(pk=self.order.pk).update(sales_admin_cancel=True)
        row, _ = recalculate('order', self.order.pk)
        self.assertEqual(row.forecast_status, 'cancelled')
        self.assertIsNone(row.effective_estimated_at)
        self.assertEqual(row.initial_estimated_at, first.initial_estimated_at)

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_auto_scope_excludes_pretrade_until_transition(self):
        with self.captureOnCommitCallbacks(execute=True):
            order = Order.objects.create(quantity=20, transportation_method='air')
            WorkFlow.objects.create(content_type=self.ct, object_id=order.pk,
                                    current_state_name='تایید مدیر فروش', wf_status=3, to_user=self.user)
        self.assertFalse(WorkflowForecastRefresh.objects.exists())
        self.assertEqual(recalculate('order', order.pk), (None, False))
        self.assertIn(order.pk, sweep_candidates('order', automatic=False))
        self.assertEqual(daily_workflow_forecasts(), {'candidates': 1})
        self.assertEqual(WorkflowForecastRefresh.objects.get().object_id, self.order.pk)
        with self.captureOnCommitCallbacks(execute=True):
            WorkFlow.objects.create(content_type=self.ct, object_id=order.pk,
                                    state='تایید مدیر فروش', current_state_name='تایید بازرگانی',
                                    wf_status=3, to_user=self.user)
        self.assertEqual(WorkflowForecastRefresh.objects.get(object_id=order.pk).reason, 'trade_entry')
        self.assertIn(order.pk, sweep_candidates('order'))

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_return_to_pretrade_reconciles_previous_forecast(self):
        first, _ = recalculate('order', self.order.pk)
        with self.captureOnCommitCallbacks(execute=True):
            WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk,
                                    state='تایید بازرگانی', current_state_name='تایید مدیر فروش',
                                    wf_status=2, to_user=self.user)
        self.assertEqual(WorkflowForecastRefresh.objects.get().reason, 'workflow_transition')
        self.assertIn(self.order.pk, sweep_candidates('order'))
        self.assertEqual(drain(1)['changed'], 1)
        current = self.records().get(is_current=True)
        self.assertEqual(current.forecast_status, 'incomplete')
        self.assertEqual(current.initial_estimated_at, first.initial_estimated_at)
        self.assertIsNone(current.effective_estimated_at)

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_automatic_stage_visibility_and_packing_scope(self):
        with self.captureOnCommitCallbacks(execute=True):
            order = Order.objects.create(quantity=10, transportation_method='air')
            WorkFlow.objects.create(content_type=self.ct, object_id=order.pk,
                                    state='تایید مدیر فروش', current_state_name='unknown',
                                    wf_status=3, to_user=self.user)
            packing = Packing.objects.create(shipment_type='air')
        self.assertEqual(list(sweep_candidates('packing')), [packing.pk])
        self.assertEqual(WorkflowForecastRefresh.objects.get().workflow_key, 'packing')
        self.assertEqual(daily_workflow_forecasts(), {'candidates': 2})
        self.assertFalse(WorkflowForecastRefresh.objects.filter(workflow_key='order', object_id=order.pk).exists())
        self.assertEqual(WorkflowForecastRefresh.objects.count(), 2)

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_daily_respects_legacy_stage_reassignment_and_deletion(self):
        WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk,
                                state='تایید بازرگانی', current_state_name='',
                                wf_status=3, to_user=self.user)
        WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk,
                                current_state_name='unknown', wf_status=4, to_user=self.user)
        self.assertIn(self.order.pk, sweep_candidates('order'))
        Order.objects.filter(pk=self.order.pk).update(is_deleted=True)
        self.assertNotIn(self.order.pk, sweep_candidates('order'))

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_drain_limit_is_forwarded_to_shared_queue(self):
        with patch('order.tasks.drain') as process:
            drain_workflow_forecasts(limit=10)
        process.assert_called_once_with(10)

    def test_database_beat_reloads_bounded_schedule(self):
        from celery.schedules import schedule
        from django_celery_beat.schedulers import ModelEntry
        from _keenthemes import celery_app

        name = 'workflow-forecast-drain'
        entry = dict(task='order.scheduling.drain', schedule=schedule(60), kwargs={'limit': 10})
        first = ModelEntry.from_entry(name, app=celery_app, **entry)
        self.assertEqual(first.kwargs, {'limit': 10})
        self.assertEqual(first.model.interval.every, 60)
        first.model.kwargs = '{}'
        first.model.save()
        restarted = ModelEntry.from_entry(name, app=celery_app, **entry)
        self.assertEqual(restarted.model.pk, first.model.pk)
        self.assertEqual(restarted.kwargs, {'limit': 10})

    def test_queue_coalescing_and_retry(self):
        enqueue('order', self.order.pk, 'trade_entry')
        enqueue('order', self.order.pk, 'order_changed')
        self.assertEqual(WorkflowForecastRefresh.objects.count(), 1)
        self.assertEqual(WorkflowForecastRefresh.objects.get().reason, 'trade_entry')
        with self.assertLogs('order.scheduling_queue', level='ERROR') as captured:
            with patch('order.scheduling_queue.recalculate', side_effect=RuntimeError('test failure')):
                self.assertEqual(drain(1)['failed'], 1)
        self.assertEqual(len(captured.records), 1)
        self.assertIn('Forecast refresh failed: order/%s' % self.order.pk, captured.output[0])
        self.assertIn('RuntimeError: test failure', captured.output[0])
        job = WorkflowForecastRefresh.objects.get()
        self.assertEqual(job.attempts, 1)
        self.assertIn('test failure', job.last_error)
        WorkflowForecastRefresh.objects.update(available_at=timezone.now())
        self.assertEqual(drain(1)['changed'], 1)
        self.assertFalse(WorkflowForecastRefresh.objects.exists())

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_events_after_commit_and_rollback(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.order.production_lead_time = 9
            self.order.save()
            self.assertFalse(WorkflowForecastRefresh.objects.exists())
        self.assertTrue(WorkflowForecastRefresh.objects.filter(workflow_key='order', object_id=self.order.pk).exists())
        WorkflowForecastRefresh.objects.all().delete()
        with self.captureOnCommitCallbacks(execute=True):
            try:
                with transaction.atomic():
                    self.order.production_lead_time = 11
                    self.order.save()
                    raise RuntimeError('rollback')
            except RuntimeError:
                pass
        self.assertFalse(WorkflowForecastRefresh.objects.exists())

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_reassignment_and_description_do_not_enqueue(self):
        with self.captureOnCommitCallbacks(execute=True):
            WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk, state='تایید بازرگانی',
                                    current_state_name='تایید بازرگانی', wf_status=4, to_user=self.user)
        self.assertFalse(WorkflowForecastRefresh.objects.exists())

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_gio_removal_refreshes_old_order(self):
        gio = GIO.objects.create(gio_date=date.today(), manual_weight_kg=Decimal('12000'))
        row = GIOItem.objects.create(gio=gio, order=self.order, quantity=5)
        with self.captureOnCommitCallbacks(execute=True):
            row.is_deleted = True
            row.save()
        self.assertTrue(WorkflowForecastRefresh.objects.filter(workflow_key='order', object_id=self.order.pk).exists())

    def test_policy_upgrade_is_explicit_and_preserves_initial(self):
        first, _ = recalculate('order', self.order.pk, reason='backfill')
        draft = clone_policy(self.policy.pk, user=self.user)
        timing = draft.stage_timings.get(workflow_key='order', stage_key='trade_approval')
        timing.default_duration += 1
        timing.save(update_fields=['default_duration'])
        publish_configured_policy(draft.pk, user=self.user)
        pinned, changed = recalculate('order', self.order.pk)
        self.assertFalse(changed)
        self.assertEqual(pinned.policy_id, self.policy.pk)
        newer, changed = recalculate('order', self.order.pk, latest_policy=True)
        self.assertTrue(changed)
        self.assertEqual(newer.policy_id, draft.pk)
        self.assertEqual(newer.initial_estimated_at, first.initial_estimated_at)
        self.assertEqual(self.records().count(), 2)

    @override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=True)
    def test_unrelated_workflow_description_does_not_enqueue(self):
        event = WorkFlow.objects.filter(content_type=self.ct, object_id=self.order.pk).first()
        with self.captureOnCommitCallbacks(execute=True):
            event.wf_description = 'unrelated'
            event.save()
        self.assertFalse(WorkflowForecastRefresh.objects.exists())

    def test_command_preview_does_not_write(self):
        call_command('recalculate_workflow_forecasts', order_id=[self.order.pk], dry_run=True)
        self.assertFalse(self.records().exists())

"""Owner-run checks on a dedicated PostgreSQL test database only."""
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from order.forecast_service import recalculate
from order.models import (
    GIO, GIOItem, Order, Packing, PackingItem, PackingSepidarTransfer, PackingSepidarTransferItem,
)
from order.scheduling_rules import TARGET
from order.scheduling_seed import seed_policy
from workflow.models import WorkFlow
from workflow.scheduling.calendars import publish_calendar_version
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from workflow.scheduling.policy_calendars import attach_central_calendar
from workflow.scheduling.policies import clone_policy
from workflow.scheduling.scheduler import publish_configured_policy
from workflow.test_calendar_days import create_version, load


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class OrderCoverageTests(TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.user = get_user_model().objects.create_superuser(username='coverage_qa', password=None)
        self.policy, _ = seed_policy('order', user=self.user, publish=True)
        seed_policy('packing', user=self.user, publish=True)
        self.ct = ContentType.objects.get_for_model(Order)

    def order(self, stage='تایید بازرگانی', **fields):
        defaults = dict(quantity=10, transportation_method='air', production_lead_time=0)
        order = Order.objects.create(**{**defaults, **fields})
        if stage:
            WorkFlow.objects.create(content_type=self.ct, object_id=order.pk, wf_status=3,
                                    current_state_name=stage, to_user=self.user)
        return order

    def packed(self, order, declared=True):
        gio = GIO.objects.create(gio_date=timezone.localdate(), manual_weight_kg=10)
        GIOItem.objects.create(order=order, gio=gio, quantity=10)
        packing = Packing.objects.create(
            shipment_type='air', estimated_arrive_to_wh_date=timezone.localdate() if declared else None,
        )
        return PackingItem.objects.create(packing=packing, order=order, quantity=10)

    def audit(self, **options):
        output = StringIO()
        call_command('audit_workflow_scheduling', stdout=output, **options)
        return output.getvalue()

    def report(self):
        return self.audit(order_coverage=True)

    def test_default_and_opt_in_preserve_deployment_checks(self):
        default = self.audit()
        self.assertIn('Guard tables checked: 9', default)
        self.assertIn('Pending jobs: 0; retrying: 0; delayed: 0', default)
        self.assertIn('Current forecasts: 0', default)
        self.assertNotIn('Order coverage', default)
        self.assertTrue(self.report().startswith(default))
        with transaction.atomic(), self.assertRaisesMessage(CommandError, 'standalone PostgreSQL'):
            self.report()

    def test_policy_error_redacted_and_missing_content_type_fails_closed(self):
        output, errors = StringIO(), StringIO()
        with patch('order.management.commands.audit_workflow_scheduling.compile_policy',
                   side_effect=ValueError('private_fixture')):
            with self.assertRaisesMessage(CommandError, 'Scheduling deployment checks failed'):
                call_command('audit_workflow_scheduling', order_coverage=True, stdout=output, stderr=errors)
        self.assertIn('Order coverage', output.getvalue())
        self.assertNotIn('private_fixture', output.getvalue() + errors.getvalue())
        with patch.object(ContentType.objects, 'get', side_effect=ContentType.DoesNotExist):
            with self.assertRaisesMessage(CommandError, 'Order content type is missing'):
                self.report()

    def test_lifecycle_and_missing_inputs_reconcile(self):
        self.order(is_deleted=True, cancel=True, is_over=True)
        self.order(cancel=True, is_over=True)
        self.order(sales_admin_cancel=True)
        self.order(is_over=True)
        self.order(stage='مرحله نهایی')
        self.order(is_bazar=True)
        self.order(is_wh=True)
        self.order(stage=None)
        self.order(stage='unknown')
        self.order(quantity=0)
        self.order(transportation_method=None, production_lead_time=None)
        self.order()
        output = self.report()
        self.assertIn('Inventory total=12 deleted=1 cancelled=2 closed=2 active=7', output)
        self.assertIn('Active total=7 trade=5 warehouse_or_bazaar=2 unknown_workflow=2 '
                      'received=0 eligible=3', output)
        self.assertIn('Coverage eligible=3 missing=3', output)
        self.assertIn('incomplete_inputs=2 missing_quantity=1 missing_transport=1 missing_lead_time=1', output)
        self.assertIn('required=18 present=0 missing=18 orders_missing_any=3', output)

    def test_arrival_scope_status_and_milestones(self):
        missing = self.order()
        WorkflowForecast.objects.create(
            content_type=self.ct, object_id=missing.pk, policy=self.policy, policy_version=self.policy.version,
            target_stage=TARGET, target_event='entry', source_stage='order.trade_approval', as_of=timezone.now(),
        )
        incomplete = self.order(quantity=0)
        provisional = self.order()
        declared = self.order()
        self.packed(declared)
        calculated = self.order()
        self.packed(calculated, declared=False)
        for order in (incomplete, provisional, declared, calculated):
            recalculate('order', order.pk)
        output = self.report()
        self.assertIn('Coverage eligible=5 missing=1 contradictory=0 incomplete=1 stale=0 pending=0 '
                      'provisional=1 unverifiable=0 verified_current=2', output)
        self.assertIn('stored_arrival=4 complete_dated=3', output)
        self.assertIn('verified_calculated=1 verified_declared=1', output)
        self.assertIn('required=30 present=24 missing=6 orders_missing_any=1', output)
        self.assertIn('full_packing_readiness=1', output)

    def test_pending_independent_of_stale_and_time_only_evidence(self):
        pending, changed, uncertain, past = [self.order() for _ in range(4)]
        self.packed(pending)
        self.packed(changed)
        self.packed(uncertain)
        item = self.packed(past)
        item.packing.estimated_arrive_to_wh_date = timezone.localdate() - timedelta(days=1)
        item.packing.save()
        for order in (pending, changed, uncertain, past):
            recalculate('order', order.pk)
        for order in (pending, changed):
            WorkflowForecastRefresh.objects.create(workflow_key='order', object_id=order.pk)
        Order.objects.filter(pk=changed.pk).update(transportation_method='road')
        Order.objects.filter(pk=uncertain.pk).update(last_update_date=timezone.now())
        output = self.report()
        self.assertIn('stale=1 pending=1 provisional=0 unverifiable=1 verified_current=1', output)
        self.assertIn('pending=2 confirmed_stale=1 unverifiable_freshness=1', output)
        self.assertIn('overdue=1', output)

    def test_prior_pin_and_invalid_snapshot(self):
        order = self.order()
        self.packed(order)
        row, _ = recalculate('order', order.pk)
        draft = clone_policy(self.policy.pk, user=self.user)
        publish_configured_policy(draft.pk, user=self.user)
        self.assertIn('verified_current=1', self.report())
        row.refresh_from_db()
        self.assertEqual(row.policy_id, self.policy.pk)
        # A distinct synthetic revision with inconsistent version metadata.
        other = self.order()
        WorkflowForecast.objects.create(
            content_type=self.ct, object_id=other.pk, policy=self.policy, policy_version=draft.version,
            target_stage=TARGET, source_stage=row.source_stage, as_of=row.as_of,
            forecast_status=row.forecast_status, forecast_source=row.forecast_source,
            effective_estimated_at=row.effective_estimated_at, declared_at=row.declared_at,
            calculated_estimated_at=row.calculated_estimated_at, calculation_version=row.calculation_version,
            policy_snapshot=row.policy_snapshot, context_snapshot=row.context_snapshot,
        )
        self.assertIn('invalid_policy_pin=1', self.report())
        broken = self.order()
        WorkflowForecast.objects.create(
            content_type=self.ct, object_id=broken.pk, policy=self.policy, policy_version=self.policy.version,
            target_stage=TARGET, source_stage='order.trade_approval', forecast_status='actual',
            as_of=timezone.now(), actual_at=timezone.now(), effective_estimated_at=timezone.now(),
            forecast_source='actual',
        )
        self.assertIn('contradictory=1', self.report())

    def test_linked_calendar_warning_and_legacy_are_distinct(self):
        old = self.order()
        self.packed(old)
        recalculate('order', old.pk)
        draft = clone_policy(self.policy.pk, user=self.user)
        version = create_version(self.user, code='coverage_fixture')
        load(version, self.user, payload=b'date,is_working_day,description\n2000-01-01,false,Fixture\n',
             start_date='2000-01-01', end_date='2000-01-31')
        published = publish_calendar_version(version.pk, user=self.user)
        attach_central_calendar(draft.calendars.get(code='working').pk, published.pk, user=self.user)
        publish_configured_policy(draft.pk, user=self.user)
        linked = self.order()
        self.packed(linked, declared=False)
        row, _ = recalculate('order', linked.pk)
        self.assertEqual(row.forecast_status, 'provisional')
        output = self.report()
        self.assertIn('calendar_warnings=1 calendar_unknown=1 calendar_partial=0 legacy_calendar=1', output)
        self.assertIn('invalid_policy_pin=0', output)

    def test_packing_step_change_and_missing_weight(self):
        order = self.order()
        item = self.packed(order)
        recalculate('order', order.pk)
        WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(Packing),
                                object_id=item.packing_id, wf_status=3, current_state_name='حمل',
                                to_user=self.user)
        self.assertIn('confirmed_stale=1', self.report())
        other = self.order()
        gio = GIO.objects.create(gio_date=timezone.localdate())
        GIOItem.objects.create(order=other, gio=gio, quantity=10)
        self.assertIn('missing_weight=1', self.report())

    def test_actual_requires_central_receipt_and_matching_date(self):
        order = self.order()
        item = self.packed(order)
        transfer = PackingSepidarTransfer.objects.create(
            packing=item.packing, transfer_type='normal', source_stock_ref=91,
            destination_stock_ref=settings.SEPIDAR_CONST_DATA['central_wh_id'],
            status='success', receipt_id=123, sent_at=timezone.now(),
        )
        PackingSepidarTransferItem.objects.create(transfer=transfer, packing_item=item, item_ref=1, quantity=10)
        self.assertIn('Received review total=1 receipt_disagreement=1', self.report())
        recalculate('order', order.pk)
        self.assertIn('Received review total=1 receipt_disagreement=0', self.report())
        PackingSepidarTransfer.objects.filter(pk=transfer.pk).update(destination_stock_ref=91)
        output = self.report()
        self.assertIn('received=0 eligible=1', output)
        self.assertIn('contradictory=1', output)
        self.assertIn('receipt_disagreement=1', output)

    def test_queue_matrix_and_redaction(self):
        now = timezone.now()
        for index, order in enumerate([self.order() for _ in range(4)]):
            WorkflowForecastRefresh.objects.create(
                workflow_key='order', object_id=order.pk, attempts=index % 2, latest_policy=index == 3,
                available_at=now + timedelta(days=1 if index >= 2 else -1), last_error='private_fixture',
            )
        WorkflowForecastRefresh.objects.create(workflow_key='packing', object_id=999999)
        output = self.report()
        self.assertIn('Queue workflow=order total=4 ready_first=1 ready_retry=1 delayed_first=1 '
                      'delayed_retry=1 orphan=0 latest_policy=1', output)
        self.assertIn('Queue workflow=packing total=1 ready_first=1 ready_retry=0 delayed_first=0 '
                      'delayed_retry=0 orphan=1 latest_policy=0', output)
        self.assertNotIn('private_fixture', output)
        self.assertNotIn(self.user.username, output)

    def test_read_only_snapshot_no_effects_and_batch_scaling(self):
        order = self.order()
        self.packed(order)
        recalculate('order', order.pk)
        self.order()
        self.order()
        statements = []

        def observe(execute, sql, params, many, context):
            statements.append(sql)
            self.assertIn(sql.split()[0].upper(), {'SELECT', 'SET', 'SHOW'})
            return execute(sql, params, many, context)

        with patch.object(ContentType.objects, 'get_for_model', side_effect=AssertionError), \
                patch('order.forecast_service.recalculate', side_effect=AssertionError), \
                patch('order.scheduling_adapters.calculate', side_effect=AssertionError), \
                patch('order.scheduling_queue.enqueue', side_effect=AssertionError), \
                patch('socket.socket.connect', side_effect=AssertionError), \
                connection.execute_wrapper(observe):
            self.report()
            initial_count = len(statements)
            self.assertIn('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY', statements)
            self.assertFalse(any('FOR UPDATE' in sql.upper() for sql in statements))
            statements.clear()
            with patch('order.forecast_coverage.BATCH_SIZE', 2):
                self.report()
            self.assertLessEqual(len(statements) - initial_count, 11)

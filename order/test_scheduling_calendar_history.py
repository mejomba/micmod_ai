"""A1.3c end-to-end integration on the isolated Django/PostgreSQL test database."""
from copy import deepcopy
from datetime import date
from decimal import Decimal
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from order.forecast_service import recalculate
from order.models import Order, GIO, GIOItem, Packing, PackingItem, PackingSepidarTransfer, PackingSepidarTransferItem
from order.scheduling_adapters import forecast_order_arrival
from order.scheduling_rules import TARGET
from order.scheduling_seed import seed_policy
from order.shipment_milestones import FIRST_RECEIPT, FIRST_SHIPPING, SHIPPING_ENTRY, first_event_result
from workflow.models import WorkFlow
from workflow.scheduling.calendars import publish_calendar_version
from workflow.scheduling.coverage_values import calendar_versions
from workflow.scheduling.engine import SchedulingError
from workflow.scheduling.history_values import json_value
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from workflow.scheduling.policies import clone_policy
from workflow.scheduling.policy_calendars import attach_central_calendar
from workflow.scheduling.registry import registry
from workflow.scheduling.scheduler import Scheduler, compile_policy, publish_configured_policy
from workflow.test_calendar_days import create_version, load


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class CalendarHistoryTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(username='calendar_history_qa', password=None)
        self.policy, _ = seed_policy('order', user=self.user, publish=True)
        self.order = Order.objects.create(quantity=1000, production_lead_time=0, transportation_method='air')
        self.ct = ContentType.objects.get_for_model(Order)
        WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk, state='تایید مدیر فروش',
                                current_state_name='تایید بازرگانی', wf_status=3, to_user=self.user)
        self.draft = clone_policy(self.policy.pk, user=self.user)
        version = create_version(self.user, code='qa_history_coverage')
        # A synthetic complete but distant coverage range ensures contemporary
        # test forecasts have missing coverage regardless of today's year.
        load(version, self.user, payload=b'date,is_working_day,description\n2000-01-01,false,Fixture\n',
             start_date='2000-01-01', end_date='2000-01-31')
        self.version = publish_calendar_version(version.pk, user=self.user)
        self.local = attach_central_calendar(self.draft.calendars.get(code='working').pk,
                                             self.version.pk, user=self.user)
        self.versions = {'working': {'version_id': self.version.pk, 'version': self.version.version}}

    def current(self, target):
        return WorkflowForecast.objects.get(content_type=self.ct, object_id=self.order.pk,
            target_stage=target[0], target_event=target[1], is_current=True)

    def publish(self):
        return publish_configured_policy(self.draft.pk, user=self.user)

    def counts(self):
        return WorkflowForecast.objects.count(), WorkflowForecastRefresh.objects.count()

    def test_preview_explicit_version_map_and_read_only_bilingual(self):
        before = self.counts()
        reg = registry.by_key('order')
        self.assertEqual(calendar_versions(compile_policy(self.draft, reg)), self.versions)
        result = Scheduler().preview(self.order, policy=self.draft, target=TARGET,
                                     expected_calendar_versions=self.versions)
        self.assertTrue(result.coverage_warnings)
        with self.assertRaises(SchedulingError):
            Scheduler().preview(self.order, policy=self.draft, target=TARGET,
                                expected_calendar_versions={})
        self.client.force_login(self.user)
        for language, phrase in (('fa', 'پوشش تقویم مسیرهای محاسباتی ناقص یا نامشخص است'),
                                  ('en', 'Calendar coverage for calculated routes is partial or unknown')):
            self.client.cookies['portal_scheduling_language'] = language
            response = self.client.post(reverse('scheduling:preview', args=[self.draft.pk]),
                                        {'document_id': self.order.pk})
            self.assertEqual(response.status_code, 200)
            result = response.context['preview_result']
            self.assertIsNotNone(result['complete_arrival'])
            self.assertEqual(result['calendar_coverage']['versions'], self.versions)
            self.assertTrue(result['calendar_coverage']['warnings'])
            self.assertContains(response, phrase)
        self.assertEqual(self.counts(), before)
        self.order.refresh_from_db()
        self.assertIsNone(self.order.trade_commitment_date)

    def test_legacy_baseline_and_linked_receipt_milestones_are_append_only(self):
        first, _ = recalculate('order', self.order.pk, reason='backfill')
        old_snapshot = deepcopy(first.policy_snapshot)
        old_context = deepcopy(first.context_snapshot)
        old_fingerprint = first.fingerprint
        self.assertEqual(first.calculation_version, '2')
        self.assertNotIn('central_calendars', old_snapshot)
        self.assertNotIn('calendar_coverage', old_context['result'])
        self.publish()
        still, _ = recalculate('order', self.order.pk)
        self.assertEqual(still.pk, first.pk)
        row, changed = recalculate('order', self.order.pk, latest_policy=True)
        self.assertTrue(changed)
        self.assertEqual(row.calculation_version, '3')
        self.assertEqual(row.policy_id, self.draft.pk)
        self.assertEqual(row.initial_estimated_at, first.initial_estimated_at)
        self.assertEqual(row.policy_snapshot['central_calendars']['schema'], 1)
        self.assertEqual(row.policy_snapshot['central_calendars']['versions']['working'],
                         self.local.central_calendar_snapshot)
        info = row.context_snapshot['result']['calendar_coverage']
        self.assertEqual(info['versions'], self.versions)
        self.assertTrue(info['warnings'])
        self.assertEqual(row.forecast_status, 'provisional')
        steps = list(row.steps.all())
        warnings = [s for s in steps if s.calculation_details.get('calendar_coverage')]
        self.assertTrue(warnings)
        self.assertTrue(all(s.status in ('provisional', 'overdue') for s in warnings))
        self.assertTrue(any(c.get('central_calendar_versions') for s in steps for c in s.duration_components))
        receipt = self.current(FIRST_RECEIPT)
        self.assertEqual(receipt.policy_id, row.policy_id)
        self.assertEqual(receipt.context_snapshot['result']['calendar_coverage'], info)
        self.assertTrue(receipt.steps.exists())  # restored from persisted arrival snapshot
        for target in (FIRST_SHIPPING, SHIPPING_ENTRY, ('order.payment_gio', 'entry'),
                       ('order.first_packing_readiness', 'entry')):
            milestone = self.current(target)
            self.assertEqual(milestone.calculation_version, '3')
            self.assertTrue(milestone.context_snapshot['result']['calendar_coverage']['warnings'], target)
        first.refresh_from_db()
        self.assertFalse(first.is_current)
        self.assertEqual(first.policy_snapshot, old_snapshot)
        self.assertEqual(first.context_snapshot, old_context)
        self.assertEqual(first.fingerprint, old_fingerprint)
        again, _ = recalculate('order', self.order.pk)
        self.assertEqual(again.pk, row.pk)
        self.assertEqual(self.current(FIRST_RECEIPT).pk, receipt.pk)

        self.client.force_login(self.user)
        url = reverse('scheduling:history', args=['order', self.order.pk])
        self.client.cookies['portal_scheduling_language'] = 'en'
        before = self.counts()
        response = self.client.get(url, {'revision': row.revision})
        self.assertContains(response, 'Calendar coverage for calculated routes is partial or unknown')
        self.assertNotContains(self.client.get(url, {'revision': first.revision}),
                               'Calendar coverage for calculated routes is partial or unknown')
        self.assertEqual(self.counts(), before)

    def test_declared_then_actual_does_not_inherit_calculated_uncertainty(self):
        self.publish()
        gio = GIO.objects.create(gio_date=date.today(), manual_weight_kg=Decimal('1000'))
        GIOItem.objects.create(gio=gio, order=self.order, quantity=1000)
        packing = Packing.objects.create(shipment_type='air', estimated_arrive_to_wh_date=date.today())
        item = PackingItem.objects.create(packing=packing, order=self.order, quantity=1000)
        declared, _ = recalculate('order', self.order.pk)
        self.assertEqual(declared.forecast_source, 'declared')
        self.assertEqual(declared.forecast_status, 'declared')
        self.assertTrue(declared.context_snapshot['result']['calendar_coverage']['warnings'])
        transfer = PackingSepidarTransfer.objects.create(packing=packing, transfer_type='normal',
            source_stock_ref=91, destination_stock_ref=settings.SEPIDAR_CONST_DATA['central_wh_id'],
            status='success', receipt_id=123, sent_at=timezone.now())
        PackingSepidarTransferItem.objects.create(transfer=transfer, packing_item=item, item_ref=1, quantity=1000)
        actual, _ = recalculate('order', self.order.pk)
        self.assertEqual(actual.forecast_status, 'actual')
        self.assertEqual(actual.actual_at, transfer.sent_at)
        self.assertEqual(actual.initial_estimated_at, declared.initial_estimated_at)
        self.assertEqual(actual.context_snapshot['result']['calendar_coverage']['warnings'], [])
        self.assertFalse(actual.steps.exists())
        receipt = self.current(FIRST_RECEIPT)
        self.assertEqual(receipt.forecast_status, 'actual')
        self.assertEqual(receipt.context_snapshot['result']['calendar_coverage']['warnings'], [])
        previous, _ = recalculate('order', self.order.pk, latest_policy=True)
        self.assertEqual(previous.pk, actual.pk)

    def test_first_candidate_roundtrip_uses_saved_route_not_live_policy(self):
        result = forecast_order_arrival(self.order, policy=self.draft)
        live = first_event_result('first_receipt', result)
        saved = first_event_result('first_receipt', json_value(result))
        self.assertEqual(json_value(live), json_value(saved))
        self.assertTrue(saved['shipments'][0].details)
        self.assertTrue(saved['calendar_coverage']['warnings'])
        self.assertEqual(saved['calendar_coverage']['versions'], self.versions)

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
from order.forecast_coverage import report_order_coverage
from order.models import Order, GIO, GIOItem, Packing, PackingItem, PackingSepidarTransfer, PackingSepidarTransferItem
from order.scheduling_adapters import forecast_order_arrival, forecast_packing_arrival
from inquiry.models import Supplier
from order.scheduling_rules import TARGET
from order.scheduling_seed import seed_policy, configure_arrival_calendars
from order.shipment_milestones import FIRST_RECEIPT, FIRST_SHIPPING, SHIPPING_ENTRY, first_event_result
from workflow.models import WorkFlow
from workflow.scheduling.calendars import publish_calendar_version
from workflow.scheduling.calendar_provisioning import provision_calendars
from workflow.scheduling.calendar_models import CalendarVersion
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

    def prepare_legacy_draft(self):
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

    def publish_calendars(self):
        plan = provision_calendars(user=self.user, apply=True, include_hong_kong=True)
        versions = {}
        for row in plan:
            version = CalendarVersion.objects.get(pk=row['version_id'])
            if version.holiday_mode == 'official':
                load(version, self.user)
            versions[row['code']] = publish_calendar_version(version.pk, user=self.user).pk
        return versions

    def publish_pair(self, versions, *, provisional_origins=True):
        packing, _ = seed_policy('packing', user=self.user)
        policies = []
        for source in (self.policy, packing):
            draft = clone_policy(source.pk, user=self.user)
            configure_arrival_calendars(draft.pk, versions, user=self.user,
                                        provisional_origins=provisional_origins)
            policies.append(publish_configured_policy(draft.pk, user=self.user))
        return policies

    def test_conditional_calendar_map_and_virtual_origins(self):
        old, _ = recalculate('order', self.order.pk)
        self.assertEqual(old.policy_id, self.policy.pk)
        self.assertNotIn('packing_origin', old.context_snapshot['document'])

        versions = self.publish_calendars()
        order_draft, packing_draft = self.publish_pair(versions, provisional_origins=False)

        # Publication and configuration load their own locked instances.
        # Refresh the caller's objects before combining their fields with live rules.
        order_draft.refresh_from_db()
        packing_draft.refresh_from_db()
        for policy in (order_draft, packing_draft):
            self.assertEqual(policy.status, 'published')
            self.assertEqual(policy.unknown_policies['packing_origin'], {'mode': 'MARK_INCOMPLETE'})
        self.assertEqual(order_draft.unknown_policies['supplier_country'], {'mode': 'MARK_INCOMPLETE'})

        pinned, changed = recalculate('order', self.order.pk)
        self.assertFalse(changed)
        self.assertEqual(pinned.pk, old.pk)
        before_preview = self.counts()
        unknown, _ = recalculate('order', self.order.pk, latest_policy=True, dry_run=True)
        self.assertEqual(unknown['policy_id'], order_draft.pk)
        self.assertEqual(self.counts(), before_preview)
        self.assertEqual(unknown['status'], 'incomplete')
        self.assertIsNotNone(unknown['milestones']['trade_start']['complete_arrival'])
        self.assertIsNone(unknown['complete_arrival'])
        self.assertEqual(self.current((TARGET, 'exit')).pk, old.pk)
        upgraded, changed = recalculate('order', self.order.pk, latest_policy=True)
        self.assertTrue(changed)
        self.assertEqual(upgraded.policy_id, order_draft.pk)
        self.assertEqual(upgraded.policy_version, 2)
        self.assertEqual(upgraded.calculation_version, '3')
        self.assertEqual(upgraded.forecast_status, unknown['status'])
        self.assertEqual(upgraded.initial_estimated_at, old.initial_estimated_at)
        old.refresh_from_db()
        self.assertFalse(old.is_current)

        WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk,
                                current_state_name='تایید نهایی بازرگانی', wf_status=3, to_user=self.user)
        partial, _ = recalculate('order', self.order.pk, latest_policy=True, dry_run=True)
        self.assertIsNotNone(partial['milestones']['gio_stage_entry']['complete_arrival'])
        self.assertIsNone(partial['complete_arrival'])
        WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk,
                                current_state_name='تایید بازرگانی', wf_status=2, to_user=self.user)
        for country, expected in [('CHN', 'china_working'), ('HKG', 'hong_kong_working')]:
            supplier = Supplier.objects.create(title='calendar-' + country, country=country)
            self.order.supplier_trade = supplier
            self.order.save(update_fields=['supplier_trade'])
            result = forecast_order_arrival(self.order, policy=order_draft)
            route = result['shipments'][0].details.scenarios[0].routes[0][1]
            calendars = {step.stage: step.components[0].calendar for step in route}
            self.assertEqual(calendars['order.supplier_approval'], expected)
            self.assertEqual(calendars['packing.draft'], expected)
            self.assertEqual(calendars['packing.handover'], expected)
            self.assertEqual(calendars['packing.shipping'], 'calendar')
            self.assertEqual(calendars['packing.clearance'], 'customs_working')
            self.assertEqual(calendars['packing.warehouse'], 'working')
            self.assertEqual(result['status'], 'provisional')

        packing = Packing.objects.create(shipment_type='sea', origin='China')
        PackingItem.objects.create(packing=packing, order=self.order, quantity=1000)
        for origin, expected in [('China', 'china_working'), ('Hong Kong', 'hong_kong_working')]:
            packing.origin = origin
            packing.save(update_fields=['origin'])
            for policy in (order_draft, packing_draft):
                with self.subTest(origin=origin, workflow=policy.workflow_key):
                    result = (forecast_order_arrival(self.order, policy=policy) if policy == order_draft
                              else forecast_packing_arrival(packing, policy=policy))
                    steps = result['shipments'][0].details['forecast'].scenarios[0].routes[0][1]
                    calendars = {step.stage: step.components[0].calendar for step in steps}
                    self.assertEqual(calendars['packing.draft'], expected)
                    self.assertEqual(calendars['packing.handover'], expected)
        packing.origin = 'Unconfirmed'
        packing.save(update_fields=['origin'])
        self.assertEqual(forecast_packing_arrival(packing, policy=packing_draft)['status'], 'incomplete')
        self.assertEqual(forecast_order_arrival(self.order, policy=order_draft)['status'], 'incomplete')

    def test_provisional_origins_preserve_history_and_confirmed_country_wins(self):
        original, _ = recalculate('order', self.order.pk)
        fact = self.current(('order.trade_approval', 'entry'))
        versions = self.publish_calendars()
        strict, _ = self.publish_pair(versions, provisional_origins=False)
        prior, _ = recalculate('order', self.order.pk, latest_policy=True)
        self.assertEqual((prior.policy_id, prior.forecast_status), (strict.pk, 'incomplete'))
        final, packing_policy = self.publish_pair(versions)
        self.assertEqual((final.version, packing_policy.version), (3, 3))
        self.assertEqual(final.unknown_policies['supplier_country'], {'mode': 'USE_DEFAULT', 'value': 'CHN'})
        for policy in (final, packing_policy):
            self.assertEqual(policy.unknown_policies['packing_origin'], {'mode': 'USE_DEFAULT', 'value': 'CHN'})

        before = self.counts()
        preview, _ = recalculate('order', self.order.pk, latest_policy=True, dry_run=True)
        self.assertEqual(self.counts(), before)
        self.assertEqual(preview['status'], 'provisional')
        self.assertIsNotNone(preview['complete_arrival'])
        self.assertTrue(any('packing_origin missing' in note for note in preview['assumptions']))
        self.order.refresh_from_db()
        self.assertIsNone(self.order.supplier_trade_id)
        for key in ('trade_start', 'gio_stage_entry', 'first_packing_readiness', 'full_packing_readiness'):
            self.assertIsNotNone(preview['milestones'][key]['complete_arrival'])
        assumed, _ = recalculate('order', self.order.pk, latest_policy=True)
        self.assertEqual((assumed.policy_id, assumed.forecast_status), (final.pk, 'provisional'))
        self.assertEqual(assumed.initial_estimated_at, original.initial_estimated_at)
        self.assertIsNone(assumed.actual_at)
        self.assertIsNone(assumed.context_snapshot['document']['packing_origin'])
        self.assertEqual(self.current(('order.trade_approval', 'entry')).pk, fact.pk)
        for field in ('supplier_country', 'packing_origin'):
            self.assertTrue(any(isinstance(note, dict) and note.get('field') == field
                                and note.get('mode') == 'USE_DEFAULT' and note.get('value') == 'CHN'
                                for note in assumed.assumptions))
        for country, expected in [('CHN', 'china_working'), ('HKG', 'hong_kong_working')]:
            supplier = Supplier.objects.create(title='confirmed-' + country, country=country)
            self.order.supplier_trade = supplier
            self.order.save(update_fields=['supplier_trade'])
            confirmed, _ = recalculate('order', self.order.pk)
            self.assertEqual(confirmed.initial_estimated_at, original.initial_estimated_at)
            self.assertFalse(any(isinstance(note, dict) and note.get('field') in ('supplier_country', 'packing_origin')
                                 for note in confirmed.assumptions))
            steps = {f"{step.workflow_key}.{step.stage_key}": step.calendar.code
                     for step in confirmed.steps.all() if step.calendar_id}
            for stage in ('order.supplier_approval', 'packing.draft', 'packing.handover'):
                self.assertEqual(steps[stage], expected)
        assumed.refresh_from_db()
        prior.refresh_from_db()
        self.assertFalse(assumed.is_current)
        self.assertFalse(prior.is_current)
        self.assertEqual(prior.forecast_status, 'incomplete')
        self.assertEqual(assumed.forecast_status, 'provisional')

    def test_recorded_packing_origin_and_unsupported_evidence(self):
        order_policy, packing_policy = self.publish_pair(self.publish_calendars())
        packing = Packing.objects.create(shipment_type='sea', origin=None)
        PackingItem.objects.create(packing=packing, order=self.order, quantity=1000)
        for kind, pk in [('order', self.order.pk), ('packing', packing.pk)]:
            row, _ = recalculate(kind, pk)
            self.assertEqual(row.forecast_status, 'provisional')
            self.assertTrue(any(isinstance(note, dict) and note.get('field') == 'packing_origin'
                                and note.get('value') == 'CHN' for note in row.assumptions))
            self.assertEqual(row.steps.get(workflow_key="packing", stage_key="draft").calendar.code, 'china_working')
        report = []
        report_order_coverage(timezone.now(), report.append)
        self.assertIn('confirmed_stale=0', ' '.join(report))
        self.assertIn('provisional=1', ' '.join(report))
        packing.refresh_from_db()
        self.assertIsNone(packing.origin)
        packing.origin = 'Hong Kong'
        packing.save(update_fields=['origin'])
        report = []
        report_order_coverage(timezone.now(), report.append)
        self.assertIn('confirmed_stale=1', ' '.join(report))
        for kind, pk in [('order', self.order.pk), ('packing', packing.pk)]:
            row, _ = recalculate(kind, pk)
            self.assertEqual(row.steps.get(workflow_key="packing", stage_key="handover").calendar.code, 'hong_kong_working')
            self.assertFalse(any(isinstance(note, dict) and note.get('field') == 'packing_origin'
                                 for note in row.assumptions))
        for origin in ('Shanghai', 'China / Hong Kong', 'Iran'):
            packing.origin = origin
            packing.save(update_fields=['origin'])
            for result in (forecast_order_arrival(self.order, policy=order_policy),
                           forecast_packing_arrival(packing, policy=packing_policy)):
                self.assertEqual(result['status'], 'incomplete')
                self.assertIsNone(result['complete_arrival'])
                self.assertTrue(any('Unsupported' in note for note in result['assumptions']))

    def test_supplier_exclusions_and_missing_weight_stay_incomplete(self):
        final, _ = self.publish_pair(self.publish_calendars())
        supplier = Supplier.objects.create(title='unsupported', country='IRI')
        self.order.supplier_trade = supplier
        self.order.save(update_fields=['supplier_trade'])
        result = forecast_order_arrival(self.order, policy=final)
        self.assertEqual(result['status'], 'incomplete')
        self.assertTrue(any('Unsupported' in note for note in result['assumptions']))
        supplier.country = None
        supplier.save(update_fields=['country'])
        self.order.refresh_from_db()
        self.assertEqual(forecast_order_arrival(self.order, policy=final)['status'], 'provisional')
        gio = GIO.objects.create(gio_date=timezone.localdate())
        GIOItem.objects.create(gio=gio, order=self.order, quantity=1000)
        result, _ = recalculate('order', self.order.pk, dry_run=True)
        self.assertEqual(result['status'], 'incomplete')
        self.assertIsNone(result['complete_arrival'])
        self.assertIsNotNone(result['milestones']['trade_start']['complete_arrival'])
        notes = result['shipments'][0].details.scenarios[0].assumptions
        self.assertIn({'field': 'gio_weight_kg', 'mode': 'MARK_INCOMPLETE'}, notes)

    def test_preview_explicit_version_map_and_read_only_bilingual(self):
        self.prepare_legacy_draft()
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
        self.prepare_legacy_draft()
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
        self.prepare_legacy_draft()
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
        self.prepare_legacy_draft()
        result = forecast_order_arrival(self.order, policy=self.draft)
        live = first_event_result('first_receipt', result)
        saved = first_event_result('first_receipt', json_value(result))
        self.assertEqual(json_value(live), json_value(saved))
        self.assertTrue(saved['shipments'][0].details)
        self.assertTrue(saved['calendar_coverage']['warnings'])
        self.assertEqual(saved['calendar_coverage']['versions'], self.versions)

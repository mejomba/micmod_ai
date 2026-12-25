"""Independent entry milestones and conservative partial allocation."""
from datetime import date, datetime, timedelta, timezone as utc_timezone
from decimal import Decimal
from types import SimpleNamespace
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, SimpleTestCase, override_settings
from django.utils import timezone
from order.models import Order, GIO, GIOItem, Packing, PackingItem
from order.forecast_service import recalculate
from order.scheduling_seed import seed_policy
from order.scheduling_milestones import (TRADE_START, GIO_ENTRY, entry_evidence,
    allocation_quantities, forecast_stage_milestone, order_allocation_snapshot)
from order.scheduling_rules import FIELDS, KEYS, ORDER_KEYS, initial_policy
from workflow.scheduling.configuration import validate_policy, context_for_target
from workflow.scheduling.registry import Binding, StageState
from workflow.scheduling.models import WorkflowForecast
from workflow.models import WorkFlow


class MilestoneCalculationTests(SimpleTestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 25, 9, tzinfo=utc_timezone.utc)
        self.binding = Binding('order', object, lambda x: None, lambda x: {}, FIELDS, frozenset(KEYS))
        self.policy = validate_policy(initial_policy('order', 'UTC'), self.binding)

    def forecast(self, stage, **values):
        context = dict(has_price_inquiry=True, production_lead_time=0,
                       shipment_type=None, gio_weight_kg=None)
        context.update(values)
        return forecast_stage_milestone('gio_stage_entry', GIO_ENTRY,
            state=StageState(stage, self.now), evidence={}, policy=self.policy,
            binding=self.binding, context=context, as_of=self.now)

    def test_gio_entry_independent_of_future_method_weight(self):
        one, ctx = self.forecast(TRADE_START)
        two, other = self.forecast(TRADE_START, shipment_type='sea', gio_weight_kg=20000)
        self.assertIsNotNone(one['complete_arrival'])
        self.assertEqual(one, two)
        self.assertEqual(ctx, other)
        self.assertIsNone(ctx['shipment_type'])
        self.assertIsNone(ctx['gio_weight_kg'])

    def test_gio_from_all_preceding_stages_including_zero_duration(self):
        for stage in ORDER_KEYS[:-1]:
            with self.subTest(stage=stage):
                result, _ = self.forecast(stage)
                self.assertIsNotNone(result['complete_arrival'])
                self.assertNotEqual(result['status'], 'actual')

    def test_unknown_lead_time_provisional(self):
        result, _ = self.forecast('order.final_trade_approval', production_lead_time=None)
        self.assertEqual(result['status'], 'provisional')
        self.assertIsNotNone(result['complete_arrival'])

    def test_entry_not_including_two_day_gio_duration(self):
        result, _ = self.forecast('order.final_trade_approval')
        forecast = result['shipments'][0].details
        steps = forecast.scenarios[0].routes[0][1]
        self.assertEqual([s.stage for s in steps], ['order.final_trade_approval'])

    def test_entry_context_excludes_target_duration(self):
        context = dict(has_price_inquiry=True, production_lead_time=0, shipment_type='sea', gio_weight_kg=20000)
        scoped = context_for_target(self.policy, context, GIO_ENTRY, GIO_ENTRY, 'entry')
        self.assertTrue(all(value is None for value in scoped.values()))

    def test_reassignment_and_return(self):
        def event(status, label, offset):
            return SimpleNamespace(wf_status=status, state=label, current_state_name=label,
                                   created_date=self.now + timedelta(days=offset))
        events = [event(3, 'تایید بازرگانی', 0), event(3, 'پرداخت / PACKING / GIO', 1),
                  event(4, 'پرداخت / PACKING / GIO', 2)]
        self.assertEqual(entry_evidence(events)[GIO_ENTRY], events[1].created_date)
        events.append(event(2, 'تایید نهایی بازرگانی', 3))
        self.assertIsNone(entry_evidence(events)[GIO_ENTRY])
        events.append(event(3, 'پرداخت / PACKING / GIO', 4))
        self.assertEqual(entry_evidence(events)[GIO_ENTRY], events[-1].created_date)
        self.assertEqual(entry_evidence(events)[TRADE_START], events[0].created_date)

    def test_registration_eligibility_is_independent_of_packing_stage(self):
        allocation = allocation_quantities(100, [(40, False, False)], [],
            at_gio_stage=False, gio_registration_eligible=True)
        self.assertEqual(allocation['ready_gio_quantity'], 60)
        self.assertEqual(allocation['ready_packing_quantity'], 0)
        allocation = allocation_quantities(100, [(40, False, False)], [],
            at_gio_stage=True, gio_registration_eligible=True)
        self.assertEqual(allocation['ready_gio_quantity'], 60)
        self.assertEqual(allocation['ready_packing_quantity'], 40)

    def test_partial_quantities_and_no_double_count(self):
        result = allocation_quantities(1000, [(400, False, False), (200, False, False)],
            [(300, False, False), (100, False, False)], at_gio_stage=True)
        self.assertEqual(result['ready_gio_quantity'], 400)
        self.assertEqual(result['ready_packing_quantity'], 200)
        self.assertEqual(result['packing_registered_quantity'], 400)
        self.assertEqual(result['gio_registered_quantity'], 600)

    def test_deleted_rows_and_overallocation_do_not_advertise_extra_capacity(self):
        result = allocation_quantities(1000, [(600, False, False), (100, True, False)],
            [(400, False, False)], at_gio_stage=True)
        self.assertEqual(result['ready_gio_quantity'], 300)
        self.assertTrue(result['selection_discrepancy'])
        result = allocation_quantities(1000, [(500, False, False)], [(600, False, False)], at_gio_stage=True)
        self.assertTrue(result['allocation_discrepancy'])
        self.assertEqual(result['ready_gio_quantity'], 0)
        self.assertEqual(result['ready_packing_quantity'], 0)

    def test_stage_or_exclusion_blocks_operational_readiness(self):
        for stage, excluded in [(False, False), (True, True)]:
            result = allocation_quantities(1000, [(600, False, False)], [],
                at_gio_stage=stage, excluded=excluded)
            self.assertEqual(result['ready_gio_quantity'], 0)
            self.assertEqual(result['ready_packing_quantity'], 0)


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class MilestoneHistoryTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(username='milestone_admin', password=None)
        self.policy, _ = seed_policy('order', user=self.user, publish=True)
        self.order = Order.objects.create(quantity=1000, production_lead_time=0, transportation_method='air')
        self.ct = ContentType.objects.get_for_model(Order)
        self.event('تایید بازرگانی')

    def event(self, target, status=3):
        return WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk,
            state=target, current_state_name=target, wf_status=status, to_user=self.user)

    def records(self, target):
        return WorkflowForecast.objects.filter(content_type=self.ct, object_id=self.order.pk,
            target_stage=target, target_event='entry')

    def current(self, target):
        return self.records(target).get(is_current=True)

    def test_independent_history_and_fingerprint(self):
        recalculate('order', self.order.pk, reason='backfill')
        first = self.current(GIO_ENTRY)
        self.assertTrue(first.initial_is_backfill)
        self.assertIsNotNone(first.initial_estimated_at)
        self.assertEqual(self.current(TRADE_START).forecast_status, 'actual')
        Order.objects.filter(pk=self.order.pk).update(transportation_method='sea')
        recalculate('order', self.order.pk)
        self.assertEqual(self.current(GIO_ENTRY).pk, first.pk)
        Order.objects.filter(pk=self.order.pk).update(production_lead_time=15)
        recalculate('order', self.order.pk)
        next_ = self.current(GIO_ENTRY)
        self.assertNotEqual(next_.pk, first.pk)
        self.assertEqual(next_.initial_estimated_at, first.initial_estimated_at)
        self.assertEqual(self.records(GIO_ENTRY).count(), 2)

    def test_actual_entry_return_and_reentry_preserve_old_revision(self):
        recalculate('order', self.order.pk, reason='backfill')
        entry = self.event('پرداخت / PACKING / GIO')
        recalculate('order', self.order.pk)
        actual = self.current(GIO_ENTRY)
        self.assertEqual(actual.actual_at, entry.created_date)
        self.event('پرداخت / PACKING / GIO', status=4)
        recalculate('order', self.order.pk)
        self.assertEqual(self.current(GIO_ENTRY).pk, actual.pk)
        self.event('تایید نهایی بازرگانی', status=2)
        recalculate('order', self.order.pk)
        self.assertIsNone(self.current(GIO_ENTRY).actual_at)
        self.assertIsNotNone(self.current(GIO_ENTRY).effective_estimated_at)
        again = self.event('پرداخت / PACKING / GIO')
        recalculate('order', self.order.pk)
        self.assertEqual(self.current(GIO_ENTRY).actual_at, again.created_date)
        actual.refresh_from_db()
        self.assertEqual(actual.actual_at, entry.created_date)
        self.assertFalse(actual.is_current)

    def test_dry_run_and_cancelled(self):
        result, changed = recalculate('order', self.order.pk, dry_run=True)
        self.assertFalse(changed)
        self.assertIn('gio_stage_entry', result['milestones'])
        self.assertFalse(self.records(GIO_ENTRY).exists())
        recalculate('order', self.order.pk)
        Order.objects.filter(pk=self.order.pk).update(sales_admin_cancel=True)
        recalculate('order', self.order.pk)
        self.assertEqual(self.current(GIO_ENTRY).forecast_status, 'cancelled')
        self.assertEqual(self.current(TRADE_START).forecast_status, 'actual')

    def test_real_partial_allocations(self):
        self.event('پرداخت / PACKING / GIO')
        for amount in (400, 200):
            gio = GIO.objects.create(gio_date=date.today(), manual_weight_kg=Decimal('12000'))
            GIOItem.objects.create(gio=gio, order=self.order, quantity=amount)
        for amount in (300, 100):
            packing = Packing.objects.create(shipment_type='air')
            PackingItem.objects.create(packing=packing, order=self.order, quantity=amount)
        result = order_allocation_snapshot(self.order)
        self.assertEqual(result['ready_gio_quantity'], 400)
        self.assertEqual(result['ready_packing_quantity'], 200)
        self.assertEqual(result['packing_registered_quantity'], 400)

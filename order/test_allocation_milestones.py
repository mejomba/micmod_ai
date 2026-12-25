"""Registration evidence and conditional packing readiness regression tests."""
from datetime import date, datetime, timedelta, timezone as utc_timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import connection, transaction
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .allocation_history import replay_registration_evidence
from .allocation_milestones import ALLOCATION_TARGETS, packing_readiness_result
from .forecast_service import recalculate
from .models import Order, GIO, GIOItem, Packing, PackingItem, OrderAllocationEvent
from .scheduling_milestones import allocation_quantities, GIO_ENTRY
from .scheduling_rules import FIELDS, KEYS, initial_policy
from .scheduling_seed import seed_policy
from workflow.models import WorkFlow
from workflow.scheduling.configuration import validate_policy
from workflow.scheduling.models import WorkflowForecast
from workflow.scheduling.registry import Binding, StageState


class RegistrationReplayTests(SimpleTestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 25, 9, tzinfo=utc_timezone.utc)
        self.order = dict(quantity=1000, quantity_trade=None, quantity_mac=None)
        self.gio = dict(is_deleted=False)
        self.item = dict(order_id=1, gio_id=2, quantity=400, is_deleted=False)
        self.full = dict(self.item, quantity=1000)

    def event(self, pk, kind, subject, before, after, tx=None):
        return SimpleNamespace(pk=pk, kind=kind, subject_id=subject,
            operation='INSERT' if before is None else 'DELETE' if after is None else 'UPDATE',
            before=before, after=after, transaction_id=str(tx if tx is not None else pk),
            recorded_at=self.now + timedelta(seconds=pk))

    def live(self, item=None, order=None, parent=None):
        return {('order', 1): order or self.order, ('gio', 2): parent or self.gio,
                ('gio_item', 3): item or self.full}

    def test_first_and_full_separate_and_reopen_on_quantity_change(self):
        events = [
            self.event(1, 'order', 1, None, self.order),
            self.event(2, 'gio', 2, None, self.gio),
            self.event(3, 'gio_item', 3, None, self.item),
            self.event(4, 'gio_item', 3, self.item, self.full),
        ]
        evidence = replay_registration_evidence(1, events, self.live())
        self.assertTrue(evidence['reconciled'])
        self.assertEqual(evidence['dates']['first_gio_registration'], events[2].recorded_at)
        self.assertEqual(evidence['dates']['full_gio_registration'], events[3].recorded_at)
        increased = dict(self.order, quantity=1200)
        events.append(self.event(5, 'order', 1, self.order, increased))
        evidence = replay_registration_evidence(1, events, self.live(order=increased))
        self.assertEqual(evidence['dates']['first_gio_registration'], events[2].recorded_at)
        self.assertIsNone(evidence['dates']['full_gio_registration'])

    def test_legacy_unknown_first_but_verified_later_completion(self):
        event = self.event(1, 'gio_item', 3, self.item, self.full)
        evidence = replay_registration_evidence(1, [event], self.live())
        self.assertTrue(evidence['reconciled'])
        self.assertFalse(evidence['origin_known'])
        self.assertIsNone(evidence['dates']['first_gio_registration'])
        self.assertEqual(evidence['dates']['full_gio_registration'], event.recorded_at)

    def test_interleaved_transactions_fail_closed(self):
        events = [self.event(1, 'order', 1, None, self.order, tx=1),
                  self.event(2, 'gio', 2, None, self.gio, tx=2),
                  self.event(3, 'gio_item', 3, None, self.full, tx=1)]
        evidence = replay_registration_evidence(1, events, self.live())
        self.assertFalse(evidence['reconciled'])
        self.assertTrue(all(value is None for value in evidence['dates'].values()))

    def test_unreconciled_current_quantity_has_no_actual_date(self):
        events = [self.event(1, 'order', 1, None, self.order),
                  self.event(2, 'gio_item', 3, None, self.item)]
        evidence = replay_registration_evidence(1, events, self.live())
        self.assertFalse(evidence['reconciled'])
        self.assertIsNone(evidence['dates']['first_gio_registration'])

    def test_same_transaction_intermediate_completion_does_not_count(self):
        events = [self.event(1, 'order', 1, None, self.order),
                  self.event(2, 'gio_item', 3, None, self.full, tx=2),
                  self.event(3, 'gio_item', 3, self.full, self.item, tx=2)]
        evidence = replay_registration_evidence(1, events, self.live(item=self.item))
        self.assertTrue(evidence['reconciled'])
        self.assertEqual(evidence['dates']['first_gio_registration'], events[-1].recorded_at)
        self.assertIsNone(evidence['dates']['full_gio_registration'])

    def test_parent_soft_delete_then_restore_establishes_new_full_threshold(self):
        deleted = dict(is_deleted=True)
        events = [self.event(1, 'order', 1, None, self.order),
                  self.event(2, 'gio', 2, None, self.gio),
                  self.event(3, 'gio_item', 3, None, self.full),
                  self.event(4, 'gio', 2, self.gio, deleted),
                  self.event(5, 'gio', 2, deleted, self.gio)]
        evidence = replay_registration_evidence(1, events, self.live())
        self.assertEqual(evidence['dates']['first_gio_registration'], events[2].recorded_at)
        self.assertEqual(evidence['dates']['full_gio_registration'], events[-1].recorded_at)


class PackingReadinessTests(SimpleTestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 25, 9, tzinfo=utc_timezone.utc)
        self.binding = Binding('order', object, lambda x: None, lambda x: {}, FIELDS, frozenset(KEYS))
        self.policy = validate_policy(initial_policy('order', 'UTC'), self.binding)

    def result(self, key, stage, gio, packed, **context):
        values = dict(has_price_inquiry=True, production_lead_time=0,
                      shipment_type=None, gio_weight_kg=None)
        values.update(context)
        allocation = allocation_quantities(1000, [(gio, False, False)],
            [(packed, False, False)], at_gio_stage=stage == GIO_ENTRY)
        return packing_readiness_result(key, allocation=allocation, state=StageState(stage, self.now),
            compiled=self.policy, binding=self.binding, context=values, as_of=self.now)

    def test_partial_readiness_and_future_full_date(self):
        first = self.result('first_packing_readiness', GIO_ENTRY, 600, 400)
        full = self.result('full_packing_readiness', GIO_ENTRY, 600, 400)
        self.assertTrue(first['ready_now'])
        self.assertEqual(first['ready_now_quantity'], 200)
        self.assertEqual(first['remaining_packing_quantity'], 600)
        self.assertEqual(first['pending_gio_quantity'], 400)
        self.assertFalse(full['ready_now'])
        self.assertEqual(full['status'], 'provisional')
        self.assertGreater(full['complete_arrival'], first['complete_arrival'])

    def test_future_method_and_weight_do_not_affect_readiness(self):
        args = ('full_packing_readiness', 'order.trade_approval', 0, 0)
        result = self.result(*args)
        self.assertIsNotNone(result['complete_arrival'])
        self.assertEqual(result, self.result(*args, shipment_type='sea', gio_weight_kg=20000))

    def test_all_remaining_ready_or_already_packed(self):
        result = self.result('full_packing_readiness', GIO_ENTRY, 1000, 400)
        self.assertTrue(result['ready_now'])
        self.assertEqual(result['ready_now_quantity'], 600)
        result = self.result('first_packing_readiness', GIO_ENTRY, 1000, 1000)
        self.assertEqual(result['remaining_packing_quantity'], 0)
        self.assertIsNone(result['complete_arrival'])

    def test_discrepancy_blocks_readiness(self):
        result = self.result('first_packing_readiness', GIO_ENTRY, 100, 400)
        self.assertEqual(result['status'], 'incomplete')
        self.assertEqual(result['ready_now_quantity'], 0)
        self.assertIsNone(result['complete_arrival'])


@skipUnless(connection.vendor == 'postgresql', 'Requires allocation ledger triggers')
@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class AllocationMilestoneIntegrationTests(TransactionTestCase):
    # Separate actual database transactions are essential: TestCase wraps
    # setup and all writes in a single transaction, obscuring event boundaries.
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(username='allocation_milestone_admin', password=None)
        self.policy, _ = seed_policy('order', user=self.user, publish=True)
        self.order = Order.objects.create(quantity=1000, production_lead_time=0)
        self.ct = ContentType.objects.get_for_model(Order)
        WorkFlow.objects.create(content_type=self.ct, object_id=self.order.pk, wf_status=3,
            state='پرداخت / PACKING / GIO', current_state_name='پرداخت / PACKING / GIO',
            to_user=self.user)
        self.gio = GIO.objects.create(gio_date=date.today(), manual_weight_kg=Decimal(100))

    def current(self, key):
        target, event = ALLOCATION_TARGETS[key]
        return WorkflowForecast.objects.get(content_type=self.ct, object_id=self.order.pk,
            target_stage=target, target_event=event, is_current=True)

    def refresh(self):
        return recalculate('order', self.order.pk)

    def test_first_and_full_registration_history_and_recompletion(self):
        row = GIOItem.objects.create(order=self.order, gio=self.gio, quantity=400)
        self.refresh()
        first = self.current('first_gio_registration')
        self.assertEqual(first.forecast_status, 'actual')
        self.assertIsNone(self.current('full_gio_registration').actual_at)
        GIOItem.objects.filter(pk=row.pk).update(quantity=1000)
        self.refresh()
        full = self.current('full_gio_registration')
        self.assertEqual(full.forecast_status, 'actual')
        self.assertEqual(self.current('first_gio_registration').pk, first.pk)
        self.assertGreaterEqual(full.actual_at, first.actual_at)
        Order.objects.filter(pk=self.order.pk).update(quantity=1200)
        self.refresh()
        self.assertIsNone(self.current('full_gio_registration').actual_at)
        full.refresh_from_db()
        self.assertFalse(full.is_current)
        self.assertIsNotNone(full.actual_at)
        GIOItem.objects.filter(pk=row.pk).update(quantity=1200)
        self.refresh()
        again = self.current('full_gio_registration')
        self.assertEqual(again.forecast_status, 'actual')
        self.assertGreater(again.actual_at, full.actual_at)
        _, changed = self.refresh()
        self.assertFalse(changed)

    def test_packing_registration_and_readiness_are_distinct(self):
        GIOItem.objects.create(order=self.order, gio=self.gio, quantity=600)
        packing = Packing.objects.create(shipment_type='air')
        PackingItem.objects.create(order=self.order, packing=packing, quantity=400)
        preview, changed = recalculate('order', self.order.pk, dry_run=True)
        self.assertFalse(changed)
        self.assertFalse(WorkflowForecast.objects.exists())
        ready = preview['milestones']['first_packing_readiness']
        self.assertTrue(ready['ready_now'])
        self.assertEqual(ready['ready_now_quantity'], 200)
        self.refresh()
        first = self.current('first_packing_registration')
        self.assertIsNotNone(first.actual_at)
        self.assertIsNone(self.current('full_packing_registration').actual_at)
        ready = self.current('first_packing_readiness')
        self.assertIsNone(ready.actual_at)
        self.assertEqual(ready.forecast_status, 'estimated')
        _, changed = self.refresh()
        self.assertFalse(changed)

    def test_transaction_group_captures_last_relevant_write(self):
        with transaction.atomic():
            row = GIOItem.objects.create(order=self.order, gio=self.gio, quantity=400)
            GIOItem.objects.filter(pk=row.pk).update(quantity=1000)
        last = OrderAllocationEvent.objects.filter(kind='gio_item', subject_id=row.pk).last()
        self.refresh()
        self.assertEqual(self.current('first_gio_registration').actual_at, last.recorded_at)
        self.assertEqual(self.current('full_gio_registration').actual_at, last.recorded_at)

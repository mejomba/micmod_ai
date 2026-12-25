from datetime import date, datetime, timedelta, timezone as utc_timezone
from decimal import Decimal
from types import SimpleNamespace
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, SimpleTestCase, override_settings
from django.utils import timezone
from order.forecast_service import recalculate
from order.models import Order, Packing, PackingItem, GIO, GIOItem, PackingSepidarTransfer, PackingSepidarTransferItem
from order.scheduling_rules import Shipment
from order.scheduling_seed import seed_policy
from order.scheduling_queue import sweep_candidates
from order.shipment_milestones import FIRST_RECEIPT, SHIPPING_ENTRY, FIRST_SHIPPING, first_event_result, shipping_entry_evidence
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast


class FirstEventTests(SimpleTestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 25, 9, tzinfo=utc_timezone.utc)

    def test_actual_beats_overdue_estimate(self):
        result = first_event_result('first_receipt', dict(status='incomplete', shipments=[
            Shipment('overdue', Decimal(100), declared=self.now - timedelta(days=3)),
            Shipment('receipt:4', Decimal(20), actual=self.now, status='actual'),
        ]))
        self.assertEqual(result['status'], 'actual')
        self.assertEqual(result['complete_arrival'], self.now)
        self.assertEqual(result['candidate_quantity'], 20)
        self.assertEqual(result['shipments'][0].key, 'receipt:4')

    def test_partial_known_date_is_provisional(self):
        result = first_event_result('first_receipt', dict(status='incomplete', shipments=[
            Shipment('known', Decimal(20), calculated=self.now, status='estimated'),
            Shipment('unknown', Decimal(100)),
        ]))
        self.assertEqual(result['status'], 'provisional')
        self.assertEqual(result['complete_arrival'], self.now)
        self.assertTrue(result['assumptions'])

    def test_partial_declared_candidate_keeps_provisional_status(self):
        from workflow.scheduling.history_values import arrival_dates
        result = first_event_result('first_receipt', dict(status='incomplete', shipments=[
            Shipment('known', Decimal(20), declared=self.now),
            Shipment('unknown', Decimal(100)),
        ]))
        self.assertEqual(arrival_dates(result)['forecast_status'], 'provisional')
        self.assertEqual(arrival_dates(result)['declared_at'], self.now)

    def test_no_evidence_and_cancelled(self):
        for status in ('incomplete', 'cancelled'):
            result = first_event_result('first_receipt', dict(status=status, shipments=[]))
            self.assertEqual(result['status'], status)
            self.assertIsNone(result['complete_arrival'])

    def test_shipping_reassignment_return_and_reentry(self):
        def event(status, target, offset):
            return SimpleNamespace(wf_status=status, state=target, current_state_name=target,
                                   created_date=self.now + timedelta(days=offset))
        events = [event(3, 'حمل', 0), event(4, 'حمل', 1)]
        self.assertEqual(shipping_entry_evidence(events, Packing), self.now)
        events.append(event(2, 'تحویل شرکت حمل', 2))
        self.assertIsNone(shipping_entry_evidence(events, Packing))
        events.append(event(3, 'حمل', 3))
        self.assertEqual(shipping_entry_evidence(events, Packing), events[-1].created_date)


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class ShipmentMilestoneTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(username='shipment_milestone_admin', password=None)
        self.policy, _ = seed_policy('order', user=self.user, publish=True)
        self.packing_policy, _ = seed_policy('packing', user=self.user, publish=True)
        self.order = Order.objects.create(quantity=1000, production_lead_time=0, transportation_method='air')
        self.event(self.order, 'تایید بازرگانی')

    def event(self, obj, label, status=3):
        return WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.pk, state=label, current_state_name=label, wf_status=status, to_user=self.user)

    def current(self, obj, target):
        return WorkflowForecast.objects.get(content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.pk, target_stage=target[0], target_event=target[1], is_current=True)

    def receipt(self, packing, row, amount, when, receipt_id):
        transfer = PackingSepidarTransfer.objects.create(packing=packing, transfer_type='normal',
            source_stock_ref=91, destination_stock_ref=settings.SEPIDAR_CONST_DATA['central_wh_id'],
            status='success', receipt_id=receipt_id, sent_at=when)
        PackingSepidarTransferItem.objects.create(transfer=transfer, packing_item=row, item_ref=1, quantity=amount)
        return transfer

    def test_first_actual_receipt_independent_from_complete(self):
        recalculate('order', self.order.pk, reason='backfill')
        initial = self.current(self.order, FIRST_RECEIPT)
        self.assertIsNotNone(initial.initial_estimated_at)
        # One normal transfer per Packing and destination. Split the order
        # into two real packing allocations, rather than two transfers for
        # the same packing (which violates the Sepidar uniqueness constraint).
        packing = Packing.objects.create(shipment_type='air')
        item = PackingItem.objects.create(packing=packing, order=self.order, quantity=100)
        remaining_packing = Packing.objects.create(shipment_type='air')
        remaining_item = PackingItem.objects.create(
            packing=remaining_packing, order=self.order, quantity=900)
        received = self.receipt(packing, item, 100, timezone.now(), 501)
        arrival, changed = recalculate('order', self.order.pk)
        first = self.current(self.order, FIRST_RECEIPT)
        self.assertTrue(changed)
        self.assertEqual(first.actual_at, received.sent_at)
        self.assertEqual(first.initial_estimated_at, initial.initial_estimated_at)
        self.assertIsNone(arrival.actual_at)
        self.assertEqual(Decimal(arrival.context_snapshot['result']['received_quantity']), Decimal(100))
        self.assertEqual(Decimal(arrival.context_snapshot['result']['remaining_quantity']), Decimal(900))
        completed = self.receipt(remaining_packing, remaining_item, 900, timezone.now(), 502)
        arrival, _ = recalculate('order', self.order.pk)
        self.assertEqual(arrival.forecast_status, 'actual')
        self.assertEqual(arrival.actual_at, completed.sent_at)
        self.assertEqual(Decimal(arrival.context_snapshot['result']['received_quantity']), Decimal(1000))
        self.assertEqual(Decimal(arrival.context_snapshot['result']['remaining_quantity']), Decimal(0))
        self.assertEqual(self.current(self.order, FIRST_RECEIPT).pk, first.pk)

    def test_packing_shipping_transition_and_return(self):
        packing = Packing.objects.create(shipment_type='air', estimated_shipping_start_date=date.today())
        PackingItem.objects.create(packing=packing, order=self.order, quantity=100)
        recalculate('packing', packing.pk)
        initial = self.current(packing, SHIPPING_ENTRY)
        self.assertEqual(initial.forecast_status, 'declared')
        entry = self.event(packing, 'حمل')
        recalculate('packing', packing.pk)
        actual = self.current(packing, SHIPPING_ENTRY)
        self.assertEqual(actual.actual_at, entry.created_date)
        self.event(packing, 'حمل', status=4)
        recalculate('packing', packing.pk)
        self.assertEqual(self.current(packing, SHIPPING_ENTRY).pk, actual.pk)
        self.event(packing, 'تحویل شرکت حمل', status=2)
        recalculate('packing', packing.pk)
        self.assertIsNone(self.current(packing, SHIPPING_ENTRY).actual_at)
        actual.refresh_from_db()
        self.assertEqual(actual.actual_at, entry.created_date)
        self.assertFalse(actual.is_current)

    def test_order_shipping_quantities_and_unknown_method(self):
        gio = GIO.objects.create(gio_date=date.today(), manual_weight_kg=Decimal(100))
        GIOItem.objects.create(gio=gio, order=self.order, quantity=600)
        packing = Packing.objects.create(shipment_type='air')
        PackingItem.objects.create(packing=packing, order=self.order, quantity=400)
        self.event(packing, 'حمل')
        Order.objects.filter(pk=self.order.pk).update(transportation_method=None)
        result, _ = recalculate('order', self.order.pk, dry_run=True)
        shipping = result['milestones']['shipping_entry']
        self.assertEqual(sum(row.quantity for row in shipping['shipments']), 1000)
        self.assertEqual(shipping['received_quantity'], 400)
        self.assertIsNone(shipping['complete_arrival'])
        self.assertEqual(result['milestones']['first_shipping']['status'], 'actual')
        self.assertFalse(WorkflowForecast.objects.exists())

    def test_row_created_after_shipping_cannot_inherit_actual(self):
        packing = Packing.objects.create(shipment_type='air')
        self.event(packing, 'حمل')
        PackingItem.objects.create(packing=packing, order=self.order, quantity=1000)
        result, _ = recalculate('order', self.order.pk, dry_run=True)
        self.assertIsNone(result['milestones']['shipping_entry']['complete_arrival'])
        self.assertIsNone(result['milestones']['first_shipping']['complete_arrival'])

    def test_row_edited_after_shipping_cannot_backdate_current_quantity(self):
        packing = Packing.objects.create(shipment_type='air')
        item = PackingItem.objects.create(packing=packing, order=self.order, quantity=1000)
        entry = self.event(packing, 'حمل')
        PackingItem.objects.filter(pk=item.pk).update(
            last_update_date=entry.created_date + timedelta(microseconds=1))
        result, _ = recalculate('order', self.order.pk, dry_run=True)
        self.assertIsNone(result['milestones']['shipping_entry']['complete_arrival'])
        self.assertIsNone(result['milestones']['first_shipping']['complete_arrival'])

    def test_completed_order_explicit_backfill_only_when_missing_milestones(self):
        packing = Packing.objects.create(shipment_type='air')
        item = PackingItem.objects.create(packing=packing, order=self.order, quantity=1000)
        self.receipt(packing, item, 1000, timezone.now(), 503)
        recalculate('order', self.order.pk)
        self.assertNotIn(self.order.pk, list(sweep_candidates('order', include_closed_legacy=True)))
        # Simulate legacy rows without newer milestones by creating another
        # complete forecast using the unchanged arrival-only entry point.
        from order.forecast_service import _recalculate_arrival
        other = Order.objects.create(quantity=100, production_lead_time=0, transportation_method='air')
        self.event(other, 'تایید بازرگانی')
        legacy_packing = Packing.objects.create(shipment_type='air')
        item = PackingItem.objects.create(packing=legacy_packing, order=other, quantity=100)
        receipt = self.receipt(legacy_packing, item, 100, timezone.now(), 504)
        legacy_arrival, _ = _recalculate_arrival('order', other.pk)
        self.assertEqual(legacy_arrival.forecast_status, 'actual')
        self.assertEqual(legacy_arrival.actual_at, receipt.sent_at)
        self.assertFalse(WorkflowForecast.objects.filter(
            content_type=ContentType.objects.get_for_model(other), object_id=other.pk,
            target_stage=FIRST_RECEIPT[0], target_event=FIRST_RECEIPT[1]).exists())
        Order.objects.filter(pk=other.pk).update(is_over=True)
        self.assertNotIn(other.pk, list(sweep_candidates('order')))
        self.assertIn(other.pk, list(sweep_candidates('order', include_closed_legacy=True)))
        recalculate('order', other.pk, reason='backfill')
        self.assertEqual(self.current(other, FIRST_RECEIPT).actual_at, receipt.sent_at)
        self.assertNotIn(other.pk, list(sweep_candidates('order', include_closed_legacy=True)))

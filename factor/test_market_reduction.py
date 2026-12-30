"""Owner-run HOTFIX-002-B and HOTFIX-003 checks on an isolated PostgreSQL test database."""
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import connection, connections, transaction
from django.test import TransactionTestCase, override_settings
from requests import Timeout

from extra_data.models import Customer, Item, PurchaseGroup
from micmod_base.base import Currency
from micmod_base.models import Month, SaleType
from notifications.models import SupplyNotification
from order.market_purchase import Attempt, PurchaseError, State, reconcile, stamp, submit
from order.models import Order, OrderBazar, WhReserve
from order.test_market_purchase import reply
from sepidar.api_call import SepidarApiCall
from .models import Factor, FactorItem, FactorItemSupplyLocation as Location
from .services.supply import SupplyLocationService, attach_supply


def selection(pk, qty, group='market'):
    return dict(group=group, source_id=pk, is_new=pk is None, qty_free=qty, from_reserves=[])


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class MarketReductionTests(TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        offline = patch('requests.sessions.Session.request', side_effect=AssertionError('Outbound HTTP disabled'))
        offline.start()
        self.addCleanup(offline.stop)
        transport = patch.object(SepidarApiCall, 'send_market_purchase', return_value=reply((71, 1000)))
        self.send = transport.start()
        self.addCleanup(transport.stop)
        users = get_user_model().objects
        self.admin = users.create_superuser(username='reduction-review', password=None, sepidar_code=55)
        self.sales = users.create_user(username='reduction-sales')
        self.other = users.create_user(username='reduction-other')
        self.permission, _ = Permission.objects.get_or_create(
            content_type=ContentType.objects.get_for_model(FactorItem), codename='cp_factor_item_sales',
            defaults={'name': 'Synthetic sales item editor'})
        self.sales.user_permissions.add(self.permission)
        self.currency = Currency.objects.create(title='HF2', title_en='HF2')
        self.sale = SaleType.objects.create(number=1, title='HF2', currency=self.currency,
                                            month=Month.objects.create(title='HF2'))
        self.item = Item(part_number='HF2-B', sku='71', sepidar_id_0=71,
                         purchase_group=PurchaseGroup.objects.create(title='HF2'))
        Item.objects.bulk_create([self.item])
        self.fi = self.line(self.sales, 71)
        self.service = SupplyLocationService()
        self.service.sync_factor_item(self.fi, [selection(None, 1000)], self.sales)
        self.sl = Location.objects.get(fi=self.fi)
        self.order = self.sl.order_bazar

    def line(self, creator, customer):
        factor = Factor.objects.create(
            is_safe=True, sale_type=self.sale, currency_ref=self.currency, creator_user=creator,
            customer_party_id=Customer.objects.create(title=f'HF2-{customer}', sepidar_party_id=customer))
        return FactorItem.objects.create(factor=factor, goods_code=self.item, quantity=1200, creator_user=creator)

    def sync(self, qty, user=None):
        self.service.sync_factor_item(self.fi, [selection(self.order.pk, qty)], user or self.sales)

    def quantities(self, order, reservation):
        saved = OrderBazar.objects.full_queryset().get(pk=self.order.pk)
        row = Location.objects.get(pk=self.sl.pk, fi=self.fi, order_bazar=saved)
        self.assertEqual((saved.quantity, row.quantity), (order, reservation))
        self.assertEqual((saved.number, saved.order_number), (self.order.number, self.order.order_number))
        return saved

    def purchase(self, qty=1000):
        return dict(submission_id=str(uuid4()), supplier='81', currency='1', total_price=qty,
                    rate=1, tax=0, discount=0, market_snapshot_1=stamp(self.order), **{
                        'form-0-quantity': 0, 'form-1-portal_order_id': self.order.pk,
                        'form-1-itemref': 71, 'form-1-quantity': qty, 'form-1-price': 1})

    def test_exclusive_repeated_and_unchanged(self):
        self.quantities(1000, 1000)
        self.sync(500)
        saved = self.quantities(500, 500)
        self.assertEqual((saved.creator_user, saved.editor_user), (self.sales, self.sales))
        log = saved.change_logs.filter(action=2, creator_user=self.sales).get()
        self.assertEqual(log.diff_json['fields']['quantity'], [500, 1000])
        self.sync(500)
        self.assertEqual(self.quantities(500, 500).last_update_date, saved.last_update_date)
        self.sync(250.25, self.admin)
        self.assertEqual(self.quantities(250.25, 250.25).editor_user, self.admin)
        self.assertFalse(SupplyNotification.objects.exists())

    def test_independent_item_quantity_and_validation(self):
        self.fi.quantity = 1500
        self.fi.save()
        self.sync(1000)
        self.quantities(1000, 1000)
        with self.assertRaises(ValidationError):
            self.sync(1501)
        self.quantities(1000, 1000)
        self.sync(500)
        self.quantities(500, 500)
        self.assertEqual(FactorItem.objects.get(pk=self.fi.pk).quantity, 1500)

    def shared(self, line):
        Location.objects.filter(pk=self.sl.pk).update(quantity=800)
        other = Location.objects.create(fi=line, order_bazar=self.order, quantity=200)
        self.sync(500)
        self.quantities(1000, 500)
        self.assertEqual(Location.objects.get(pk=other.pk).quantity, 200)

    def test_shared_different_customer_and_actor(self):
        self.shared(self.line(self.other, 72))

    def test_same_salesperson_second_item(self):
        self.shared(FactorItem.objects.create(factor=self.fi.factor, goods_code=self.item,
                                              quantity=200, creator_user=self.sales))

    def test_competing_claim_even_if_current_row_matches_total(self):
        Location.objects.create(fi=self.line(self.other, 72), order_bazar=self.order, quantity=1)
        self.sync(500)
        self.quantities(1000, 500)

    def test_free_capacity_and_growth(self):
        Location.objects.filter(pk=self.sl.pk).update(quantity=800)
        self.sync(500)
        self.quantities(1000, 500)
        self.sync(900)
        self.quantities(1000, 900)
        with self.assertRaises(ValidationError):
            self.sync(1001)
        self.quantities(1000, 900)

    def test_partial_purchase(self):
        self.send.return_value = reply((71, 200))
        self.assertEqual(submit(SimpleNamespace(user=self.admin), self.purchase(200)).state, State.SUCCESS)
        self.sync(500)
        saved = self.quantities(1000, 500)
        self.assertEqual(saved.buy_factor_quantity_in_sepidar, 200)
        self.assertEqual(saved.buy_factors, [{'(901, 123)': [9010, 200]}])

    def test_protected_order_fields_individually(self):
        for field, value in [('cancel', True), ('is_deleted', True), ('is_over', True),
                             ('receipt_in_wh', True), ('sepidar_wh_code', 2), ('supplier', 'HF2'),
                             ('buy_factors', [{'(901, 123)': [9010, 1000]}]), ('buy_factors', None),
                             ('buy_factor_quantity_in_sepidar', 1), ('buy_factor_quantity_in_sepidar', 1000)]:
            with self.subTest(field=field, value=value), transaction.atomic():
                OrderBazar.objects.filter(pk=self.order.pk).update(**{field: value})
                self.sync(500)
                self.assertEqual(getattr(self.quantities(1000, 500), field), value)
                transaction.set_rollback(True)

    def test_existing_payment_and_deleted_claim(self):
        with transaction.atomic():
            self.order.payments.create(total_amount=20, creator_user=self.admin)
            self.sync(500)
            self.quantities(1000, 500)
            transaction.set_rollback(True)
        Location.objects.create(order_bazar=self.order, quantity=0, is_deleted=True)
        self.sync(500)
        self.quantities(1000, 500)

    def test_persisted_item_or_factor_conflict(self):
        for model, pk, attrs in [(FactorItem, self.fi.pk, dict(goods_code=None)),
                                 (FactorItem, self.fi.pk, dict(sepidar_id=123)),
                                 (Factor, self.fi.factor_id, dict(cancel=True)),
                                 (Factor, self.fi.factor_id, dict(is_safe=False))]:
            with self.subTest(attrs=attrs), transaction.atomic():
                model.objects.filter(pk=pk).update(**attrs)
                self.sync(500)
                self.quantities(1000, 500)
                transaction.set_rollback(True)

    def test_historical_and_warehouse_sources(self):
        for origin in ('bazar', 'bazar_order', 'order_bazar', 'market', None):
            with self.subTest(origin=origin), transaction.atomic():
                Location.objects.create(original_source_type=origin, original_source_id=self.order.pk,
                                        quantity=100, is_deleted=True)
                self.sync(500)
                self.quantities(1000, 500)
                transaction.set_rollback(True)
        for attrs in [dict(wh_code=2), dict(wh_receipt_quantity=0), dict(original_source_type='foreign'),
                      dict(original_source_id=91)]:
            with self.subTest(attrs=attrs), transaction.atomic():
                Location.objects.filter(pk=self.sl.pk).update(**attrs)
                self.sync(500)
                self.quantities(1000, 500)
                transaction.set_rollback(True)

    def test_transfer_zero_source_and_return_notification(self):
        other = self.line(self.other, 72)
        transferred = self.service._take_from_order_reserve(other, self.sl, 1000, self.other)
        self.assertEqual(Location.objects.get(pk=self.sl.pk).quantity, 0)
        self.assertTrue(SupplyNotification.objects.filter(kind='reserve_taken', qty=1000).exists())
        self.service.sync_factor_item(other, [selection(self.order.pk, 500)], self.admin)
        self.assertEqual(Location.objects.get(pk=transferred.pk).quantity, 500)
        self.quantities(1000, 0)
        Location.objects.filter(pk=transferred.pk).update(taken_from=self.sl)
        entry = selection(self.order.pk, 0)
        entry['from_reserves'] = [dict(reserve_id=self.sl.pk, qty=250)]
        self.service.sync_factor_item(other, [entry], self.admin)
        self.quantities(1000, 250)
        self.assertEqual(Location.objects.get(pk=transferred.pk).quantity, 250)
        self.assertTrue(SupplyNotification.objects.filter(kind='reserve_returned', qty=250).exists())

    def test_detached_transfer_child(self):
        Location.objects.create(taken_from=self.sl, quantity=20, is_deleted=True)
        self.sync(500)
        self.quantities(1000, 500)

    def test_unknown_and_confirmed_absence(self):
        self.send.side_effect = Timeout()
        attempt = submit(SimpleNamespace(user=self.admin), self.purchase())
        self.assertEqual(attempt.state, State.UNKNOWN)
        self.sync(500)
        self.quantities(1000, 500)
        self.sync(1000)
        reconcile(attempt.pk, self.admin, dict(decision='absent', reference='synthetic',
                  submission_id=str(attempt.pk)), 'Synthetic timeout, no external request')
        self.sync(500)
        self.quantities(500, 500)
        self.send.assert_called_once()

    def test_definitive_rejection(self):
        self.send.return_value = SimpleNamespace(status_code=403)
        self.assertEqual(submit(SimpleNamespace(user=self.admin), self.purchase()).state, State.REJECTED)
        self.sync(500)
        self.quantities(500, 500)

    def test_success_survives_missing_local_links(self):
        submit(SimpleNamespace(user=self.admin), self.purchase())
        OrderBazar.objects.filter(pk=self.order.pk).update(buy_factors=[], buy_factor_quantity_in_sepidar=None)
        self.sync(500)
        self.quantities(1000, 500)

    def test_reservation_save_failure_rolls_back_order_and_audit(self):
        before = self.order.change_logs.count()
        with patch.object(Location, 'save', side_effect=RuntimeError('synthetic write failure')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic write failure'):
                self.sync(500)
        self.quantities(1000, 1000)
        self.assertEqual(self.order.change_logs.count(), before)

    def test_zero_and_full_release(self):
        for selections in ([], [selection(self.order.pk, 0)]):
            with self.subTest(selections=selections), transaction.atomic():
                self.service.sync_factor_item(self.fi, selections, self.sales)
                self.assertFalse(Location.objects.filter(pk=self.sl.pk).exists())
                self.deleted_order('release_allocation')
                transaction.set_rollback(True)

    def test_cancel_and_item_deletion(self):
        with transaction.atomic():
            self.service.cancel_factor(self.fi.factor, self.sales)
            self.assertTrue(Factor.objects.get(pk=self.fi.factor_id).cancel)
            self.assertFalse(Location.objects.filter(pk=self.sl.pk).exists())
            self.deleted_order('cancel_factor')
            transaction.set_rollback(True)
        self.fi.refresh_from_db()
        self.service.delete_factor_item(self.fi, self.sales)
        self.assertFalse(Location.objects.filter(pk=self.sl.pk).exists())
        self.assertFalse(FactorItem.objects.filter(pk=self.fi.pk).exists())
        self.deleted_order('delete_factor_item')

    def test_same_key_legacy_foreign_and_warehouse(self):
        self.fi.quantity = 1400
        self.fi.save()
        legacy = Order.objects.bulk_create([Order(pk=self.order.pk, item=self.item, is_bazar=True,
                                                  quantity=400, final_quantity_db=400)])[0]
        foreign = Order.objects.bulk_create([Order(pk=self.order.pk + 100, item=self.item, quantity=200,
                                                   final_quantity_db=200)])[0]
        wh = WhReserve.objects.create(item=self.item, sepidar_wh_code=2, quantity=200)
        old = Location.objects.create(fi=self.fi, order=foreign, quantity=200)
        stock = Location.objects.create(fi=self.fi, wh_reserve=wh, quantity=200)
        self.service.sync_factor_item(self.fi, [selection(self.order.pk, 500),
                                      selection(foreign.pk, 100, 'foreign'), selection(2, 100, 'warehouse')], self.sales)
        self.quantities(500, 500)
        self.assertEqual(Order.objects.get(pk=legacy.pk).quantity, 400)
        self.assertEqual(Order.objects.get(pk=foreign.pk).quantity, 200)
        self.assertEqual(Location.objects.get(pk=old.pk).quantity, 100)
        self.assertEqual(Location.objects.get(pk=stock.pk).quantity, 100)
        self.assertEqual(WhReserve.objects.get(pk=wh.pk).quantity, 100)

    def test_no_sales_permission_or_out_of_scope(self):
        for permitted in (False, True):
            with self.subTest(permitted=permitted), transaction.atomic():
                if permitted:
                    self.other.user_permissions.add(self.permission)
                actor = get_user_model().objects.get(pk=self.other.pk)
                self.assertEqual(actor.has_perm('factor.cp_factor_item_sales'), permitted)
                self.sync(500, actor)
                self.quantities(1000, 500)
                transaction.set_rollback(True)

    def test_sepidar_edit_denied_even_with_cached_factor(self):
        Factor.objects.filter(pk=self.fi.factor_id).update(sepidar_id=123)
        with self.assertRaises(ValidationError):
            self.sync(500)
        self.quantities(1000, 1000)

    @staticmethod
    def worker(actor, data, pids):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET statement_timeout = '15s'")
                cursor.execute('SELECT pg_backend_pid()')
                pids.put(cursor.fetchone()[0])
            return submit(SimpleNamespace(user=actor), data)
        finally:
            connections.close_all()

    def test_purchase_sending_before_reduction(self):
        sending, finish = Event(), Event()
        pids = Queue()

        def wait_for_reduction(*args):
            sending.set()
            if not finish.wait(15):
                raise Timeout()
            return reply((71, 1000))

        self.send.side_effect = wait_for_reduction
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.worker, self.admin, self.purchase(), pids)
            try:
                self.assertTrue(sending.wait(10))
                self.assertEqual(Attempt.objects.get().state, State.SENDING)
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    self.assertNotEqual(pids.get(timeout=5), cursor.fetchone()[0])
                self.sync(500)
                self.quantities(1000, 500)
            finally:
                finish.set()
            self.assertEqual(future.result(timeout=20).state, State.SUCCESS)
        self.assertEqual(self.quantities(1000, 500).buy_factor_quantity_in_sepidar, 1000)
        self.send.assert_called_once()

    def test_reduction_lock_then_stale_purchase(self):
        stale = self.purchase(200)
        pids = Queue()
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic(), connection.cursor() as cursor:
                self.sync(500)
                future = pool.submit(self.worker, self.admin, stale, pids)
                pid = pids.get(timeout=5)
                deadline = monotonic() + 10
                while True:
                    cursor.execute('SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))', [pid])
                    if cursor.fetchone()[0]:
                        break
                    if future.done() or monotonic() > deadline:
                        self.fail('Purchase did not wait for the reduction transaction')
                    sleep(0.02)
            with self.assertRaises(PurchaseError):
                future.result(timeout=20)
        self.quantities(500, 500)
        self.assertFalse(Attempt.objects.exists())
        self.send.assert_not_called()
        self.order.refresh_from_db()
        self.send.return_value = reply((71, 200))
        self.assertEqual(submit(SimpleNamespace(user=self.admin), self.purchase(200)).state, State.SUCCESS)
        self.assertEqual(self.quantities(500, 500).buy_factor_quantity_in_sepidar, 200)
        self.send.assert_called_once()

    # HOTFIX-003. Reuse the same isolated PostgreSQL actors and synthetic transport.
    def deleted_order(self, operation='release_allocation', quantity=1000, actor=None):
        saved = OrderBazar.objects.full_queryset().get(pk=self.order.pk)
        self.assertTrue(saved.is_deleted)
        self.assertFalse(OrderBazar.objects.filter(pk=saved.pk).exists())
        self.assertEqual((saved.number, saved.order_number, saved.created_date, saved.creator_user_id, saved.quantity),
                         (self.order.number, self.order.order_number, self.order.created_date,
                          self.order.creator_user_id, quantity))
        self.assertFalse(Location.objects.filter(order_bazar=saved).exists())
        log = saved.change_logs.get(diff_json__fields__is_deleted=[True, False])
        self.assertEqual((saved.editor_user, log.creator_user), (actor or self.sales,) * 2)
        self.assertEqual(log.diff_json['market_release'], dict(
            factor=self.fi.factor_id, factor_item=self.fi.pk, allocation=self.sl.pk, operation=operation))
        return saved

    def retained_order(self, deleted=False):
        self.assertFalse(Location.objects.filter(pk=self.sl.pk).exists())
        saved = OrderBazar.objects.full_queryset().get(pk=self.order.pk)
        self.assertEqual((saved.is_deleted, saved.quantity, saved.order_number),
                         (deleted, 1000, self.order.order_number))
        self.assertFalse(saved.change_logs.filter(diff_json__has_key='market_release').exists())
        return saved

    def test_release_after_reduction_once_with_audit(self):
        self.sync(500)
        before = list(self.order.change_logs.order_by('pk').values())
        self.sync(0, self.admin)
        self.sync(0, self.admin)
        saved = self.deleted_order(quantity=500, actor=self.admin)
        self.assertEqual(list(saved.change_logs.order_by('pk').values())[:-1], before)
        self.assertEqual(saved.change_logs.count(), len(before) + 1)

    def test_release_latest_number_not_reused(self):
        self.sync(0)
        self.deleted_order()
        self.service.sync_factor_item(self.fi, [selection(None, 1000)], self.sales)
        new = Location.objects.get(fi=self.fi).order_bazar
        self.assertEqual(new.number, self.order.number + 1)
        self.assertNotEqual(new.order_number, self.order.order_number)
        self.assertTrue(new.order_number.endswith(f'-{new.number}'))

    def test_release_shared_across_customers(self):
        self.shared(self.line(self.other, 72))
        self.sync(0)
        self.retained_order()
        self.assertEqual(Location.objects.get(order_bazar=self.order).quantity, 200)

    def test_release_cancel_all_claims_preserves_pre_release_evidence(self):
        other = FactorItem.objects.create(factor=self.fi.factor, goods_code=self.item,
                                          quantity=1200, creator_user=self.sales)
        Location.objects.filter(pk=self.sl.pk).update(quantity=0)
        Location.objects.create(fi=other, order_bazar=self.order, quantity=1000)
        self.service.cancel_factor(self.fi.factor, self.sales)
        self.retained_order()
        self.assertFalse(Location.objects.filter(order_bazar=self.order).exists())

    def test_release_free_capacity_zero_and_nonfinite(self):
        for qty in (800, 0, float('inf')):
            with self.subTest(qty=qty), transaction.atomic():
                Location.objects.filter(pk=self.sl.pk).update(quantity=qty)
                self.sync(0)
                self.retained_order()
                transaction.set_rollback(True)

    def test_release_transfer_and_detached_history(self):
        for attrs in [dict(taken_from=self.sl), dict(order_bazar=self.order),
                      dict(original_source_type='order_bazar', original_source_id=self.order.pk),
                      dict(original_source_id=self.order.pk)]:
            with self.subTest(attrs=attrs), transaction.atomic():
                Location.objects.create(quantity=0, is_deleted=True, **attrs)
                self.sync(0)
                self.retained_order()
                transaction.set_rollback(True)
        other = self.line(self.other, 72)
        transferred = self.service._take_from_order_reserve(other, self.sl, 1000, self.other)
        self.service.sync_factor_item(other, [], self.admin)
        self.assertFalse(Location.objects.filter(pk=transferred.pk).exists())
        self.quantities(1000, 0)

    def test_release_conflicting_source_or_receipt(self):
        for attrs in [dict(original_source_id=91), dict(original_source_type='market'),
                      dict(wh_code=2), dict(wh_receipt_quantity=50)]:
            with self.subTest(attrs=attrs), transaction.atomic():
                Location.objects.filter(pk=self.sl.pk).update(**attrs)
                self.sync(0)
                self.retained_order()
                transaction.set_rollback(True)

    def test_release_lifecycle_and_invoice_guards(self):
        for field, value in [('cancel', True), ('is_deleted', True), ('is_over', True),
                             ('receipt_in_wh', True), ('sepidar_wh_code', 2), ('supplier', 'Synthetic'),
                             ('buy_factors', [{'(901, 123)': [9010, 1000]}]), ('buy_factors', None),
                             ('buy_factor_quantity_in_sepidar', 1000), ('buy_factor_quantity_in_sepidar', 1)]:
            with self.subTest(field=field), transaction.atomic():
                OrderBazar.objects.filter(pk=self.order.pk).update(**{field: value})
                self.sync(0)
                saved = self.retained_order(deleted=field == 'is_deleted')
                self.assertEqual(getattr(saved, field), value)
                transaction.set_rollback(True)

    def test_release_payment_and_workflow(self):
        with transaction.atomic():
            payment = self.order.payments.create(total_amount=50, creator_user=self.sales)
            self.sync(0)
            self.assertTrue(self.retained_order().payments.filter(pk=payment.pk).exists())
            transaction.set_rollback(True)
        flow = self.order.workflows.create(to_user=self.sales, wf_status=5)
        self.sync(0)
        self.assertTrue(self.retained_order().workflows.filter(pk=flow.pk).exists())

    def test_release_partial_purchase_keeps_invoice(self):
        self.send.return_value = reply((71, 200))
        attempt = submit(SimpleNamespace(user=self.admin), self.purchase(200))
        self.sync(0)
        self.assertEqual(self.retained_order().buy_factors, [{'(901, 123)': [9010, 200]}])
        self.assertEqual(attempt.lines.get().invoice_line_id, 9010)

    def test_release_success_missing_local_links(self):
        attempt = submit(SimpleNamespace(user=self.admin), self.purchase())
        OrderBazar.objects.filter(pk=self.order.pk).update(buy_factors=[], buy_factor_quantity_in_sepidar=None)
        self.sync(0)
        self.retained_order()
        self.assertEqual(Attempt.objects.get(pk=attempt.pk).state, State.SUCCESS)

    def test_release_unknown_preserved(self):
        self.send.side_effect = Timeout()
        attempt = submit(SimpleNamespace(user=self.admin), self.purchase())
        self.service.delete_factor_item(self.fi, self.sales)
        self.retained_order()
        self.assertEqual(Attempt.objects.get(pk=attempt.pk).state, State.UNKNOWN)

    def test_release_rejected_preserves_history(self):
        self.send.return_value = SimpleNamespace(status_code=403)
        attempt = submit(SimpleNamespace(user=self.admin), self.purchase())
        self.sync(0)
        saved = self.deleted_order()
        self.assertEqual(saved.purchase_attempt_lines.get().attempt_id, attempt.pk)
        self.assertEqual(Attempt.objects.get(pk=attempt.pk).state, State.REJECTED)

    def test_release_confirmed_absent_preserves_review(self):
        self.send.side_effect = Timeout()
        attempt = submit(SimpleNamespace(user=self.admin), self.purchase())
        evidence = dict(decision='absent', reference='synthetic', submission_id=str(attempt.pk))
        reconcile(attempt.pk, self.admin, evidence, 'Confirmed synthetic absence')
        before = Attempt.objects.values().get(pk=attempt.pk)
        self.sync(0)
        self.assertEqual(self.deleted_order().purchase_attempt_lines.get().attempt.state, State.ABSENT)
        self.assertEqual(Attempt.objects.values().get(pk=attempt.pk), before)
        self.send.assert_called_once()

    def test_release_permission_and_object_scope_on_cancellation(self):
        for permitted in (False, True):
            with self.subTest(permitted=permitted), transaction.atomic():
                if permitted:
                    self.other.user_permissions.add(self.permission)
                actor = get_user_model().objects.get(pk=self.other.pk)
                self.assertEqual(actor.has_perm('factor.cp_factor_item_sales'), permitted)
                self.service.cancel_factor(Factor.objects.get(pk=self.fi.factor_id), actor)
                self.retained_order()
                transaction.set_rollback(True)
        self.sales.user_permissions.clear()
        actor = get_user_model().objects.get(pk=self.sales.pk)
        self.service.cancel_factor(self.fi.factor, actor)
        self.retained_order()

    def test_release_protected_factor_and_line(self):
        for model, pk, attrs in [(Factor, self.fi.factor_id, dict(is_safe=False)),
                                 (Factor, self.fi.factor_id, dict(cancel=True)),
                                 (FactorItem, self.fi.pk, dict(sepidar_id=11)),
                                 (FactorItem, self.fi.pk, dict(goods_code=None))]:
            with self.subTest(attrs=attrs), transaction.atomic():
                model.objects.filter(pk=pk).update(**attrs)
                self.sync(0)
                self.retained_order()
                transaction.set_rollback(True)
        factor = self.fi.factor
        flow = factor.workflows.create(wf_status=1, to_user=self.sales, state='unrecognized')
        Factor.objects.filter(pk=factor.pk).update(last_work_flow=flow)
        self.service.cancel_factor(factor, self.sales)
        self.retained_order()

    def test_release_cached_submitted_factor_denied(self):
        Factor.objects.filter(pk=self.fi.factor_id).update(sepidar_id=123)
        for action in (lambda: self.sync(0), lambda: self.service.delete_factor_item(self.fi, self.sales),
                       lambda: self.service.cancel_factor(self.fi.factor, self.sales)):
            with self.assertRaises(ValidationError):
                action()
            self.quantities(1000, 1000)

    def test_release_rollback_including_audit(self):
        before = list(self.order.change_logs.order_by('pk').values())
        with self.assertRaisesRegex(RuntimeError, 'after deletion'), transaction.atomic():
            self.service.delete_factor_item(self.fi, self.sales)
            self.deleted_order('delete_factor_item')
            raise RuntimeError('after deletion')
        self.quantities(1000, 1000)
        self.assertTrue(FactorItem.objects.filter(pk=self.fi.pk).exists())
        self.assertEqual(list(self.order.change_logs.order_by('pk').values()), before)

    def test_release_same_formset_new_line_reallocation(self):
        new = FactorItem(factor=self.fi.factor, goods_code=self.item, quantity=1200, creator_user=self.sales)
        edits = [(new, [selection(self.order.pk, 1000)], False)]
        with self.service.save_factor_items(self.fi.factor, [self.fi], edits, self.sales):
            self.assertFalse(Location.objects.filter(pk=self.sl.pk).exists())
            self.assertTrue(OrderBazar.objects.filter(pk=self.order.pk).exists())
            new.save()
        self.retained_order()
        self.assertEqual(Location.objects.get(fi=new, order_bazar=self.order).quantity, 1000)

    def test_release_same_formset_existing_row_reallocation(self):
        target = FactorItem.objects.create(factor=self.fi.factor, goods_code=self.item, quantity=1200)
        import json
        from django.test import RequestFactory
        from .views import SafeFactorView

        factor = self.fi.factor
        view = SafeFactorView()
        view.request = RequestFactory().post(f'/factor/view/safe/{factor.pk}/', {
            'draft': '1', 'factoritem_set-0-supply_locations': '[]',
            'factoritem_set-1-supply_locations': json.dumps([selection(self.order.pk, 500)]),
        })
        view.request.user = self.sales
        view.object, view.state_index = factor, 0
        # Exercise the actual POST transaction, indices and service with already-valid forms.
        header = SimpleNamespace(is_valid=lambda: True, instance=factor, save=lambda: factor, file_model=None)
        forms = [SimpleNamespace(instance=item, cleaned_data={}, changed_data=[]) for item in (self.fi, target)]
        rows = SimpleNamespace(is_valid=lambda: True, forms=forms, saved_forms=[], deleted_objects=[],
                               save=lambda commit: [])
        with patch.object(view, 'get_form_kwargs'), patch.object(view, 'get_object', return_value=factor), \
                patch.object(view, 'get_form', return_value=header), \
                patch.object(view, '_build_item_formset', return_value=rows), \
                patch.object(view, 'submit_flow', return_value=None):
            self.assertEqual(view.post(view.request).status_code, 302)
        self.retained_order()
        self.assertEqual(Location.objects.get(fi=target, order_bazar=self.order).quantity, 500)

    def test_release_active_selectors_and_future_requests(self):
        from order.views import NewBazarOrderDataTableListView
        table = NewBazarOrderDataTableListView()
        self.assertTrue(table.get_initial_queryset().filter(pk=self.order.pk).exists())
        stale = self.purchase()
        self.sync(0)
        self.deleted_order()
        self.assertFalse(table.get_initial_queryset().filter(pk=self.order.pk).exists())
        with patch.object(Item, 'stock_quantity_snapshot', return_value={}):
            attach_supply([self.fi])
        self.assertNotIn(self.order.pk, [o['id'] for o in self.fi.supply['market_orders']])
        with self.assertRaises(ValidationError):
            self.sync(1)
        with self.assertRaises(PurchaseError):
            submit(SimpleNamespace(user=self.admin), stale)
        self.send.assert_not_called()
        self.assertFalse(Attempt.objects.exists())

    def test_release_same_pk_and_other_sources(self):
        legacy = Order.objects.bulk_create([Order(pk=self.order.pk, is_bazar=True, item=self.item,
                                                  quantity=400, final_quantity_db=400)])[0]
        foreign = Order.objects.bulk_create([Order(pk=self.order.pk + 100, item=self.item,
                                                   quantity=100, final_quantity_db=100)])[0]
        wh = WhReserve.objects.create(item=self.item, sepidar_wh_code=2, quantity=100)
        Location.objects.create(fi=self.fi, order=foreign, quantity=100)
        Location.objects.create(fi=self.fi, wh_reserve=wh, quantity=100)
        self.sync(0)
        self.deleted_order()
        self.assertEqual(Order.objects.get(pk=legacy.pk).quantity, 400)
        self.assertEqual(Order.objects.get(pk=foreign.pk).quantity, 100)
        self.assertFalse(WhReserve.objects.filter(pk=wh.pk).exists())
        self.assertFalse(Location.objects.filter(fi=self.fi).exists())

    def test_release_purchase_reserved_first(self):
        sending, finish, pids = Event(), Event(), Queue()

        def respond(*args):
            sending.set()
            if not finish.wait(15):
                raise Timeout()
            return reply((71, 1000))

        self.send.side_effect = respond
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.worker, self.admin, self.purchase(), pids)
            try:
                self.assertTrue(sending.wait(10))
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    self.assertNotEqual(pids.get(timeout=5), cursor.fetchone()[0])
                self.assertEqual(Attempt.objects.get().state, State.SENDING)
                self.service.cancel_factor(self.fi.factor, self.sales)
                self.retained_order()
            finally:
                finish.set()
            self.assertEqual(future.result(timeout=20).state, State.SUCCESS)
        self.assertEqual(self.retained_order().buy_factor_quantity_in_sepidar, 1000)
        self.send.assert_called_once()

    def wait_for_lock(self, future, pids):
        pid = pids.get(timeout=5)
        deadline = monotonic() + 10
        with connection.cursor() as cursor:
            while True:
                cursor.execute('SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))', [pid])
                if cursor.fetchone()[0]:
                    return
                if future.done() or monotonic() > deadline:
                    self.fail('Competing transaction did not wait for the market lock')
                sleep(0.02)

    def test_release_deletion_wins_before_purchase(self):
        stale, pids = self.purchase(), Queue()
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                self.service.delete_factor_item(self.fi, self.sales)
                future = pool.submit(self.worker, self.admin, stale, pids)
                self.wait_for_lock(future, pids)
            with self.assertRaises(PurchaseError):
                future.result(timeout=20)
        self.deleted_order('delete_factor_item')
        self.assertFalse(Attempt.objects.exists())
        self.send.assert_not_called()

    def test_release_blocks_competing_allocation(self):
        other, pids = self.line(self.other, 72), Queue()

        def allocate():
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SET statement_timeout = '15s'")
                    cursor.execute('SELECT pg_backend_pid()')
                    pids.put(cursor.fetchone()[0])
                SupplyLocationService().sync_factor_item(other, [selection(self.order.pk, 100)], self.other)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                self.sync(0)
                future = pool.submit(allocate)
                self.wait_for_lock(future, pids)
            with self.assertRaises(ValidationError):
                future.result(timeout=20)
        self.deleted_order()
        self.assertFalse(Location.objects.filter(fi=other).exists())

    def test_release_sales_draft_and_later_workflow(self):
        from django.conf import settings
        factor = self.fi.factor
        states = factor.get_flow_config(settings.BASE_DIR / '_keenthemes/view_config.json', 'Factor')['flow_state_list']
        for index in (0, 1, 2):
            with self.subTest(index=index), transaction.atomic():
                flow = factor.workflows.create(to_user=self.sales, wf_status=1, state=states[index])
                Factor.objects.filter(pk=factor.pk).update(last_work_flow=flow)
                self.sync(0)
                if index < 2:
                    self.deleted_order()
                else:
                    self.retained_order()
                transaction.set_rollback(True)

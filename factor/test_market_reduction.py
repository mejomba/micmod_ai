"""Owner-run HOTFIX-002-B checks on an isolated PostgreSQL test database."""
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
from .services.supply import SupplyLocationService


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
                self.assertEqual(OrderBazar.objects.get(pk=self.order.pk).quantity, 1000)
                transaction.set_rollback(True)

    def test_cancel_and_item_deletion(self):
        with transaction.atomic():
            self.service.cancel_factor(self.fi.factor, self.sales)
            self.assertTrue(Factor.objects.get(pk=self.fi.factor_id).cancel)
            self.assertFalse(Location.objects.filter(pk=self.sl.pk).exists())
            self.assertEqual(OrderBazar.objects.get(pk=self.order.pk).quantity, 1000)
            transaction.set_rollback(True)
        self.fi.refresh_from_db()
        self.service.delete_factor_item(self.fi, self.sales)
        self.assertFalse(Location.objects.filter(pk=self.sl.pk).exists())
        self.assertFalse(FactorItem.objects.filter(pk=self.fi.pk).exists())
        self.assertEqual(OrderBazar.objects.get(pk=self.order.pk).quantity, 1000)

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

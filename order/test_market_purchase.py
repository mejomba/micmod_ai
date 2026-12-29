"""Owner-run PostgreSQL regressions. Every outbound purchase is simulated."""
import ast
import json
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.management import call_command, CommandError
from django.db import connection, connections, transaction
from django.test import RequestFactory, TransactionTestCase, override_settings
from django.urls import resolve, reverse
from requests import Timeout

from extra_data.models import Item, PurchaseGroup
from sepidar.api_call import SepidarApiCall
from .market_purchase import Attempt, Line, PurchaseError, State, reconcile, stamp, submit, unresolved
from .models import Order, OrderBazar, SepidarOrderDocument
from .views import BazarOrderForBuyFactorDataTableListView, NewBazarOrderDataTableListView, OrderAndSepidar


def invoice(*pairs, invoice_id=901):
    return dict(inventorypurchaseinvoiceid=invoice_id, number=123, vendordlref=81,
                inventorypurchaseinvoice_item=[
                    dict(itemref=ref, quantity=qty, inventorypurchaseinvoiceitemid=invoice_id * 10 + i)
                    for i, (ref, qty) in enumerate(pairs)])


def reply(*pairs, invoice_id=901):
    return SimpleNamespace(status_code=201, json=lambda: invoice(*pairs, invoice_id=invoice_id))


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class MarketTests(TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.actor = get_user_model().objects.create_user(username='market-test', sepidar_code=55)
        self.actor.groups.add(Group.objects.get_or_create(name='bazar_user')[0])
        self.admin = get_user_model().objects.create_superuser(username='market-review', password=None)
        self.req = SimpleNamespace(user=self.actor)
        group = PurchaseGroup.objects.create(title='market-test')
        items = [Item(part_number=f'TEST-{n}', sku=str(n), purchase_group=group,
                      sepidar_id_0=n) for n in (71, 72)]
        Item.objects.bulk_create(items)
        self.a, self.b = [OrderBazar.objects.create(item=i, quantity=1000.0, creator_user=self.actor)
                          for i in items]
        offline = patch('requests.sessions.Session.request', side_effect=AssertionError('Outbound HTTP disabled'))
        offline.start()
        self.addCleanup(offline.stop)
        self.transport_method = SepidarApiCall.send_market_purchase
        transport = patch.object(SepidarApiCall, 'send_market_purchase', return_value=reply((71, 1000)))
        self.send = transport.start()
        self.addCleanup(transport.stop)

    def form(self, *rows):
        data = dict(submission_id=str(uuid4()), supplier='81', currency='1', total_price=1000,
                    rate=1, tax=0, discount=0)
        data['form-0-quantity'] = 0
        for i, (order, qty) in enumerate(rows or [(self.a, 1000)], 1):
            order.refresh_from_db()
            data[f'form-{i}-portal_order_id'] = order.pk
            data[f'form-{i}-itemref'] = order.item.sepidar_id_0
            data[f'form-{i}-quantity'] = qty
            data[f'form-{i}-price'] = 1
            data[f'market_snapshot_{i}'] = stamp(order)
        return data

    def test_both_handlers_same_identity_and_warehouse_invoice_format(self):
        data = self.form()
        for handler in ('bazar_buy_factor', 'new_bazar_buy_factor'):
            url = reverse('order:order_and_sepidar') + '?view_name=' + handler
            req = RequestFactory().post(url, data, content_type='application/json')
            req.user = self.actor
            self.assertEqual(OrderAndSepidar.as_view()(req).status_code, 201)
        self.send.assert_called_once()
        self.a.refresh_from_db()
        self.assertEqual(self.a.buy_factor_quantity_in_sepidar, 1000)
        self.assertEqual(self.a.editor_user, self.actor)
        self.assertEqual(len(self.a.buy_factors), 1)
        key, value = next(iter(self.a.buy_factors[0].items()))
        self.assertEqual((ast.literal_eval(key), value), ((901, 123), [9010, 1000]))
        self.assertTrue(self.a.change_logs.filter(action=2).exists())
        self.assertEqual(Line.objects.get().invoice_line_id, 9010)

    def test_reordered_multi_order(self):
        self.send.return_value = reply((72, 300), (71, 200))
        attempt = submit(self.req, self.form((self.a, 200), (self.b, 300)))
        self.assertEqual(attempt.state, State.SUCCESS)
        self.assertEqual(attempt.lines.get(order=self.a).invoice_line_id, 9011)
        self.assertEqual(attempt.lines.get(order=self.b).invoice_line_id, 9010)
        self.assertEqual(OrderBazar.objects.get(pk=self.b.pk).buy_factor_quantity_in_sepidar, 300)

    def test_partial_then_stale_then_fresh(self):
        stale = self.form((self.a, 200))
        self.send.return_value = reply((71, 400))
        submit(self.req, self.form((self.a, 400)))
        with self.assertRaises(PurchaseError):
            submit(self.req, stale)
        with self.assertRaises(PurchaseError):
            submit(self.req, self.form((self.a, 601)))
        self.send.return_value = reply((71, 600), invoice_id=902)
        submit(self.req, self.form((self.a, 600)))
        self.a.refresh_from_db()
        self.assertEqual((len(self.a.buy_factors), self.a.buy_factor_quantity_in_sepidar), (2, 1000))
        self.assertEqual(self.send.call_count, 2)

    def test_identity_conflict(self):
        data = self.form()
        submit(self.req, data)
        with self.assertRaises(PurchaseError):
            submit(self.req, dict(data, supplier='99'))
        self.send.assert_called_once()

    def test_invalid_or_stale_lines(self):
        data = self.form()
        for field, value in [('itemref', 72), ('quantity', 1001), ('quantity', -1), ('quantity', 0.1)]:
            with self.assertRaises(PurchaseError):
                submit(self.req, {**data, 'form-1-' + field: value})
        OrderBazar.objects.filter(pk=self.a.pk).update(quantity=500)
        with self.assertRaises(PurchaseError):
            submit(self.req, data)
        self.send.assert_not_called()

    def test_protected_orders(self):
        for field in ('cancel', 'is_over', 'receipt_in_wh', 'is_deleted'):
            data = self.form()
            OrderBazar.objects.filter(pk=self.a.pk).update(**{field: True})
            with self.assertRaises(PurchaseError):
                submit(self.req, data)
            OrderBazar._base_manager.filter(pk=self.a.pk).update(**{field: False})
        OrderBazar.objects.filter(pk=self.a.pk).update(
            buy_factors=[{'(777, 99)': [700, 500]}], buy_factor_quantity_in_sepidar=100)
        with self.assertRaises(PurchaseError):
            submit(self.req, self.form((self.a, 200)))
        self.send.assert_not_called()

    def test_duplicate_order_and_indistinguishable_pairs(self):
        self.b.item = self.a.item
        self.b.save()
        for second in (self.a, self.b):
            with self.assertRaises(PurchaseError):
                submit(self.req, self.form((self.a, 500), (second, 500)))
        self.send.assert_not_called()

    def test_denied_and_nested_transaction(self):
        data = self.form()
        with transaction.atomic(), self.assertRaises(PurchaseError):
            submit(self.req, data)
        self.actor.groups.clear()
        with self.assertRaises(PermissionDenied):
            submit(self.req, data)
        self.assertFalse(Attempt.objects.exists())
        self.send.assert_not_called()

    def test_definitive_denial(self):
        self.send.return_value = SimpleNamespace(status_code=403)
        data = self.form()
        self.assertEqual(submit(self.req, data).state, State.REJECTED)
        self.assertEqual(submit(self.req, data).state, State.REJECTED)
        self.assertFalse(unresolved([self.a.pk]))
        self.send.assert_called_once()

    def test_timeout_and_replay(self):
        self.send.side_effect = Timeout()
        data = self.form()
        self.assertEqual(submit(self.req, data).state, State.UNKNOWN)
        self.assertEqual(submit(self.req, data).state, State.UNKNOWN)
        with self.assertRaises(PurchaseError):
            submit(self.req, self.form())
        self.send.assert_called_once()

    def test_interrupted_sender_remains_blocked(self):
        self.send.side_effect = SystemExit
        with self.assertRaises(SystemExit):
            submit(self.req, self.form())
        self.assertEqual(Attempt.objects.get().state, State.SENDING)
        with self.assertRaises(PurchaseError):
            submit(self.req, self.form())
        self.send.assert_called_once()

    def test_malformed_and_duplicate_response(self):
        self.send.return_value = reply((71, 500), (71, 500))
        attempt = submit(self.req, self.form((self.a, 500), (self.b, 500)))
        self.assertEqual(attempt.state, State.UNKNOWN)
        self.assertEqual(attempt.lines.filter(invoice_line_id__isnull=True).count(), 2)
        self.assertFalse(OrderBazar.objects.exclude(buy_factors=[]).exists())

    def test_incomplete_response(self):
        self.send.return_value = SimpleNamespace(status_code=200, json=lambda: {'number': 123})
        self.assertEqual(submit(self.req, self.form()).state, State.UNKNOWN)

    def test_local_failure_rolls_back_all_lines(self):
        self.send.return_value = reply((71, 500), (72, 300))
        original = OrderBazar.save

        def fail_second(order, *args, **kwargs):
            if order.pk == self.b.pk:
                raise RuntimeError
            return original(order, *args, **kwargs)

        with patch.object(OrderBazar, 'save', fail_second):
            attempt = submit(self.req, self.form((self.a, 500), (self.b, 300)))
        self.assertEqual(attempt.state, State.UNKNOWN)
        self.assertFalse(Line.objects.filter(invoice_line_id__isnull=False).exists())
        self.assertFalse(OrderBazar.objects.exclude(buy_factors=[]).exists())
        self.assertTrue(unresolved([self.a.pk]))

    def test_concurrent_sender_and_review_use_distinct_connections(self):
        started, release = Event(), Event()
        data = self.form()
        other = self.form()

        def sender(*args):
            if connection.in_atomic_block or not connection.get_autocommit():
                raise AssertionError('Network inside transaction')
            started.set()
            if not release.wait(10):
                raise Timeout()
            return reply((71, 1000))

        def worker():
            try:
                return submit(self.req, data)
            finally:
                connections.close_all()

        self.send.side_effect = sender
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(worker)
            try:
                self.assertTrue(started.wait(10))
                attempt = Attempt.objects.get(state=State.SENDING)
                for payload in (other, data):
                    with self.assertRaises(PurchaseError):
                        submit(self.req, payload)
                with self.assertRaises(PurchaseError):
                    reconcile(attempt.pk, self.admin, dict(submission_id=str(attempt.pk), reference='lab',
                                                           decision='absent'), 'concurrent')
            finally:
                release.set()
            self.assertEqual(future.result().state, State.SUCCESS)
        self.send.assert_called_once()

    def test_reconcile_once_with_audit(self):
        self.send.side_effect = Timeout()
        attempt = submit(self.req, self.form())
        proof = dict(decision='success', submission_id=str(attempt.pk), reference='lab-1',
                     invoice=invoice((71, 1000)))
        with self.assertRaises(PermissionDenied):
            reconcile(attempt.pk, self.actor, proof, 'checked')
        for _ in range(2):
            reconcile(attempt.pk, self.admin, proof, 'checked')
        attempt.refresh_from_db()
        self.a.refresh_from_db()
        self.assertEqual(len(self.a.buy_factors), 1)
        self.assertEqual(attempt.state, State.RECONCILED)
        self.assertEqual((attempt.actor, attempt.reviewer), (self.actor, self.admin))
        self.assertEqual(attempt.evidence, proof)
        self.assertIsNotNone(attempt.reviewed_at)
        self.send.assert_called_once()

    def test_command_requires_approval_and_absence_is_audited(self):
        self.send.side_effect = Timeout()
        attempt = submit(self.req, self.form())
        self.admin.set_password('synthetic-only')
        self.admin.save()
        with TemporaryDirectory() as d, patch('order.management.commands.reconcile_market_purchase.getpass',
                                             return_value='synthetic-only'):
            path = Path(d) / 'evidence.json'
            path.write_text(json.dumps(dict(submission_id=str(attempt.pk), decision='absent', reference='lab-2')))
            args = ['--attempt', str(attempt.pk), '--reviewer', self.admin.username,
                    '--evidence', str(path), '--reason', 'verified lab absence']
            for action in ('list', 'review'):
                call_command('reconcile_market_purchase', action, *args, stdout=StringIO())
            with self.assertRaises(CommandError):
                call_command('reconcile_market_purchase', 'resolve', *args)
            self.assertTrue(unresolved([self.a.pk]))
            for _ in range(2):
                call_command('reconcile_market_purchase', 'resolve', *args, '--confirm-quiescent',
                             '--approve', str(attempt.pk), stdout=StringIO())
        attempt.refresh_from_db()
        self.assertEqual(attempt.state, State.ABSENT)
        self.assertFalse(unresolved([self.a.pk]))
        self.assertEqual(attempt.justification, 'verified lab absence')
        self.send.assert_called_once()

    def test_api_wire_shape_and_timeout(self):
        # Exercise the actual transport method through the original descriptor.
        payload = SepidarApiCall.data.get_inventory_purchase_invoice_data(self.form(), request=self.req)
        self.assertEqual(payload['inventorypurchaseinvoice_item'][0]['quantity'], 1000)
        self.assertEqual(payload['inventorypurchaseinvoice_item'][0]['itemref'], 71)
        with patch('django.core.cache.cache.get', return_value='lab'), patch('sepidar.api_call.requests.post') as post:
            self.transport_method(payload)
            post.assert_called_once()
            self.assertEqual(post.call_args.kwargs['timeout'], (10, 90))
            self.assertFalse(post.call_args.kwargs['allow_redirects'])
            self.assertEqual(post.call_args.kwargs['json'], payload)

    def test_reject_conflicting_recovery(self):
        self.send.return_value = SimpleNamespace(status_code=200, json=lambda: {'inventorypurchaseinvoiceid': 12})
        attempt = submit(self.req, self.form())
        proof = dict(decision='absent', submission_id=str(attempt.pk), reference='lab')
        with self.assertRaises(PurchaseError):
            reconcile(attempt.pk, self.admin, proof, 'contradictory')
        with self.assertRaises(PurchaseError):
            reconcile(attempt.pk, self.admin, dict(proof, decision='success', invoice=invoice((71, 1000))), 'wrong')
        self.assertTrue(unresolved([self.a.pk]))
        self.send.assert_called_once()

    def same_pk_legacy(self):
        # The second market PK avoids the existing warehouse list's 0/1 route markers.
        return Order.objects.bulk_create([Order(
            pk=self.b.pk, item=self.a.item, is_bazar=True, quantity=400,
            creator_user=self.admin, final_quantity_db=400,
        )])[0]

    def legacy_form(self):
        return {'supplier': '81', 'currency': '1', 'rate': 1, 'tax': 0, 'discount': 0,
                'total_price': 800, 'form-0-quantity': 0, 'form-1-portal_order_id': self.b.pk,
                'form-1-itemref': 71, 'form-1-quantity': 400, 'form-1-price': 2}

    def purchase(self, data, handler=None):
        url = reverse('order:order_and_sepidar')
        if handler:
            url += '?view_name=' + handler
        req = RequestFactory().post(url, data, content_type='application/json')
        req.user = self.actor
        response = resolve(req.path).func(req)
        self.assertEqual(response.status_code, 201, response.content)
        return response

    def legacy_purchase(self):
        # Keep the actual Sepidar login, payload builder and response adapter in the path.
        login = SimpleNamespace(ok=True, json=lambda: {'access': 'synthetic-market-token'})
        result = SimpleNamespace(ok=True, json=lambda: invoice((71, 400), invoice_id=902))
        with patch.object(SepidarApiCall, 'token', ''), patch.object(SepidarApiCall, 'headers', {}), \
                patch('django.core.cache.cache.get', return_value=None), patch('django.core.cache.cache.set'), \
                patch('sepidar.api_call.requests.post', side_effect=[login, result]) as post:
            self.purchase(self.legacy_form())
        endpoints = SepidarApiCall.endpoints[settings.SEPIDAR_CUSTOM_API_VERSION]
        auth, purchase = post.call_args_list
        self.assertEqual(auth.args[0], endpoints['login'])
        self.assertEqual(set(auth.kwargs), {'data'})
        self.assertEqual(purchase.args[0], endpoints['inventory_purchase_invoice'])
        self.assertEqual(set(purchase.kwargs), {'headers', 'json'})
        self.assertEqual(purchase.kwargs['headers']['Authorization'], 'Bearer synthetic-market-token')
        payload = purchase.kwargs['json']
        self.assertEqual(int(payload['vendordlref']), 81)
        row, = payload['inventorypurchaseinvoice_item']
        self.assertEqual((row['itemref'], row['quantity'], row['fee']), (71, 400, 2))

    def assert_independent(self, legacy):
        legacy.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual(legacy.pk, self.b.pk)
        self.assertEqual((legacy.quantity, legacy.buy_factor_quantity_in_sepidar), (400, 400))
        self.assertEqual(legacy.buy_factors, [{'(902, 123)': [9020, 400]}])
        self.assertEqual((self.b.quantity, self.b.buy_factor_quantity_in_sepidar), (1000, 1000))
        self.assertEqual(self.b.buy_factors, [{'(901, 123)': [9010, 1000]}])
        self.assertEqual(Attempt.objects.get().invoice_id, 901)
        self.assertEqual(Line.objects.get().order, self.b)
        self.assertEqual(Line.objects.get().invoice_line_id, 9010)
        self.send.assert_called_once()

    def test_purchase_page_and_table_pairing(self):
        legacy = self.same_pk_legacy()
        for name, template, table, source, selector in (
            ('bazar_buyfactor.view', 'bazar_view.html', BazarOrderForBuyFactorDataTableListView,
             legacy, 'order:bazar.order.for.buyfactor.list.datatable'),
            ('new_bazar_buyfactor.view', 'new_bazar_view.html', NewBazarOrderDataTableListView,
             self.b, 'order:new_bazar_order.list.datatable'),
        ):
            page = resolve(reverse('order:' + name)).func.view_class
            self.assertEqual(page.template_name, 'order/' + template)
            self.assertIs(resolve(reverse(selector)).func.view_class, table)
            self.assertIsInstance(table().get_initial_queryset().get(pk=source.pk), type(source))
            html = (Path(__file__).parent / 'templates' / 'order' / template).read_text()
            self.assertIn(selector, html)
            self.assertIn('form.bazar_supplier', html)
            if source is legacy:
                self.assertIn("'/order/ajax/order_and_sepidar/'", html)
                self.assertNotIn('submission_id', html)
                self.assertNotIn('market_snapshot_', html)
            else:
                self.assertIn('view_name=bazar_buy_factor', html)
                self.assertIn('data.submission_id', html)
                self.assertIn('market_snapshot_', html)

    def test_legacy_tokenless_purchase_preserves_same_pk_market(self):
        legacy = self.same_pk_legacy()
        before = OrderBazar.objects.values().get(pk=legacy.pk)
        self.legacy_purchase()
        legacy.refresh_from_db()
        self.assertEqual(legacy.buy_factor_quantity_in_sepidar, 400)
        self.assertEqual(legacy.buy_factors, [{'(902, 123)': [9020, 400]}])
        self.assertEqual(legacy.editor_user, self.actor)
        self.assertTrue(legacy.change_logs.filter(action=2).exists())
        self.assertEqual(OrderBazar.objects.values().get(pk=legacy.pk), before)
        self.assertFalse(Attempt.objects.exists())
        self.assertFalse(Line.objects.exists())
        self.send.assert_not_called()

    def test_legacy_cached_auth_appends_to_existing_invoice_history(self):
        legacy = self.same_pk_legacy()
        prior = {'(880, 122)': [8800, 100]}
        Order.objects.filter(pk=legacy.pk).update(quantity=500, buy_factors=[prior],
                                                 buy_factor_quantity_in_sepidar=100)
        result = SimpleNamespace(ok=True, json=lambda: invoice((71, 400), invoice_id=902))
        with patch.object(SepidarApiCall, 'token', ''), patch.object(SepidarApiCall, 'headers', {}), \
                patch('django.core.cache.cache.get', return_value='lab-cached'), \
                patch('sepidar.api_call.requests.post', return_value=result) as post:
            self.purchase(self.legacy_form())
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer lab-cached')
        legacy.refresh_from_db()
        self.assertEqual(legacy.buy_factors, [prior, {'(902, 123)': [9020, 400]}])
        self.assertEqual(legacy.buy_factor_quantity_in_sepidar, 500)
        self.assertFalse(Attempt.objects.exists())
        self.send.assert_not_called()

    def test_coordinated_purchase_preserves_same_pk_legacy(self):
        legacy = self.same_pk_legacy()
        before = Order.objects.values().get(pk=legacy.pk)
        self.send.return_value = reply((72, 1000))
        with patch.object(SepidarApiCall, 'buy_factor_to_sepidar') as old:
            self.purchase(self.form((self.b, 1000)), 'bazar_buy_factor')
            old.assert_not_called()
        self.assertEqual(Order.objects.values().get(pk=legacy.pk), before)
        self.assertEqual(Line.objects.get().order, self.b)
        self.assertEqual(Attempt.objects.get().state, State.SUCCESS)
        self.legacy_purchase()
        self.assert_independent(legacy)

    def test_bazar_admin_can_purchase_both_structures(self):
        legacy = self.same_pk_legacy()
        self.actor.groups.set([Group.objects.get_or_create(name='bazar_admin')[0]])
        self.legacy_purchase()
        self.send.return_value = reply((72, 1000))
        self.purchase(self.form((self.b, 1000)), 'new_bazar_buy_factor')
        self.assert_independent(legacy)

    def test_active_superuser_with_creator_code_can_purchase_both(self):
        self.actor = self.admin
        self.actor.sepidar_code = 56
        self.actor.save(update_fields=['sepidar_code'])
        legacy = self.same_pk_legacy()
        self.legacy_purchase()
        self.send.return_value = reply((72, 1000))
        self.purchase(self.form((self.b, 1000)), 'bazar_buy_factor')
        self.assert_independent(legacy)
        self.assertEqual(Attempt.objects.get().actor, self.admin)

    def test_same_pk_warehouse_routing_and_receipts(self):
        legacy = self.same_pk_legacy()
        self.legacy_purchase()
        self.send.return_value = reply((72, 1000))
        self.purchase(self.form((self.b, 1000)), 'bazar_buy_factor')
        factory = RequestFactory()
        listing = factory.get(reverse('order:wh_packing_view'))
        listing.user = self.actor
        with patch('order.views.render') as render:
            resolve(listing.path).func(listing)
            routing = render.call_args.kwargs['context']['buy_factor_id_dict']
        self.assertEqual(routing[(902, 123)], [legacy.pk, 0])
        self.assertEqual(routing[(901, 123)], [self.b.pk, 1])
        with patch.object(SepidarApiCall, 'wh_receipt_from_bazar', return_value={'bazar': {'sepidar': []}}) as receipt:
            for name, invoice_id, quantity in [('wh_packing_view', 902, 400), ('wh_packing_view.new', 901, 1000)]:
                path = reverse('order:' + name, args=[invoice_id])
                req = factory.post(path + f'?order_ids={legacy.pk}', {str(invoice_id * 10): quantity},
                                   content_type='application/json')
                req.user = self.actor
                match = resolve(path)
                response = match.func(req, **match.kwargs)
                self.assertEqual(response.status_code, 200, response.content)
                self.assertEqual(receipt.call_args.args[0]['sepidar_buy_factor_id'], invoice_id)
                legacy.refresh_from_db()
                self.b.refresh_from_db()
                self.assertTrue(legacy.is_wh and legacy.receipt_in_wh)
                self.assertEqual(self.b.receipt_in_wh, invoice_id == 901)
                self.assertEqual(SepidarOrderDocument.objects.get().order, legacy)
        self.assert_independent(legacy)

    def test_overlapping_same_pk_legacy_and_coordinated_submissions(self):
        legacy = self.same_pk_legacy()
        payload = self.form((self.b, 1000))
        rendezvous = Barrier(2)
        recorded = Event()

        def wait_for_legacy(*args):
            rendezvous.wait(timeout=10)
            if not recorded.wait(timeout=10):
                raise Timeout()
            return reply((72, 1000))

        def legacy_worker():
            try:
                rendezvous.wait(timeout=10)
                self.assertEqual(Attempt.objects.get().state, State.SENDING)
                self.legacy_purchase()
                self.assertEqual(Order.objects.get(pk=self.b.pk).buy_factor_quantity_in_sepidar, 400)
                self.assertEqual(Attempt.objects.get().state, State.SENDING)
                recorded.set()
            finally:
                connections.close_all()

        self.send.side_effect = wait_for_legacy
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(legacy_worker)
            self.purchase(payload, 'bazar_buy_factor')
            future.result(timeout=15)
        self.assert_independent(legacy)

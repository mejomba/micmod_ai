import json
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from requests.exceptions import ConnectionError

from django.test import RequestFactory, SimpleTestCase

from inquiry.quotation_stock import can_view_quotation_stock, can_view_reserve_documents
from inquiry.views import get_items
from order.views import portal_reserve_


class QuotationStockAccessTests(SimpleTestCase):
    def user(self, *permissions, authenticated=True):
        return SimpleNamespace(is_authenticated=authenticated, has_perm=lambda p: p in permissions)

    def test_quote_permission_matches_view(self):
        self.assertTrue(can_view_quotation_stock(self.user('micmod_base.change_quotation')))
        self.assertFalse(can_view_quotation_stock(self.user('factor.view_factor')))
        self.assertFalse(can_view_quotation_stock(self.user('micmod_base.view_quotation', authenticated=False)))

    def test_factor_documents_require_factor_permission(self):
        self.assertTrue(can_view_reserve_documents(self.user('factor.view_factor')))
        self.assertFalse(can_view_reserve_documents(self.user('micmod_base.view_quotation')))

    def test_stock_opt_in_forbidden_before_queries(self):
        request = RequestFactory().get('/inquiry/items_list/', {'q': '1', 'include_stock_details': '1'})
        request.user = self.user()
        with patch('inquiry.views.sepidar_item.get_items') as search:
            self.assertEqual(get_items(request).status_code, 403)
            search.assert_not_called()

    def test_reserve_documents_forbidden_before_queries(self):
        request = RequestFactory().get('/order/portal_reserve/1/')
        request.user = self.user('micmod_base.view_quotation')
        with patch('order.views.Factor.get_qs') as scope:
            self.assertEqual(portal_reserve_(request, 1).status_code, 403)
            scope.assert_not_called()

    def test_old_search_does_not_enrich_stock(self):
        request = RequestFactory().get('/inquiry/items_list/', {'q': '1'})
        request.user = self.user()
        with patch('inquiry.views.sepidar_item.get_items', return_value=[]), \
                patch('inquiry.quotation_stock.attach_stock_details') as enrich:
            self.assertEqual(get_items(request).status_code, 200)
            enrich.assert_not_called()


    def _search_stock(self, fees, alternative=True, failure=False, opt_in=True):
        from inquiry import views
        day = datetime(2026, 1, 1)
        remote = [
            SimpleNamespace(code=str(i), itemid=i, title='Product ' + str(i),
                            f_date_cust=day if fee is not None else None,
                            f_fee_cust=fee, f_qty_cust=1, quotation_date=None,
                            quotation_fee=None, quotation_qty=None, f_qty_all=1,
                            min_price=1, avg_price=1, max_price=1,
                            stock_qty=10, stock_res_qty=2)
            for i, fee in enumerate(fees, start=1)
        ]
        local = {
            r.code: SimpleNamespace(pk=int(r.code), sku=r.code, batch_count=1,
                                    count_in_box=10, count_in_main_box=100,
                                    parent=None, price=None, bazar_price=None)
            for r in remote
        }
        def find_item(*args, **kwargs):
            if 'sku' in kwargs:
                return SimpleNamespace(first=lambda: local[kwargs['sku']])
            return []
        params = {'q': 'Product'}
        if opt_in:
            params['include_stock_details'] = '1'
        if alternative:
            params['alternative_only'] = '1'
        request = RequestFactory().get('/inquiry/items_list/', params)
        request.user = self.user('micmod_base.view_quotation')
        snapshot = {r.code: {'2__Central': 10} for r in remote}
        with patch.object(views.sepidar_item, 'get_items', return_value=remote), \
                patch.object(views.Item.objects, 'filter', side_effect=find_item) as lookup, \
                patch.object(views, 'to_jalali', return_value=None), \
                patch.object(views.Item, 'stock_quantity_snapshot', return_value=snapshot,
                             side_effect=ConnectionError('Connection refused') if failure else None) as stock, \
                patch.object(views.Item, 'reserved_counts_in_portal', return_value={}) as reserve, \
                patch('inquiry.quotation_stock.stock_details', return_value={'status': 'available',
                                                                            'portal_item_pk': 1}), \
                patch('inquiry.quotation_stock.logger.exception') as log:
            response = get_items(request)
            self.assertEqual(response.status_code, 200)
            return json.loads(response.content), stock.call_count, reserve.call_args, lookup.call_count, log.call_count

    def test_alternative_without_results_never_requests_stock(self):
        for fees in ([], [None], [None, 0, '']):
            with self.subTest(fees=fees):
                payload, stock, reserve, lookup, log = self._search_stock(fees, failure=True)
                self.assertEqual(payload, {'items': [], 'total_count': 0})
                self.assertEqual(stock, 0)
                self.assertIsNone(reserve)
                self.assertEqual(lookup, 0)
                self.assertEqual(log, 0)

    def test_alternative_only_enriches_eligible_items(self):
        payload, stock, reserve, lookup, log = self._search_stock([None, 125, 0])
        self.assertEqual([r['id'] for r in payload['items']], ['2'])
        self.assertEqual(payload['total_count'], 1)
        self.assertEqual(stock, 1)
        self.assertEqual(reserve.args, ([2],))
        self.assertEqual(lookup, 1)
        self.assertEqual(payload['items'][0]['stock_details']['status'], 'available')

    def test_alternative_keeps_existing_json_decimal_truthiness(self):
        payload, stock, reserve, lookup, log = self._search_stock([Decimal('0'), Decimal('12.5')])
        self.assertEqual([r['id'] for r in payload['items']], ['1', '2'])
        self.assertEqual(stock, 1)
        self.assertEqual(reserve.args, ([1, 2],))

    def test_alternative_stock_failure_keeps_eligible_search_results(self):
        payload, stock, reserve, lookup, log = self._search_stock([None, 125], failure=True)
        self.assertEqual(payload['total_count'], 1)
        item = payload['items'][0]
        self.assertEqual(item['id'], '2')
        self.assertEqual(item['f_fee_cust'], 125)
        self.assertEqual(item['stock_qty'], 10)
        self.assertEqual(item['stock_details']['status'], 'error')
        self.assertIsNone(item['stock_details']['total_free'])
        self.assertEqual(stock, 1)
        self.assertIsNone(reserve)
        self.assertEqual(log, 1)

    def test_main_search_keeps_products_without_customer_history(self):
        payload, stock, reserve, lookup, log = self._search_stock([None, 125], alternative=False)
        self.assertEqual([r['id'] for r in payload['items']], ['1', '2'])
        self.assertEqual(stock, 1)
        self.assertEqual(reserve.args, ([1, 2],))

    def test_alternative_flag_alone_does_not_change_legacy_search(self):
        payload, stock, reserve, lookup, log = self._search_stock([None, 125], opt_in=False)
        self.assertEqual([r['id'] for r in payload['items']], ['1', '2'])
        self.assertEqual(stock, 0)
        self.assertTrue(all('stock_details' not in row for row in payload['items']))

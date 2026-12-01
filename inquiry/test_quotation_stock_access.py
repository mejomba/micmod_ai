from types import SimpleNamespace
from unittest.mock import patch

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

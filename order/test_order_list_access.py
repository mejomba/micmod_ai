"""Role visibility rules are testable without Django or the portal database."""
from types import SimpleNamespace
from unittest import TestCase

from order.order_list_access import (
    ORDER_PRICE_COLUMNS, can_view_order_payments, can_view_order_prices, order_price_values,
    restricted_payment_request, visible_order_filters,
)


class OrderListAccessTests(TestCase):
    def user(self, role, admin=False):
        return SimpleNamespace(base_group=role, is_superuser=admin)

    def keys(self, role, admin=False):
        return [key for key, label in visible_order_filters(self.user(role, admin))]

    def test_trade_filters_unchanged(self):
        self.assertEqual(self.keys('trade'), [
            'all', 'active', 'is_force_order', 'cancel_request',
            'gio_complete', 'gio_incomplete', 'packing_complete', 'packing_incomplete',
            'payment_complete', 'payment_incomplete', 'has_customer_prepaid',
        ])

    def test_sales_filters_unchanged(self):
        self.assertEqual(self.keys('sales'), [
            'all', 'quantity_difference', 'need_sale_admin_confirmation', 'has_error',
            'pcb_item', 'back', 'is_sample', 'is_force_order', 'cancel_denied', 'cancel',
            'has_customer_prepaid', 'duplicated_codes', 'my_orders',
        ])

    def test_superusers_see_same_unique_union_independent_of_role(self):
        expected = set(self.keys('trade')) | set(self.keys('sales')) | {'commitment_date_difference'}
        self.assertEqual(len(expected), 22)
        baseline = self.keys(None, True)
        for role in ('trade', 'sales', 'mac', 'bazar', None):
            with self.subTest(role=role):
                keys = self.keys(role, True)
                self.assertEqual(keys, baseline)
                self.assertEqual(set(keys), expected)
                self.assertEqual(len(keys), len(set(keys)))

    def test_other_roles_do_not_gain_old_filters(self):
        for role in ('mac', 'bazar', None):
            self.assertEqual(self.keys(role), [])

    def test_price_visibility_is_independent_of_payment_access(self):
        for role in ('trade', 'sales', 'mac', 'bazar', None):
            for admin in (True, False):
                user = self.user(role, admin)
                self.assertEqual(can_view_order_prices(user), admin or role in ('mac', 'trade'))
        inactive = self.user('mac')
        inactive.is_active = False
        self.assertFalse(can_view_order_prices(inactive))

    def test_price_projection_and_restricted_fields(self):
        user = self.user('mac')
        order = SimpleNamespace(price_mac=0, price_trade=9, final_price=12, total_price=36,
                                currency=SimpleNamespace(title='Dollar', title_en='USD'))
        self.assertEqual(order_price_values(order), dict(
            price_mac=0, price_trade=9, final_price=12, total_price=36, currency='USD',
        ))
        for name in ORDER_PRICE_COLUMNS:
            self.assertFalse(restricted_payment_request({'columns[0][name]': name}, user))
        for name in ('payment', 'total_paid', 'remaining_amount', 'can_gio', 'payment_info',
                     'has_customer_prepaid', 'order_payment_items__total_amount',
                     'price_inquiry_result__price', 'static_price_inquiry_result', 'price',
                     'order__price_mac', 'payment_summary'):
            for key in ('columns[0][name]', 'columns[1][data]', 'order[0][name]'):
                self.assertTrue(restricted_payment_request({key: name}, user), (key, name))
        for name in ('price_mac', 'price_trade', 'final_price', 'total_price'):
            self.assertTrue(restricted_payment_request({'columns[0][name]': name}, self.user('sales')))

    def test_payment_tools_visibility(self):
        for role in ('trade', 'sales', 'mac', 'bazar', None):
            for admin in (True, False):
                with self.subTest(role=role, admin=admin):
                    self.assertEqual(can_view_order_payments(self.user(role, admin)), admin or role == 'trade')

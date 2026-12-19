from datetime import date
from types import SimpleNamespace
from django.test import TestCase, override_settings
from django.urls import reverse
from order.models import Order, Packing, PackingItem
from order.views import OrderDataTableListView


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class OrderListPackingLinkTests(TestCase):
    def setUp(self):
        self.order = Order.objects.create(quantity=1000, transportation_method='air')
        self.packing = Packing.objects.create(shipment_type='air')
        PackingItem.objects.create(packing=self.packing, order=self.order, quantity=1000)
        self.view = OrderDataTableListView()

    def test_sales_unique_packing_links_and_empty(self):
        PackingItem.objects.create(packing=self.packing, order=self.order, quantity=1)
        link = reverse('order:packing.update', kwargs={'pk': self.packing.pk})
        row = {}
        self.view.customize_row_sales(row, self.order)
        self.assertIn(link, row['packing'])
        self.assertEqual(row['packing'].count(link), 1)
        self.assertEqual(row['packing_quantity'], 1001)
        self.assertEqual(self.view._sales_order_packing_numbers(Order.objects.create(quantity=1)), '-')

    def test_trade_and_mac_packing_links(self):
        link = reverse('order:packing.update', kwargs={'pk': self.packing.pk})
        for method in (self.view.customize_row_trade, self.view.customize_row_mac):
            with self.subTest(method=method.__name__):
                row = {}
                method(row, self.order)
                self.assertIn(link, row['packing'])

    def test_missing_item_renders_sales_row(self):
        self.view.request = SimpleNamespace(user=SimpleNamespace(base_group='sales'), COOKIES={}, GET={}, LANGUAGE_CODE='fa')
        row = {}
        self.view.customize_row(row, self.order)
        self.assertEqual(row['item_brand'], '')
        self.assertIn(reverse('order:packing.update', kwargs={'pk': self.packing.pk}), row['packing'])

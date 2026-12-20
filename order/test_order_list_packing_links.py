from types import SimpleNamespace
from django.test import TestCase, override_settings
from django.urls import resolve, reverse
from order.models import Order, Packing, PackingItem
from order.views import OrderDataTableListView, QuickPackingView


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class OrderListPackingLinkTests(TestCase):
    def setUp(self):
        self.order = Order.objects.create(quantity=1000, transportation_method='air')
        self.packing = Packing.objects.create(shipment_type='air')
        PackingItem.objects.create(packing=self.packing, order=self.order, quantity=1000)
        self.view = OrderDataTableListView()

    def test_quick_packing_route_resolves_to_existing_document_view(self):
        link = reverse('order:quick_packing', kwargs={'pk': self.packing.pk})
        match = resolve(link)
        self.assertIs(match.func.view_class, QuickPackingView)
        self.assertEqual(match.kwargs['pk'], self.packing.pk)
        self.assertTrue(link.endswith(f'/quick_packing/{self.packing.pk}/'))

    def test_sales_unique_packing_links_and_empty(self):
        PackingItem.objects.create(packing=self.packing, order=self.order, quantity=1)
        link = reverse('order:quick_packing', kwargs={'pk': self.packing.pk})
        row = {}
        self.view.customize_row_sales(row, self.order)
        self.assertIn(link, row['packing'])
        self.assertNotIn(reverse('order:packing.update', kwargs={'pk': self.packing.pk}), row['packing'])
        self.assertEqual(row['packing'].count(link), 1)
        self.assertEqual(row['packing_quantity'], 1001)
        self.assertEqual(self.view._sales_order_packing_numbers(Order.objects.create(quantity=1)), '-')

    def test_trade_and_mac_packing_links(self):
        link = reverse('order:quick_packing', kwargs={'pk': self.packing.pk})
        self.assertIsNone(self.order.last_work_flow)
        for method in (self.view.customize_row_trade, self.view.customize_row_mac):
            with self.subTest(method=method.__name__):
                row = {}
                method(row, self.order)
                self.assertIn(link, row['packing'])
                self.assertNotIn(reverse('order:packing.update', kwargs={'pk': self.packing.pk}), row['packing'])
                if method.__name__ == 'customize_row_mac':
                    self.assertEqual(row['last_work_flow'], '-')
                    self.assertEqual(row['gio'], '')

    def test_mac_with_workflow_preserves_status_and_packing_link(self):
        obj = SimpleNamespace(
            last_work_flow=SimpleNamespace(current_state_name='ارسال به تامین کننده'),
            gio_items=self.order.gio_items,
            packing_item_order=self.order.packing_item_order,
        )
        row = {}
        self.view.customize_row_mac(row, obj)
        self.assertEqual(row['last_work_flow'], 'send to supplier')
        self.assertIn(reverse('order:quick_packing', kwargs={'pk': self.packing.pk}), row['packing'])

    def test_missing_item_renders_sales_row(self):
        self.view.request = SimpleNamespace(user=SimpleNamespace(base_group='sales'), COOKIES={}, GET={}, LANGUAGE_CODE='fa')
        row = {}
        self.view.customize_row(row, self.order)
        self.assertEqual(row['item_brand'], '')
        self.assertIn(reverse('order:quick_packing', kwargs={'pk': self.packing.pk}), row['packing'])

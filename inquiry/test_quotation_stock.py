from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from extra_data.models import Item
from inquiry.quotation_stock import attach_stock_details, stock_details


class QuotationStockTests(SimpleTestCase):
    def setUp(self):
        self.item = Item(pk=23, sku='123', sepidar_id_0=42)
        self.snapshot = {'123': {'2__Central': 100, '40__Five': 0, '50__Reserved': 0}}

    def test_totals_zero_negative_and_names(self):
        details = stock_details(self.item, self.snapshot, {'2': 30, '40': 5, '85': 7})
        self.assertEqual(details['total_stock'], 100)
        self.assertEqual(details['total_portal_reserved'], 42)
        self.assertEqual(details['total_free'], 58)
        self.assertEqual([row['warehouse_code'] for row in details['warehouses']], [2, 40, 85])
        self.assertEqual(details['warehouses'][1]['free'], -5)
        self.assertEqual(details['warehouses'][0]['warehouse_name'], 'Central')

    def test_legacy_and_group_calculation_match(self):
        with patch.object(Item, 'reserved_count_in_portal', return_value=30):
            legacy = self.item.free_qty_dict(stock_snapshot=self.snapshot)
        grouped = self.item.free_qty_dict(stock_snapshot=self.snapshot, reservations={'2': 30})
        self.assertEqual(legacy, grouped)

    def test_zero_and_missing_are_distinct(self):
        zero = stock_details(self.item, {'123': {'2__Central': 0}}, {})
        missing = stock_details(self.item, {}, {})
        self.assertEqual(zero['total_free'], 0)
        self.assertIsNone(missing['total_free'])
        self.assertEqual(missing['status'], 'unavailable')
        self.assertEqual(self.item.free_qty_dict(stock_snapshot={}), (0, 0))

    def test_batch_one_snapshot_one_reservation_call(self):
        second = Item(pk=24, sku='456', sepidar_id_0=43)
        a, b = {'price_list': [1]}, {}
        snapshot = dict(self.snapshot, **{'456': {'2__Central': 20}})
        with patch.object(Item, 'stock_quantity_snapshot', return_value=snapshot) as stock, \
                patch.object(Item, 'reserved_counts_in_portal', return_value={23: {'2': 10}}) as reserve:
            attach_stock_details([(a, self.item, False), (b, second, False)])
        stock.assert_called_once_with()
        reserve.assert_called_once_with([23, 24])
        self.assertEqual(a['price_list'], [1])
        self.assertEqual(a['stock_details']['total_free'], 90)
        self.assertEqual(b['stock_details']['total_free'], 20)

    def test_error_preserves_result(self):
        result = {'id': '123', 'price_list': [1]}
        with patch.object(Item, 'stock_quantity_snapshot', side_effect=RuntimeError):
            attach_stock_details([(result, self.item, False)])
        self.assertEqual(result['stock_details']['status'], 'error')
        self.assertEqual(result['price_list'], [1])

    def test_local_does_not_request_stock(self):
        result = {}
        with patch.object(Item, 'stock_quantity_snapshot') as stock:
            attach_stock_details([(result, self.item, True)])
        stock.assert_not_called()
        self.assertEqual(result['stock_details']['status'], 'not_registered')

    def test_remote_match_with_missing_local_sepidar_id(self):
        self.item.sepidar_id_0 = None
        result = {}
        with patch.object(Item, 'stock_quantity_snapshot', return_value=self.snapshot), \
                patch.object(Item, 'reserved_counts_in_portal', return_value={}):
            attach_stock_details([(result, self.item, False)])
        self.assertEqual(result['stock_details']['status'], 'available')

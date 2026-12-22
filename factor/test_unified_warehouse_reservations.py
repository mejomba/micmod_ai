"""Regression coverage for warehouse reservations across factor versions.

Run in the portal test environment:
    python manage.py test factor.test_unified_warehouse_reservations
"""
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

from extra_data.models import Item, ItemStockSummary, PurchaseGroup
from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from factor.services.supply import SupplyLocationService, _wh_entry, attach_supply
from micmod_base.base import Currency
from micmod_base.models import Month, SaleType
from order.models import Order, OrderOrder, WhReserve


class WarehouseSupplyUnitTests(SimpleTestCase):
    def setUp(self):
        self.service = SupplyLocationService()
        self.fi = SimpleNamespace(pk=100, factor_id=20, goods_code_id=1)

    @staticmethod
    def source(*, item_id=1, fi_item_id=1, warehouse=2, qty=30,
               wh_qty=None, factor_id=21, pk=80):
        factor = SimpleNamespace(pk=factor_id, creator_user='owner',
                                 is_deleted=False, cancel=False, sepidar_id=None)
        fi = SimpleNamespace(goods_code_id=fi_item_id, factor_id=factor_id,
                             factor=factor, is_deleted=False)
        wh = SimpleNamespace(item_id=item_id, sepidar_wh_code=warehouse,
                             quantity=qty if wh_qty is None else wh_qty,
                             cancel=False, is_deleted=False, save=Mock())
        return SimpleNamespace(pk=pk, fi=fi, fi_id=200, wh_reserve_id=90,
                               wh_reserve=wh, quantity=qty, is_deleted=False,
                               save=Mock(), order_id=None, order_bazar_id=None)

    def test_free_qty_is_global_but_max_includes_own_reservation(self):
        row = _wh_entry(2, 'Central', 100, self.fi,
                        {(1, 2): [self.source()], (2, 2): [self.source(item_id=2)]},
                        {(2, None): 20}, {(1, 2): 60})
        self.assertEqual(row['free_qty'], 40)
        self.assertEqual(row['max_free_qty'], 60)
        self.assertEqual([r['id'] for r in row['other_reserves']], [80])
        self.assertEqual(row['other_reserves_total'], 30)

    def test_negative_free_keeps_existing_qty_but_cannot_increase_it(self):
        row = _wh_entry(2, 'Central', 10, self.fi, {},
                        {(2, None): 20}, {(1, 2): 30})
        self.assertEqual(row['free_qty'], -20)
        self.assertEqual(row['max_free_qty'], 20)

    def test_exhausted_historical_source_is_retained_without_new_capacity(self):
        row = _wh_entry(2, 'Central', 0, self.fi, {},
                        {(2, 80): 1.5}, {(1, 2): 1.5})
        self.assertEqual(row['other_reserves_total'], 0)
        self.assertEqual(row['other_reserves'][0]['preselected_qty'], 1.5)
        self.assertEqual(row['other_reserves'][0]['max_qty'], 1.5)

    def test_same_invoice_reserves_not_offered_and_fractional_limit(self):
        sources = [self.source(factor_id=20), self.source(pk=81, qty=3.5, wh_qty=2.5)]
        row = _wh_entry(2, 'Central', 100, self.fi, {(1, 2): sources},
                        {(2, 81): 1.25}, {(1, 2): 60})
        self.assertEqual([r['id'] for r in row['other_reserves']], [81])
        self.assertEqual(row['other_reserves'][0]['qty'], 2.5)
        self.assertEqual(row['other_reserves'][0]['max_qty'], 3.75)

    def test_reject_cross_item_transfer_before_mutating_either_reserve(self):
        for source in (self.source(item_id=2), self.source(fi_item_id=2)):
            with self.subTest(source=source), self.assertRaises(ValidationError):
                self.service._take_from_warehouse_reserve(self.fi, source, 1, None)
            source.save.assert_not_called()
            source.wh_reserve.save.assert_not_called()

    def test_reject_cross_warehouse_and_forged_group_before_mutation(self):
        source = self.source()
        for key in (('warehouse', 5, 80), ('market', 9, 80)):
            with self.subTest(key=key), patch.object(
                FactorItemSupplyLocation.objects, 'filter'
            ) as lookup:
                lookup.return_value.first.return_value = source
                with self.assertRaises(ValidationError):
                    self.service._create_from_key(self.fi, key, 1, None)
                source.save.assert_not_called()
                source.wh_reserve.save.assert_not_called()

    def test_transfer_rejects_sent_cancelled_or_insufficient_source(self):
        sent = self.source()
        sent.fi.factor.sepidar_id = 42
        cancelled = self.source()
        cancelled.wh_reserve.cancel = True
        for source in (sent, cancelled, self.source(wh_qty=0.5)):
            with self.subTest(source=source), self.assertRaises(ValidationError):
                self.service._take_from_warehouse_reserve(self.fi, source, 1, None)
            source.save.assert_not_called()

    def test_transfer_merge_targets_same_item_and_warehouse(self):
        source = self.source(qty=30)
        dest_wh = SimpleNamespace(quantity=10, save=Mock())
        dest = SimpleNamespace(quantity=10, wh_reserve=dest_wh, save=Mock())
        related = Mock()
        related.filter.return_value.select_related.return_value.order_by.return_value.first.return_value = dest
        self.fi.factoritemsupplylocation_set = related
        with patch.object(self.service, '_notify_taken'):
            self.service._take_from_warehouse_reserve(self.fi, source, 5, None)
        self.assertEqual((source.quantity, source.wh_reserve.quantity), (25, 25))
        self.assertEqual((dest.quantity, dest_wh.quantity), (15, 15))
        filters = related.filter.call_args.kwargs
        self.assertEqual(filters['wh_reserve__item_id'], 1)
        self.assertEqual(filters['wh_reserve__sepidar_wh_code'], 2)

    def test_verify_on_write_subtracts_the_shared_reservation_total(self):
        item = Mock()
        item.reserved_count_in_portal.return_value = 50
        with patch.object(self.service, '_refresh_stock', return_value=100) as fresh:
            self.assertEqual(self.service.warehouse_free_qty(item, 2, fresh=True), 50)
            fresh.assert_called_once_with(item, 2)
            item.reserved_count_in_portal.assert_called_once_with(2)

    def test_invalid_quantities_fail_before_plan(self):
        fi = SimpleNamespace(quantity=10)
        for bad in (-1, float('nan'), float('inf')):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                self.service._validate(fi, [{
                    'group': 'warehouse', 'source_id': '2',
                    'is_new': False, 'qty_free': bad,
                }])


class WarehouseReservationORMTests(TestCase):
    """Use portal DB fixtures only; no contact with operational Sepidar."""

    @staticmethod
    def insert(model, **kwargs):
        obj = model(**kwargs)
        # Bypass workflows, custom saves and change logs in fixture setup.
        model.objects.bulk_create([obj])
        return obj

    @classmethod
    def setUpTestData(cls):
        cls.group = cls.insert(PurchaseGroup, title='Warehouse Regression Group')
        cls.currency = cls.insert(Currency, title='Warehouse Test', title_en='WHT')
        month = cls.insert(Month, title='Test', month=0)
        cls.sale_type = cls.insert(SaleType, title='Warehouse test', number=901,
                                   month=month, currency=cls.currency)
        cls.item_a = cls.insert(Item, sku='WH-REG-A', part_number='Warehouse REG A',
                                purchase_group=cls.group, sepidar_id_0=90101)
        cls.item_b = cls.insert(Item, sku='WH-REG-B', part_number='Warehouse REG B',
                                purchase_group=cls.group, sepidar_id_0=90102)

    def factor(self, **kwargs):
        fields = {'is_safe': True, 'sale_type': self.sale_type,
                  'currency_ref': self.currency, **kwargs}
        return self.insert(Factor, **fields)

    def fi(self, item, factor=None, **kwargs):
        if factor is None:
            factor = self.factor()
        return self.insert(FactorItem, goods_code=item, factor=factor,
                           quantity=100, **kwargs)

    def allocation(self, fi, qty, *, item=None, warehouse=2, wh_cancel=False, **kwargs):
        reserve = self.insert(WhReserve, item=item or fi.goods_code, quantity=qty,
                              sepidar_wh_code=warehouse, cancel=wh_cancel)
        return self.insert(FactorItemSupplyLocation,
                           fi=fi, wh_reserve=reserve, quantity=qty, **kwargs)

    def legacy_reserves(self):
        factor = self.factor(is_safe=False)
        order = self.insert(Order, item=self.item_a, quantity=15, is_wh=True,
                            receipt_in_wh=True, sepidar_wh_code=2)
        first = self.fi(self.item_a, factor, supply_locations=order)
        second = self.fi(self.item_a, factor, supply_locations=order)
        # Count the received order once; do not also count its linked reserve.
        self.insert(OrderOrder, fi=first, item=self.item_a, order_rel=order,
                    sepidar_wh_code=2, quantity=15)
        self.insert(OrderOrder, fi=second, item=self.item_a, sepidar_wh_code=2,
                    quantity=5)

    def test_old_new_active_only_and_item_warehouse_isolation(self):
        self.legacy_reserves()
        self.allocation(self.fi(self.item_a), 30, wh_code=None)
        self.allocation(self.fi(self.item_a), 4, warehouse=5)
        self.allocation(self.fi(self.item_b), 10)
        self.allocation(self.fi(self.item_a, self.factor(sepidar_id=123)), 90)
        self.allocation(self.fi(self.item_a, self.factor(cancel=True)), 90)
        self.allocation(self.fi(self.item_a, self.factor(is_deleted=True)), 90)
        self.allocation(self.fi(self.item_a), 90, is_deleted=True)
        self.allocation(self.fi(self.item_a), 90, wh_cancel=True)
        self.allocation(self.fi(self.item_a, is_deleted=True), 90)
        self.allocation(self.fi(self.item_a), 0)
        self.assertEqual(self.item_a.reserved_count_in_portal('2'), 50)
        self.assertEqual(Item.reserved_quantities_in_portal(
            [self.item_a.pk, self.item_b.pk], [2, 5]
        ), {(self.item_a.pk, 2): 50, (self.item_a.pk, 5): 4,
            (self.item_b.pk, 2): 10})

    def test_batch_display_matches_list_and_does_not_offer_other_products(self):
        self.legacy_reserves()
        current_factor = self.factor()
        row_a = self.fi(self.item_a, current_factor)
        row_b = self.fi(self.item_b, current_factor)
        own = self.allocation(row_a, 20)
        other_a = self.allocation(self.fi(self.item_a), 10)
        self.allocation(self.fi(self.item_b), 40)
        # A corrupt allocation is still counted against the physical item,
        # but it is never visible as a borrowable reservation.
        self.allocation(self.fi(self.item_b), 3, item=self.item_a)
        stock = {self.item_a.sku: {'2__Central': 100},
                 self.item_b.sku: {'2__Central': 200}}
        with patch.object(Item, 'stock_quantity_snapshot', return_value=stock):
            attach_supply([row_a, row_b])
            _, free_text, _ = self.item_a.qty_str()
        wh_a = row_a.supply['warehouses'][0]
        wh_b = row_b.supply['warehouses'][0]
        self.assertEqual(wh_a['free_qty'], 47)
        self.assertIn('47', free_text)
        self.assertEqual(wh_a['max_free_qty'], 67)
        self.assertEqual(wh_a['preselected_qty_free'], own.quantity)
        self.assertEqual([row['id'] for row in wh_a['other_reserves']], [other_a.pk])
        self.assertEqual(wh_b['free_qty'], 160)
        self.assertEqual(wh_b['other_reserves_total'], 40)

    def test_snapshot_uses_sku_not_portal_pk_and_cache(self):
        data = {self.item_a.sku: {'2__Central': 100}}
        with patch('extra_data.models.cache.get', return_value=None), patch(
            'extra_data.models.cache.set'
        ) as cache_set, patch(
            'extra_data.models.SepidarApiCall.get_stock_quantity_list', return_value=data
        ):
            self.assertEqual(Item.stock_quantity_snapshot(), data)
            cache_set.assert_called_once_with('all_stock_quantity', data, 120)
            self.assertEqual(ItemStockSummary.objects.get(item=self.item_a, stockref=2).quantity, 100)
        with patch('extra_data.models.cache.get', return_value=data), patch(
            'extra_data.models.SepidarApiCall.get_stock_quantity_list'
        ) as remote:
            self.assertEqual(Item.stock_quantity_snapshot(), data)
            remote.assert_not_called()

    def test_keep_own_warehouse_when_stock_missing_from_snapshot(self):
        row = self.fi(self.item_a)
        self.allocation(row, 20)
        with patch.object(Item, 'stock_quantity_snapshot', return_value={}):
            attach_supply([row])
            _, free_text, has_reserves = self.item_a.qty_str()
        self.assertIn('-20', free_text)
        self.assertTrue(has_reserves)
        wh = row.supply['warehouses'][0]
        self.assertEqual(wh['free_qty'], -20)
        self.assertEqual(wh['max_free_qty'], 20)
        self.assertEqual(wh['preselected_qty_free'], 20)

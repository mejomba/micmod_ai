"""Regression coverage for warehouse reservations across factor versions.

Run in the portal test environment:
    python manage.py test factor.test_unified_warehouse_reservations
"""
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import SimpleTestCase, TestCase

from extra_data.models import Item, ItemStockSummary, PurchaseGroup
from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from factor.services.supply import SupplyLocationService, _wh_entry, attach_supply
from micmod_base.base import Currency
from micmod_base.models import Month, SaleType
from order.models import Order, OrderOrder, WhReserve
from sepidar.data import SepidarDataFactory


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

    # HOTFIX-004. Exercise the normal supply service with synthetic stock only.
    @staticmethod
    def selection(code, qty):
        return dict(group='warehouse', source_id=code, is_new=False,
                    qty_free=qty, from_reserves=[])

    def test_selectable_names_and_per_product_legacy_and_safe_totals(self):
        names = {2: 'Central', 61: 'Sample', 73: 'Resalat'}
        stock = {item.sku: {f'{code}__{name}': 100 for code, name in names.items()}
                 for item in (self.item_a, self.item_b)}
        stock[self.item_a.sku]['5__Unrelated'] = 900
        for i, code in enumerate(names, start=1):
            legacy = self.fi(self.item_a, self.factor(is_safe=False))
            self.insert(OrderOrder, fi=legacy, item=self.item_a, quantity=i, sepidar_wh_code=code)
            self.allocation(self.fi(self.item_a), i * 10, warehouse=code)
        self.allocation(self.fi(self.item_b), 9, warehouse=61)
        a, b = self.fi(self.item_a), self.fi(self.item_b)
        with patch.object(Item, 'stock_quantity_snapshot', return_value=stock):
            attach_supply([a, b])
        cards = a.supply['warehouses']
        self.assertEqual([(w['id'], w['name']) for w in cards], list(names.items()))
        self.assertEqual([w['free_qty'] for w in cards], [89, 78, 67])
        self.assertEqual([w['other_reserves_total'] for w in cards], [10, 20, 30])
        self.assertEqual([w['free_qty'] for w in b.supply['warehouses']], [100, 91, 100])

    def test_unlisted_warehouse_stays_on_its_own_row_only(self):
        saved = self.fi(self.item_a)
        fresh = FactorItem(goods_code=self.item_a, quantity=100)
        loc = self.allocation(saved, 8, warehouse=5)
        stock = {self.item_a.sku: {'5__Other': 30, '61__Sample': 40}}
        with patch.object(Item, 'stock_quantity_snapshot', return_value=stock):
            attach_supply([saved, fresh])
        self.assertEqual([w['id'] for w in fresh.supply['warehouses']], [61])
        card, sample = saved.supply['warehouses']
        self.assertEqual((card['id'], card['free_qty'], card['preselected_qty_free']), (5, 22, 8))
        self.assertEqual(sample['id'], 61)
        with patch.object(Item, 'stock_quantity_snapshot', return_value={}):
            attach_supply([saved, fresh])
        self.assertEqual(fresh.supply['warehouses'], [])
        retained, = saved.supply['warehouses']
        self.assertEqual((retained['id'], retained['preselected_qty_free']), (5, 8))
        SupplyLocationService().sync_factor_item(saved, [self.selection(5, 8)], None)
        self.assertEqual(FactorItemSupplyLocation.objects.get(fi=saved).pk, loc.pk)

    def test_zero_and_missing_stock_retain_only_selected_cards(self):
        stock = {self.item_a.sku: {'2__Central': 0, '61__Sample': 0}}
        rows = [self.fi(self.item_a) for _ in range(3)]
        self.allocation(rows[0], 7, warehouse=61)
        self.allocation(rows[1], 9, warehouse=73)
        with patch.object(Item, 'stock_quantity_snapshot', return_value=stock):
            attach_supply(rows)
        self.assertEqual(rows[2].supply['warehouses'], [])
        for row, code, name, qty in [(rows[0], 61, 'Sample', 7), (rows[1], 73, Order.sepidar_wh_map[73], 9)]:
            card, = row.supply['warehouses']
            self.assertEqual((card['id'], card['name'], card['max_free_qty']), (code, name, qty))
            self.assertEqual(card['free_qty'], -qty)

    def test_create_grow_reduce_and_remove_refresh_the_selected_stock(self):
        service = SupplyLocationService()
        user = get_user_model().objects.create_user(username='warehouse-editor')
        for code in (2, 61, 73):
            row = self.fi(self.item_a, creator_user=user)
            with self.subTest(code=code), patch('factor.services.supply.SepidarItemStock.objects.using') as db:
                query = db.return_value.filter
                query.return_value.aggregate.return_value = {'total': 60}
                for qty in (20, 60, 12):
                    service.sync_factor_item(row, [self.selection(code, qty)], user)
                    loc = FactorItemSupplyLocation.objects.get(fi=row)
                    if qty == 20:
                        ids = loc.pk, loc.wh_reserve_id
                    self.assertEqual((loc.pk, loc.wh_reserve_id), ids)
                    self.assertEqual((loc.quantity, loc.wh_reserve.quantity), (qty, qty))
                    self.assertEqual(loc.wh_reserve.sepidar_wh_code, code)
                    self.assertEqual(self.item_a.reserved_count_in_portal(code), qty)
                service.sync_factor_item(row, [], user)
                self.assertEqual(self.item_a.reserved_count_in_portal(code), 0)
                self.assertFalse(WhReserve.objects.filter(pk=ids[1]).exists())
                self.assertFalse(FactorItemSupplyLocation.objects.filter(pk=ids[0]).exists())
                self.assertEqual(db.call_count, 2)
                db.assert_called_with('sepidar')
                self.assertEqual(query.call_count, 2)
                for call in query.call_args_list:
                    self.assertEqual(call.kwargs, dict(itemref_id=90101, stockref=code,
                                                       fiscalyearref=service.fiscalyearref))

    def test_insufficient_fresh_inventory_rejects_create_and_growth(self):
        service = SupplyLocationService()
        for code in (61, 73):
            row = self.fi(self.item_a)
            self.allocation(self.fi(self.item_a), 8, warehouse=code)
            with patch.object(service, '_refresh_stock', return_value=10):
                with self.assertRaises(ValidationError):
                    service.sync_factor_item(row, [self.selection(code, 3)], None)
                self.assertFalse(FactorItemSupplyLocation.objects.filter(fi=row).exists())
                loc = self.allocation(row, 2, warehouse=code)
                with self.assertRaises(ValidationError):
                    service.sync_factor_item(row, [self.selection(code, 3)], None)
                loc.refresh_from_db()
                self.assertEqual((loc.quantity, loc.wh_reserve.quantity), (2, 2))

    def test_mixed_warehouses_on_one_row_rejected_before_writing(self):
        row = self.fi(self.item_a)
        loc = self.allocation(row, 20, warehouse=61)
        with self.assertRaises(ValidationError):
            SupplyLocationService().sync_factor_item(
                row, [self.selection(61, 10), self.selection(73, 10)], None)
        saved = FactorItemSupplyLocation.objects.get(fi=row)
        self.assertEqual((saved.pk, saved.quantity, saved.wh_reserve.quantity), (loc.pk, 20, 20))

    def test_independent_rows_reopen_and_invoice_stockrefs_without_submission(self):
        service = SupplyLocationService()
        factor = self.factor(self_discount=0, is_official=False)
        user = get_user_model().objects.create_user(username='warehouse-sales')
        codes = [2, 61, 73]
        stock = {self.item_a.sku: {f'{c}__{Order.sepidar_wh_map[c]}': 150 for c in codes}}
        with patch.object(service, '_refresh_stock', return_value=150):
            for code in codes:
                row = self.fi(self.item_a, factor, price=1000, creator_user=user)
                service.sync_factor_item(row, [self.selection(code, 100)], user)
        saved = Factor.objects.get(pk=factor.pk)
        rows = list(saved.factoritem_set.order_by('pk'))
        with patch.object(Item, 'stock_quantity_snapshot', return_value=stock):
            attach_supply(rows)
        for row, code in zip(rows, codes):
            selected, = [w for w in row.supply['warehouses'] if w['preselected_qty_free']]
            self.assertEqual((selected['id'], selected['preselected_qty_free']), (code, 100))
            self.assertEqual(selected['name'], Order.sepidar_wh_map[code])
        with patch('requests.sessions.Session.request', side_effect=AssertionError('No HTTP')):
            lines = SepidarDataFactory._get_invoice_item_data(saved)
        self.assertEqual([(line['itemref'], line['stockref']) for line in lines],
                         [(90101, code) for code in codes])

    def test_line_delete_and_cancellation_release_warehouse_stock(self):
        service = SupplyLocationService()
        for code in (61, 73):
            row = self.fi(self.item_a, self.factor(tracking_code=f'WH-{code}'))
            loc = self.allocation(row, 25, warehouse=code)
            if code == 61:
                service.delete_factor_item(row, None)
                self.assertFalse(FactorItem.objects.filter(pk=row.pk).exists())
            else:
                service.cancel_factor(row.factor, None)
                self.assertTrue(Factor.objects.get(pk=row.factor_id).cancel)
            self.assertFalse(WhReserve.objects.filter(pk=loc.wh_reserve_id).exists())
            self.assertFalse(FactorItemSupplyLocation.objects.filter(pk=loc.pk).exists())
            self.assertEqual(self.item_a.reserved_count_in_portal(code), 0)

    def test_transfer_policy_source_isolation_and_submitted_factor_guard(self):
        service = SupplyLocationService()
        dest = self.fi(self.item_a)
        for code in (61, 73):
            source = self.allocation(self.fi(self.item_a), 20, warehouse=code)
            take = dict(self.selection(code, 0), from_reserves=[dict(reserve_id=source.pk, qty=4)])
            with patch.object(service, '_can_take_from_others', return_value=False):
                with self.assertRaises(PermissionDenied):
                    service.sync_factor_item(dest, [take], None)
            for invalid in (self.fi(self.item_b), self.fi(self.item_a, source.fi.factor),
                            self.fi(self.item_a, self.factor(sepidar_id=code))):
                with self.assertRaises(ValidationError):
                    service.sync_factor_item(invalid, [take], None)
            source.refresh_from_db()
            self.assertEqual((source.quantity, source.wh_reserve.quantity), (20, 20))
            self.assertFalse(FactorItemSupplyLocation.objects.filter(fi=dest).exists())

    def test_allowed_transfer_preserves_item_and_warehouse_totals(self):
        service = SupplyLocationService()
        user = get_user_model().objects.create_user(username='warehouse-transfer')
        for code in (61, 73):
            source = self.allocation(self.fi(self.item_a, self.factor(creator_user=user)),
                                     20, warehouse=code)
            dest = self.fi(self.item_a, self.factor(creator_user=user))
            take = dict(self.selection(code, 0), from_reserves=[dict(reserve_id=source.pk, qty=4)])
            service.sync_factor_item(dest, [take], user)
            source.refresh_from_db()
            moved = FactorItemSupplyLocation.objects.get(fi=dest)
            self.assertEqual((source.quantity, source.wh_reserve.quantity), (16, 16))
            self.assertEqual((moved.quantity, moved.wh_reserve.quantity), (4, 4))
            self.assertEqual((moved.wh_reserve.item_id, moved.wh_reserve.sepidar_wh_code),
                             (self.item_a.pk, code))
            self.assertEqual(self.item_a.reserved_count_in_portal(code), 20)

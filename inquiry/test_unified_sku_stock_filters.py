"""6D-4 isolated cache/ORM parity and bounded-query regression."""
import json
from unittest.mock import patch

from django.db import connection
from django.db.models import Sum
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext

from core.unified_filters import FilterValidationError
from extra_data.models import Item
from extra_data.stock_reservation import grouped_reservations
from factor.models import Factor, FactorItem
from micmod_base.models import Currency, Month, SaleType
from order.models import Order, OrderOrder
from inquiry import test_unified_sku_filters as baseline
from inquiry.sku_stock_filters import StockUnavailable, evaluate_stock, matches, StockRow
from inquiry.unified_sku_filters import MARKER, filtered_queryset, validate_request, sku_schema
from inquiry.unified_sku_filter_views import sku_filter_preview
from inquiry.views import SkuListDataTableView
from core.views import CustomAjaxDataTable


class SkuStockTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        baseline.SkuUnifiedBackendTests.setUpTestData.__func__(cls)
        currency = Currency.objects.create(title="UF6D4", title_en="UF6D4")
        month = Month.objects.bulk_create([Month(title="UF6D4", month=1)])[0]
        sale = SaleType.objects.bulk_create([SaleType(title="UF6D4", number=1, month=month, currency=currency)])[0]
        open_factor, sent_factor = Factor.objects.bulk_create([
            Factor(sale_type=sale, currency_ref=currency),
            Factor(sale_type=sale, currency_ref=currency, sepidar_id=1234)])
        def receipt(item, qty, **kwargs):
            return Order(item=item, quantity=qty, is_wh=True, receipt_in_wh=True,
                         sepidar_wh_code=2, **kwargs)
        r, canceled, shortage, deleted, invoiced = Order.objects.bulk_create([
            receipt(cls.a, 4), receipt(cls.a, 100, cancel=True),
            receipt(cls.a, 100, is_kasri=True), receipt(cls.a, 100, is_deleted=True),
            receipt(cls.a, 100)])
        fi1, fi2, sent = FactorItem.objects.bulk_create([
            FactorItem(factor=open_factor, supply_locations=r),
            FactorItem(factor=open_factor, supply_locations=r),
            FactorItem(factor=sent_factor, supply_locations=invoiced)])
        OrderOrder.objects.bulk_create([
            OrderOrder(item=cls.a, sepidar_wh_code=2, quantity=50, order_rel=r, fi=fi1),
            OrderOrder(item=cls.a, sepidar_wh_code=2, quantity=2, fi=fi2),
            OrderOrder(item=cls.a, sepidar_wh_code=28, quantity=7, order_rel=r),
            OrderOrder(item=cls.a, sepidar_wh_code=2, quantity=90, fi=sent),
            OrderOrder(item=cls.a, sepidar_wh_code=2, quantity=90, is_deleted=True),
            OrderOrder(item=cls.b, sepidar_wh_code=2, quantity=-3),
            OrderOrder(item=cls.b, sepidar_wh_code=2, quantity=None),
        ])
        cls.snapshot = {cls.a.sku: {"2__Central": 10, "28__Customs": 5},
                        cls.b.sku: {"2__Central": 8, "28__Customs": -8},
                        cls.c.sku: {"2__Central": 0},
                        cls.deleted.sku: {"2__Central": 1}}

    def scope(self):
        return Item.objects.get_access_object(self.user).filter(pk__in=self.ids)

    def evaluate(self, values, snapshot=None, scope=None):
        with patch("inquiry.sku_stock_filters.cache.get", return_value=self.snapshot if snapshot is None else snapshot):
            return evaluate_stock(self.scope() if scope is None else scope, values)

    def request(self, data):
        request = RequestFactory().post("/", {MARKER: "1", **data})
        request.user = self.user
        request._dont_enforce_csrf_checks = True
        return request

    def test_grouped_reservation_parity_overlap_join_and_clamp(self):
        def frozen_reference(item, code):
            # Independent exact legacy predicates; do not call the new shared
            # source builder here, otherwise a source regression could self-pass.
            receipts = Order.objects.filter(
                item=item, is_wh=True, receipt_in_wh=True, sepidar_wh_code=code,
                is_deleted=False, factor_items__factor__sepidar_id__isnull=True,
                cancel=False, is_kasri=False)
            excluded = receipts.values_list("id", flat=True)
            receipt = receipts.aggregate(total=Sum("quantity"))["total"] or 0
            allocation = OrderOrder.objects.filter(
                sepidar_wh_code__isnull=False, sepidar_wh_code=code, item=item,
                fi__factor__sepidar_id__isnull=True).exclude(
                    order_rel_id__in=excluded).aggregate(total=Sum("quantity"))["total"] or 0
            result = allocation + receipt
            return 0 if not result or result < 0 else result
        result = grouped_reservations(self.ids, [2, 28])
        self.assertEqual(self.a.reserved_count_in_portal(2), 10)
        self.assertEqual(self.a.reserved_count_in_portal(28), 7)
        for item in (self.a, self.b, self.c):
            for code in (2, 28):
                expected = frozen_reference(item, code)
                self.assertEqual(item.reserved_count_in_portal(code), expected)
                self.assertEqual(result.get((item.pk, code), 0), expected)
        self.assertEqual(result.get((self.b.pk, 2)), 0)

    def test_snapshot_matches_legacy_free_helper(self):
        selected = self.evaluate({"stock_presence": "known"})
        with patch("extra_data.models.cache.get", return_value=self.snapshot):
            for item in (self.a, self.b):
                expected = item.free_qty_dict()
                actual = {str(r.code): {"sepidar": r.sepidar, "free": r.free}
                          for r in selected.rows_by_pk[item.pk]}
                self.assertEqual(actual, expected)

    def test_known_zero_unknown_and_selected_warehouse(self):
        for values, expected in [
            ({"stock_warehouse": "wh_2", "stock_free": "zero"}, [self.a.pk]),
            ({"stock_presence": "unknown"}, [self.c.pk]),
            ({"stock_warehouse": "wh_2"}, [self.a.pk, self.b.pk]),
            ({"stock_sepidar": "zero"}, [self.b.pk]),
            ({"stock_warehouse": "wh_28", "stock_sepidar": "negative"}, [self.b.pk]),
        ]:
            with self.subTest(values=values):
                self.assertEqual(set(self.evaluate(values).matched_ids), set(expected))

    def test_any_negative_independent_from_selected_warehouse(self):
        row1, row2 = StockRow(2, "A", 100, 30), StockRow(28, "B", 20, 35)
        self.assertTrue(matches((row1, row2), {"stock_free": "positive", "stock_any_negative": "yes"}))
        self.assertTrue(matches((row1, row2), {"stock_warehouse": "wh_2", "stock_free": "positive", "stock_any_negative": "yes"}))
        self.assertFalse(matches((row1, row2), {"stock_free": "negative"}))

    def test_sign_and_reservation_intersection(self):
        self.assertEqual(self.evaluate({"stock_free": "negative", "stock_reserved": "reserved"}).matched_ids, [self.a.pk])
        self.assertEqual(self.evaluate({"stock_free": "zero", "stock_reserved": "unreserved"}).matched_ids, [self.b.pk])
        self.assertEqual(self.evaluate({"stock_warehouse": "wh_28", "stock_free": "negative", "stock_reserved": "unreserved"}).matched_ids, [self.b.pk])

    def test_invalid_or_unavailable_snapshot_fails_closed(self):
        for bad in (None, {}, [], {"error": "bad"}, {"x": {"bad": 1}},
                    {"x": {"2__A": float("nan")}}, {"x": {"2__A": 1, "2__B": 2}}):
            with self.subTest(bad=bad), patch("inquiry.sku_stock_filters.cache.get", return_value=bad):
                with self.assertRaises(StockUnavailable):
                    evaluate_stock(self.scope(), {"stock_presence": "unknown"})

    def test_schema_wire_validation_and_scope(self):
        schema = sku_schema(self.user)
        self.assertIn("wh_2", schema["warehouseLabels"])
        for bad in ({"uf.stock_warehouse": "wh_999999"},
                    {"uf.stock_free": ["zero", "negative"]},
                    {"uf.stock_presence": "unknown", "uf.stock_reserved": "reserved"}):
            with self.subTest(bad=bad), self.assertRaises(FilterValidationError):
                validate_request(self.user, self.request(bad).POST)
        mode, raw = validate_request(self.user, self.request({"uf.stock_free": "negative", "uf.part_number": "Alpha"}).POST)
        with patch("inquiry.sku_stock_filters.cache.get", return_value=self.snapshot):
            qs = filtered_queryset(self.user, self.scope(), mode, raw, SkuListDataTableView()._legacy_initial_queryset)
            self.assertEqual(list(qs.values_list("pk", flat=True)), [self.a.pk])
            restricted = filtered_queryset(self.user, self.scope().filter(pk=self.b.pk), mode, raw, SkuListDataTableView()._legacy_initial_queryset)
            self.assertFalse(restricted.exists())

    def test_preview_and_table_error_do_not_fallback(self):
        req = self.request({"draw": "7", "start": "0", "length": "25", "uf.stock_presence": "unknown"})
        with patch("inquiry.sku_stock_filters.cache.get", return_value=None), patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api:
            response = sku_filter_preview(req)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(json.loads(response.content)["filter_errors"]["_"], "stock_unavailable")
            view = SkuListDataTableView()
            view.setup(req)
            with patch.object(CustomAjaxDataTable, "get", side_effect=lambda *a, **k: view.get_initial_queryset(req)):
                response = view.get(req)
            body = json.loads(response.content)
            self.assertEqual((body["draw"], body["data"], body["recordsFiltered"]), (7, [], 0))
            self.assertEqual(body["filter_errors"]["_"], "stock_unavailable")
            api.assert_not_called()

    def test_query_count_constant_and_no_external_refresh(self):
        scope = self.scope()
        small = scope.filter(pk=self.a.pk)
        with patch("inquiry.sku_stock_filters.cache.get", return_value=self.snapshot), \
                patch("extra_data.models.Item.free_qty_dict") as per_item, \
                patch("extra_data.models.Item.reserved_count_in_portal") as reserve, \
                patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api:
            with CaptureQueriesContext(connection) as one:
                evaluate_stock(small, {"stock_presence": "known"})
            with CaptureQueriesContext(connection) as many:
                evaluate_stock(scope, {"stock_presence": "known"})
            self.assertEqual(len(one), 3)
            self.assertEqual(len(many), 3)
            per_item.assert_not_called()
            reserve.assert_not_called()
            api.assert_not_called()

    def test_marked_table_reuses_evaluated_rows(self):
        req = self.request({"uf.stock_free": "negative"})
        view = SkuListDataTableView()
        view.setup(req)
        # Both modules import the same Django ConnectionProxy. Patching
        # its get method twice overwrites the first mock and breaks cleanup.
        # Replace each module's cache binding independently instead.
        with patch("inquiry.sku_stock_filters.cache") as cache_read, \
                patch("inquiry.views.cache") as render_cache, \
                patch("extra_data.models.Item.reserved_count_in_portal") as reserve, \
                patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api:
            cache_read.get.return_value = self.snapshot
            qs = view.get_initial_queryset(req)
            obj = qs.get(pk=self.a.pk)
            stock, free = view.qty_str(obj)
            self.assertIn("Central", stock)
            self.assertIn("جمع: 15", stock)
            self.assertIn("-2", free)
            self.assertIn("getPortalReserveQuantity", free)
            self.assertFalse(view.get_response_metadata(qs)["sku_bulk_available"])
            cache_read.get.assert_called_once_with("all_stock_quantity")
            render_cache.get.assert_not_called()
            render_cache.set.assert_not_called()
            reserve.assert_not_called()
            api.assert_not_called()

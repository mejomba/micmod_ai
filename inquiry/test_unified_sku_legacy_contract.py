"""6D-1 pre-migration characterization on synthetic data only.
No live Sepidar, cache mutation, bulk cost update or production HTTP calls.
These are reference contracts, not authorization approval of legacy endpoints.
"""
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ajax_datatable import AjaxDatatableView
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models import CharField, Q
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import resolve, reverse

from extra_data.models import Item, ItemStockSummary, PurchaseGroup
from extra_data.views import SkuListView
from inquiry.test_unified_sku_legacy_reference import LegacySkuColumns
from inquiry.views import SkuListDataTableView
from inventory.views import ReceiptList, ReceiptDetailList
from tools.utils import build_column_filter


class SkuLegacyPresentationTests(SimpleTestCase):
    def test_routes_remain_separate(self):
        for name, view in (
            ("extra_data:sku.list", SkuListView),
            ("inquiry:sku.list.datatable", SkuListDataTableView),
            ("inventory:receipt.list", ReceiptList),
            ("inventory:receipt_detail.list", ReceiptDetailList),
        ):
            self.assertIs(resolve(reverse(name)).func.view_class, view)

    def test_column_contract_matches_frozen_reference(self):
        # Isolate mutable class definitions per request in the test. This
        # deliberately does not bless possible cross-request mutation in legacy.
        for mode in ("", "sales_user", "not_confirm", "weight_percentage", "package_weight_percentage"):
            for groups, superuser in (([], False), (["technical_admin"], False),
                                      (["CEO"], False), (["total_admin"], False),
                                      (["CEO", "total_admin"], False), ([], True)):
                with self.subTest(mode=mode, groups=groups, superuser=superuser):
                    group_manager = Mock()
                    group_manager.values_list.return_value = groups
                    group_manager.filter.return_value.exists.return_value = "CEO" in groups
                    request = RequestFactory().post("/", {"q": mode})
                    request.user = SimpleNamespace(groups=group_manager, is_superuser=superuser)
                    before, after = LegacySkuColumns(), SkuListDataTableView()
                    for view in (before, after):
                        view.request = request
                        view.column_defs = deepcopy(type(view).column_defs)
                    with patch.object(AjaxDatatableView, "get_column_defs",
                                      lambda view, req: view.column_defs):
                        self.assertEqual(after.get_column_defs(request), before.get_column_defs(request))

    def test_native_search_and_paging_contract(self):
        view = SkuListDataTableView()
        self.assertEqual(view.search_values_separator, "+")
        self.assertEqual(view.not_search_values_separator, "|")
        self.assertTrue(view.show_date_filters)
        self.assertTrue(view.show_column_filters)
        self.assertEqual(view.length_menu, [[10, 25, 50, 100, 500], [10, 25, 50, 100, 500]])
        self.assertEqual(view.render_row_details_template_name, "inquiry_detail_on_item_list.html")

    def test_native_positive_terms_keep_or_semantics(self):
        column = Mock(has_choices_available=False, model_field=CharField())
        column.get_field_search_path.return_value = "part_number"
        self.assertEqual(build_column_filter("part_number", column,
                         {"lookup_field": "__icontains"}, ["alpha", "beta"], False),
                         Q(part_number__icontains="alpha") | Q(part_number__icontains="beta"))

    def test_native_negative_terms_characterize_legacy_or(self):
        # Characterization, not an endorsement of this surprising OR behavior.
        # A future change to AND needs explicit approval and a revised contract.
        column = Mock(has_choices_available=False, model_field=CharField())
        column.get_field_search_path.return_value = "part_number"
        self.assertEqual(build_column_filter("part_number", column,
                         {"lookup_field": "__icontains"}, None, False, ["", "alpha", "beta"]),
                         ~Q(part_number__icontains="alpha") | ~Q(part_number__icontains="beta"))


class SkuLegacyStockTests(SimpleTestCase):
    def fake_item(self):
        return SimpleNamespace(sku="600001", total_quantity=15,
                               reserved_count_in_portal=Mock(side_effect=lambda code: {"2": 12, "28": 1}[code]))

    def test_free_quantity_per_warehouse_including_negative(self):
        item = self.fake_item()
        with patch("extra_data.models.cache") as cache, patch("extra_data.models.SepidarApiCall.get_stock_quantity_list") as api:
            cache.get.return_value = {"600001": {"2__انبار الف": 10, "28__انبار ب": 5, "51__انبار صفر": 0}}
            result = Item.free_qty_dict(item)
        self.assertEqual(result, {"2": {"sepidar": 10, "free": -2}, "28": {"sepidar": 5, "free": 4}})
        self.assertEqual([call.args for call in item.reserved_count_in_portal.call_args_list], [("2",), ("28",)])
        api.assert_not_called()
        cache.set.assert_not_called()

    def test_missing_stock_legacy_return_shape(self):
        item = self.fake_item()
        with patch("extra_data.models.cache") as cache, patch("extra_data.models.SepidarApiCall.get_stock_quantity_list") as api:
            cache.get.return_value = {"other": {"2__انبار": 1}}
            self.assertEqual(Item.free_qty_dict(item), (0, 0))
        api.assert_not_called()
        item.reserved_count_in_portal.assert_not_called()

    @override_settings(SEPIDAR_CONST_DATA={"fiscalyearref": 42})
    def test_cold_cache_upsert_is_mocked_and_uses_fiscal_year(self):
        item = self.fake_item()
        stocks = {"600001": {"2__انبار الف": 10}}
        with patch("extra_data.models.cache") as cache, patch("extra_data.models.SepidarApiCall.get_stock_quantity_list", return_value=stocks) as api, patch.object(ItemStockSummary.objects, "bulk_create") as upsert:
            cache.get.return_value = None
            self.assertEqual(Item.free_qty_dict(item), {"2": {"sepidar": 10, "free": -2}})
        api.assert_called_once_with()
        cache.set.assert_called_once_with("all_stock_quantity", stocks, 120)
        rows = upsert.call_args.args[0]
        self.assertEqual(len(rows), 1)
        self.assertEqual((str(rows[0].item_id), str(rows[0].stockref), rows[0].quantity, rows[0].fiscalyearref),
                         ("600001", "2", 10, 42))
        self.assertTrue(upsert.call_args.kwargs["update_conflicts"])
        self.assertEqual(upsert.call_args.kwargs["unique_fields"], ["item", "fiscalyearref", "stockref"])

    def test_table_render_keeps_warehouse_and_reserve_modal(self):
        item = self.fake_item()
        with patch("inquiry.views.cache") as cache, patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api:
            cache.get.return_value = {"600001": {"2__انبار الف": 10, "28__انبار ب": 5, "51__انبار صفر": 0}}
            stock, free = SkuListDataTableView().qty_str(item)
        self.assertIn("10", stock)
        self.assertIn("15", stock)
        self.assertIn("-2", free)
        self.assertIn("getPortalReserveQuantity", free)
        self.assertNotIn("صفر", stock)
        api.assert_not_called()


class SkuLegacyQueryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.sales, cls.other = User.objects.bulk_create([User(username="uf6d-sales"), User(username="uf6d-other")])
        cls.sales.groups.add(Group.objects.get_or_create(name="sales_user")[0])
        group = PurchaseGroup.objects.bulk_create([PurchaseGroup(title="UF6D fixture purchase group")])[0]
        cls.a, cls.b, cls.c, cls.deleted = Item.objects.bulk_create([
            Item(sku="96000001", part_number="UF6D-A", purchase_group=group, creator_user=cls.sales, technical_confirm=True),
            Item(sku="96000002", part_number="UF6D-B", purchase_group=group, creator_user=cls.other, technical_confirm=False),
            Item(sku="96000003", part_number="UF6D-C", purchase_group=group, creator_user=cls.sales, technical_confirm=False),
            Item(sku="96000004", part_number="UF6D-D", purchase_group=group, creator_user=cls.sales, is_deleted=True),
        ])
        cls.ids = [row.pk for row in (cls.a, cls.b, cls.c, cls.deleted)]
        ItemStockSummary.objects.bulk_create([
            ItemStockSummary(item=cls.a, stockref=2, fiscalyearref=42, quantity=2),
            ItemStockSummary(item=cls.a, stockref=28, fiscalyearref=42, quantity=3),
            ItemStockSummary(item=cls.b, stockref=2, fiscalyearref=42, quantity=10),
        ])

    def queryset(self, mode="", user=None):
        request = RequestFactory().post("/", {"q": mode, "status_array": "[]"})
        request.user = user or self.other
        view = SkuListDataTableView()
        view.setup(request)
        return view.get_initial_queryset(request).filter(pk__in=self.ids)

    def test_public_non_deleted_scope_for_authenticated_users(self):
        expected = {self.a.pk, self.b.pk, self.c.pk}
        for user in (self.sales, self.other):
            self.assertEqual(set(self.queryset(user=user).values_list("pk", flat=True)), expected)

    def test_legacy_q_filters_return_expected_ids(self):
        for mode, expected in (("sales_user", {self.a.pk, self.c.pk}),
                               ("not_confirm", {self.b.pk, self.c.pk}),
                               ("package_weight_percentage", {self.a.pk, self.b.pk, self.c.pk})):
            with self.subTest(mode=mode):
                self.assertEqual(set(self.queryset(mode).values_list("pk", flat=True)), expected)

    def test_stock_summary_order_and_zero_fallback(self):
        values = list(self.queryset().values_list("pk", "total_quantity"))
        self.assertEqual(values, [(self.b.pk, 10.0), (self.a.pk, 5.0), (self.c.pk, 0.0)])

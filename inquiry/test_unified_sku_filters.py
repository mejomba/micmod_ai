"""6D-2 staged read-only SKU backend tests; isolated database and mocks."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.http import QueryDict
from django.test import RequestFactory, TestCase
from django.urls import resolve, reverse

from core.unified_filters import FilterAccessError, FilterValidationError
from extra_data.models import Brand, Item, ItemPackage, ItemStockSummary, ItemWeight, PurchaseGroup, SaleGroup
from inquiry.unified_sku_filters import (
    MARKER, filtered_queryset, preview_window, sku_page, validate_request,
)
from inquiry.unified_sku_filter_views import ROW_FIELDS, sku_filter_preview, sku_filter_schema
from inquiry.views import SkuListDataTableView


class SkuUnifiedBackendTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user, cls.technical, cls.sales, cls.admin, cls.inactive, cls.trade, cls.wh = User.objects.bulk_create([
            User(username="uf6d2-user"), User(username="uf6d2-tech"),
            User(username="uf6d2-sales"), User(username="uf6d2-admin", is_superuser=True),
            User(username="uf6d2-inactive", is_active=False),
            User(username="uf6d2-trade"), User(username="uf6d2-wh"),
        ])
        for user, name in ((cls.technical, "technical_admin"), (cls.sales, "sales_user"),
                           (cls.trade, "trade_user"), (cls.wh, "wh_user")):
            user.groups.add(Group.objects.get_or_create(name=name)[0])
        purchase = PurchaseGroup.objects.bulk_create([PurchaseGroup(title="UF6D2 Purchase")])[0]
        sale = SaleGroup.objects.bulk_create([SaleGroup(title="UF6D2 Sales")])[0]
        brand = Brand.objects.bulk_create([Brand(title="UF6D2 Brand")])[0]
        package = ItemPackage.objects.bulk_create([ItemPackage(title="UF6D2 Catalog")])[0]
        cls.a, cls.b, cls.c, cls.deleted = Item.objects.bulk_create([
            Item(sku="97000001", part_number="UF6D2 Alpha", purchase_group=purchase, sale_group=sale,
                 brand=brand, package="SMD", package2=package, technical_confirm=True,
                 creator_user=cls.sales, sepidar_id_0=97000001),
            Item(sku="97000002", part_number="UF6D2 Beta", purchase_group=purchase,
                 package="DIP", technical_confirm=False, creator_user=cls.sales),
            Item(sku="97000003", part_number="UF6D2 Gamma", purchase_group=purchase,
                 technical_confirm=False, creator_user=cls.user),
            Item(sku="97000004", part_number="UF6D2 Deleted", purchase_group=purchase,
                 is_deleted=True, creator_user=cls.sales),
        ])
        cls.ids = [row.pk for row in (cls.a, cls.b, cls.c, cls.deleted)]
        Item.objects.filter(pk=cls.b.pk).update(parent_id=cls.a.pk)
        tz = ZoneInfo("Asia/Tehran")
        Item.objects.filter(pk=cls.a.pk).update(created_date=datetime(2026, 12, 13, 23, 59, tzinfo=tz))
        Item.objects.filter(pk=cls.b.pk).update(created_date=datetime(2026, 12, 14, 0, 0, tzinfo=tz))
        Item.objects.filter(pk=cls.c.pk).update(created_date=datetime(2026, 12, 14, 23, 59, tzinfo=tz))
        ItemStockSummary.objects.bulk_create([
            ItemStockSummary(item=cls.a, stockref=2, fiscalyearref=42, quantity=5),
            ItemStockSummary(item=cls.b, stockref=2, fiscalyearref=42, quantity=10),
        ])
        ItemWeight.objects.bulk_create([
            ItemWeight(sku=cls.a, weight=10, creator_user=cls.trade),
            ItemWeight(sku=cls.a, weight=12, creator_user=cls.wh),
            ItemWeight(sku=cls.b, weight=10, creator_user=cls.trade),
            ItemWeight(sku=cls.b, weight=11, creator_user=cls.wh),
        ])

    def request(self, data=None, user=None, get=False):
        factory = RequestFactory()
        request = factory.get("/") if get else factory.post("/", data or {})
        request.user = self.user if user is None else user
        # Direct dispatch tests; CSRF enforcement has a separate test.
        request._dont_enforce_csrf_checks = True
        return request

    def params(self, data=None, user=None):
        return self.request({MARKER: "1", **(data or {})}, user).POST

    def ids_for(self, data=None, user=None, scope=None):
        user = self.user if user is None else user
        mode, raw = validate_request(user, self.params(data, user))
        scope = Item.objects.filter(pk__in=self.ids) if scope is None else scope
        qs = filtered_queryset(user, scope, mode, raw, SkuListDataTableView()._legacy_initial_queryset)
        return list(qs.order_by("pk").values_list("pk", flat=True))

    def test_schema_role_menu_and_financial_exclusion(self):
        for user, allowed in ((self.user, False), (self.technical, True), (self.admin, True)):
            with self.subTest(user=user.username):
                schema = sku_page(user).schema(user)
                fields = {field["key"]: field for field in schema["fields"]}
                self.assertEqual(schema["page"], "sku_list")
                self.assertEqual("legacy_mode" in fields, allowed)
                self.assertEqual("technical_confirmed" in fields, allowed)
                self.assertNotIn("extra_cost_percentage", fields)
                self.assertNotIn("free_qty", fields)
                if allowed:
                    self.assertEqual(fields["legacy_mode"]["choices"],
                                     ["sales_user", "not_confirm", "weight_percentage", "package_weight_percentage"])

    def test_schema_and_preview_deny_anonymous_and_inactive(self):
        for user in (AnonymousUser(), self.inactive):
            with self.subTest(user=user):
                self.assertEqual(sku_filter_schema(self.request(user=user, get=True)).status_code, 403)
                with patch("inquiry.unified_sku_filter_views.Item.objects.get_access_object") as scope:
                    self.assertEqual(sku_filter_preview(self.request({MARKER: "1"}, user)).status_code, 403)
                    scope.assert_not_called()
                with self.assertRaises(FilterAccessError):
                    validate_request(user, self.params(user=user))

    def test_invalid_markers_and_wire_fields_rejected(self):
        for data in ({}, {MARKER: "2"}, {MARKER: ["1", "1"]},
                     {MARKER: "1", "uf_factor_version": "1"},
                     {MARKER: "1", "uf.extra_cost_percentage": "5"},
                     {MARKER: "1", "uf.free_qty": "5"},
                     {MARKER: "1", "uf.part_number__regex": "x"},
                     {MARKER: "1", "uf.sku": ["1", "2"]},
                     {MARKER: "1", "uf.sku[]": "1"},
                     {MARKER: "1", "uf.sku": "1" * 11},
                     {MARKER: "1", "uf.part_number": "   "},
                     {MARKER: "1", "uf.part_number": "a\x00b"},
                     {MARKER: "1", "uf.sepidar_id": "9223372036854775808"},
                     {MARKER: "1", "uf.sepidar_id": "0"}):
            with self.subTest(data=data), self.assertRaises(FilterValidationError):
                validate_request(self.user, self.request(data).POST)

    def test_mode_validation_and_no_external_mode(self):
        for data in ({"q": "sales_user"}, {"uf.technical_confirmed": "no"},
                     {"uf.legacy_mode": "sales_user"}):
            with self.subTest(data=data), self.assertRaises(FilterValidationError):
                validate_request(self.user, self.params(data))
        for data in ({"q": "partnumber_diff"}, {"q": ["", "sales_user"]},
                     {"q": "sales_user", "uf.legacy_mode": "not_confirm"},
                     {"uf.legacy_mode": "not_confirm"}):
            with self.subTest(data=data), self.assertRaises(FilterValidationError):
                validate_request(self.technical, self.params(data, self.technical))
        self.assertEqual(validate_request(self.technical, self.params(
            {"q": "sales_user", "uf.legacy_mode": "sales_user"}, self.technical)), ("sales_user", {}))

    def test_text_and_relationship_fields_intersect(self):
        self.assertEqual(self.ids_for({"uf.sku": "970000", "uf.part_number": "alpha",
                                      "uf.brand": "uf6d2", "uf.sale_group": "sales",
                                      "uf.purchase_group": "purchase", "uf.package": "smd",
                                      "uf.package2": "catalog", "uf.sepidar_id": "97000001"}), [self.a.pk])
        self.assertEqual(self.ids_for({"uf.parent_sku": "97000001"}), [self.b.pk])
        self.assertEqual(self.ids_for({"uf.package": "SMD", "uf.part_number": "Beta"}), [])

    def test_text_is_literal_not_native_expression(self):
        self.assertEqual(self.ids_for({"uf.part_number": "Alpha+Beta"}), [])
        self.assertEqual(self.ids_for({"uf.part_number": "|Alpha"}), [])

    def test_existing_modes_and_intersection(self):
        for mode, expected in (("", [self.a.pk, self.b.pk, self.c.pk]),
                               ("sales_user", [self.a.pk, self.b.pk]),
                               ("not_confirm", [self.b.pk, self.c.pk]),
                               ("package_weight_percentage", [self.a.pk, self.b.pk, self.c.pk]),
                               ("weight_percentage", [self.a.pk])):
            with self.subTest(mode=mode):
                self.assertEqual(self.ids_for({"q": mode}, self.technical), expected)
        self.assertEqual(self.ids_for({"q": "sales_user", "uf.technical_confirmed": "no"},
                                      self.technical), [self.b.pk])

    def test_mandatory_scope_and_soft_delete(self):
        self.assertEqual(self.ids_for({"uf.sku": "97000004"}), [])
        self.assertEqual(self.ids_for({"q": "sales_user"}, self.technical,
                                      Item.objects.filter(pk=self.c.pk)), [])
        self.assertEqual(self.ids_for({"q": "weight_percentage"}, self.technical,
                                      Item.objects.filter(pk__in=[self.a.pk, self.b.pk])), [self.a.pk])

    def test_inclusive_tehran_creation_dates_and_relative_period(self):
        data = {"uf.created_from": "2026-12-14", "uf.created_to": "2026-12-14"}
        self.assertEqual(self.ids_for(data), [self.b.pk, self.c.pk])
        from datetime import date
        with patch("core.saved_filter_dates.portal_today", return_value=date(2026, 12, 14)):
            self.assertEqual(self.ids_for({"uf.created_period": "today"}), [self.b.pk, self.c.pk])

    def test_invalid_or_conflicting_dates(self):
        for data in ({"uf.created_from": "2026-12-15", "uf.created_to": "2026-12-14"},
                     {"uf.created_period": "today", "uf.created_from": "2026-12-14"},
                     {"uf.created_from": "2026-02-30"}, {"uf.created_period": "next7"}):
            with self.subTest(data=data), self.assertRaises(FilterValidationError):
                validate_request(self.user, self.params(data))

    def test_pagination_limits(self):
        self.assertEqual(preview_window(QueryDict("")), (0, 25))
        self.assertEqual(preview_window(QueryDict("start=10&length=500")), (10, 500))
        for raw in ("length=-1", "length=0", "length=501", "length=10&length=25",
                    "start=-1", "start=1000001", "start=x"):
            with self.subTest(raw=raw), self.assertRaises(FilterValidationError):
                preview_window(QueryDict(raw))

    def test_preview_projection_paging_and_no_stock_calls(self):
        request = self.request({MARKER: "1", "uf.part_number": "UF6D2", "length": "10"})
        with patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api, \
                patch("inquiry.views.SkuListDataTableView.qty_str") as renderer, \
                patch("extra_data.models.Item.free_qty_dict") as stock:
            response = sku_filter_preview(request)
        self.assertEqual(response.status_code, 200)
        result = json.loads(response.content)
        self.assertEqual(result["count"], 3)
        self.assertEqual([row["sku"] for row in result["rows"]], ["97000002", "97000001", "97000003"])
        self.assertEqual(set(result["rows"][0]), set(ROW_FIELDS))
        self.assertEqual(set(result), {"count", "start", "length", "mode", "rows"})
        self.assertIn("no-store", response.headers["Cache-Control"])
        api.assert_not_called()
        renderer.assert_not_called()
        stock.assert_not_called()

    def test_preview_invalid_fails_before_scope_or_legacy(self):
        for data in ({MARKER: "1", "q": "partnumber_diff"}, {MARKER: "1", "length": "-1"},
                     {MARKER: "1", "uf.unknown": "1"}):
            with self.subTest(data=data), patch("inquiry.unified_sku_filter_views.Item.objects.get_access_object") as scope:
                response = sku_filter_preview(self.request(data, self.technical))
                self.assertEqual(response.status_code, 400)
                self.assertIn("filter_errors", json.loads(response.content))
                scope.assert_not_called()

    def test_routes_methods_and_csrf(self):
        self.assertIs(resolve(reverse("inquiry:sku.filter.schema")).func, sku_filter_schema)
        self.assertIs(resolve(reverse("inquiry:sku.filter.preview")).func, sku_filter_preview)
        self.assertIs(resolve(reverse("inquiry:sku.list.datatable")).func.view_class, SkuListDataTableView)
        self.assertEqual(sku_filter_preview(self.request(get=True)).status_code, 405)
        self.assertEqual(sku_filter_schema(self.request()).status_code, 405)
        request = self.request({MARKER: "1"})
        request._dont_enforce_csrf_checks = False
        self.assertEqual(sku_filter_preview(request).status_code, 403)

    def test_unmarked_legacy_table_ignores_new_fields(self):
        request = self.request({"q": "not_confirm", "status_array": "[]", "uf.part_number": "Alpha"})
        view = SkuListDataTableView()
        view.setup(request)
        ids = list(view.get_initial_queryset(request).filter(pk__in=self.ids).order_by("pk").values_list("pk", flat=True))
        self.assertEqual(ids, [self.b.pk, self.c.pk])

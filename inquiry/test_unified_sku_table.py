"""6D-3 SKU table integration on isolated fixtures; no real Sepidar/bulk calls."""
import json
from unittest.mock import patch
from django.contrib.auth.models import AnonymousUser, Group
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.template.loader import get_template

from core.views import CustomAjaxDataTable
from extra_data.models import Item
from inquiry import test_unified_sku_filters as baseline
from inquiry.unified_sku_filters import MARKER
from inquiry.views import SkuListDataTableView


class SkuTableIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        baseline.SkuUnifiedBackendTests.setUpTestData.__func__(cls)
        cls.technical.groups.add(Group.objects.get_or_create(name="total_admin")[0])
        cls.sales.groups.add(Group.objects.get_or_create(name="CEO")[0])

    def view(self, data, user=None):
        request = RequestFactory().post(reverse("inquiry:sku.list.datatable"), data)
        request.user = self.user if user is None else user
        view = SkuListDataTableView()
        view.setup(request)
        return view, request

    def test_marked_table_uses_same_scope_and_predicates(self):
        view, request = self.view({MARKER: "1", "q": "", "uf.part_number": "Alpha"})
        self.assertEqual(list(view.get_initial_queryset(request).filter(pk__in=self.ids)
                              .values_list("pk", flat=True)), [self.a.pk])
        view, request = self.view({MARKER: "1", "q": "sales_user", "uf.technical_confirmed": "no"}, self.technical)
        self.assertEqual(list(view.get_initial_queryset(request).filter(pk__in=self.ids)
                              .values_list("pk", flat=True)), [self.b.pk])
        view, request = self.view({MARKER: "1", "uf.sku": "97000004"})
        self.assertFalse(view.get_initial_queryset(request).exists())

    def test_marked_weight_mode_keeps_table_annotation(self):
        view, request = self.view({MARKER: "1", "q": "weight_percentage", "uf.sku": "970000"}, self.technical)
        qs = view.get_initial_queryset(request).filter(pk__in=self.ids)
        self.assertEqual(list(qs.values_list("pk", "sku_int")), [(self.a.pk, 97000001)])

    def test_invalid_draw_does_not_run_legacy_or_metadata(self):
        for data in ({MARKER: "2"}, {MARKER: "1", "uf.part_number__regex": "x"},
                     {MARKER: "1", "q": "partnumber_diff"}):
            view, request = self.view({"draw": "7", **data})
            with patch.object(CustomAjaxDataTable, "get") as parent:
                response = view.get(request)
            parent.assert_not_called()
            result = json.loads(response.content)
            self.assertEqual((result["draw"], result["recordsFiltered"], result["data"]), (7, 0, []))
            self.assertIn("filter_errors", result)

    def test_marked_unauthenticated_inactive_and_actions_forbidden(self):
        for user in (AnonymousUser(), self.inactive):
            view, request = self.view({MARKER: "1", "draw": "1"}, user)
            self.assertEqual(view.dispatch(request).status_code, 403)
        for data in ({MARKER: "1", "action": "initialize"},
                     {MARKER: "1", "draw": "1", "action": "row_details"}):
            view, request = self.view(data)
            self.assertEqual(view.dispatch(request).status_code, 400)

    def test_actual_details_action_and_get_marker_are_rejected(self):
        for action in ("details", "initialize", "anything"):
            view, request = self.view({MARKER: "1", "draw": "1", "action": action})
            with patch.object(CustomAjaxDataTable, "dispatch") as parent:
                response = view.dispatch(request)
            parent.assert_not_called()
            self.assertEqual(response.status_code, 400)
            self.assertIn("no-store", response["Cache-Control"])
        request = RequestFactory().get("/", {MARKER: "1", "action": "details", "pk": self.a.pk})
        request.user = self.user
        self.assertEqual(SkuListDataTableView.as_view()(request).status_code, 400)

    def test_legacy_direct_catalog_and_details_require_auth_and_scope(self):
        for user in (AnonymousUser(), self.inactive):
            view, request = self.view({"action": "initialize"}, user)
            self.assertEqual(view.dispatch(request).status_code, 403)
        for pk in (self.deleted.pk, 9223372036854775807, "bad"):
            request = RequestFactory().get("/", {"action": "details", "pk": pk})
            request.user = self.user
            with patch.object(CustomAjaxDataTable, "dispatch") as parent:
                response = SkuListDataTableView.as_view()(request)
            self.assertEqual(response.status_code, 404)
            parent.assert_not_called()
        request = RequestFactory().get("/", {"action": "details", "pk": self.a.pk})
        request.user = self.user
        from django.http import JsonResponse
        with patch.object(CustomAjaxDataTable, "dispatch", return_value=JsonResponse({"html": "ok"})) as parent:
            response = SkuListDataTableView.as_view()(request)
        parent.assert_called_once()
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])

    def test_marked_window_bounds_reject_before_data_query(self):
        base = {MARKER: "1", "draw": "1", "start": "0", "length": "25"}
        for change in ({"length": "-1"}, {"length": "1000"}, {"start": "-1"},
                       {"start": "1000001"}, {"draw": ["1", "2"]}, {"length": ["25", "50"]}):
            view, request = self.view({**base, **change})
            with patch.object(CustomAjaxDataTable, "get") as parent:
                response = view.get(request)
            parent.assert_not_called()
            self.assertIn("filter_errors", json.loads(response.content))
            self.assertIn("no-store", response["Cache-Control"])

    def test_marked_native_cannot_forge_hidden_or_unknown_columns(self):
        base = {MARKER: "1", "draw": "1", "start": "0", "length": "25",
                "columns[0][name]": "part_number", "columns[0][data]": "part_number",
                "columns[0][searchable]": "true", "columns[0][orderable]": "true",
                "columns[0][search][value]": "Alpha", "columns[0][search][regex]": "false"}
        for change in ({"columns[0][name]": "extra_cost_percentage"},
                       {"columns[0][name]": "pk"}, {"columns[0][name]": "free_qty"},
                       {"columns[0][search][regex]": "true"}, {"search[value]": "x"*501},
                       {"order[0][column]": "999", "order[0][dir]": "asc"}):
            view, request = self.view({**base, **change})
            view.initialize(request)
            with patch.object(CustomAjaxDataTable, "get") as parent:
                response = view.get(request)
            parent.assert_not_called()
            self.assertEqual(json.loads(response.content)["filter_errors"]["_"], "invalid_native")
        view, request = self.view(base)
        view.initialize(request)
        from django.http import JsonResponse
        with patch.object(CustomAjaxDataTable, "get", return_value=JsonResponse({"ok": True})) as parent:
            self.assertEqual(view.get(request).status_code, 200)
        parent.assert_called_once()

    def test_stock_html_escapes_warehouse_names_and_sku_attribute(self):
        from types import SimpleNamespace
        view = SkuListDataTableView()
        stock, free = view._render_stock_rows(SimpleNamespace(sku='1" onclick="bad', total_quantity=3),
                                                [("<script>bad</script>", 3, 1)])
        self.assertIn("&lt;script&gt;", stock)
        self.assertNotIn("<script>", free)
        self.assertIn('data-sku="1&quot; onclick=&quot;bad"', free)

    def test_marked_render_projection_loads_required_fields_and_relations(self):
        from inquiry.views import SkuListDataTableView
        from inquiry.unified_sku_filters import MARKER
        from extra_data.models import Item
        from django.test import RequestFactory
        request = RequestFactory().post("/", {MARKER: "1", "q": ""})
        request.user = self.user
        view = SkuListDataTableView()
        view.setup(request)
        view.initialize(request)
        qs = view.optimize_queryset(Item.objects.filter(pk__in=[self.a.pk, self.b.pk, self.c.pk]))
        with self.assertNumQueries(1):
            rows = list(qs)
        with self.assertNumQueries(0):
            for obj in rows:
                _ = (obj.sku, obj.technical_confirm, obj.part_number,
                     str(obj.parent), str(obj.brand), str(obj.sale_group),
                     str(obj.purchase_group), str(obj.package2))
        self.assertEqual({obj.pk for obj in rows}, {self.a.pk, self.b.pk, self.c.pk})

    def test_page_weight_loader_matches_legacy_and_uses_one_query(self):
        from inquiry.sku_page_weights import load_page_weights
        objects = list(Item.objects.filter(pk__in=[self.a.pk, self.b.pk, self.c.pk]))
        expected = {obj.pk: (obj.weight, obj.wh_last_weight, obj.trade_last_weight,
                             obj.weight_percentage) for obj in objects}
        with self.assertNumQueries(1):
            values = load_page_weights([obj.pk for obj in objects])
        with self.assertNumQueries(0):
            for obj in objects:
                obj._sku_page_weights = values[obj.pk]
                self.assertEqual((obj.weight, obj.wh_last_weight, obj.trade_last_weight,
                                  obj.weight_percentage), expected[obj.pk])
                obj.__dict__.pop("_sku_page_weights")
        self.assertEqual(load_page_weights([]), {})

    def test_page_weights_are_request_local_and_removed_after_render(self):
        view, request = self.view({MARKER: "1"})
        objects = list(Item.objects.filter(pk__in=[self.a.pk, self.b.pk]))
        def render(req, rows):
            self.assertIs(req, request)
            for obj in rows:
                self.assertIn("_sku_page_weights", obj.__dict__)
            return ["rendered"]
        with patch.object(CustomAjaxDataTable, "prepare_results", side_effect=render):
            self.assertEqual(view.prepare_results(request, objects), ["rendered"])
        self.assertTrue(all("_sku_page_weights" not in obj.__dict__ for obj in objects))
        with patch.object(CustomAjaxDataTable, "prepare_results", side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                view.prepare_results(request, objects)
        self.assertTrue(all("_sku_page_weights" not in obj.__dict__ for obj in objects))

    def test_marked_metadata_never_issues_bulk_ids(self):
        for user in (self.user, self.technical, self.sales, self.admin):
            view, _ = self.view({MARKER: "1"}, user)
            metadata = view.get_response_metadata(Item.objects.filter(pk=self.a.pk))
            self.assertEqual(metadata["count"], 1)
            self.assertIs(metadata["sku_bulk_available"], False)
            self.assertNotIn("pk_values", metadata)
            self.assertEqual("avg" in metadata, user in (self.sales, self.admin))

    def test_legacy_metadata_contract_unchanged(self):
        view, _ = self.view({"status_array": "[]"}, self.sales)
        metadata = view.get_response_metadata(Item.objects.filter(pk=self.a.pk))
        self.assertEqual(set(metadata), {"avg", "count", "pk_values"})
        self.assertEqual(metadata["pk_values"], str(self.a.pk))

    def test_initialize_schema_isolated_between_roles_and_modes(self):
        def columns(user, mode=""):
            request = RequestFactory().post(reverse("inquiry:sku.list.datatable"),
                                            {"action": "initialize", "q": mode})
            request.user = user
            response = SkuListDataTableView.as_view()(request)
            self.assertEqual(response.status_code, 200)
            return [row["name"] for row in json.loads(response.content)["columns"]]
        regular = columns(self.user)
        package = columns(self.technical, "package_weight_percentage")
        self.assertIn("package_weight_diff", package)
        self.assertIn("extra_cost_percentage", package)
        self.assertNotIn("package_weight_diff", regular)
        self.assertNotIn("extra_cost_percentage", regular)
        self.assertEqual(columns(self.user), regular)
        self.assertEqual(columns(self.technical, "package_weight_percentage"), package)

    def test_ceo_lookup_does_not_leak_between_instances(self):
        view, request = self.view({}, self.sales)
        view.get_column_defs(request)
        ordinary, _ = self.view({})
        cols = {row["name"]: row for row in ordinary.column_defs}
        self.assertEqual(cols["sale_group"]["lookup_field"], "__title__icontains")
        self.assertEqual(cols["purchase_group"]["lookup_field"], "__title__icontains")

    def test_template_preserves_independent_legacy_controls(self):
        source = get_template("extra_data/sku_list.html").template.source
        for marker in ("skuLegacyModes", "mohandes_search", "skuBulkSubmit", "change_all_value(event)",
                       "getPortalReserveQuantity", "update_from_sepidar", "sku.create", "excelHtml5",
                       "csvHtml5", "pdfHtml5", "sku.list.datatable", "PortalSkuFilters.mount"):
            self.assertIn(marker, source)
        self.assertIn("unified_sku_filters.html", source)
        self.assertIn("js/local/unified-saved-filters.js", source)
        self.assertLess(source.index("js/local/unified-saved-filters.js"),
                        source.index("js/local/unified-sku-filters.js"))
        self.assertIn("PortalSavedFilters.prepare(", source)
        self.assertIn("sku.filter.facets", source)
        self.assertNotIn("uf_factor_version", source)

    def test_unmarked_legacy_table_ignores_new_fields(self):
        view, request = self.view({"q": "not_confirm", "status_array": "[]", "uf.part_number": "Alpha"})
        self.assertEqual(set(view.get_initial_queryset(request).filter(pk__in=self.ids)
                             .values_list("pk", flat=True)), {self.b.pk, self.c.pk})

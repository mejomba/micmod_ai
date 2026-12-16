"""6D-5 SKU saved API / read-only facet scope and snapshot tests."""
import json
from unittest.mock import patch

from django.test import TestCase, RequestFactory
from django.urls import reverse
from django.core.exceptions import PermissionDenied

from core.saved_filters import SKU_PAGE, validate_state
from inquiry import test_unified_sku_stock_filters as baseline
from inquiry.sku_facets import sku_facets
from inquiry.sku_stock_filters import evaluate_stock


class SkuPersonalFacetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        baseline.SkuStockTests.setUpTestData.__func__(cls)

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse("core:saved_filters", args=[SKU_PAGE])

    def state(self):
        return {"filters": {"stock_warehouse": "wh_2", "stock_free": "zero", "created_period": "today"},
                "native": {"search": "", "columns": {"part_number": "Alpha"}, "order": [["sku_int", "asc"]],
                           "length": 25, "start": 0}, "relative": {}}

    def post(self, action, status=200, **payload):
        response = self.client.post(self.url, json.dumps({"version": 1, "action": action, **payload}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, status, response.content[:500])
        return response.json()

    def facets(self, filters, groups, user=None, native=None):
        request = RequestFactory().post("/")
        request.user = user or self.user
        return sku_facets(request, {"version": 1, "filters": filters, "groups": groups,
                                  "native": native or {"search": "", "columns": {}}})

    def test_saved_stock_state_roundtrip_default_and_no_cache(self):
        state = self.state()
        with patch("inquiry.sku_stock_filters.cache") as cache:
            key = self.post("create", name="Stock", state=state)["id"]
            self.post("remember", state=state)
            self.post("default", id=key, enabled=True)
            self.assertEqual(self.post("load", id=key)["state"], state)
            self.assertEqual(self.client.get(self.url).json()["initial"]["state"], state)
            cache.get.assert_not_called()

    def test_share_revalidation_revocation_and_page_isolation(self):
        self.client.force_login(self.technical)
        state = self.state()
        state["filters"]["legacy_mode"] = "package_weight_percentage"
        key = self.post("create", name="Technical", state=state)["id"]
        self.post("share", 400, id=key, recipients=[self.user.username])
        self.client.force_login(self.user)
        self.post("load", 404, id=key)
        key = self.post("create", name="Common", state=self.state())["id"]
        self.post("share", id=key, recipients=[self.sales.username])
        self.client.force_login(self.sales)
        self.assertEqual(self.post("load", id=key)["state"], self.state())
        self.post("delete", 404, id=key)
        self.assertEqual(self.client.get(reverse("core:saved_filters", args=["factor_list"])).json()["views"], [])
        self.client.force_login(self.user)
        self.post("share", id=key, recipients=[])
        self.client.force_login(self.sales)
        self.post("load", 404, id=key)

    def test_invalid_native_and_stock_values_rejected(self):
        for changes in ({"columns": {"id": "1"}}, {"order": [["extra_cost_percentage", "asc"]]},
                        {"order": [["duplicate_item", "asc"]]}, {"length": -1}):
            state = self.state()
            state["native"].update(changes)
            self.post("create", 400, name="Invalid", state=state)
        state = self.state()
        state["filters"]["stock_presence"] = "unknown"
        self.post("create", 400, name="Invalid", state=state)

    def test_initialize_native_contract_and_real_default_saved_state(self):
        from core.saved_filters import native_columns, policy_user
        from inquiry.views import SkuListDataTableView
        for user, mode in ((self.user, ""), (self.technical, "package_weight_percentage")):
            request = RequestFactory().post(reverse("inquiry:sku.list.datatable"),
                                            {"action": "initialize", "q": mode})
            request.user = user
            response = SkuListDataTableView.as_view()(request)
            self.assertEqual(response.status_code, 200)
            wire = json.loads(response.content)
            self.assertEqual(wire["order"], [])
            self.assertEqual(wire["length_menu"][0], [10, 25, 50, 100, 500])
            columns = {c["name"]: c for c in wire["columns"]}
            for name, definition in native_columns(policy_user(user), SKU_PAGE).items():
                self.assertIn(definition["wire_name"], columns, name)
            state = self.state()
            state["native"].update(length=10, order=[])
            self.assertEqual(validate_state(SKU_PAGE, user, state), state)
            self.client.force_login(user)
            key = self.post("create", name="Real default", state=state)["id"]
            self.assertEqual(self.post("load", id=key)["state"], state)

    def test_role_loss_invalidates_saved_mode(self):
        state = self.state()
        state["filters"]["legacy_mode"] = "package_weight_percentage"
        self.assertEqual(validate_state(SKU_PAGE, self.technical, state), state)
        self.client.force_login(self.technical)
        key = self.post("create", name="Package", state=state)["id"]
        self.technical.groups.clear()
        catalog = self.client.get(self.url).json()
        self.assertFalse(next(row for row in catalog["views"] if row["id"] == key)["valid"])
        self.post("load", 400, id=key)

    def test_technical_counts_own_condition_removed_without_cache(self):
        with patch("inquiry.sku_stock_filters.cache") as cache:
            result = self.facets({"technical_confirmed": "yes", "part_number": "UF6D2"},
                                 ["technical_confirmed"], self.technical)
            self.assertEqual(result["matched_count"], 1)
            self.assertEqual(result["facets"]["technical_confirmed"]["options"],
                             [{"value": "yes", "count": 1}, {"value": "no", "count": 2}])
            cache.get.assert_not_called()

    def test_stock_facets_single_snapshot_and_own_condition_projection(self):
        with patch("inquiry.sku_stock_filters.cache") as cache, \
                patch("inquiry.sku_facets.evaluate_stock", wraps=evaluate_stock) as evaluate, \
                patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api:
            cache.get.return_value = self.snapshot
            result = self.facets({"stock_free": "negative", "part_number": "UF6D2"},
                                 ["stock_free", "stock_reserved", "stock_presence"])
            self.assertEqual(result["matched_count"], 1)
            self.assertEqual(result["facets"]["stock_free"]["options"],
                             [{"value": "positive", "count": 0}, {"value": "zero", "count": 1},
                              {"value": "negative", "count": 1}])
            self.assertEqual(result["facets"]["stock_presence"]["options"], [{"value": "known", "count": 1}])
            evaluate.assert_called_once()
            cache.get.assert_called_once()
            api.assert_not_called()

    def test_native_scope_and_forbidden_group(self):
        with patch("inquiry.sku_stock_filters.cache") as cache:
            cache.get.return_value = self.snapshot
            result = self.facets({"stock_presence": "known"}, ["stock_free"],
                                 native={"search": "", "columns": {"part_number": "Alpha"}})
            self.assertEqual(result["matched_count"], 1)
        with self.assertRaises(PermissionDenied):
            self.facets({}, ["technical_confirmed"])
        with self.assertRaises(ValueError):
            self.facets({"legacy_mode": "weight_percentage"}, ["technical_confirmed"], self.technical)

    def test_warehouse_options_respect_other_stock_conditions(self):
        with patch("inquiry.sku_stock_filters.cache") as cache, \
                patch("inquiry.sku_facets.evaluate_stock", wraps=evaluate_stock) as evaluate:
            cache.get.return_value = self.snapshot
            result = self.facets({"stock_warehouse": "wh_2", "stock_free": "negative",
                                  "part_number": "UF6D2"}, ["stock_warehouse", "stock_free"])
            self.assertEqual(result["matched_count"], 0)
            counts = {o["value"]: o["count"] for o in result["facets"]["stock_warehouse"]["options"]}
            self.assertEqual(counts["wh_2"], 0)
            self.assertEqual(counts["wh_28"], 2)
            self.assertEqual(result["facets"]["stock_free"]["options"],
                             [{"value": "positive", "count": 1}, {"value": "zero", "count": 1},
                              {"value": "negative", "count": 0}])
            evaluate.assert_called_once()
            cache.get.assert_called_once()

    def test_combined_technical_stock_facets_remove_only_own_condition(self):
        with patch("inquiry.sku_stock_filters.cache") as cache, \
                patch("inquiry.sku_facets.evaluate_stock", wraps=evaluate_stock) as evaluate:
            cache.get.return_value = self.snapshot
            result = self.facets({"technical_confirmed": "no", "stock_presence": "known",
                                  "part_number": "UF6D2"}, ["technical_confirmed", "stock_free"],
                                 self.technical)
            self.assertEqual(result["matched_count"], 1)
            self.assertEqual(result["facets"]["technical_confirmed"]["options"],
                             [{"value": "yes", "count": 1}, {"value": "no", "count": 1}])
            self.assertEqual(result["facets"]["stock_free"]["options"],
                             [{"value": "positive", "count": 0}, {"value": "zero", "count": 1},
                              {"value": "negative", "count": 0}])
            evaluate.assert_called_once()
            cache.get.assert_called_once()
        with self.assertRaises(PermissionDenied):
            self.facets({"stock_presence": "known"}, ["technical_confirmed"], self.user)

    def test_unknown_warehouse_counts_and_any_negative_global(self):
        with patch("inquiry.sku_stock_filters.cache") as cache:
            cache.get.return_value = self.snapshot
            result = self.facets({"stock_presence": "unknown", "stock_warehouse": "wh_2",
                                  "part_number": "UF6D2"}, ["stock_warehouse"])
            self.assertEqual(result["matched_count"], 1)
            counts = {o["value"]: o["count"] for o in result["facets"]["stock_warehouse"]["options"]}
            self.assertEqual(counts["wh_2"], 1)
            self.assertEqual(counts["wh_28"], 1)
            result = self.facets({"stock_warehouse": "wh_2", "stock_free": "positive",
                                  "stock_any_negative": "yes", "part_number": "UF6D2"},
                                 ["stock_warehouse", "stock_free"])
            self.assertEqual(result["matched_count"], 1)
            counts = {o["value"]: o["count"] for o in result["facets"]["stock_free"]["options"]}
            self.assertEqual(counts, {"positive": 1, "zero": 1, "negative": 0})

    def test_facet_budget_fails_closed_before_reservation_queries(self):
        from inquiry.sku_stock_filters import StockUnavailable
        with patch("inquiry.sku_stock_filters.cache") as cache, \
                patch("inquiry.sku_facets.MAX_FACET_MATCH_CHECKS", 1), \
                patch("inquiry.sku_stock_filters.grouped_reservations") as reserve:
            cache.get.return_value = self.snapshot
            with self.assertRaises(StockUnavailable) as error:
                self.facets({"stock_presence": "known"}, ["stock_warehouse"])
            self.assertEqual(error.exception.errors, {"_": "stock_limit"})
            reserve.assert_not_called()

    def test_sparse_warehouse_counts_match_exhaustive_reference(self):
        from inquiry.sku_facets import count_stock_facets
        from inquiry.sku_stock_filters import StockRow, StockSelection, matches, stock_checks
        from inquiry.unified_sku_filters import sku_page
        from types import SimpleNamespace
        fields = {field.key: field for field in sku_page(self.technical).visible_fields(self.technical)}
        groups = ["technical_confirmed", "stock_warehouse", "stock_sepidar",
                  "stock_free", "stock_presence", "stock_reserved", "stock_any_negative"]
        rows = {1: (StockRow(2, "A", 10, 4), StockRow(28, "B", 3, 5)),
                2: (StockRow(2, "A", 3, 3),), 3: None, 4: (),
                5: (StockRow(999999999, "Other", -3, 0),),
                6: (StockRow(28, "B", 4, 0),)}
        flags = {1: True, 2: False, 3: True, 4: False, 5: False, 6: False}
        selection = StockSelection(rows, list(rows), flags)
        cases = ({"stock_presence": "known"}, {"stock_presence": "unknown"},
                 {"stock_warehouse": "wh_2", "stock_free": "negative"},
                 {"stock_warehouse": "wh_28", "stock_presence": "unknown"},
                 {"stock_free": "zero", "stock_reserved": "reserved"},
                 {"stock_warehouse": "wh_2", "stock_free": "positive", "stock_any_negative": "yes"})
        with patch("inquiry.sku_facets.evaluate_stock", return_value=selection):
            for stock in cases:
                for technical in (None, "yes", "no"):
                    with self.subTest(stock=stock, technical=technical):
                        matched, facets = count_stock_facets(None, stock, technical, fields, groups)
                        def tech_ok(pk, choice):
                            return not choice or flags[pk] == (choice == "yes")
                        self.assertEqual(matched, sum(tech_ok(pk, technical) and matches(row, stock)
                                                      for pk, row in rows.items()))
                        expected = {}
                        for group in groups:
                            options = []
                            for value in fields[group].choices:
                                variant = stock if group == "technical_confirmed" else {**stock, group: value}
                                if stock_checks(variant):
                                    continue
                                choice = value if group == "technical_confirmed" else technical
                                count = sum(tech_ok(pk, choice) and matches(row, variant)
                                            for pk, row in rows.items())
                                options.append({"value": value, "count": count})
                            expected[group] = {"options": options}
                        self.assertEqual(facets, expected)

    def test_native_facet_dates_are_validated_and_forwarded(self):
        from core.unified_filters import FilterValidationError
        from inquiry.views import SkuListDataTableView
        with patch("inquiry.sku_stock_filters.cache") as cache:
            cache.get.return_value = self.snapshot
            with self.assertRaises(FilterValidationError):
                self.facets({"stock_presence": "known"}, ["stock_free"],
                            native={"search": "", "columns": {}, "date_from": "2026-02-30"})
            cache.get.assert_not_called()
            original = SkuListDataTableView.filter_queryset
            def check(view, params, qs):
                self.assertEqual(params["date_from"], "2026-12-14")
                return original(view, params, qs)
            with patch.object(SkuListDataTableView, "filter_queryset", check):
                result = self.facets({"stock_presence": "known"}, ["stock_free"],
                                     native={"search": "", "columns": {}, "date_from": "2026-12-14"})
                self.assertGreaterEqual(result["matched_count"], 0)

    def test_actual_marked_draw_matches_facets_without_refresh_or_bulk_ids(self):
        from inquiry.views import SkuListDataTableView
        from tools.benchmark_unified_sku_6d6 import build_wire
        factory = RequestFactory()
        init = factory.post("/", {"action": "initialize", "q": ""})
        init.user = self.user
        columns = json.loads(SkuListDataTableView.as_view()(init).content)["columns"]
        filters = {"stock_presence": "known", "part_number": "UF6D2"}
        request = factory.post("/", build_wire(columns, filters, 25, 1))
        request.user = self.user
        request._dont_enforce_csrf_checks = True
        with patch("inquiry.sku_stock_filters.cache") as cache, \
                patch("inquiry.views.cache") as render_cache, \
                patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api, \
                patch("extra_data.models.Item.reserved_count_in_portal") as reserve:
            cache.get.return_value = self.snapshot
            response = SkuListDataTableView.as_view()(request)
            self.assertEqual(response.status_code, 200)
            result = json.loads(response.content)
            self.assertNotIn("filter_errors", result)
            self.assertEqual(result["recordsFiltered"], 2)
            self.assertEqual(len(result["data"]), 2)
            self.assertTrue(all("جمع:" in row["sepidar_qty"] for row in result["data"]))
            self.assertNotIn("pk_values", result)
            self.assertIs(result["sku_bulk_available"], False)
            cache.get.assert_called_once()
            counts = self.facets(filters, ["stock_warehouse", "stock_free"])
            self.assertEqual(counts["matched_count"], result["recordsFiltered"])
            render_cache.get.assert_not_called()
            render_cache.set.assert_not_called()
            reserve.assert_not_called()
            api.assert_not_called()

    def test_facet_endpoint_unavailable_and_access(self):
        url = reverse("inquiry:sku.filter.facets")
        payload = {"version": 1, "filters": {"stock_presence": "known"},
                   "native": {"search": "", "columns": {}}, "groups": ["stock_free"]}
        with patch("inquiry.sku_stock_filters.cache") as cache:
            cache.get.return_value = None
            self.assertEqual(self.client.post(url, json.dumps(payload), content_type="application/json").status_code, 503)
        self.client.logout()
        self.assertEqual(self.client.post(url, json.dumps(payload), content_type="application/json").status_code, 403)

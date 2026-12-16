"""6D-7 HTTP and preserved-policy characterization; no legacy mutations."""
import json
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import resolve, reverse

from inquiry import test_unified_sku_stock_filters as baseline
from inquiry.unified_sku_filters import MARKER
from tools.benchmark_unified_sku_6d6 import build_wire


class SkuHttpPreservationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        baseline.SkuStockTests.setUpTestData.__func__(cls)

    def setUp(self):
        self.table = reverse("inquiry:sku.list.datatable")
        self.schema = reverse("inquiry:sku.filter.schema")
        self.preview = reverse("inquiry:sku.filter.preview")
        self.facets = reverse("inquiry:sku.filter.facets")

    def initialize(self, user, mode=""):
        self.client.force_login(user)
        response = self.client.post(self.table, {"action": "initialize", "q": mode},
                                    HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 200, response.content[:200])
        return response.json()["columns"]

    def test_anonymous_direct_sku_endpoints_fail_closed(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.schema).status_code, 403)
        self.assertEqual(self.client.post(self.preview, {MARKER: "1"}).status_code, 403)
        self.assertEqual(self.client.post(self.table, {"action": "initialize"},
                                          HTTP_ACCEPT="application/json").status_code, 403)
        self.assertEqual(self.client.post(self.facets, json.dumps({
            "version": 1, "filters": {}, "native": {"search": "", "columns": {}},
            "groups": ["technical_confirmed"]}),
            content_type="application/json").status_code, 403)

    def test_csrf_required_for_marked_preview_and_facets(self):
        # The real CSRF middleware/decorators are exercised, not bypassed via
        # RequestFactory._dont_enforce_csrf_checks.
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.preview, {MARKER: "1"}).status_code, 403)
        self.assertEqual(client.post(self.facets, json.dumps({
            "version": 1, "filters": {}, "native": {"search": "", "columns": {}},
            "groups": ["technical_confirmed"]}),
            content_type="application/json").status_code, 403)

    def test_schema_keeps_existing_technical_visibility(self):
        for user, technical in ((self.user, False), (self.technical, True),
                                (self.admin, True)):
            self.client.force_login(user)
            response = self.client.get(self.schema)
            self.assertEqual(response.status_code, 200)
            keys = {row["key"] for row in response.json()["schema"]["fields"]}
            self.assertEqual("technical_confirmed" in keys, technical)
            self.assertEqual("legacy_mode" in keys, technical)
            self.assertNotIn("extra_cost_percentage", keys)

    def test_cache_miss_is_not_empty_stock_or_silent_sepidar_refresh(self):
        columns = self.initialize(self.user)
        with patch("inquiry.sku_stock_filters.cache") as stock_cache, \
                patch("inquiry.views.cache") as legacy_cache, \
                patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api, \
                patch("extra_data.models.Item.reserved_count_in_portal") as reserve:
            stock_cache.get.return_value = None
            response = self.client.post(self.preview,
                {MARKER: "1", "uf.stock_presence": "known", "start": "0", "length": "25"})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["filter_errors"]["_"], "stock_unavailable")
            response = self.client.post(self.facets, json.dumps({
                "version": 1, "filters": {"stock_presence": "known"},
                "native": {"search": "", "columns": {}}, "groups": ["stock_free"]}),
                content_type="application/json")
            self.assertEqual(response.status_code, 503)
            response = self.client.post(self.table,
                build_wire(columns, {"stock_presence": "known"}, 25, 1),
                HTTP_ACCEPT="application/json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["filter_errors"]["_"], "stock_unavailable")
            legacy_cache.get.assert_not_called()
            legacy_cache.set.assert_not_called()
            api.assert_not_called()
            reserve.assert_not_called()

    def test_http_table_preview_and_facet_agree_on_fixture(self):
        columns = self.initialize(self.user)
        conditions = {"part_number": "UF6D2", "stock_presence": "known"}
        with patch("inquiry.sku_stock_filters.cache") as cache, \
                patch("inquiry.views.cache") as renderer_cache, \
                patch("inquiry.views.SepidarApiCall.get_stock_quantity_list") as api:
            cache.get.return_value = self.snapshot
            preview = self.client.post(self.preview, {
                MARKER: "1", "uf.part_number": "UF6D2",
                "uf.stock_presence": "known", "start": "0", "length": "25"})
            self.assertEqual(preview.status_code, 200, preview.content[:200])
            table = self.client.post(self.table, build_wire(columns, conditions, 25, 1),
                                     HTTP_ACCEPT="application/json")
            self.assertEqual(table.status_code, 200, table.content[:200])
            facets = self.client.post(self.facets, json.dumps({
                "version": 1, "filters": conditions,
                "native": {"search": "", "columns": {}}, "groups": ["stock_free"]}),
                content_type="application/json")
            self.assertEqual(facets.status_code, 200, facets.content[:200])
            self.assertEqual(preview.json()["count"], table.json()["recordsFiltered"])
            self.assertEqual(table.json()["recordsFiltered"], facets.json()["matched_count"])
            self.assertEqual(table.json()["recordsFiltered"], 2)
            self.assertIs(table.json()["sku_bulk_available"], False)
            self.assertNotIn("pk_values", table.json())
            renderer_cache.get.assert_not_called()
            renderer_cache.set.assert_not_called()
            api.assert_not_called()

    def test_legacy_mutation_routes_remain_registered_unchanged(self):
        # Never invoke these URLs in a test or benchmark: both may mutate.
        from extra_data.views import ItemListUpdate, ajax_update_from_sepidar
        bulk = resolve(reverse("extra_data:item_list.update"))
        sync = resolve(reverse("extra_data:update_from_sepidar"))
        self.assertIs(bulk.func.view_class, ItemListUpdate)
        self.assertIs(sync.func, ajax_update_from_sepidar)

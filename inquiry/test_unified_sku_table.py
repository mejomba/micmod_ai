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

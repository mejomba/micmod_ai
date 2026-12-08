"""6A-1: independent Bazar list filter contract, never the selection tables."""
from types import SimpleNamespace
from django.contrib.auth import get_user_model
from django.http import QueryDict
from django.test import RequestFactory, TestCase
from django.template.loader import get_template

from order.models import OrderBazar
from order.unified_bazar_filters import PAGE, apply_bazar_filters
from order.views import BazarOrderDataTableListView, NewBazarOrderDataTableListView


class BazarUnifiedFiltersTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.bulk_create([User(username="uf6a-bazar")])[0]
        cls.rows = OrderBazar.objects.bulk_create([
            OrderBazar(order_number="UF6A-A", quantity=10, buy_factor_quantity_in_sepidar=None),
            OrderBazar(order_number="UF6A-B", quantity=10, buy_factor_quantity_in_sepidar=5, cancel=True),
            OrderBazar(order_number="UF6A-C", quantity=10, buy_factor_quantity_in_sepidar=10, is_over=True, receipt_in_wh=True),
            OrderBazar(order_number="UF6A-D", quantity=10, buy_factor_quantity_in_sepidar=12, is_over=True),
            OrderBazar(order_number="UF6A-E", quantity=10, is_deleted=True),
        ])

    def numbers(self, raw, user=None):
        req = RequestFactory().post("/order/bazar/list/datatable/", raw)
        req.user = self.user if user is None else user
        view = BazarOrderDataTableListView()
        qs = view.get_initial_queryset(req)
        return list(qs.filter(pk__in=[o.pk for o in self.rows]).order_by("order_number")
                    .values_list("order_number", flat=True)), view.bazar_filter_errors

    def test_legacy_q_and_unmarked_payload_unchanged(self):
        for raw in ({}, {"q":"not_complete"}, {"q":"is_trade"}, {"uf.completion":"closed"}):
            self.assertEqual(self.numbers(raw), (["UF6A-A","UF6A-B","UF6A-C","UF6A-D"], {}))

    def test_coverage_and_independent_statuses(self):
        for raw, expected in [
            ({"uf.purchase_coverage":"remaining"}, ["UF6A-A","UF6A-B"]),
            ({"uf.purchase_coverage":"covered"}, ["UF6A-C","UF6A-D"]),
            ({"uf.completion":"closed","uf.warehouse_receipt":"received"}, ["UF6A-C"]),
            ({"uf.completion":"open","uf.cancellation":"active","uf.purchase_coverage":"remaining"}, ["UF6A-A"]),
            ({"uf.cancellation":"cancelled"}, ["UF6A-B"]),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(self.numbers({"uf_bazar_version":"1", **raw}), (expected, {}))

    def test_invalid_marked_requests_fail_closed(self):
        for raw in (
            {"uf_bazar_version":"2"},
            {"uf_bazar_version":["1","1"]},
            {"uf_bazar_version":"1","uf.completion":"bad"},
            {"uf_bazar_version":"1","uf.completion":["open","closed"]},
            {"uf_bazar_version":"1","uf.completion[]":"closed"},
            {"uf_bazar_version":"1","uf.unknown":"x"},
        ):
            with self.subTest(raw=raw):
                numbers, errors = self.numbers(raw)
                self.assertEqual(numbers, [])
                self.assertTrue(errors)
        for user in (SimpleNamespace(is_authenticated=False,is_active=False),
                     SimpleNamespace(is_authenticated=True,is_active=False)):
            numbers, errors = self.numbers({"uf_bazar_version":"1"},user)
            self.assertEqual(numbers, [])
            self.assertEqual(errors, {"_":"forbidden"})

    def test_scope_is_intersection_and_selection_unchanged(self):
        scope = OrderBazar.objects.filter(pk=self.rows[1].pk)
        result, errors = apply_bazar_filters(self.user, scope, QueryDict("uf_bazar_version=1&uf.purchase_coverage=remaining"))
        self.assertEqual(errors, {})
        self.assertEqual(list(result.values_list("pk",flat=True)), [self.rows[1].pk])
        req = RequestFactory().post("/", {"uf_bazar_version":"1","uf.completion":"closed"})
        req.user = self.user
        selected = NewBazarOrderDataTableListView().get_initial_queryset(req)
        self.assertEqual(list(selected.filter(pk__in=[o.pk for o in self.rows]).values_list("pk",flat=True)), [self.rows[0].pk])

    def test_schema_and_template_are_page_specific(self):
        self.assertEqual(PAGE.schema(self.user)["page"], "bazar_order_list")
        source = get_template("order/bazar_list.html").template.source
        self.assertIn("PortalSimpleListFilters.mount",source)
        self.assertIn("unified_bazar_filters.html",source)
        self.assertIn("excelHtml5",source)
        self.assertIn("bazar.order.list.datatable",source)
        self.assertNotIn("PortalOrderFilters.mount",source)

    def test_default_sort_is_compatible_with_saved_native_state(self):
        from core.saved_filters import validate_state
        # The DataTables request preserves the configured direction verbatim.
        order = BazarOrderDataTableListView.initial_order
        self.assertEqual(order, [["id", "desc"]])
        for length in (10, 25, 50, -1):
            state = validate_state("bazar_order_list", self.user, {
                "filters": {"completion": "open"},
                "native": {"order": order, "length": length},
                "relative": {},
            })
            self.assertEqual(state["native"]["order"], [["id", "desc"]])
        with self.assertRaises(ValueError):
            validate_state("bazar_order_list", self.user, {
                "filters": {}, "native": {"order": [["id", "des"]]}, "relative": {},
            })

    def test_creation_date_boundaries_and_relative_period(self):
        from datetime import date, datetime, timezone
        from unittest.mock import patch
        # Tehran midnight on Dec 8 is 20:30 UTC on Dec 7.
        for row, stamp in zip(self.rows, [
            datetime(2026, 12, 7, 20, 29, tzinfo=timezone.utc),
            datetime(2026, 12, 7, 20, 30, tzinfo=timezone.utc),
            datetime(2026, 12, 8, 20, 29, tzinfo=timezone.utc),
            datetime(2026, 12, 8, 20, 30, tzinfo=timezone.utc),
            datetime(2026, 12, 8, 12, tzinfo=timezone.utc),
        ]):
            OrderBazar._base_manager.filter(pk=row.pk).update(created_date=stamp)
        marker = {"uf_bazar_version": "1"}
        self.assertEqual(self.numbers({**marker, "uf.created_from": "2026-12-08",
                         "uf.created_to": "2026-12-08"}), (["UF6A-B", "UF6A-C"], {}))
        self.assertEqual(self.numbers({**marker, "uf.created_from": "2026-12-09"}),
                         (["UF6A-D"], {}))
        with patch("order.unified_bazar_filters.portal_today", return_value=date(2026, 12, 8)):
            self.assertEqual(self.numbers({**marker, "uf.created_period": "today"}),
                             (["UF6A-B", "UF6A-C"], {}))
        with patch("order.unified_bazar_filters.portal_today", return_value=date(2026, 12, 9)):
            self.assertEqual(self.numbers({**marker, "uf.created_period": "today"}),
                             (["UF6A-D"], {}))

    def test_creation_date_conflicts_and_invalid_dates(self):
        for raw in (
            {"uf.created_from": "2026-12-09", "uf.created_to": "2026-12-08"},
            {"uf.created_from": "2026-02-29"},
            {"uf.created_period": "today", "uf.created_to": "2026-12-08"},
            {"uf.created_period": "next7"},
            {"uf.created_from": ["2026-12-08", "2026-12-09"]},
        ):
            with self.subTest(raw=raw):
                rows, errors = self.numbers({"uf_bazar_version": "1", **raw})
                self.assertEqual(rows, [])
                self.assertTrue(errors)

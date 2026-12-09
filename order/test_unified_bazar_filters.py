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


    def test_legacy_mode_schema_matches_original_group_menu(self):
        from django.contrib.auth.models import Group
        from order.unified_bazar_filters import bazar_page
        expected = {
            None: ("all", "not_complete"),
            "sales_admin": ("all", "not_complete", "sales_admin", "dependent"),
            "sales_user": ("all", "not_complete", "bazar_user", "is_wh", "is_trade"),
            "bazar_user": ("all", "not_complete", "bazar_user"),
            "wh_user": ("all", "not_complete", "is_wh"),
            "trade_user": ("all", "not_complete", "is_trade"),
        }
        User = get_user_model()
        for role, modes in expected.items():
            user = User.objects.bulk_create([User(username="uf6r-bazar-" + str(role))])[0]
            if role:
                user.groups.add(Group.objects.get_or_create(name=role)[0])
            schema = bazar_page(user).schema(user)
            self.assertEqual(next(f for f in schema["fields"] if f["key"] == "legacy_mode")["choices"],
                             list(modes))
        user.groups.add(Group.objects.get_or_create(name="sales_admin")[0])
        self.assertEqual(bazar_page(user).fields[0].choices,
                         ("all", "not_complete", "sales_admin", "dependent", "is_trade"))
        user.is_superuser = True
        self.assertEqual(bazar_page(user).fields[0].choices,
                         ("all", "not_complete", "sales_admin", "dependent", "bazar_user", "is_wh", "is_trade"))

    def test_all_legacy_modes_are_noop_with_or_without_real_filters(self):
        self.user.is_superuser = True
        marker = {"uf_bazar_version": "1"}
        # Independent reference: the pinned original view returns objects.all().
        expected = list(OrderBazar.objects.filter(pk__in=[o.pk for o in self.rows])
                        .order_by("order_number").values_list("order_number", flat=True))
        for mode in ("all", "not_complete", "sales_admin", "dependent",
                     "bazar_user", "is_wh", "is_trade"):
            with self.subTest(mode=mode):
                self.assertEqual(self.numbers({"q": mode}), (expected, {}))
                self.assertEqual(self.numbers({**marker, "q": mode}), (expected, {}))
                self.assertEqual(self.numbers({**marker, "q": mode, "uf.legacy_mode": mode}), (expected, {}))
                self.assertEqual(self.numbers({**marker, "q": mode, "uf.legacy_mode": mode,
                                              "uf.completion": "closed"}),
                                 (["UF6A-C", "UF6A-D"], {}))

    def test_legacy_metadata_validation_and_no_scope_expansion(self):
        marker = {"uf_bazar_version": "1"}
        for raw in ({"uf.legacy_mode": "sales_admin"}, {"uf.legacy_mode": "invalid"},
                    {"uf.legacy_mode": ["all", "not_complete"]},
                    {"uf.legacy_mode": "all", "q": "not_complete"}):
            numbers, errors = self.numbers({**marker, **raw})
            self.assertEqual(numbers, [])
            self.assertTrue(errors)
        result, errors = apply_bazar_filters(self.user, OrderBazar.objects.filter(pk=self.rows[0].pk),
            QueryDict("uf_bazar_version=1&uf.legacy_mode=all"))
        self.assertEqual(errors, {})
        self.assertEqual(list(result.values_list("pk", flat=True)), [self.rows[0].pk])


    def test_policy_snapshot_preserves_exact_group_union_without_extra_queries(self):
        from django.contrib.auth.models import Group
        from core.saved_filters import policy_user, validate_filters
        from core.unified_filters import FilterValidationError
        from order.unified_bazar_filters import bazar_page

        self.user.groups.add(Group.objects.get_or_create(name="trade_user")[0],
                             Group.objects.get_or_create(name="sales_admin")[0])
        snapshot = policy_user(self.user)
        self.assertEqual(snapshot.group_names, frozenset(("trade_user", "sales_admin")))
        expected = bazar_page(self.user).schema(self.user)
        with self.assertNumQueries(0):
            self.assertIs(policy_user(snapshot), snapshot)
            self.assertEqual(bazar_page(snapshot).schema(snapshot), expected)
            self.assertEqual(validate_filters("bazar_order_list", snapshot,
                             {"legacy_mode": "sales_admin"}), {"legacy_mode": "sales_admin"})
            with self.assertRaises(FilterValidationError):
                validate_filters("bazar_order_list", snapshot, {"legacy_mode": "is_wh"})
        # The next snapshot reflects group revocation; no role is inferred
        # from base_group or from a client-controlled saved filter.
        self.user.groups.remove(Group.objects.get(name="sales_admin"))
        fresh = policy_user(self.user)
        self.assertEqual(bazar_page(fresh).fields[0].choices, ("all", "not_complete", "is_trade"))
        self.assertEqual(bazar_page(SimpleNamespace(is_authenticated=True, is_active=True,
                         is_superuser=False, base_group="sales")).fields[0].choices,
                         ("all", "not_complete"))

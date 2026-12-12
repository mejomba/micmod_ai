"""6B-1: additive invoice filters; legacy list and print are unchanged."""
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.template.loader import get_template
from django.test import RequestFactory, TestCase

from factor.models import Factor, FactorItem
from factor.unified_factor_filters import MARKER, PAGE
from factor.views import FactorListDatatable
from micmod_base.models import Currency, Month, SaleType


class UnifiedFactorFiltersTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.sales, cls.wh, cls.accounting, cls.admin = User.objects.bulk_create([
            User(username="uf6b-sales"), User(username="uf6b-wh"),
            User(username="uf6b-accounting"), User(username="uf6b-admin", is_superuser=True),
        ])
        for user, group in [(cls.sales, "sales_user"), (cls.wh, "wh_user"),
                            (cls.accounting, "accounting_user")]:
            user.groups.add(Group.objects.get_or_create(name=group)[0])
        currency = Currency.objects.create(title="UF6B", title_en="UF6B")
        month = Month.objects.bulk_create([Month(title="UF6B", month=1)])[0]
        sale = SaleType.objects.bulk_create([SaleType(
            title="UF6B", number=1, month=month, currency=currency)])[0]
        cls.rows = Factor.objects.bulk_create([
            Factor(sale_type=sale, currency_ref=currency, creator_user=cls.sales,
                   is_reserve=True, request_cancel=True),
            Factor(sale_type=sale, currency_ref=currency, creator_user=cls.sales,
                   is_official=True, accounting_confirm=True),
            Factor(sale_type=sale, currency_ref=currency, creator_user=cls.admin,
                   is_reserve=True, request_cancel=True),
            Factor(sale_type=sale, currency_ref=currency, creator_user=cls.sales,
                   is_reserve=True, is_deleted=True),
        ])
        FactorItem.objects.bulk_create([
            FactorItem(factor=row, is_bazar=True) for row in cls.rows
        ])

    def query(self, raw, user=None):
        request = RequestFactory().post("/factor/factor/list/datatable/", raw)
        request.user = self.sales if user is None else user
        view = FactorListDatatable()
        view.request = request
        qs = view.get_initial_queryset(request)
        return set(qs.filter(pk__in=[row.pk for row in self.rows]).values_list("pk", flat=True)), view.factor_filter_errors

    def test_unmarked_legacy_modes_unchanged(self):
        scope = Factor.objects.filter(pk=self.rows[0].pk)
        with patch.object(Factor, "get_qs", return_value=scope):
            self.assertEqual(self.query({}), ({self.rows[0].pk}, {}))
            self.assertEqual(self.query({"uf.reserved": "no"}), ({self.rows[0].pk}, {}))
            self.assertEqual(self.query({"q": "include_bazar"}),
                             ({row.pk for row in self.rows[:3]}, {}))

    def test_marked_legacy_intersection_and_flags(self):
        scope = Factor.objects.filter(pk__in=[row.pk for row in self.rows[:2]])
        with patch.object(Factor, "get_qs", return_value=scope):
            self.assertEqual(self.query({MARKER: "1", "q": "include_bazar",
                                         "uf.reserved": "yes", "uf.cancel_requested": "yes"}),
                             ({self.rows[0].pk}, {}))
            self.assertEqual(self.query({MARKER: "1", "q": "include_bazar",
                                         "uf.official": "yes", "uf.financial_confirmed": "yes"}),
                             ({self.rows[1].pk}, {}))
            self.assertEqual(self.query({MARKER: "1", "q": "include_bazar"}),
                             ({row.pk for row in self.rows[:2]}, {}))

    def test_actual_sales_role_scope(self):
        # The existing sales access manager uses creator/editor/team/workflow
        # and direct-access permissions; this user has no direct-access grant.
        self.assertEqual(self.query({MARKER: "1", "q": "include_bazar",
                                     "uf.reserved": "yes"}), ({self.rows[0].pk}, {}))

    def test_accounting_all_legacy_unchanged_but_marked_intersected(self):
        scope = Factor.objects.filter(pk=self.rows[1].pk)
        with patch.object(Factor, "get_qs", return_value=scope):
            self.assertEqual(self.query({"q": "all"}, self.accounting),
                             ({row.pk for row in self.rows[:3]}, {}))
            self.assertEqual(self.query({MARKER: "1", "q": "all",
                                         "uf.financial_confirmed": "yes"}, self.accounting),
                             ({self.rows[1].pk}, {}))

    def test_invalid_marked_payload_fails_closed_before_legacy(self):
        with patch.object(Factor, "get_qs") as get_qs:
            for raw in (
                {MARKER: "2"},
                {MARKER: ["1", "1"]},
                {MARKER: "1", "q": ["active", "all"]},
                {MARKER: "1", "q": "not_over"},
                {MARKER: "1", "uf.reserved": "maybe"},
                {MARKER: "1", "uf.reserved": ["yes", "no"]},
                {MARKER: "1", "uf.creator_user__password": "x"},
            ):
                rows, errors = self.query(raw)
                self.assertEqual(rows, set())
                self.assertTrue(errors)
            get_qs.assert_not_called()

    def test_role_visible_fields_and_forged_field(self):
        sales = {f["key"] for f in PAGE.schema(self.sales)["fields"]}
        wh = {f["key"] for f in PAGE.schema(self.wh)["fields"]}
        self.assertIn("reserved", sales)
        self.assertIn("official", sales)
        self.assertNotIn("reserved", wh)
        self.assertNotIn("official", wh)
        rows, errors = self.query({MARKER: "1", "uf.reserved": "yes"}, self.wh)
        self.assertEqual(rows, set())
        self.assertEqual(errors, {"reserved": "unknown_or_forbidden"})
        inactive = SimpleNamespace(is_authenticated=True, is_active=False)
        self.assertEqual(self.query({MARKER: "1"}, inactive), (set(), {"_": "forbidden"}))

    def test_template_preserves_legacy_controls_and_bulk_print(self):
        source = get_template("factor/partial/list_datatable.html").template.source
        self.assertIn("PortalSimpleListFilters.mount", source)
        self.assertIn("markerWhenFiltered:true", source)
        self.assertIn("factor/partial/unified_factor_filters.html", source)
        self.assertIn("factor.bulk_print", source)
        self.assertIn("factor-bulk-all", source)
        self.assertIn("excelHtml5", source)
        self.assertIn("?q=include_bazar", source)
        self.assertIn("?q=not_delivered_items", source)

    def test_creation_date_boundaries_and_relative_period(self):
        from datetime import date, datetime, timezone
        for row, stamp in zip(self.rows, [
            datetime(2026, 12, 7, 20, 29, tzinfo=timezone.utc),
            datetime(2026, 12, 7, 20, 30, tzinfo=timezone.utc),
            datetime(2026, 12, 8, 20, 30, tzinfo=timezone.utc),
            datetime(2026, 12, 8, 12, tzinfo=timezone.utc),
        ]):
            Factor._base_manager.filter(pk=row.pk).update(created_date=stamp)
        scope = Factor.objects.filter(pk__in=[row.pk for row in self.rows])
        with patch.object(Factor, "get_qs", return_value=scope):
            self.assertEqual(self.query({MARKER: "1", "uf.created_from": "2026-12-08",
                                         "uf.created_to": "2026-12-08"}),
                             ({self.rows[1].pk}, {}))
            with patch("core.saved_filter_dates.portal_today", return_value=date(2026, 12, 8)):
                self.assertEqual(self.query({MARKER: "1", "uf.created_period": "today"}),
                                 ({self.rows[1].pk}, {}))
            with patch("core.saved_filter_dates.portal_today", return_value=date(2026, 12, 9)):
                self.assertEqual(self.query({MARKER: "1", "uf.created_period": "today"}),
                                 ({self.rows[2].pk}, {}))

    def test_creation_and_mode_validation(self):
        from factor.unified_factor_filters import factor_page
        modes = {f["key"]: f["choices"] for f in factor_page(self.sales).schema(self.sales)["fields"]}
        self.assertIn("include_bazar", modes["legacy_mode"])
        self.assertNotIn("not_delivered_items", modes["legacy_mode"])
        self.assertNotIn("legacy_mode", {f["key"] for f in factor_page(self.wh).schema(self.wh)["fields"]})
        for raw in (
            {"uf.created_period": "today", "uf.created_to": "2026-12-08"},
            {"uf.created_from": "2026-12-09", "uf.created_to": "2026-12-08"},
            {"uf.created_from": "2026-02-29"},
            {"uf.legacy_mode": "not_delivered_items", "q": "not_delivered_items"},
            {"uf.legacy_mode": "include_bazar", "q": "all"},
        ):
            with self.subTest(raw=raw):
                rows, errors = self.query({MARKER: "1", **raw})
                self.assertEqual(rows, set())
                self.assertTrue(errors)
        rows, errors = self.query({MARKER: "1", "q": "include_bazar",
                                   "uf.legacy_mode": "include_bazar", "uf.reserved": "yes"})
        self.assertEqual((rows, errors), ({self.rows[0].pk}, {}))

    def test_factor_facets_role_scope_and_self_exclusion(self):
        from factor.factor_facets import factor_facets
        request = RequestFactory().post("/factor/list/facets/")
        request.user = self.sales
        # The legacy include_bazar list has 3 rows. The authorized projection
        # contains only the two sales-owned, non-deleted rows.
        result = factor_facets(request, {
            "version": 1, "filters": {"legacy_mode": "include_bazar", "reserved": "yes"},
            "native": {"search": "", "columns": {}},
            "groups": ["reserved", "official", "cancel_requested"],
        })
        self.assertEqual(result["page"], "factor_list")
        self.assertEqual(result["matched_count"], 1)
        def counts(group):
            return {r["value"]: r["count"] for r in result["facets"][group]["options"]}
        self.assertEqual(counts("reserved"), {"yes": 1, "no": 1})
        self.assertEqual(counts("official"), {"yes": 0, "no": 1})
        self.assertEqual(counts("cancel_requested"), {"yes": 1, "no": 0})

    def test_factor_facets_native_search_distinct_and_bounded_queries(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from factor.factor_facets import factor_facets
        Factor.objects.filter(pk=self.rows[0].pk).update(description="UF6B unique invoice")
        self.rows[0].wh_user.add(self.sales, self.admin)
        request = RequestFactory().post("/factor/list/facets/")
        request.user = self.sales
        filters = {"legacy_mode": "include_bazar"}
        native = {"search": "UF6B unique invoice", "columns": {"wh_user": "uf6b-"}}
        payload = {"version": 1, "filters": filters, "native": native, "groups": ["reserved"]}
        with CaptureQueriesContext(connection) as one:
            result = factor_facets(request, payload)
        self.assertEqual(result["matched_count"], 1)
        self.assertEqual(result["facets"]["reserved"]["options"],
                         [{"value": "yes", "count": 1}, {"value": "no", "count": 0}])
        payload["groups"] = ["cancel_requested", "cancelled", "financial_confirmed", "official", "reserved"]
        with CaptureQueriesContext(connection) as all_groups:
            result = factor_facets(request, payload)
        self.assertEqual(result["matched_count"], 1)
        # One extra aggregate per additional group, not repeated scope/native
        # initialization or per-row queries. Allow small initialization variance.
        self.assertLessEqual(len(all_groups), len(one) + 6)

    def test_factor_facet_api_validation_and_access(self):
        import json
        from django.urls import reverse
        from django.test import Client
        url = reverse("factor:factor.list.facets")
        self.client.force_login(self.sales)
        payload = {"version": 1, "filters": {}, "native": {}, "groups": ["reserved"]}
        def post(data, status, client=None):
            response = (client or self.client).post(url, json.dumps(data), content_type="application/json")
            self.assertEqual(response.status_code, status, response.content[:500])
            return response
        response = post(payload, 200)
        self.assertIn("no-store", response["Cache-Control"])
        post({**payload, "groups": ["reserved", "reserved"]}, 400)
        post({**payload, "native": {"columns": {"bulk_select": "1"}}}, 400)
        post({**payload, "filters": {"created_period": "today", "created_from": "2026-12-08"}}, 400)
        self.client.force_login(self.wh)
        post(payload, 403)
        self.client.logout()
        post(payload, 403)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.sales)
        post(payload, 403, csrf)
        self.assertEqual(self.client.get(url).status_code, 405)


    def test_all_legacy_modes_match_pinned_queryset_and_marked_scope(self):
        from factor.test_factor_legacy_reference import legacy_initial_queryset
        from factor.unified_factor_filters import factor_page
        User = get_user_model()
        manager = User.objects.bulk_create([User(username="uf6r-factor-manager")])[0]
        manager.groups.add(Group.objects.get_or_create(name="sales_admin")[0])
        for user, modes in (
            (self.sales, ("", "active", "all", "today", "include_bazar", "include_trade",
                          "all_wh", "without_accounting_confirm", "not_delivered")),
            (manager, ("", "active", "all", "today", "include_bazar", "include_trade",
                       "all_wh", "without_accounting_confirm", "not_delivered")),
            (self.accounting, ("", "all", "not_delivered_items")),
            (self.wh, ("",)), (self.admin, ("",)),
        ):
            for mode in modes:
                with self.subTest(user=user.username, mode=mode):
                    request = RequestFactory().post("/factor/factor/list/datatable/", {"q": mode})
                    request.user = user
                    view = FactorListDatatable()
                    view.request = request
                    expected = set(legacy_initial_queryset(view, request)
                                   .filter(pk__in=[row.pk for row in self.rows]).values_list("pk", flat=True))
                    self.assertEqual(self.query({"q": mode}, user), (expected, {}))
                    scope = set(Factor.get_qs(request, lst=False).values_list("pk", flat=True))
                    raw = {MARKER: "1", "q": mode}
                    if mode:
                        raw["uf.legacy_mode"] = mode
                    self.assertEqual(self.query(raw, user), (expected & scope, {}))

    def test_rendered_legacy_toolbar_and_widgets_keep_original_role_visibility(self):
        from django.template import engines
        from factor.unified_factor_filters import factor_page
        source = get_template("factor/partial/list_datatable.html").template.source
        block = source.split("{% block content %}", 1)[1].split("{% endblock content %}", 1)[0]
        template = engines["django"].from_string("{% load static jalali_tags accounts_tag %}" + block)
        User = get_user_model()
        combined = User.objects.bulk_create([User(username="uf6r-factor-combined")])[0]
        combined.groups.add(*Group.objects.filter(name__in=["sales_user", "wh_user", "accounting_user"]))
        wh_admin = User.objects.bulk_create([User(username="uf6r-factor-whadmin")])[0]
        wh_admin.groups.add(Group.objects.get_or_create(name="wh_admin")[0])
        for user in (self.sales, self.wh, self.accounting, self.admin, combined, wh_admin):
            with self.subTest(user=user.username):
                request = RequestFactory().get("/factor/list/")
                request.user = user
                html = template.render({"factor_filter_schema": factor_page(user).schema(user)}, request)
                names = set(user.groups.values_list("name", flat=True))
                # Frozen legacy has_group semantics: superusers pass every
                # group check, even without explicit membership. Keep this
                # expectation independent of the production template filter.
                admin = user.is_superuser
                expected = {
                    "ttwBtn": admin or "sales_user" in names or user.pk == 52,
                    "ffBody": admin or "wh_user" in names,
                    "sfBody": admin or "wh_user" in names,
                    "acBody": admin or "wh_user" in names,
                    "sf1-body": admin or "accounting_user" in names,
                    "forceFactorBox": admin or "wh_admin" in names,
                }
                for identifier, visible in expected.items():
                    self.assertEqual(html.count('id="' + identifier + '"'), int(visible),
                                     f"{user.username}: legacy widget {identifier}")
                positions = [html.index('id="' + key + '"') for key in
                             ("factorUnifiedFilters", "factorLegacyWidgets", "total-price-dt",
                              "factor-bulk-toolbar", "factor_list")]
                self.assertEqual(positions, sorted(positions))
                for identifier in ("ttwBtn", "ffBody", "sfBody", "acBody", "sf1-body"):
                    if expected[identifier]:
                        self.assertTrue(positions[1] < html.index('id="' + identifier + '"') < positions[2])
                import re
                modes = re.findall(r'data-simple-mode="([^"]*)"', html)
                if user.base_group == "sales":
                    self.assertEqual(modes, ["active", "all", "today", "include_bazar", "include_trade",
                                             "all_wh", "without_accounting_confirm", "not_delivered"])
                elif user.base_group == "accounting":
                    self.assertEqual(modes, ["", "all", "not_delivered_items"])
                    self.assertIn("data-bs-title=", html)
                else:
                    self.assertEqual(modes, [])

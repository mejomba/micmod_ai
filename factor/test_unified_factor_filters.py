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

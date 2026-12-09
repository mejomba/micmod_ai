"""6C-1: additive quotation filters and preservation of legacy modes."""
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.template.loader import get_template
from django.test import RequestFactory, TestCase

from micmod_base.models import Currency, Month, SaleType, Quotation, QuotationItem
from micmod_base.unified_quotation_filters import MARKER, PAGE
from micmod_base.views import QuotationListDatatable


class UnifiedQuotationFiltersTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.sales, cls.trade, cls.other = User.objects.bulk_create([
            User(username="uf6c-sales"), User(username="uf6c-trade"),
            User(username="uf6c-other"),
        ])
        cls.sales.groups.add(Group.objects.get_or_create(name="sales_user")[0])
        cls.trade.groups.add(Group.objects.get_or_create(name="trade_user")[0])
        currency = Currency.objects.create(title="UF6C", title_en="UF6C")
        month = Month.objects.bulk_create([Month(title="UF6C", month=1)])[0]
        sale = SaleType.objects.bulk_create([SaleType(
            title="UF6C", number=1, month=month, currency=currency)])[0]
        common = dict(sale_type=sale, currency_ref=currency, request_date=date(2026, 12, 8))
        cls.rows = Quotation.objects.bulk_create([
            Quotation(**common, creator_user=cls.sales, sales_admin_confirm=True,
                      sepidar_number=1001, expiration_date=date(2026, 12, 20)),
            Quotation(**common, creator_user=cls.sales, cancel=True),
            Quotation(**common, creator_user=cls.trade, cancel=True,
                      expiration_date=date(2026, 12, 10)),
            Quotation(**common, creator_user=cls.other, cancel=True),
            Quotation(**common, creator_user=cls.sales, is_direct=True),
            Quotation(**common, creator_user=cls.sales, is_deleted=True),
            Quotation(**common, creator_user=cls.trade, cancel=True, is_direct=True),
        ])
        # Duplicate qualifying items must not duplicate documents in the list.
        QuotationItem.objects.bulk_create([
            QuotationItem(quotation=cls.rows[index], goods_code="UF6C",
                          need_foreign_price_inquiry=True, foreign_price_inquiry_done=True)
            for index in (2, 2, 3, 6)
        ])

    def query(self, raw, user=None):
        request = RequestFactory().post("/micmod_base/quotation/list/datatable", raw)
        request.user = self.sales if user is None else user
        view = QuotationListDatatable()
        view.request = request
        qs = view.get_initial_queryset(request)
        return list(qs.filter(pk__in=[row.pk for row in self.rows]).values_list("pk", flat=True)), view.quotation_filter_errors

    def assert_rows(self, result, indices):
        rows, errors = result
        self.assertEqual(errors, {})
        self.assertCountEqual(rows, [self.rows[i].pk for i in indices])

    def test_unmarked_legacy_and_actual_sales_scope(self):
        self.assert_rows(self.query({"q": "sales_user"}), [0, 1])
        self.assert_rows(self.query({"q": "sales_user", "uf.cancellation": "active_record"}), [0, 1])
        self.assert_rows(self.query({MARKER: "1", "q": "sales_user",
                                     "uf.cancellation": "cancelled"}), [1])
        self.assert_rows(self.query({MARKER: "1", "q": "sales_user",
                                     "uf.cancellation": "active_record",
                                     "uf.sales_confirmation": "approved",
                                     "uf.sepidar_number_presence": "has_number",
                                     "uf.expiration_presence": "has_expiration"}), [0])

    def test_presence_is_not_inferred_conversion_or_validity(self):
        self.assert_rows(self.query({MARKER: "1", "uf.sepidar_number_presence": "no_number",
                                     "uf.expiration_presence": "no_expiration"}), [1])
        Quotation.objects.filter(pk=self.rows[0].pk).update(
            sepidar_number=0, expiration_date=date(2000, 1, 1))
        self.assert_rows(self.query({MARKER: "1", "uf.sepidar_number_presence": "has_number",
                                     "uf.expiration_presence": "has_expiration"}), [0])

    def test_trade_legacy_and_marked_intersection(self):
        self.assert_rows(self.query({"q": "sales_user"}, self.trade), [2, 3, 6])
        self.assert_rows(self.query({MARKER: "1", "q": "sales_user",
                                     "uf.cancellation": "cancelled"}, self.trade), [2])
        self.assert_rows(self.query({MARKER: "1", "q": "sales_user",
                                     "uf.expiration_presence": "no_expiration"}, self.trade), [])

    def test_preserve_exact_existing_mode_before_additive_filter(self):
        # The existing manager owns aggregate not_over, completed inquiry and
        # active workflow semantics. New filters must not replace that scope.
        for mode in ("active", "not_over", "is_inquiry", "sales_admin_confirm"):
            with self.subTest(mode=mode), patch.object(
                    Quotation, "get_qs", return_value=Quotation.objects.filter(pk=self.rows[1].pk)) as legacy:
                self.assert_rows(self.query({MARKER: "1", "q": mode,
                                             "uf.cancellation": "cancelled"}), [1])
                self.assertEqual(legacy.call_args.args[0].POST.get("q"), mode)
                self.assert_rows(self.query({MARKER: "1", "q": mode,
                                             "uf.cancellation": "active_record"}), [])

    def test_invalid_marked_payload_fails_closed_before_legacy(self):
        with patch.object(Quotation, "get_qs") as get_qs:
            for raw in (
                {MARKER: "2"},
                {MARKER: ["1", "1"]},
                {MARKER: "1", "q": ["active", "sales_user"]},
                {MARKER: "1", "q": "unknown_mode"},
                {MARKER: "1", "uf.cancellation": "invalid"},
                {MARKER: "1", "uf.cancellation": ["active_record", "cancelled"]},
                {MARKER: "1", "uf.creator_user__password": "x"},
            ):
                with self.subTest(raw=raw):
                    rows, errors = self.query(raw)
                    self.assertEqual(rows, [])
                    self.assertTrue(errors)
            get_qs.assert_not_called()
        inactive = SimpleNamespace(is_authenticated=True, is_active=False)
        self.assertEqual(self.query({MARKER: "1"}, inactive), ([], {"_": "forbidden"}))

    def test_page_schema_and_original_timing_annotation(self):
        self.assertEqual({f["key"] for f in PAGE.schema(self.sales)["fields"]},
                         {"cancellation", "sales_confirmation", "sepidar_number_presence",
                          "expiration_presence"})
        request = RequestFactory().post("/micmod_base/quotation/list/datatable",
                                        {MARKER: "1", "uf.cancellation": "active_record"})
        request.user = self.sales
        view = QuotationListDatatable()
        view.request = request
        qs = view.get_initial_queryset(request)
        self.assertIn("_inq_first_entry", qs.query.annotations)
        self.assertIn("_inq_latest_exit", qs.query.annotations)
        self.assertEqual(view.initial_order, [["pk", "desc"]])
        self.assertEqual(view.length_menu[0], [6, 10, 15, 50, -1])

    def test_template_preserves_report_print_and_legacy_modes(self):
        source = get_template("micmod-base/quotation/list_datatable.html").template.source
        for expected in ("PortalSimpleListFilters.mount", "markerWhenFiltered:true",
                         "quotation/partial/unified_quotation_filters.html",
                         "quotation.bulk_print", "quotation-bulk-all", "excelHtml5",
                         "id_sale_user_report", "?q=active", "?q=sales_user",
                         "?q=is_inquiry", "?q=not_over"):
            self.assertIn(expected, source)

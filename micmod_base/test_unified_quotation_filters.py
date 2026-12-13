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
                          "expiration_presence", "created_period", "created_from", "created_to",
                          "expiration_period", "expiration_from", "expiration_to"})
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


    def test_visible_legacy_modes_and_metadata_validation(self):
        from micmod_base.unified_quotation_filters import quotation_page
        from django.http import QueryDict
        from micmod_base.unified_quotation_filters import validate_request
        for user in (self.sales, self.trade, self.other):
            fields = quotation_page(user).schema(user)["fields"]
            self.assertEqual(fields[0]["key"], "legacy_mode")
            self.assertEqual(fields[0]["choices"], ["active", "sales_user", "is_inquiry", "not_over"])
        self.assert_rows(self.query({MARKER: "1", "q": "sales_user",
                                     "uf.legacy_mode": "sales_user", "uf.cancellation": "cancelled"}), [1])
        for raw in (
            {"q": "active", "uf.legacy_mode": "sales_user"},
            {"uf.legacy_mode": "active"},
            {"q": "active", "uf.legacy_mode": ["active", "active"]},
            {"q": "sales_admin_confirm", "uf.legacy_mode": "sales_admin_confirm"},
            {"q": "active", "uf.legacy_mode[]": "active"},
        ):
            with self.subTest(raw=raw), patch.object(Quotation, "get_qs") as get_qs:
                rows, errors = self.query({MARKER: "1", **raw})
                self.assertEqual(rows, [])
                self.assertTrue(errors)
                get_qs.assert_not_called()
        for mode in ("sales_admin_confirm", "all", "pay", "delivery"):
            data = QueryDict(MARKER + "=1&q=" + mode + "&uf.cancellation=cancelled")
            self.assertEqual(validate_request(self.sales, data), {"cancellation": ["cancelled"]})

    def test_pinned_legacy_scope_for_all_modes_and_trade_intersection(self):
        from micmod_base.test_quotation_legacy_reference import legacy_initial_queryset
        from workflow.models import WorkFlow
        User = get_user_model()
        manager, admin, direct = User.objects.bulk_create([
            User(username="uf6r-quotation-manager"),
            User(username="uf6r-quotation-admin", is_superuser=True),
            User(username="uf6r-quotation-direct"),
        ])
        manager.groups.add(Group.objects.get_or_create(name="sales_admin")[0])
        direct.groups.add(Group.objects.get_or_create(name="quotation_direct_access")[0])
        inquiry, consumption = WorkFlow.objects.bulk_create([
            WorkFlow(current_state_name="استعلام قیمت", to_user=self.sales),
            WorkFlow(current_state_name="تایید کارشناس", to_user=self.sales),
        ])
        Quotation.objects.filter(pk=self.rows[0].pk).update(last_work_flow=inquiry)
        Quotation.objects.filter(pk=self.rows[1].pk).update(last_work_flow=consumption, cancel=False)
        QuotationItem.objects.bulk_create([
            QuotationItem(quotation=self.rows[0], goods_code="UF6R-L", quantity=5,
                          need_local_price_inquiry=True, local_price_inquiry_done=True),
            QuotationItem(quotation=self.rows[0], goods_code="UF6R-F", quantity=5,
                          need_foreign_price_inquiry=True, foreign_price_inquiry_done=True),
            QuotationItem(quotation=self.rows[0], goods_code="UF6R-D", quantity=1, is_deleted=True,
                          need_local_price_inquiry=True, local_price_inquiry_done=False),
            QuotationItem(quotation=self.rows[1], goods_code="UF6R-Q", quantity=10),
        ])
        self.assert_rows(self.query({"q": "is_inquiry"}), [0])
        self.assert_rows(self.query({"q": "not_over"}), [1])
        self.assert_rows(self.query({"q": "active"}), [1])
        ids = [row.pk for row in self.rows]
        visible = ("active", "sales_user", "is_inquiry", "not_over")
        for user in (self.sales, manager, self.trade, self.other, admin, direct):
            for mode in ("", *visible, "sales_admin_confirm", "all", "pay", "delivery"):
                with self.subTest(user=user.username, mode=mode):
                    request = RequestFactory().post("/micmod_base/quotation/list/datatable", {"q": mode})
                    request.user = user
                    view = QuotationListDatatable()
                    view.request = request
                    expected = list(legacy_initial_queryset(view, request)
                                    .filter(pk__in=ids).values_list("pk", flat=True))
                    raw = {"q": mode}
                    if mode in visible:
                        raw["uf.legacy_mode"] = mode
                    rows, errors = self.query(raw, user)
                    self.assertEqual(errors, {})
                    self.assertCountEqual(rows, expected)
                    if user.base_group == "trade":
                        permitted = set(Quotation.get_qs(request).filter(pk__in=ids)
                                        .values_list("pk", flat=True))
                        expected = [pk for pk in expected if pk in permitted]
                    rows, errors = self.query({MARKER: "1", **raw}, user)
                    self.assertEqual(errors, {})
                    self.assertCountEqual(rows, expected)
        # One unanswered active item excludes an otherwise answered inquiry.
        QuotationItem.objects.bulk_create([QuotationItem(
            quotation=self.rows[0], goods_code="UF6R-P", need_foreign_price_inquiry=True,
            foreign_price_inquiry_done=False)])
        self.assert_rows(self.query({"q": "is_inquiry"}), [])

    def test_rendered_legacy_actions_report_and_role_visibility(self):
        import re
        from django.template import engines
        from django.urls import reverse
        from micmod_base.forms import TimeForm
        from micmod_base.unified_quotation_filters import quotation_page
        source = get_template("micmod-base/quotation/list_datatable.html").template.source
        block = source.split("{% block content %}", 1)[1].split("{% endblock content %}", 1)[0]
        template = engines["django"].from_string("{% load static quotation_tag jalali_tags accounts_tag %}" + block)
        User = get_user_model()
        manager, admin = User.objects.bulk_create([
            User(username="uf6r-quotation-render-manager"),
            User(username="uf6r-quotation-render-admin", is_superuser=True),
        ])
        manager.groups.add(Group.objects.get_or_create(name="sales_admin")[0])
        for user, approve in ((self.sales, False), (self.trade, False), (self.other, False),
                              (manager, True), (admin, True)):
            with self.subTest(user=user.username):
                request = RequestFactory().get("/micmod_base/quotation/list/")
                request.user = user
                html = template.render({"quotation_filter_schema": quotation_page(user).schema(user),
                                        "time_form": TimeForm()}, request)
                self.assertEqual(re.findall(r'data-simple-mode="([^"]*)"', html),
                                 ["active", "sales_user", "is_inquiry", "not_over"])
                self.assertEqual(html.count('href="' + reverse("micmod_base:quotation_item_approve") + '"'),
                                 int(approve))
                self.assertIn('href="' + reverse("micmod_base:quotations.create") + '"', html)
                self.assertIn('href="' + reverse("micmod_base:sale_user_report") + '"', html)
                self.assertIn('data-bs-target="#id_kt_empty_modal_lg"', html)
                keys = ("quotationUnifiedFilters", "quotationLegacyActions", "id_sale_user_report",
                        "id_from_time", "id_to_time", "quotation-bulk-toolbar", "quotation_list")
                positions = [html.index('id="' + key + '"') for key in keys]
                self.assertEqual(positions, sorted(positions))
                for key in ("quotation-bulk-form", "id-empty-modal-body-lg"):
                    self.assertIn('id="' + key + '"', html)
                self.assertIn('action="' + reverse("micmod_base:quotation.bulk_print") + '"', html)


    def test_not_over_aggregate_types_and_fractional_consumption_boundaries(self):
        from factor.models import Factor, FactorItem
        from workflow.models import WorkFlow
        workflow = WorkFlow.objects.bulk_create([
            WorkFlow(current_state_name="مرحله نهایی", to_user=self.sales)
        ])[0]
        quotation = self.rows[0]
        Quotation.objects.filter(pk=quotation.pk).update(last_work_flow=workflow)
        item = QuotationItem.objects.bulk_create([
            QuotationItem(quotation=quotation, goods_code="UF6R-FRACTION", quantity=10)
        ])[0]

        def check(indices):
            self.assert_rows(self.query({"q": "not_over"}), indices)
            self.assert_rows(self.query({MARKER: "1", "q": "not_over",
                                         "uf.legacy_mode": "not_over",
                                         "uf.cancellation": "active_record"}), indices)

        # No invoice row -> typed zero. Preserve the integer quotation sum.
        check([0])
        qs = Quotation.objects.get_access_object(self.sales, q="not_over",
                                                  quotation=True, lst=False)
        row = qs.get(pk=quotation.pk)
        self.assertIsInstance(row.factor_item_quantity, float)
        self.assertEqual(row.factor_item_quantity, 0.0)
        self.assertIsInstance(row.qi_quantity, int)
        self.assertEqual(row.qi_quantity, 10)

        invoice = Factor.objects.bulk_create([
            Factor(q=quotation, sale_type=quotation.sale_type,
                   currency_ref=quotation.currency_ref, creator_user=self.sales)
        ])[0]
        consumed = FactorItem.objects.bulk_create([
            FactorItem(factor=invoice, qi=item, quantity=9.5)
        ])[0]
        check([0])
        self.assertEqual(qs.get(pk=quotation.pk).factor_item_quantity, 9.5)
        for quantity, expected in ((10.0, []), (10.5, []), (None, [0]), (0.0, [0])):
            with self.subTest(quantity=quantity):
                FactorItem.objects.filter(pk=consumed.pk).update(quantity=quantity)
                check(expected)

        # NULL/zero requested quantity must not satisfy the strict > test.
        FactorItem.objects.filter(pk=consumed.pk).update(quantity=None)
        for quantity in (None, 0):
            QuotationItem.objects.filter(pk=item.pk).update(quantity=quantity)
            check([])


    def test_creation_and_expiration_date_boundaries(self):
        from datetime import datetime, timezone
        for row, stamp in zip(self.rows[:2], [
                datetime(2026, 12, 7, 20, 29, tzinfo=timezone.utc),
                datetime(2026, 12, 7, 20, 30, tzinfo=timezone.utc)]):
            Quotation._base_manager.filter(pk=row.pk).update(created_date=stamp)
        mark = {MARKER: "1", "q": "sales_user"}
        self.assert_rows(self.query({**mark, "uf.created_from": "2026-12-08",
                                     "uf.created_to": "2026-12-08"}), [1])
        self.assert_rows(self.query({**mark, "uf.expiration_from": "2026-12-20",
                                     "uf.expiration_to": "2026-12-20"}), [0])
        self.assert_rows(self.query({**mark, "uf.created_to": "2026-12-07",
                                     "uf.expiration_from": "2026-12-20"}), [0])
        with patch("micmod_base.unified_quotation_filters.portal_today", return_value=date(2026, 12, 8)):
            self.assert_rows(self.query({**mark, "uf.created_period": "today"}), [1])
            self.assert_rows(self.query({**mark, "uf.expiration_period": "next7"}, self.trade), [2])
            self.assert_rows(self.query({**mark, "uf.expiration_period": "next3"}), [])
        with patch("micmod_base.unified_quotation_filters.portal_today", return_value=date(2026, 12, 19)):
            self.assert_rows(self.query({**mark, "uf.expiration_period": "next3"}), [0])

    def test_date_validation_fail_closed(self):
        for raw in (
            {"uf.created_period": "next7"},
            {"uf.created_from": "2026-12-09", "uf.created_to": "2026-12-08"},
            {"uf.expiration_from": "2026-02-29"},
            {"uf.expiration_period": "next7", "uf.expiration_to": "2026-12-08"},
            {"uf.expiration_from": "2026-12-09", "uf.expiration_to": "2026-12-08"},
            {"uf.expiration_presence": "no_expiration", "uf.expiration_from": "2026-12-08"},
        ):
            with self.subTest(raw=raw), patch.object(Quotation, "get_qs") as get_qs:
                rows, errors = self.query({MARKER: "1", **raw})
                self.assertEqual(rows, [])
                self.assertTrue(errors)
                get_qs.assert_not_called()

    def test_quotation_facets_scope_self_exclusion_and_native(self):
        from micmod_base.quotation_facets import quotation_facets
        request = RequestFactory().post("/")
        request.user = self.sales
        payload = {"version": 1, "filters": {"legacy_mode": "sales_user", "cancellation": "cancelled"},
                   "native": {}, "groups": ["cancellation", "expiration_presence"]}
        result = quotation_facets(request, payload)
        self.assertEqual(result["page"], "quotation_list")
        self.assertEqual(result["matched_count"], 1)
        self.assertEqual({o["value"]: o["count"] for o in result["facets"]["cancellation"]["options"]},
                         {"active_record": 1, "cancelled": 1})
        self.assertEqual({o["value"]: o["count"] for o in result["facets"]["expiration_presence"]["options"]},
                         {"has_expiration": 0, "no_expiration": 1})
        request.user = self.trade
        payload["native"] = {"columns": {"pk": str(self.rows[2].pk)}}
        result = quotation_facets(request, payload)
        self.assertEqual(result["matched_count"], 1)
        self.assertEqual(result["facets"]["cancellation"]["options"],
                         [{"value": "active_record", "count": 0}, {"value": "cancelled", "count": 1}])
        payload["native"] = {"columns": {"pk": str(self.rows[3].pk)}}
        self.assertEqual(quotation_facets(request, payload)["matched_count"], 0)

    def test_quotation_facet_api_validation(self):
        import json
        from django.urls import reverse
        from django.test import Client
        url = reverse("micmod_base:quotation.list.facets")
        payload = {"version": 1, "filters": {}, "native": {}, "groups": ["cancellation"]}
        self.client.force_login(self.sales)
        def post(data, status, client=None):
            response = (client or self.client).post(url, json.dumps(data), content_type="application/json")
            self.assertEqual(response.status_code, status, response.content[:500])
            return response
        self.assertIn("no-store", post(payload, 200)["Cache-Control"])
        for bad in (
            {**payload, "groups": ["cancellation", "cancellation"]},
            {**payload, "groups": ["unknown_mode_group"]},
            {**payload, "filters": {"legacy_mode": "pay"}},
            {**payload, "native": {"columns": {"id": "1"}}},
            {**payload, "native": {"columns": {"bulk_select": "1"}}},
        ):
            post(bad, 400)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.sales)
        post(payload, 403, csrf)
        self.client.logout()
        post(payload, 403)
        self.assertEqual(self.client.get(url).status_code, 405)


    def test_scope_is_lazy_identity_query_and_facet_skips_timing(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from micmod_base.quotation_facets import quotation_facets
        request = RequestFactory().post("/", {MARKER: "1", "q": "sales_user"})
        request.user = self.sales
        view = QuotationListDatatable()
        # base_group is a property which reads auth_user_groups. Isolate that
        # known authorization metadata access from the laziness assertion.
        from unittest.mock import PropertyMock
        scope = Quotation.objects.filter(pk=self.rows[0].pk)
        with patch.object(type(self.sales), "base_group", new_callable=PropertyMock, return_value="sales"), \
                patch.object(Quotation, "get_qs", return_value=scope):
            with CaptureQueriesContext(connection) as captured:
                qs = view._legacy_list_scope(request)
            self.assertEqual(len(captured), 0)
            self.assertIsNone(scope._result_cache)
            self.assertIsNone(qs._result_cache)
            self.assertIn("SELECT", str(qs.query))
            self.assertEqual(list(qs.values_list("pk", flat=True)), [self.rows[0].pk])
        with patch("micmod_base.views.annotate_quotation_inquiry_timing", side_effect=AssertionError("display annotation in facets")):
            with CaptureQueriesContext(connection) as one:
                result = quotation_facets(request, {"version": 1, "filters": {"legacy_mode": "sales_user"},
                    "native": {}, "groups": ["cancellation"]})
            with CaptureQueriesContext(connection) as all_groups:
                expanded = quotation_facets(request, {"version": 1, "filters": {"legacy_mode": "sales_user"},
                    "native": {}, "groups": ["cancellation", "sales_confirmation", "sepidar_number_presence", "expiration_presence"]})
        self.assertEqual(result["matched_count"], 2)
        self.assertEqual(expanded["matched_count"], 2)
        self.assertEqual(expanded["facets"]["cancellation"], result["facets"]["cancellation"])
        self.assertLessEqual(len(all_groups), len(one) + 1)

    def test_calendar_stylesheets_present_in_production(self):
        from django.template.loader import get_template
        for template in ("micmod-base/quotation/list_datatable.html", "factor/partial/list_datatable.html"):
            source = get_template(template).template.source
            self.assertIn("css/local/trade-payment-filters.css", source)
            self.assertLess(source.index("css/local/trade-payment-filters.css"),
                            source.index("css/local/unified-order-filters.css"))


    def test_mode_facets_replace_only_q_keep_native_and_authorized_filters(self):
        from micmod_base.quotation_facets import quotation_facets
        from workflow.models import WorkFlow
        flow = WorkFlow.objects.bulk_create([
            WorkFlow(current_state_name="تایید کارشناس", to_user=self.sales)
        ])[0]
        Quotation.objects.filter(pk=self.rows[1].pk).update(
            last_work_flow=flow, cancel=False)
        request = RequestFactory().post("/")
        request.user = self.sales

        def counts(result):
            return {option["value"]: option["count"]
                    for option in result["facets"]["legacy_mode"]["options"]}

        payload = {"version": 1, "filters": {"legacy_mode": "sales_user"},
                   "native": {}, "groups": ["legacy_mode", "cancellation"]}
        result = quotation_facets(request, payload)
        self.assertEqual(result["matched_count"], 2)
        self.assertEqual(counts(result), {"sales_user": 2, "active": 1})
        payload["filters"] = {"legacy_mode": "active", "expiration_presence": "has_expiration"}
        result = quotation_facets(request, payload)
        self.assertEqual(result["matched_count"], 0)
        self.assertEqual(counts(result), {"sales_user": 1, "active": 0})
        payload["filters"] = {"legacy_mode": "sales_user", "expiration_presence": "no_expiration"}
        payload["native"] = {"columns": {"pk": str(self.rows[1].pk)}}
        self.assertEqual(counts(quotation_facets(request, payload)), {"sales_user": 1, "active": 1})
        payload["native"] = {"columns": {"pk": str(self.rows[3].pk)}}
        self.assertEqual(counts(quotation_facets(request, payload)), {"sales_user": 0, "active": 0})
        # Trade must use the marked scope intersection for BOTH alternatives.
        request.user = self.trade
        payload["filters"] = {"legacy_mode": "sales_user"}
        payload["native"] = {"columns": {"pk": str(self.rows[3].pk)}}
        self.assertEqual(counts(quotation_facets(request, payload)), {"sales_user": 0, "active": 0})

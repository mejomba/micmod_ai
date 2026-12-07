"""Phase 5A: preserve authorized scope, original predicates and native search."""
from datetime import date
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.http import QueryDict
from django.test import RequestFactory, SimpleTestCase, TestCase
from openpyxl import load_workbook

from core.unified_filters import FilterAccessError, FilterValidationError
from order.models import Order, OrderPaymentItem
from order.unified_order_filters import project_order_filter_data
from order.views import OrderDataTableListView, trade_order_excel
from workflow.models import WorkFlow


class FacetProjectionTests(SimpleTestCase):
    def user(self, role="trade", authenticated=True):
        return SimpleNamespace(base_group=role, is_superuser=False,
                               is_authenticated=authenticated)

    def test_projection_preserves_native_and_unrelated_conditions(self):
        data = QueryDict(
            "uf_order_version=1&q=active&forecast_statuses%5B%5D=actual"
            "&forecast_statuses%5B%5D=missing&forecast_date_presence=has_date"
            "&forecast_from=2026-12-01&search%5Bvalue%5D=ABC"
            "&columns%5B0%5D%5Bsearch%5D%5Bvalue%5D=XYZ&length=10"
        )
        projected = project_order_filter_data(self.user(), data, "forecast_status")
        self.assertNotIn("forecast_statuses[]", projected)
        self.assertEqual(projected["forecast_date_presence"], "has_date")
        self.assertEqual(projected["forecast_from"], "2026-12-01")
        self.assertEqual(projected["q"], "active")
        self.assertEqual(projected["search[value]"], "ABC")
        self.assertEqual(projected["columns[0][search][value]"], "XYZ")
        self.assertEqual(data.getlist("forecast_statuses[]"), ["actual", "missing"])
        self.assertEqual(project_order_filter_data(self.user(), data, "q").getlist(
            "forecast_statuses[]"), ["actual", "missing"])

    def test_expert_stage_and_payment_dependencies(self):
        data = QueryDict("", mutable=True)
        data.update({"uf_order_version": "1", "filter_type": "specific_expert",
                     "filter_value": "7", "filter_stage": "تایید مهندس",
                     "payment_filter": "date_range", "payment_start": "2026-12-01",
                     "payment_end": "2026-12-07", "forecast_status": "missing"})
        stage = project_order_filter_data(self.user(), data, "stage")
        self.assertEqual(stage["filter_value"], "7")
        self.assertNotIn("filter_stage", stage)
        expert = project_order_filter_data(self.user(), data, "expert")
        self.assertFalse({"filter_type", "filter_value", "filter_stage"} & set(expert))
        self.assertEqual(expert["payment_filter"], "date_range")
        payment = project_order_filter_data(self.user(), data, "payment")
        self.assertFalse({"payment_filter", "payment_start", "payment_end"} & set(payment))
        self.assertEqual(payment["filter_stage"], "تایید مهندس")
        self.assertEqual(payment["forecast_status"], "missing")

    def test_validate_before_exclusion_and_reject_forbidden_groups(self):
        for raw, group in [
            ("uf_order_version=1&forecast_status=bad", "forecast_status"),
            ("uf_order_version=1&forecast_status=actual&forecast_statuses=missing", "forecast_status"),
            ("uf_order_version=1&filter_type=specific_expert", "expert"),
            ("uf_order_version=1&payment_filter=date_range", "payment"),
            ("uf_order_version=2&q=all", "q"),
            ("q=all", "q"),
            ("uf_order_version=1", "trade_user__password"),
        ]:
            with self.subTest(raw=raw, group=group), self.assertRaises(FilterValidationError):
                project_order_filter_data(self.user(), QueryDict(raw), group)
        with self.assertRaises(FilterValidationError):
            project_order_filter_data(self.user("sales"),
                QueryDict("uf_order_version=1&payment_filter=overdue"), "payment")
        with self.assertRaises(FilterAccessError):
            project_order_filter_data(self.user("sales"), QueryDict("uf_order_version=1"), "payment")
        with self.assertRaises(FilterAccessError):
            project_order_filter_data(self.user("bazar"), QueryDict("uf_order_version=1"), "forecast_status")
        with self.assertRaises(FilterAccessError):
            project_order_filter_data(self.user(authenticated=False), QueryDict("uf_order_version=1"), "q")


class OrderQueryArchitectureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.trade, cls.other, cls.sales, cls.mac, cls.bazar, cls.admin = User.objects.bulk_create([
            User(username="uf5a-trade"), User(username="uf5a-other"),
            User(username="uf5a-sales"), User(username="uf5a-mac"),
            User(username="uf5a-bazar"), User(username="uf5a-admin", is_superuser=True),
        ])
        for user, role in [(cls.trade, "trade_user"), (cls.other, "trade_user"),
                           (cls.sales, "sales_user"), (cls.mac, "mac"),
                           (cls.bazar, "bazar_user")]:
            group, _ = Group.objects.get_or_create(name=role)
            user.groups.add(group)
        trade_wf, draft_wf = WorkFlow.objects.bulk_create([
            WorkFlow(current_state_name="تایید بازرگانی", to_user=cls.trade),
            WorkFlow(current_state_name="پیش نویس", to_user=cls.trade),
        ])
        rows = Order.objects.bulk_create([
            Order(order_number="UF5A-A", order_title="UF5A alpha", trade_user=cls.trade,
                  creator_user=cls.other, last_work_flow=trade_wf, is_force_order=True, apply_mac=True),
            Order(order_number="UF5A-B", order_title="UF5A beta", trade_user=cls.other,
                  creator_user=cls.trade, last_work_flow=trade_wf),
            Order(order_number="UF5A-C", order_title="UF5A draft", trade_user=cls.trade,
                  last_work_flow=draft_wf),
            Order(order_number="UF5A-D", order_title="UF5A deleted", trade_user=cls.trade,
                  last_work_flow=trade_wf, is_deleted=True, apply_mac=True),
            Order(order_number="UF5A-E", order_title="UF5A bazar", trade_user=cls.trade,
                  last_work_flow=trade_wf, is_bazar=True),
            Order(order_number="UF5A-F", order_title="UF5A cancelled", trade_user=cls.trade,
                  last_work_flow=trade_wf, cancel=True),
            Order(order_number="UF5A-G", order_title="UF5A خودکار", trade_user=cls.trade,
                  last_work_flow=trade_wf),
        ])
        cls.ids = [row.pk for row in rows]
        OrderPaymentItem.objects.bulk_create([
            OrderPaymentItem(order=rows[0], pay_date=date(2026, 12, 6), total_amount=10),
            OrderPaymentItem(order=rows[0], pay_date=date(2026, 12, 6), total_amount=20),
            OrderPaymentItem(order=rows[1], pay_date=date(2026, 12, 8), total_amount=30),
        ])

    def request(self, user, data):
        request = RequestFactory().post("/order/list/datatable/", data)
        request.user = user
        request._dont_enforce_csrf_checks = True
        return request

    def numbers(self, user, data):
        request = self.request(user, data)
        view = OrderDataTableListView()
        view.setup(request)
        with patch("order.views.timezone.localdate", return_value=date(2026, 12, 7)):
            qs = view.get_initial_queryset(request)
            numbers = list(qs.filter(pk__in=self.ids).order_by("order_number")
                           .values_list("order_number", flat=True))
        return numbers, view

    def test_existing_role_scope_marked_and_legacy(self):
        self.assertTrue(Order.objects.full_queryset(pk=self.ids[3], is_deleted=True).exists())
        self.assertFalse(Order.objects.filter(pk=self.ids[3]).exists())
        for user, expected in [
            (self.trade, ["A", "B"]), (self.sales, ["A", "B", "C"]),
            (self.mac, ["A"]), (self.bazar, ["E"]),
            # BaseManager excludes soft-deleted orders even for superusers.
            (self.admin, list("ABCEFG")),
        ]:
            for marker in ({}, {"uf_order_version": "1"}):
                with self.subTest(user=user.username, marker=marker):
                    numbers, view = self.numbers(user, {"q": "all", **marker})
                    self.assertFalse(view.unified_filter_errors)
                    self.assertEqual(numbers, ["UF5A-" + suffix for suffix in expected])

    def test_original_q_expert_and_payment_intersections(self):
        for data, expected in [
            ({"q": "my_orders"}, ["UF5A-B"]),
            ({"filter_type": "my_orders"}, ["UF5A-A"]),
            ({"q": "is_force_order", "filter_type": "my_orders",
              "payment_filter": "overdue", "forecast_status": "missing"}, ["UF5A-A"]),
            ({"q": "is_force_order", "payment_filter": "scheduled"}, []),
            ({"filter_type": "specific_expert", "filter_value": str(self.other.pk),
              "filter_stage": "تایید بازرگانی", "payment_filter": "scheduled"}, ["UF5A-B"]),
        ]:
            for marker in ({}, {"uf_order_version": "1"}):
                with self.subTest(data=data, marker=marker):
                    numbers, view = self.numbers(self.trade, {**data, **marker})
                    self.assertFalse(view.unified_filter_errors)
                    self.assertEqual(numbers, expected)

    def test_invalid_marked_filters_remain_empty_not_unfiltered(self):
        for user, data in [
            (self.sales, {"payment_filter": "overdue"}),
            (self.trade, {"filter_type": "specific_expert"}),
            (self.bazar, {"forecast_status": "missing"}),
        ]:
            numbers, view = self.numbers(user, {"uf_order_version": "1", **data})
            self.assertEqual(numbers, [])
            self.assertTrue(view.unified_filter_errors)

    def test_projected_query_changes_only_its_group(self):
        data = QueryDict("uf_order_version=1&q=is_force_order&payment_filter=scheduled")
        self.assertEqual(self.numbers(self.trade, dict(data.items()))[0], [])
        projected = project_order_filter_data(self.trade, data, "q")
        self.assertEqual(self.numbers(self.trade, dict(projected.items()))[0], ["UF5A-B"])
        projected = project_order_filter_data(self.trade, data, "payment")
        self.assertEqual(self.numbers(self.trade, dict(projected.items()))[0], ["UF5A-A"])
        self.assertEqual(data["q"], "is_force_order")
        self.assertEqual(data["payment_filter"], "scheduled")

    def test_native_search_and_export_reuse_same_unpaginated_query(self):
        data = {
            "uf_order_version": "1", "q": "all", "forecast_status": "missing",
            "export_fields[]": ["order_number"], "draw": "1", "start": "0", "length": "1",
            "search[value]": "UF5A", "search[regex]": "false",
            "columns[0][name]": "order_number", "columns[0][searchable]": "true",
            "columns[0][orderable]": "true", "columns[0][search][value]": "UF5A-A",
            "columns[0][search][regex]": "false",
            "order[0][column]": "0", "order[0][dir]": "asc",
        }
        for marked in (True, False):
            for global_search, column_search, expected in [
                ("UF5A", "UF5A-A", ["UF5A-A"]),
                ("alpha", "", ["UF5A-A"]),
                ("alpha", "UF5A-B", []),
                ("UF5A", "", ["UF5A-A", "UF5A-B"]),
            ]:
                with self.subTest(marked=marked, global_search=global_search,
                                  column_search=column_search):
                    payload = dict(data, **{"search[value]": global_search,
                                            "columns[0][search][value]": column_search})
                    if not marked:
                        payload.pop("uf_order_version")
                    request = self.request(self.trade, payload)
                    view = OrderDataTableListView()
                    view.setup(request)
                    work_day = next(c for c in view.get_column_defs(request)
                                    if c["name"] == "work_day")
                    self.assertTrue(work_day["visible"])
                    self.assertFalse(work_day["searchable"])
                    self.assertFalse(work_day["orderable"])
                    view.initialize(request)
                    params = view.read_parameters(request.POST)
                    qs = view.prepare_queryset(params, view.get_initial_queryset(request))
                    numbers = list(qs.values_list("order_number", flat=True))
                    self.assertEqual(numbers, expected)
                    response = trade_order_excel(request)
                    self.assertEqual(response.status_code, 200)
                    workbook = load_workbook(BytesIO(response.content))
                    self.assertEqual(list(workbook["Orders"].values)[1:],
                                     [(n,) for n in numbers])

    def test_phase5d_multiple_native_columns_saved_facet_and_excel_parity(self):
        from core.saved_filters import validate_state
        from order.order_facets import OrderFacetEngine

        # Use full role-specific table column order, including display-only
        # and hidden columns, rather than assuming visible column indices.
        schema_request = self.request(self.trade, {})
        schema_view = OrderDataTableListView()
        schema_view.setup(schema_request)
        schema_view.initialize(schema_request)
        definitions = schema_view.column_specs
        self.assertIn("pk", schema_view.column_index)
        self.assertNotIn("id", schema_view.column_index)
        order_index = next(i for i, col in enumerate(definitions)
                           if col.get("name") == "order_number")
        filters = {"q": "all", "forecast_status": "missing"}
        for global_search, column_searches, expected in [
            ("alpha", {"order_number": "UF5A", "order_title": "beta"}, []),
            ("alpha", {"order_number": "UF5A"}, ["UF5A-A"]),
            ("", {"order_number": "UF5A"}, ["UF5A-A", "UF5A-B"]),
            ("", {"order_title": "beta"}, ["UF5A-B"]),
            ("", {}, ["UF5A-A", "UF5A-B"]),
        ]:
            with self.subTest(search=global_search, columns=column_searches):
                saved_state = validate_state("order_list", self.trade, {
                    "filters": filters,
                    "native": {"search": global_search, "columns": column_searches,
                               "order": [["order_number", "asc"]], "length": 10, "start": 0},
                    "relative": {},
                })
                native = saved_state["native"]
                payload = dict(saved_state["filters"], uf_order_version="1",
                               draw="1", start="0", length="10")
                payload.update({"search[value]": native["search"], "search[regex]": "false",
                                "order[0][column]": str(order_index), "order[0][dir]": "asc",
                                "export_fields[]": ["order_number"]})
                for i, definition in enumerate(definitions):
                    name = definition["name"]
                    saved_name = "id" if name == "pk" else name
                    prefix = "columns[%d]" % i
                    payload.update({
                        prefix + "[name]": name,
                        prefix + "[data]": definition["data"] or "",
                        prefix + "[searchable]": str(definition["searchable"]).lower(),
                        prefix + "[orderable]": str(definition["orderable"]).lower(),
                        prefix + "[search][value]": native["columns"].get(saved_name, ""),
                        prefix + "[search][regex]": "false",
                    })
                request = self.request(self.trade, payload)
                view = OrderDataTableListView()
                view.setup(request)
                view.initialize(request)
                params = view.read_parameters(request.POST)
                qs = view.prepare_queryset(params, view.get_initial_queryset(request))
                self.assertEqual(list(qs.values_list("order_number", flat=True)), expected)
                facet = OrderFacetEngine(self.request(self.trade, {}), {
                    "version": 1, "filters": saved_state["filters"],
                    "native": {"search": native["search"], "columns": native["columns"]},
                    "groups": ["forecast_status"],
                }).run()
                self.assertEqual(facet["matched_count"], len(expected))
                status = {option["value"]: option["count"]
                          for option in facet["facets"]["forecast_status"]["options"]}
                self.assertEqual(status["missing"], len(expected))
                response = trade_order_excel(request)
                self.assertEqual(response.status_code, 200)
                workbook = load_workbook(BytesIO(response.content))
                self.assertEqual(list(workbook["Orders"].values)[1:],
                                 [(number,) for number in expected])

    def test_phase5d_pk_alias_saved_schema_and_role_permissions(self):
        from core.saved_filters import validate_state
        from django.core.exceptions import PermissionDenied
        from order.order_facets import OrderFacetEngine

        # Sales exposes the identifier; trade's hidden id has no searchable
        # override, so the actual library marks it non-searchable.
        native = {"search": "", "order": [["pk", "asc"]],
                  "columns": {"pk": str(self.ids[0]), "order_number": "UF5A-A"}}
        state = {"filters": {"q": "all"}, "native": native, "relative": {}}
        checked = validate_state("order_list", self.sales, state)
        self.assertEqual(checked["native"]["order"], [["id", "asc"]])
        self.assertEqual(checked["native"]["columns"],
                         {"id": str(self.ids[0]), "order_number": "UF5A-A"})
        self.assertEqual(validate_state("order_list", self.sales, checked), checked)
        for key in ("id", "pk"):
            payload = {"version": 1, "filters": {"q": "all"},
                       "native": {"search": "", "columns": {
                           key: str(self.ids[0]), "order_number": "UF5A-A"}},
                       "groups": ["forecast_status"]}
            engine = OrderFacetEngine(self.request(self.sales, {}), payload)
            self.assertEqual(engine.data["columns[1][name]"], "pk")
            self.assertEqual(engine.run()["matched_count"], 1)
            with self.assertRaises(PermissionDenied):
                OrderFacetEngine(self.request(self.trade, {}), payload)
        with self.assertRaises(ValueError):
            validate_state("order_list", self.trade, state)
        for bad in ({"columns": {"id": "", "pk": "7"}},
                    {"order": [["id", "asc"], ["pk", "desc"]]}):
            with self.assertRaises(ValueError):
                validate_state("order_list", self.sales, {
                    "filters": {}, "native": bad, "relative": {}})

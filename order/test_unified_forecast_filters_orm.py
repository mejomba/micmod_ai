"""Phase 3: new forecast filters on the existing order scope and export."""
from datetime import datetime
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory, TestCase
from django.utils import timezone
from openpyxl import load_workbook

from order.models import Order
from order.scheduling_rules import TARGET
from order.views import OrderDataTableListView, trade_order_excel
from workflow.scheduling.models import WorkflowForecast, WorkflowSchedulePolicy


class UnifiedForecastFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.bulk_create([get_user_model()(username="uf-phase3-trade")])[0]
        group, _ = Group.objects.get_or_create(name="trade_user")
        cls.user.groups.add(group)
        orders = Order.objects.bulk_create([
            Order(order_number="UF3-A", trade_user=cls.user),
            Order(order_number="UF3-B", trade_user=cls.user),
            Order(order_number="UF3-C", trade_user=cls.user),
            Order(order_number="UF3-D", trade_user=cls.user),
            Order(order_number="UF3-E", trade_user=cls.user, is_deleted=True),
            Order(order_number="UF3-F", trade_user=cls.user, is_bazar=True),
        ])
        cls.ids = [row.pk for row in orders]
        policy = WorkflowSchedulePolicy.objects.create(name="UF3 fixture", code="uf3-fixture", workflow_key="order")
        ct = ContentType.objects.get_for_model(Order)
        as_of = timezone.make_aware(datetime(2026, 12, 1, 12))
        day = timezone.make_aware(datetime(2026, 12, 6, 12))
        for index, status, arrival in [(0, "estimated", day), (1, "incomplete", None), (2, "actual", day), (4, "estimated", day), (5, "estimated", day)]:
            WorkflowForecast.objects.create(
                content_type=ct, object_id=orders[index].pk, policy=policy,
                policy_version=policy.version, source_stage="order.trade", target_stage=TARGET,
                as_of=as_of, forecast_status=status, effective_estimated_at=arrival,
                calculated_estimated_at=arrival if status == "estimated" else None,
                actual_at=arrival if status == "actual" else None,
                forecast_source="actual" if status == "actual" else "calculated" if arrival else "none",
            )

    def request(self, params, marked=True):
        request = RequestFactory().post("/order/list/datatable/", {
            "q": "all", **params, **({"uf_order_version": "1"} if marked else {}),
        })
        request.user = self.user
        request._dont_enforce_csrf_checks = True
        return request

    def numbers(self, params, marked=True):
        request = self.request(params, marked)
        view = OrderDataTableListView()
        view.setup(request)
        qs = view.get_initial_queryset(request).filter(pk__in=self.ids)
        self.assertFalse(view.unified_filter_errors)
        return list(qs.order_by("order_number").values_list("order_number", flat=True))

    def test_or_scope_and_date_presence_are_distinct(self):
        self.assertEqual(self.numbers({"forecast_statuses[]": ["estimated", "missing"]}), ["UF3-A", "UF3-D"])
        self.assertEqual(self.numbers({"forecast_date_presence": "no_date"}), ["UF3-B", "UF3-D"])
        self.assertEqual(self.numbers({"forecast_statuses": ["estimated", "missing"], "forecast_date_presence": "has_date"}), ["UF3-A"])
        self.assertEqual(self.numbers({"forecast_statuses": ["actual", "estimated"], "forecast_from": "2026-12-06", "forecast_to": "2026-12-06"}), ["UF3-A", "UF3-C"])

    def test_legacy_scalar_and_new_fields_opt_in(self):
        for marked in (True, False):
            self.assertEqual(self.numbers({"forecast_status": "missing"}, marked), ["UF3-D"])
        self.assertEqual(self.numbers({"forecast_statuses": ["estimated"], "forecast_date_presence": "has_date"}, False),
                         ["UF3-A", "UF3-B", "UF3-C", "UF3-D"])

    def test_trade_export_matches_multi_filter_full_queryset(self):
        params = {
            "forecast_statuses[]": ["estimated", "missing"], "export_fields[]": ["order_number"],
            "draw": "1", "start": "0", "length": "1",
            "columns[0][name]": "order_number", "columns[0][searchable]": "true",
            "columns[0][orderable]": "true", "columns[0][search][value]": "UF3-",
            "order[0][column]": "0", "order[0][dir]": "asc",
        }
        response = trade_order_excel(self.request(params))
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content))
        self.assertEqual(list(workbook["Orders"].values)[1:], [("UF3-A",), ("UF3-D",)])
        params["forecast_status"] = "actual"
        self.assertEqual(trade_order_excel(self.request(params)).status_code, 400)

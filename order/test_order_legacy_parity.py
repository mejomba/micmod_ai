"""6R-2: compare actual marked/unmarked Order filters against pinned legacy source."""
from datetime import date, datetime
from io import BytesIO
import json
from types import SimpleNamespace
from unittest.mock import patch

from ajax_datatable.views import AjaxDatatableView
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.template import engines
from django.template.loader import get_template
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.utils import timezone
from openpyxl import load_workbook

from comments.models import Comments
from extra_data.models import Item, PurchaseGroup
from order.models import (DelayReasonText, Order, OrderDelayReason, OrderOrder,
                          OrderPaymentItem, PackingItem)
from order.order_list_access import can_view_order_payments, visible_order_filters
from order.test_order_legacy_reference import LegacyOrderListReference
from order import test_order_list_render_performance as render_fixture
from order.trade_order_excel import EXPORT_FIELDS, build_order_export
from order.trade_payment_filters import payment_totals
from order.unified_order_filters import LEGACY_Q, schema_for_order
from order.views import OrderDataTableListView, my_orders, trade_order_excel
from tools.benchmark_order_filter_http import scenario_config, table_payload
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowSchedulePolicy
from order.scheduling_rules import TARGET


TODAY = date(2026, 12, 7)
BASELINE_PRESETS = ['all','active','dependent','need_sale_admin_confirmation','bazar_user','not_complete','is_wh','is_trade','quantity_difference','has_delay','has_error','pcb_item','back','is_sample','is_force_order','cancel_request','cancel','cancel_denied','gio_complete','gio_incomplete','payment_complete','payment_incomplete','packing_complete','packing_incomplete','has_customer_prepaid','duplicated_codes','commitment_date_difference','my_orders']


class LegacyOrderPresentationParityTests(SimpleTestCase):
    def test_role_column_definitions_match_pinned_baseline(self):
        # Compare raw dictionaries, before library aliasing/defaults, including
        # row-tools, ordering, visibility, labels and native lookup fields.
        # The existing Phase 5 work_day correction is the sole exception.
        for role in ("sales", "trade", "mac", "bazar", "accounting", "office", "wh", "store", None):
            for admin in (False, True):
                for lang in ("fa", "en"):
                    with self.subTest(role=role, admin=admin, lang=lang):
                        request = RequestFactory().get("/order/list/")
                        request.LANGUAGE_CODE = lang
                        request.user = SimpleNamespace(base_group=role, is_superuser=admin)
                        before = LegacyOrderListReference()
                        after = OrderDataTableListView()
                        before.setup(request)
                        after.setup(request)
                        with patch.object(AjaxDatatableView, "get_column_defs",
                                          lambda view, req: view.column_defs):
                            expected = before.get_column_defs(request)
                            actual = after.get_column_defs(request)
                        expected = [dict(col) for col in expected]
                        for col in expected:
                            if col.get("name") == "work_day":
                                col.update(searchable=False, orderable=False)
                        self.assertEqual(actual, expected)
                        self.assertEqual(after.length_menu, before.length_menu)
                        self.assertEqual(after.search_values_separator, before.search_values_separator)
                        self.assertEqual(after.render_row_details_template_name,
                                         before.render_row_details_template_name)

    def test_widget_order_and_visibility_in_rendered_content_block(self):
        # Render the actual content block and its includes, avoiding unrelated
        # base-layout navigation dependencies. Not merely an include-name test.
        source = get_template("order/list.html").template.source
        block = source.split("{% block content %}", 1)[1].split("{% endblock content %}", 1)[0]
        template = engines["django"].from_string(
            "{% load static quotation_tag jalali_tags accounts_tag %}" + block)
        for role in ("trade", "sales", "mac", "bazar", "accounting", "office", "wh", "store", None):
            for admin in (False, True):
                with self.subTest(role=role, admin=admin):
                    request = RequestFactory().get("/order/list/")
                    request.user = SimpleNamespace(base_group=role, is_superuser=admin,
                                                   is_authenticated=True)
                    allowed = can_view_order_payments(request.user)
                    html = template.render({
                        "order_filter_schema": schema_for_order(request.user),
                        "order_list_filters": visible_order_filters(request.user),
                        "can_view_order_payments": allowed,
                        "trade_export_fields": EXPORT_FIELDS,
                    }, request)
                    self.assertEqual(html.count('id="unifiedOrderFilters"'), 1)
                    self.assertEqual(html.count('id="order_list"'), 1)
                    for identifier in ("ffBody", "ffCountVal", "ffTimerLabel",
                                       "tradePaymentSummary", "tradeOrderExport"):
                        self.assertEqual(html.count('id="' + identifier + '"'), int(allowed))
                    if allowed:
                        positions = [html.index('id="' + identifier + '"') for identifier in (
                            "ffBody", "unifiedOrderFilters", "tradePaymentSummary",
                            "tradeOrderExport", "order_list")]
                        self.assertEqual(positions, sorted(positions))
                        self.assertIn("ffManualRefresh()", html)
                        self.assertIn("/order/my_orders/", html)
                        self.assertIn('id="tradeExportDetails"', html)
                        for field in ("paid", "overdue", "today", "scheduled"):
                            self.assertIn('data-payment-total="' + field + '"', html)


class LegacyOrderFunctionalParityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Reuse the rich Phase 5 render fixture without inheriting its tests.
        render_fixture.OrderListRenderPerformanceTests.setUpTestData.__func__(cls)
        User = get_user_model()
        cls.admin, cls.other = User.objects.bulk_create([
            User(username="uf6r-admin", is_superuser=True),
            User(username="uf6r-other"),
        ])
        cls.fallback_users = []
        for role, group in (("accounting", "accounting_user"), ("office", "office"),
                            ("wh", "wh_user"), ("store", "store_user")):
            member = User.objects.bulk_create([User(username="uf6r-" + role)])[0]
            member.groups.add(Group.objects.get_or_create(name=group)[0])
            cls.fallback_users.append(member)
        wf_trade, wf_sales, wf_draft, wf_payment = WorkFlow.objects.bulk_create([
            WorkFlow(current_state_name="تایید بازرگانی", to_user=cls.trade),
            WorkFlow(current_state_name="تایید مدیر فروش", to_user=cls.sales, wf_status=2),
            WorkFlow(current_state_name="پیش نویس", to_user=cls.trade),
            WorkFlow(current_state_name="پرداخت / PACKING / GIO", to_user=cls.trade),
        ])
        item_id = Order.objects.get(pk=cls.ids[0]).item_id
        a, b, c, d, e, f, g = Order.objects.bulk_create([
            Order(order_number="UF6R-A", item_id=item_id, quantity=10,
                  trade_user=cls.trade, creator_user=cls.sales, last_work_flow=wf_trade,
                  is_force_order=True, is_sample=True, has_customer_prepaid=True),
            Order(order_number="UF6R-B", item_id=item_id, quantity=10,
                  trade_user=cls.other, creator_user=cls.trade, last_work_flow=wf_sales,
                  cancel=True),
            Order(order_number="UF6R-C", item_id=item_id, quantity=10,
                  trade_user=cls.trade, creator_user=cls.sales, last_work_flow=wf_sales,
                  is_wh=True),
            Order(order_number="UF6R-D", item_id=item_id, quantity=10,
                  trade_user=cls.trade, last_work_flow=wf_draft),
            Order(order_number="UF6R-E", quantity=10, trade_user=cls.trade,
                  last_work_flow=wf_trade, is_deleted=True),
            Order(order_number="UF6R-F", quantity=10, trade_user=cls.other,
                  last_work_flow=wf_trade, order_title="خودکار",
                  sales_admin_cancel=True, cancel_check=False),
            Order(order_number="UF6R-G", item_id=item_id, quantity=10, price=1,
                  trade_user=cls.trade, last_work_flow=wf_payment),
        ])
        cls.extra_ids = [r.pk for r in (a, b, c, d, e, f, g)]
        # Nonempty legacy modes: PCB, delay, complete payment/packing,
        # incomplete GIO. Keep these records outside the render fixture search.
        pcb = PurchaseGroup.objects.filter(title="PCB").first()
        if pcb is None:
            pcb = PurchaseGroup.objects.bulk_create([PurchaseGroup(title="PCB")])[0]
        Item.objects.filter(pk=item_id).update(purchase_group_id=pcb.pk)
        reason = DelayReasonText.objects.create(title="UF6R test delay")
        OrderDelayReason.objects.bulk_create([
            OrderDelayReason(order=a, reason=reason, actor=cls.trade,
                             start_date=timezone.now(), description="UF6R delayed"),
        ])
        OrderPaymentItem.objects.bulk_create([
            OrderPaymentItem(order=g, pay_date=TODAY, total_amount=10),
        ])
        PackingItem.objects.bulk_create([
            PackingItem(order=g, packing_id=cls.packing_id, quantity=10,
                        wh_receipt_quantity=10),
        ])
        cls.widget_order_id = a.pk
        OrderOrder.objects.bulk_create([
            OrderOrder(order_base_id=b.pk, sepidar_wh_code=2, quantity=2),
        ])
        ct = ContentType.objects.get_for_model(Order)
        Comments.objects.bulk_create([
            Comments(content_type=ct, object_id=a.pk, comment_title="U", comment_content="cancel"),
            Comments(content_type=ct, object_id=c.pk, comment_title="R", comment_content="error"),
            Comments(content_type=ct, object_id=c.pk, comment_title="V", comment_content="denied"),
        ])
        # Seven original forecast values, with one no-forecast row retained.
        policy = WorkflowSchedulePolicy.objects.create(name="UF6R fixture",
                    code="uf6r-fixture", workflow_key="order")
        day = timezone.make_aware(datetime(2026, 12, 6, 12))
        as_of = timezone.make_aware(datetime(2026, 12, 1, 12))
        for pk, status in zip(cls.ids + cls.extra_ids, (
                "estimated", "provisional", "incomplete", "declared", "actual", "cancelled")):
            WorkflowForecast.objects.create(
                content_type=ct, object_id=pk, policy=policy,
                policy_version=policy.version, source_stage="order.trade", target_stage=TARGET,
                as_of=as_of, forecast_status=status,
                effective_estimated_at=day if status not in ("incomplete", "cancelled") else None,
                calculated_estimated_at=day if status in ("estimated", "provisional") else None,
                declared_at=day if status == "declared" else None,
                actual_at=day if status == "actual" else None,
                forecast_source=("actual" if status == "actual" else "declared" if status == "declared"
                                 else "calculated" if status in ("estimated", "provisional") else "none"),
            )
        # Summary must include rows outside the selected payment-date filter.
        OrderPaymentItem.objects.bulk_create([
            OrderPaymentItem(order_id=cls.ids[0], pay_date=TODAY, total_amount=7),
            OrderPaymentItem(order_id=cls.ids[1], pay_date=date(2026, 12, 6), total_amount=11),
            OrderPaymentItem(order_id=cls.ids[1], pay_date=TODAY, total_amount=13, is_pay=True),
        ])

    def request(self, user, data):
        request = RequestFactory().post("/order/list/datatable/", data, HTTP_ACCEPT="application/json")
        request.user = user
        request._dont_enforce_csrf_checks = True
        return request

    def queryset(self, view_class, user, data):
        request = self.request(user, data)
        view = view_class()
        view.setup(request)
        return view.get_initial_queryset(request), view

    def assert_parity(self, user, data):
        with patch("order.views.timezone.localdate", return_value=TODAY):
            expected, _ = self.queryset(LegacyOrderListReference, user, data)
            expected_ids = list(expected.order_by("pk").values_list("pk", flat=True))
            for marked in (False, True):
                payload = dict(data, **({"uf_order_version": "1"} if marked else {}))
                actual, view = self.queryset(OrderDataTableListView, user, payload)
                self.assertFalse(view.unified_filter_errors)
                self.assertEqual(list(actual.order_by("pk").values_list("pk", flat=True)), expected_ids)
                self.assertNotIn(self.extra_ids[4], expected_ids)

    def test_every_legacy_preset_and_default_across_roles(self):
        self.assertTrue(set(BASELINE_PRESETS).issubset(LEGACY_Q))
        for user in (self.trade, self.sales, self.mac, self.bazar, self.other, self.admin):
            for mode in ("", *BASELINE_PRESETS):
                with self.subTest(role=user.base_group, admin=user.is_superuser, mode=mode):
                    self.assert_parity(user, {"q": mode} if mode else {})
        for user in self.fallback_users:
            for mode in ("", "all", "active", "is_force_order"):
                with self.subTest(role=user.base_group, mode=mode):
                    self.assert_parity(user, {"q": mode} if mode else {})

    def test_original_expert_and_forecast_filters(self):
        for user in (self.trade, self.sales, self.mac, self.bazar, self.other, self.admin):
            for data in (
                    {"filter_type": "my_orders"},
                    {"filter_type": "specific_expert", "filter_value": str(self.trade.pk)},
                    {"filter_type": "specific_expert", "filter_value": str(self.trade.pk),
                     "filter_stage": "تایید بازرگانی"},
                    {"filter_type": "specific_expert", "filter_value": str(self.trade.pk),
                     "filter_stage": "تایید نهایی بازرگانیelled"}):
                with self.subTest(role=user.base_group, data=data):
                    self.assert_parity(user, {"q": "all", **data})
            if user.base_group != "bazar":
                for status in ("estimated", "provisional", "incomplete", "declared",
                               "actual", "cancelled", "missing"):
                    with self.subTest(role=user.base_group, status=status):
                        self.assert_parity(user, {"forecast_status": status})
                for data in ({"forecast_from": "2026-12-06"},
                             {"forecast_to": "2026-12-06"},
                             {"forecast_from": "2026-12-06", "forecast_to": "2026-12-06"}):
                    self.assert_parity(user, data)

    def test_all_payment_modes_and_combined_scope(self):
        for user in (self.trade, self.admin):
            for data in (
                    {"payment_filter": "scheduled"}, {"payment_filter": "overdue"},
                    {"payment_filter": "today"},
                    {"payment_filter": "due_until", "payment_end": "2026-12-07"},
                    {"payment_filter": "date_range", "payment_start": "2026-12-06",
                     "payment_end": "2026-12-08"}):
                with self.subTest(role=user.base_group, data=data):
                    self.assert_parity(user, data)
                    self.assert_parity(user, {"q": "all", "filter_type": "my_orders",
                                              "forecast_status": "estimated", **data})

    def test_summary_and_excel_match_legacy_population_beyond_first_page(self):
        # Search by a real native column with length=1. Compare complete
        # population from legacy predicates, not the current page or rows.
        user = self.trade
        wire = OrderDataTableListView.as_view()(self.request(user, {"action": "initialize"}))
        self.assertEqual(wire.status_code, 200)
        definitions = json.loads(wire.content)["columns"]
        filters = {"q": "all", "payment_filter": "scheduled"}
        cfg = scenario_config({"filters": filters, "length": 10,
                               "native": {"search": "", "columns": {"order_number": "UF5E"}},
                               "order": [["order_number", "asc"]]})
        data = table_payload(cfg, definitions)
        data["length"] = "1"
        legacy_data = dict(data)
        legacy_data.pop("uf_order_version", None)
        with patch("order.views.timezone.localdate", return_value=TODAY):
            expected, _ = self.queryset(LegacyOrderListReference, user, legacy_data)
            expected = expected.filter(order_number__icontains="UF5E").order_by("order_number")
            expected_numbers = list(expected.values_list("order_number", flat=True))
            self.assertGreater(len(expected_numbers), 1)
            totals = payment_totals(expected, TODAY)
            response = OrderDataTableListView.as_view()(self.request(user, data))
            self.assertEqual(response.status_code, 200)
            result = json.loads(response.content)
            self.assertEqual(result["recordsFiltered"], len(expected_numbers))
            self.assertEqual(len(result["data"]), 1)
            for key, value in totals.items():
                self.assertEqual(result["payment_summary"][key], value)
            keys = ["order_number", "scheduled", "overdue", "today", "paid"]
            export = trade_order_excel(self.request(user, {
                **data, "export_fields[]": keys, "export_payment_details": "1",
            }))
            self.assertEqual(export.status_code, 200)
            actual_book = load_workbook(BytesIO(export.content))
            expected_book = load_workbook(build_order_export(
                expected.iterator(chunk_size=500), keys, TODAY, True))
            self.assertEqual(actual_book.sheetnames, expected_book.sheetnames)
            for sheet in expected_book.sheetnames:
                self.assertEqual(list(actual_book[sheet].values), list(expected_book[sheet].values))
            self.assertEqual([row[0] for row in list(actual_book["Orders"].values)[1:]],
                             expected_numbers)

    def test_my_orders_widget_keeps_independent_legacy_scope(self):
        # The widget is not the q=my_orders preset or the expert condition.
        request = RequestFactory().get("/order/my_orders/", {"q": "is_sample"})
        request.user = self.trade
        response = my_orders(request)
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["res"], [self.widget_order_id])

    def test_row_rendering_matches_original_formatters_on_real_table_dispatch(self):
        # Isolate row rendering from predicate and column tests above. Use
        # the same wire contract for both runs; the frozen methods use the
        # old per-object rendering path, not current hydration helpers.
        methods = {name: getattr(LegacyOrderListReference, name) for name in (
            "customize_row", "customize_payment_columns", "customize_row_trade",
            "customize_row_sales", "_sales_order_packing_numbers", "customize_row_mac",
        )}
        methods["prepare_results"] = AjaxDatatableView.prepare_results
        for user in (self.trade, self.sales, self.mac, self.bazar):
            with self.subTest(role=user.base_group):
                wire = OrderDataTableListView.as_view()(self.request(user, {"action": "initialize"}))
                self.assertEqual(wire.status_code, 200)
                payload = table_payload(scenario_config({
                    "filters": {"q": "all"},
                    "native": {"search": "", "columns": {"order_number": "UF5E"}},
                }), json.loads(wire.content)["columns"])
                with patch("core.models.elapsed_time", return_value="fixed elapsed"):
                    with patch("order.views.timezone.localdate", return_value=TODAY):
                        with patch.multiple(OrderDataTableListView, **methods):
                            expected = OrderDataTableListView.as_view()(self.request(user, payload))
                        actual = OrderDataTableListView.as_view()(self.request(user, payload))
                self.assertEqual(expected.status_code, 200)
                self.assertEqual(actual.status_code, 200)
                self.assertEqual(json.loads(actual.content), json.loads(expected.content))

"""Phase 5B regression tests for the explicit order-list facet endpoint."""
from datetime import date, datetime
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.http import HttpRequest
from django.middleware.csrf import get_token
from django.test import Client, RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from core.filter_facets import count_members, facet_members, grouped_counts
from order.models import GIO, GIOItem, Order, OrderPaymentItem
from order.order_facet_views import order_facets_api
from order.scheduling_rules import TARGET
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowSchedulePolicy


class OrderFacetApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.trade, cls.peer, cls.hidden, cls.sales, cls.bazar, cls.inactive, cls.admin = User.objects.bulk_create([
            User(username="uf5b-trade"), User(username="uf5b-peer"),
            User(username="uf5b-hidden"), User(username="uf5b-sales"),
            User(username="uf5b-bazar"), User(username="uf5b-inactive", is_active=False),
            User(username="uf5b-admin", is_superuser=True),
        ])
        cls.trade_group, _ = Group.objects.get_or_create(name="trade_user")
        for user in (cls.trade, cls.peer, cls.hidden, cls.inactive):
            user.groups.add(cls.trade_group)
        for user, group in [(cls.sales, "sales_user"), (cls.bazar, "bazar_user")]:
            user.groups.add(Group.objects.get_or_create(name=group)[0])
        trade_wf, engineer_wf, draft_wf = WorkFlow.objects.bulk_create([
            WorkFlow(current_state_name="تایید بازرگانی", to_user=cls.trade),
            WorkFlow(current_state_name="تایید مهندس", to_user=cls.trade),
            WorkFlow(current_state_name="پیش نویس", to_user=cls.trade),
        ])
        rows = Order.objects.bulk_create([
            Order(order_number="UF5B-A", order_title="UF5B alpha", trade_user=cls.trade,
                  creator_user=cls.peer, last_work_flow=trade_wf, is_force_order=True),
            Order(order_number="UF5B-B", order_title="UF5B beta", trade_user=cls.trade,
                  creator_user=cls.trade, last_work_flow=engineer_wf),
            Order(order_number="UF5B-C", order_title="UF5B gamma", trade_user=cls.peer,
                  creator_user=cls.trade, last_work_flow=trade_wf, has_customer_prepaid=True),
            Order(order_number="UF5B-D", order_title="UF5B delta", trade_user=cls.peer,
                  last_work_flow=engineer_wf),
            Order(order_number="UF5B-E", order_title="UF5B deleted", trade_user=cls.hidden,
                  last_work_flow=trade_wf, is_deleted=True),
            Order(order_number="UF5B-F", order_title="UF5B bazar", trade_user=cls.hidden,
                  last_work_flow=trade_wf, is_bazar=True),
            Order(order_number="UF5B-G", order_title="UF5B draft", trade_user=cls.hidden,
                  last_work_flow=draft_wf),
            Order(order_number="UF5B-H", order_title="UF5B cancelled", trade_user=cls.hidden,
                  last_work_flow=trade_wf, cancel=True),
            Order(order_number="UF5B-I", order_title="UF5B خودکار", trade_user=cls.hidden,
                  last_work_flow=trade_wf),
        ])
        cls.ids = [row.pk for row in rows]
        OrderPaymentItem.objects.bulk_create([
            OrderPaymentItem(order=rows[0], pay_date=date(2026, 12, 6), total_amount=10),
            OrderPaymentItem(order=rows[0], pay_date=date(2026, 12, 6), total_amount=20),
            OrderPaymentItem(order=rows[0], pay_date=date(2026, 12, 7), total_amount=30, is_pay=True),
            OrderPaymentItem(order=rows[1], pay_date=date(2026, 12, 8), total_amount=10, is_pay=True),
            OrderPaymentItem(order=rows[2], pay_date=date(2026, 12, 8), total_amount=10, is_deleted=True),
            OrderPaymentItem(order=rows[3], pay_date=date(2026, 12, 6), total_amount=10, is_pay=True),
        ])
        policy = WorkflowSchedulePolicy.objects.create(name="UF5B", code="uf5b-fixture", workflow_key="order")
        ct = ContentType.objects.get_for_model(Order)
        as_of = timezone.make_aware(datetime(2026, 12, 1, 12))
        day = timezone.make_aware(datetime(2026, 12, 7, 12))
        for index, status, arrival in [(0, "estimated", day), (1, "incomplete", None),
                                       (2, "actual", day), (5, "estimated", day)]:
            WorkflowForecast.objects.create(
                content_type=ct, object_id=rows[index].pk, policy=policy,
                policy_version=policy.version, source_stage="order.trade", target_stage=TARGET,
                as_of=as_of, forecast_status=status, effective_estimated_at=arrival,
                calculated_estimated_at=arrival if status == "estimated" else None,
                actual_at=arrival if status == "actual" else None,
                forecast_source="actual" if status == "actual" else "calculated" if arrival else "none",
            )

    def setUp(self):
        self.url = reverse("order:order.list.facets")
        self.client.force_login(self.trade)

    def payload(self, filters=None, groups=None, native=None, **extra):
        return {"version": 1, "filters": filters if filters is not None else {"q": "all"},
                "native": native if native is not None else {"search": "UF5B", "columns": {}},
                "groups": groups if groups is not None else ["forecast_status"], **extra}

    def post(self, payload, status=200, client=None, **headers):
        with patch("order.order_facets.timezone.localdate", return_value=date(2026, 12, 7)):
            response = (client or self.client).post(self.url, data=json.dumps(payload),
                content_type="application/json", **headers)
        self.assertEqual(response.status_code, status, response.content[:500])
        return response

    def counts(self, result, group):
        return {row["value"]: row["count"] for row in result["facets"][group]["options"]}

    def test_forecast_self_exclusion_or_missing_and_presence(self):
        response = self.post(self.payload(
            {"forecast_statuses": ["estimated", "missing"]},
            ["forecast_status", "forecast_date_presence"]))
        result = response.json()
        self.assertEqual(result["matched_count"], 2)
        status = self.counts(result, "forecast_status")
        self.assertEqual({key: status[key] for key in ("estimated", "incomplete", "actual", "missing")},
                         {"estimated": 1, "incomplete": 1, "actual": 1, "missing": 1})
        self.assertEqual(status["cancelled"], 0)
        self.assertEqual(self.counts(result, "forecast_date_presence"), {"has_date": 1, "no_date": 1})
        self.assertIn("no-store", response["Cache-Control"])
        ranged = self.post(self.payload({"forecast_from": "2026-12-07", "forecast_to": "2026-12-07"},
            ["forecast_status", "forecast_date_presence"])).json()
        self.assertEqual(ranged["matched_count"], 2)
        self.assertEqual(self.counts(ranged, "forecast_date_presence"), {"has_date": 2, "no_date": 0})
        self.assertEqual(self.counts(ranged, "forecast_status")["missing"], 0)

    def test_expert_stage_and_scope_zero_options(self):
        result = self.post(self.payload(
            {"filter_type": "specific_expert", "filter_value": str(self.trade.pk),
             "filter_stage": "تایید مهندس", "forecast_status": "incomplete"},
            ["expert", "stage", "forecast_status"])).json()
        self.assertEqual(result["matched_count"], 1)
        self.assertEqual(self.counts(result, "expert"), {str(self.trade.pk): 1, str(self.peer.pk): 0})
        self.assertEqual(self.counts(result, "stage")["تایید مهندس"], 1)
        self.assertEqual(self.counts(result, "stage")["تایید بازرگانی"], 0)
        self.assertEqual(result["facets"]["expert"]["all_count"], 1)
        self.assertEqual(result["facets"]["expert"]["assigned_to_me_count"], 1)
        self.assertNotIn(str(self.hidden.pk), self.counts(result, "expert"))
        # A selected allowed expert stays in the catalog despite a text search.
        searched = self.post(self.payload(
            {"filter_type": "specific_expert", "filter_value": str(self.trade.pk)},
            ["expert"], expert_search="uf5b-peer")).json()
        self.assertEqual(set(self.counts(searched, "expert")), {str(self.trade.pk), str(self.peer.pk)})
        unavailable = self.post(self.payload(
            {"filter_type": "specific_expert", "filter_value": str(self.hidden.pk)}, ["expert"])).json()
        self.assertTrue(unavailable["facets"]["expert"]["selected_unavailable"])
        self.assertEqual(unavailable["matched_count"], 0)

    def test_quick_counts_reuse_original_q_and_defer_heavy(self):
        result = self.post(self.payload({"q": "is_force_order"}, ["q"])).json()
        self.assertEqual(result["matched_count"], 1)
        counts = self.counts(result, "q")
        self.assertEqual(counts["all"], 4)
        self.assertEqual(counts["active"], 4)
        self.assertEqual(counts["is_force_order"], 1)
        self.assertEqual(counts["has_customer_prepaid"], 1)
        self.assertIn("gio_complete", result["facets"]["q"]["deferred"])
        self.assertNotIn("gio_complete", counts)
        self.assertNotIn("my_orders", counts)

    def test_payment_counts_are_orders_and_preserve_paid_date_semantics(self):
        result = self.post(self.payload({"payment_filter": "overdue"}, ["payment"])).json()
        self.assertEqual(result["matched_count"], 1)
        self.assertEqual(self.counts(result, "payment"), {"overdue": 1, "today": 1, "scheduled": 1})
        # Multiple overdue payments count as a single order. Today and future
        # modes deliberately include paid rows, matching apply_payment_filter.

    def test_native_search_and_columns_are_kept_in_every_projection(self):
        result = self.post(self.payload(
            {"forecast_status": "missing"}, ["forecast_status", "q", "expert"],
            native={"search": "alpha", "columns": {"order_number": "UF5B-A"}})).json()
        self.assertEqual(result["matched_count"], 0)
        self.assertEqual(self.counts(result, "forecast_status")["estimated"], 1)
        self.assertEqual(self.counts(result, "forecast_status")["missing"], 0)
        self.assertEqual(self.counts(result, "q")["all"], 0)
        self.assertEqual(self.counts(result, "expert")[str(self.trade.pk)], 0)
        conflict = self.post(self.payload({}, ["forecast_status"],
            native={"search": "alpha", "columns": {"order_number": "UF5B-B"}})).json()
        self.assertEqual(conflict["matched_count"], 0)
        self.assertTrue(all(count == 0 for count in self.counts(conflict, "forecast_status").values()))

    def test_role_permissions_and_invalid_full_payload(self):
        self.client.force_login(self.sales)
        self.post(self.payload({}, ["payment"]), 403)
        self.post(self.payload({"q": "payment_complete"}, ["forecast_status"]), 400)
        self.post(self.payload({}, ["forecast_status"],
            native={"columns": {"work_day": "فردا"}}), 403)
        sales = self.post(self.payload({}, ["forecast_status"])).json()
        self.assertNotIn("payment", sales["available_groups"])
        self.assertEqual(sales["matched_count"], 5)
        self.client.force_login(self.bazar)
        self.post(self.payload({}, ["forecast_status"]), 403)
        bazar = self.post(self.payload({}, ["expert"])).json()
        self.assertEqual(bazar["matched_count"], 1)
        self.assertNotIn("forecast_status", bazar["available_groups"])
        self.client.force_login(self.admin)
        admin = self.post(self.payload({}, ["payment"])).json()
        self.assertEqual(admin["matched_count"], 8)
        self.client.force_login(self.trade)
        for payload in [
            self.payload({"forecast_status": "bad"}),
            self.payload({"forecast_status": "actual", "forecast_statuses": ["missing"]}),
            self.payload({"filter_type": "specific_expert"}, ["expert"]),
            self.payload({}, ["unknown"]),
            self.payload({}, ["q", "q"]),
            self.payload({}, ["stage"]),
            self.payload({}, native={"columns": {"trade_user__password": "x"}}),
            self.payload({}, native={"search": "x", "regex": True}),
        ]:
            with self.subTest(payload=payload):
                self.post(payload, 403 if payload["groups"] == ["stage"] else 400)

    def test_auth_csrf_method_and_request_limits(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.get(self.url).status_code, 405)
        client.force_login(self.trade)
        self.post(self.payload(), 403, client=client)
        from django.conf import settings
        request = HttpRequest()
        token = get_token(request)
        client.cookies[settings.CSRF_COOKIE_NAME] = request.META["CSRF_COOKIE"]
        self.post(self.payload(), client=client, **{settings.CSRF_HEADER_NAME: token})
        for user in (self.inactive,):
            req = RequestFactory().post(self.url, data=json.dumps(self.payload()),
                                        content_type="application/json")
            req.user = user
            req._dont_enforce_csrf_checks = True
            self.assertEqual(order_facets_api(req).status_code, 403)
        self.client.logout()
        self.post(self.payload(), 403)
        self.client.force_login(self.trade)
        duplicate = self.client.post(self.url, '{"version":1,"version":1}', content_type="application/json")
        self.assertEqual(duplicate.status_code, 400)
        large = self.client.post(self.url, " " * 33000, content_type="application/json")
        self.assertEqual(large.status_code, 413)

    def test_expert_catalog_is_bounded_and_queries_not_per_expert(self):
        payload = self.payload({}, ["expert"])
        self.post(payload)  # warm content-type cache
        with CaptureQueriesContext(connection) as initial:
            self.post(payload)
        User = get_user_model()
        users = User.objects.bulk_create([User(username="uf5b-extra-%02d" % i) for i in range(52)])
        for user in users:
            user.groups.add(self.trade_group)
        Order.objects.bulk_create([Order(order_number="UF5B-extra-%02d" % i, trade_user=user)
                                   for i, user in enumerate(users)])
        with CaptureQueriesContext(connection) as expanded:
            result = self.post(payload).json()["facets"]["expert"]
        self.assertEqual(len(result["options"]), 50)
        self.assertTrue(result["has_more"])
        self.assertLessEqual(len(expanded), len(initial) + 2)
        self.assertEqual(result["all_count"], 56)

    def test_distinct_members_do_not_multiply_joined_orders(self):
        qs = Order.objects.filter(pk=self.ids[0], order_payment_items__is_deleted=False)
        self.assertEqual(qs.count(), 3)
        self.assertEqual(count_members(qs), 1)
        self.assertEqual(grouped_counts(facet_members(qs), "trade_user_id"),
                         {self.trade.pk: 1})
        with self.assertRaises(ValueError):
            count_members(qs[:1])

    def test_active_heavy_q_retains_having_and_scope(self):
        # Heavy alternatives remain deferred, but an active existing q still
        # filters the other facets exactly as it filters the order table.
        workflow = WorkFlow.objects.bulk_create([
            WorkFlow(current_state_name="پرداخت / PACKING / GIO", to_user=self.trade),
        ])[0]
        Order.objects.filter(pk__in=self.ids[:2]).update(last_work_flow=workflow, quantity=10)
        gio = GIO.objects.bulk_create([GIO(gio_date=date(2026, 12, 7))])[0]
        GIOItem.objects.bulk_create([
            GIOItem(order_id=self.ids[0], gio=gio, quantity=6),
            GIOItem(order_id=self.ids[0], gio=gio, quantity=4),
            GIOItem(order_id=self.ids[1], gio=gio, quantity=2),
            GIOItem(order_id=self.ids[1], gio=gio, quantity=100, is_deleted=True),
        ])
        for preset, status in [("gio_complete", "estimated"), ("gio_incomplete", "incomplete")]:
            with self.subTest(preset=preset):
                result = self.post(self.payload({"q": preset}, ["forecast_status", "q"])).json()
                self.assertEqual(result["matched_count"], 1)
                self.assertEqual(self.counts(result, "forecast_status")[status], 1)
                self.assertEqual(sum(self.counts(result, "forecast_status").values()), 1)
                self.assertEqual(self.counts(result, "q")["all"], 4)

    def test_unavailable_response_never_reports_false_zero(self):
        from django.core.exceptions import FieldError
        with self.assertLogs("order.order_facet_views", level="ERROR") as logged, \
                patch("order.order_facet_views.OrderFacetEngine.run", side_effect=FieldError("internal detail")):
            response = self.post(self.payload(), 503)
        self.assertTrue(any("Order-list facet query failed" in line for line in logged.output))
        self.assertEqual(response.json(), {"error": "facet_unavailable"})

    def test_native_preparation_once_and_request_local_permission_snapshot(self):
        from order.order_facets import OrderFacetEngine
        from order.views import OrderDataTableListView

        payload = self.payload({"q": "all"},
            ["forecast_status", "forecast_date_presence", "expert", "payment", "q"])
        req = RequestFactory().post(self.url, data=json.dumps(payload),
                                    content_type="application/json")
        req.user = self.trade
        initialize = OrderDataTableListView.initialize
        read_parameters = OrderDataTableListView.read_parameters
        with patch.object(OrderDataTableListView, "initialize", autospec=True,
                          side_effect=initialize) as init, \
                patch.object(OrderDataTableListView, "read_parameters", autospec=True,
                             side_effect=read_parameters) as read, \
                patch("order.order_facets.timezone.localdate", return_value=date(2026, 12, 7)):
            result = OrderFacetEngine(req, payload).run()
        self.assertEqual(init.call_count, 1)
        self.assertEqual(read.call_count, 1)
        self.assertEqual(result["matched_count"], 4)
        self.assertEqual(self.counts(result, "q")["all"], 4)
        self.assertEqual(self.counts(result, "forecast_status")["missing"], 1)
        self.assertEqual(self.counts(result, "payment")["overdue"], 1)
        # A new request must re-read current permissions; no role cache survives.
        self.trade.groups.remove(self.trade_group)
        self.trade.groups.add(Group.objects.get_or_create(name="sales_user")[0])
        self.post(payload, 403)

    def test_five_facet_groups_have_bounded_warm_query_count(self):
        from order.order_facets import OrderFacetEngine

        payload = self.payload({"q": "all"},
            ["forecast_status", "forecast_date_presence", "expert", "payment", "q"])
        req = RequestFactory().post(self.url, data=json.dumps(payload),
                                    content_type="application/json")
        req.user = self.trade
        with patch("order.order_facets.timezone.localdate", return_value=date(2026, 12, 7)):
            OrderFacetEngine(req, payload).run()
            with CaptureQueriesContext(connection) as captured:
                result = OrderFacetEngine(req, payload).run()
        self.assertEqual(result["matched_count"], 4)
        # Generous guard against the previous 77-query repeated initialization.
        # Not a latency SLA or a production performance measurement.
        self.assertLessEqual(len(captured), 40)

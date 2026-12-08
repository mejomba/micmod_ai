"""Bounded-page rendering regressions for Phase 5E (Django 4.2)."""
from datetime import date
import json
from unittest.mock import patch

from ajax_datatable.views import AjaxDatatableView
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Paginator
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.extra_models import Profile
from comments.models import Comments
from extra_data.models import Brand, Customer, Item, ItemWeight, PurchaseGroup
from micmod_base.base import Currency
from micmod_base.models import Month, Quotation, QuotationItem, SaleType
from order.models import GIO, GIOItem, Order, OrderOrder, OrderPaymentItem, Packing, PackingItem
from order.views import OrderDataTableListView
from tools.benchmark_order_filter_http import scenario_config, table_payload
from workflow.models import WorkFlow


class OrderListRenderPerformanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.trade, cls.sales, cls.mac, cls.bazar = User.objects.bulk_create(
            [User(username="uf5e-" + role) for role in ("trade", "sales", "mac", "bazar")])
        for user, group in [(cls.trade, "trade_user"), (cls.sales, "sales_user"),
                            (cls.mac, "mac"), (cls.bazar, "bazar_user")]:
            user.groups.add(Group.objects.get_or_create(name=group)[0])
        Profile.objects.bulk_create([
            Profile(user=cls.trade, first_name="Trade", last_name="Expert"),
            Profile(user=cls.sales, first_name="Sales", last_name="Creator"),
        ])
        purchase = PurchaseGroup.objects.bulk_create([PurchaseGroup(title="UF5E purchase")])[0]
        brand = Brand.objects.bulk_create([Brand(title="UF5E brand")])[0]
        item, trade_item = Item.objects.bulk_create([
            Item(sku="UF5E-1", part_number="UF5E part", purchase_group=purchase, brand=brand),
            Item(sku="UF5E-2", part_number="UF5E replacement", purchase_group=purchase, brand=brand),
        ])
        ItemWeight.objects.bulk_create([
            ItemWeight(sku=trade_item, weight=2.5, creator_user=cls.trade, editor_user=cls.trade)
        ])
        customer = Customer.objects.bulk_create([
            Customer(title="UF5E customer", sepidar_party_id=987654)
        ])[0]
        currency = Currency.objects.create(title="UF5E Yuan", title_en="RMB")
        quoted_customer = Customer.objects.bulk_create([
            Customer(title="UF5E quotation customer", sepidar_party_id=987655)
        ])[0]
        month = Month.objects.bulk_create([Month(title="UF5E month", month=1)])[0]
        sale_type = SaleType.objects.bulk_create([
            SaleType(number=1, title="UF5E sale", month=month, currency=currency)
        ])[0]
        quotation = Quotation.objects.bulk_create([
            Quotation(customer_party_id=quoted_customer, request_date=date(2026, 12, 1),
                      sale_type=sale_type, currency_ref=currency)
        ])[0]
        qi = QuotationItem.objects.bulk_create([
            QuotationItem(quotation=quotation, goods_code="UF5E-1", goods_code_fk=item)
        ])[0]
        wf = WorkFlow.objects.bulk_create([
            WorkFlow(current_state_name="پرداخت / PACKING / GIO", to_user=cls.trade)
        ])[0]
        rows = Order.objects.bulk_create([
            Order(order_number="UF5E-%02d" % i, order_title="UF5E test",
                  item=item, item_trade=trade_item, customer_party_id=customer,
                  creator_user=cls.sales, trade_user=cls.trade, last_work_flow=wf,
                  currency=currency, qi=qi if i == 0 else None,
                  quantity=10, quantity_trade=8, quantity_mac=6,
                  price_trade=20, price_mac=30, price=40, apply_mac=True, is_bazar=(i == 3))
            for i in range(4)
        ])
        cls.ids = [row.pk for row in rows]
        ct = ContentType.objects.get_for_model(Order)
        WorkFlow.objects.bulk_create([
            WorkFlow(content_type=ct, object_id=row.pk, to_user=cls.trade,
                     current_state_name="تایید مهندس", state="تایید مدیر فروش", wf_status=3)
            for row in rows
        ])
        Comments.objects.bulk_create([
            Comments(content_type=ct, object_id=rows[0].pk, comment_title="R", comment_content="UF5E error"),
            Comments(content_type=ct, object_id=rows[0].pk, comment_title="O", comment_content="UF5E normal"),
            Comments(content_type=ct, object_id=rows[1].pk, comment_title="R", comment_content="UF5E deleted", is_deleted=True),
        ])
        gio = GIO.objects.bulk_create([GIO(gio_date=date(2026, 12, 7))])[0]
        packing = Packing.objects.bulk_create([Packing(packing_number="UF5E packing")])[0]
        cls.packing_id = packing.pk
        GIOItem.objects.bulk_create([
            GIOItem(order=row, gio=gio, quantity=6) for row in rows
        ])
        PackingItem.objects.bulk_create([
            PackingItem(order=row, packing=packing, quantity=6, wh_receipt_quantity=3)
            for row in rows
        ])
        OrderPaymentItem.objects.bulk_create([
            OrderPaymentItem(order=row, pay_date=date(2026, 12, 8), total_amount=50)
            for row in rows
        ])

    def request(self, user, data):
        request = RequestFactory().post("/order/list/datatable/", data, HTTP_ACCEPT="application/json")
        request.user = user
        return request

    def wire(self, user):
        response = OrderDataTableListView.as_view()(self.request(user, {"action": "initialize"}))
        self.assertEqual(response.status_code, 200)
        return table_payload(scenario_config({"native": {"search": "", "columns": {"order_number": "UF5E"}}}),
                             json.loads(response.content)["columns"])

    def render(self, user, payload, legacy=False):
        request = self.request(user, payload)
        # Compare actual full dispatch, including all library-rendered columns,
        # payment summary and order counts, with the old preparation path.
        with patch("core.models.elapsed_time", return_value="fixed elapsed"):
            with CaptureQueriesContext(connection) as captured:
                if legacy:
                    with patch.object(OrderDataTableListView, "prepare_results", AjaxDatatableView.prepare_results):
                        response = OrderDataTableListView.as_view()(request)
                else:
                    response = OrderDataTableListView.as_view()(request)
        self.assertEqual(response.status_code, 200)
        return json.loads(response.content), len(captured)

    def test_trade_complete_response_parity_and_query_reduction(self):
        payload = self.wire(self.trade)
        legacy, before = self.render(self.trade, payload, legacy=True)
        actual, after = self.render(self.trade, payload)
        self.assertEqual(actual, legacy)
        self.assertEqual(actual["recordsFiltered"], 3)
        self.assertEqual(len(actual["data"]), 3)
        self.assertIn("UF5E replacement", actual["data"][0]["item_trade__part_number"])
        self.assertIn("UF5E quotation customer", actual["data"][0]["customer_party_id"])
        self.assertIn("UF5E customer", actual["data"][1]["customer_party_id"])
        self.assertIn("UF5E error", actual["data"][0]["comments"])
        self.assertNotIn("UF5E normal", actual["data"][0]["comments"])
        self.assertNotIn("UF5E deleted", actual["data"][1]["comments"])
        self.assertIn("6", actual["data"][0]["gio"])
        self.assertIn("6", actual["data"][0]["packing"])
        self.assertIn(reverse("order:packing.update", kwargs={"pk": self.packing_id}),
                      actual["data"][0]["packing"])
        self.assertIn("payment_summary", actual)
        self.assertLess(after, before, (before, after))

    def test_other_role_response_parity(self):
        for user, count in [(self.sales, 3), (self.mac, 4), (self.bazar, 1)]:
            with self.subTest(user=user.username):
                payload = self.wire(user)
                legacy, _ = self.render(user, payload, legacy=True)
                actual, _ = self.render(user, payload)
                self.assertEqual(actual, legacy)
                self.assertEqual(actual["recordsFiltered"], count)
                self.assertNotIn("payment_summary", actual)
                if user in (self.sales, self.mac):
                    for row in actual["data"]:
                        self.assertIn(reverse("order:packing.update", kwargs={"pk": self.packing_id}),
                                      row["packing"])
                        if user == self.sales:
                            self.assertIn("UF5E packing", row["packing"])
                        else:
                            self.assertIn("6", row["packing"])

    def test_page_hydration_preserves_slice_and_original_queryset(self):
        from core.saved_filters import policy_user
        request = self.request(self.trade, {"q": "all"})
        view = OrderDataTableListView()
        view.setup(request)
        view.initialize(request)
        queryset = view.optimize_queryset(view.get_initial_queryset(request)).order_by("order_number")
        paginator = Paginator(queryset, 2)
        page = paginator.page(2)
        original = page.object_list
        prepared = view._prepare_list_page(page, policy_user(self.trade))
        self.assertIs(page.object_list, original)
        self.assertEqual((prepared.query.low_mark, prepared.query.high_mark),
                         (original.query.low_mark, original.query.high_mark))
        self.assertEqual([row.pk for row in prepared], [self.ids[2]])
        self.assertEqual(paginator.count, 3)
        self.assertEqual(paginator.object_list.query.deferred_loading, queryset.query.deferred_loading)
        large = Paginator(queryset, 100).page(1)
        self.assertIs(view._prepare_list_page(large, policy_user(self.trade)), large)

    def test_pass2_full_response_and_query_reduction_against_pass1(self):
        payload = self.wire(self.trade)
        with patch("order.order_list_render.hydrate_order_list_metrics"):
            before, queries_before = self.render(self.trade, payload)
        after, queries_after = self.render(self.trade, payload)
        self.assertEqual(after, before)
        self.assertLess(queries_after, queries_before, (queries_before, queries_after))

    def test_batch_metrics_match_original_properties_and_active_managers(self):
        from order.order_list_render import (
            hydrate_order_list_metrics, list_total_weight, list_arrival_flags,
            list_has_packing, list_has_gio,
        )

        a, b, c, bazar = self.ids
        # Fractional warehouse receipt, no receipt, and a cancelled order
        # supplied from warehouse / dependent order. Keep the public model
        # property as the oracle (not a copied expected calculation).
        PackingItem.objects.filter(order_id=a).update(wh_receipt_quantity=5.9)
        PackingItem.objects.filter(order_id=b).update(is_deleted=True)
        GIOItem.objects.filter(order_id=b).update(is_deleted=True)
        Order.objects.filter(pk=c).update(cancel=True)
        OrderOrder.objects.bulk_create([
            OrderOrder(order_base_id=c, sepidar_wh_code=2, quantity=2),
            OrderOrder(order_base_id=c, order_rel_id=a, quantity=4),
        ])
        # Deleted packing with a large quantity must not change arrival.
        PackingItem.objects.bulk_create([
            PackingItem(order_id=a, packing_id=self.packing_id, quantity=100,
                        wh_receipt_quantity=100, is_deleted=True),
        ])
        # Missing trade replacement weight falls back to original item only
        # when the replacement itself is absent, not when it has no weight.
        Order.objects.filter(pk=b).update(item_trade=None)
        a_obj = Order.objects.get(pk=a)
        ItemWeight.objects.bulk_create([
            ItemWeight(sku_id=a_obj.item_id, weight=1.25, creator_user=self.sales, editor_user=self.sales),
            ItemWeight(sku_id=a_obj.item_trade_id, weight=999, creator_user=None, editor_user=self.trade),
            ItemWeight(sku_id=a_obj.item_trade_id, weight=999, creator_user=self.trade, editor_user=self.trade,
                       is_deleted=True),
            ItemWeight(sku_id=a_obj.item_trade_id, weight=1.5, creator_user=self.sales, editor_user=self.sales),
        ])
        # Test all rows, including cancelled/bazar outside the trade scope.
        rows = list(Order.objects.filter(pk__in=self.ids).select_related("item", "item_trade"))
        expected = {o.pk: (o.final_total_weight, (o.is_all_arrival is True, o.is_partial_arrival),
                           o.packing_item_order.exists(), o.gio_items.exists()) for o in rows}
        with CaptureQueriesContext(connection) as captured:
            hydrate_order_list_metrics(rows, "default")
        self.assertLessEqual(len(captured), 3)
        for o in rows:
            with self.subTest(order=o.pk):
                self.assertEqual((list_total_weight(o), list_arrival_flags(o),
                                  list_has_packing(o), list_has_gio(o)), expected[o.pk])
        self.assertFalse(hasattr(next(o for o in rows if o.pk == c), "_list_arrival_flags"))
        self.assertEqual(expected[a][1], (False, True))
        self.assertEqual(expected[b][1:], ((False, False), False, False))
        self.assertEqual(expected[bazar][1], (True, False))
        self.assertEqual(expected[a][0], 15)
        self.assertEqual(expected[b][0], 7.5)

        # A replacement without any eligible weight is not allowed to use
        # the original item's known weight. A null receipt still counts as
        # a packing relation, but contributes zero to arrival quantity.
        replacement_id = Item.objects.bulk_create([
            Item(sku="UF5E-3", part_number="UF5E no weight",
                 purchase_group_id=a_obj.item.purchase_group_id,
                 brand_id=a_obj.item.brand_id),
        ])[0].pk
        Order.objects.filter(pk=a).update(item_trade_id=replacement_id)
        PackingItem.objects.filter(order_id=a).update(wh_receipt_quantity=None)
        row = Order.objects.select_related("item", "item_trade").get(pk=a)
        expected_flags = (row.is_all_arrival is True, row.is_partial_arrival)
        hydrate_order_list_metrics([row], "default")
        self.assertEqual(list_total_weight(row), row.final_total_weight)
        self.assertEqual(list_total_weight(row), 0)
        self.assertEqual(list_arrival_flags(row), expected_flags)
        self.assertEqual(list_arrival_flags(row), (False, False))
        self.assertTrue(list_has_packing(row))

    def test_empty_and_zero_quantity_keep_fallback_without_batch_queries_for_empty(self):
        from order.order_list_render import hydrate_order_list_metrics, list_arrival_flags, list_total_weight
        with self.assertNumQueries(0):
            hydrate_order_list_metrics([], "default")
        pk = self.ids[0]
        Order.objects.filter(pk=pk).update(quantity=0, quantity_trade=0, quantity_mac=0,
                                           item_trade=None)
        PackingItem.objects.filter(order_id=pk).update(is_deleted=True)
        row = Order.objects.get(pk=pk)
        expected = (row.is_all_arrival is True, row.is_partial_arrival)
        hydrate_order_list_metrics([row], "default")
        self.assertFalse(hasattr(row, "_list_arrival_flags"))
        self.assertEqual(list_arrival_flags(row), expected)
        self.assertEqual(list_total_weight(row), 0)

    def _create_pass3_forecast(self):
        from datetime import datetime
        from django.utils import timezone
        from order.scheduling_rules import TARGET
        from workflow.scheduling.models import WorkflowForecast, WorkflowSchedulePolicy

        policy = WorkflowSchedulePolicy.objects.create(
            name="UF5E forecast", code="uf5e-pass3", workflow_key="order")
        day = timezone.make_aware(datetime(2026, 12, 6, 12))
        WorkflowForecast.objects.create(
            content_type=ContentType.objects.get_for_model(Order), object_id=self.ids[0],
            policy=policy, policy_version=policy.version,
            source_stage="order.trade", target_stage=TARGET,
            as_of=day, forecast_status="estimated", effective_estimated_at=day,
            calculated_estimated_at=day, forecast_source="calculated",
        )

    def test_pass3_full_response_parity_with_pass2(self):
        self._create_pass3_forecast()
        for user in (self.trade, self.sales, self.mac, self.bazar):
            payload = self.wire(user)
            for start in ("0", "2", "999"):
                # Small pages exercise the actual paginator boundaries and
                # clamping behavior without requiring a large test fixture.
                payload.update(length="2", start=start)
                with self.subTest(user=user.username, start=start):
                    with patch("order.order_list_query.narrow_list_count", return_value=None), \
                            patch("order.order_list_query.split_list_joins", side_effect=lambda qs: qs):
                        before, _ = self.render(user, payload)
                    after, _ = self.render(user, payload)
                    self.assertEqual(after, before)

        # Real forecast values, explicit stable secondary sort and a forecast
        # predicate must produce identical cells and page membership.
        payload = self.wire(self.trade)
        index = next(i for i in range(100)
                     if payload.get("columns[%d][name]" % i) == "estimated_arrive_date")
        payload.update({"order[1][column]": payload["order[0][column]"],
                        "order[1][dir]": "asc", "order[0][column]": str(index),
                        "order[0][dir]": "desc", "forecast_statuses[]": ["estimated", "missing"]})
        with patch("order.order_list_query.narrow_list_count", return_value=None), \
                patch("order.order_list_query.split_list_joins", side_effect=lambda qs: qs):
            before, _ = self.render(self.trade, payload)
        after, _ = self.render(self.trade, payload)
        self.assertEqual(after, before)
        self.assertEqual(after["recordsFiltered"], 3)

    def test_narrow_count_drops_display_subqueries_but_retains_forecast_predicate(self):
        from order.order_list_query import narrow_list_count

        self._create_pass3_forecast()
        for filters in ({}, {"forecast_status": "missing"}, {"forecast_date_presence": "has_date"}):
            with self.subTest(filters=filters):
                request = self.request(self.trade, {"q": "all", "uf_order_version": "1", **filters})
                view = OrderDataTableListView()
                view.setup(request)
                view.initialize(request)
                qs = view.optimize_queryset(view.get_initial_queryset(request)).order_by("order_number")
                expected = qs.count()
                with CaptureQueriesContext(connection) as captured:
                    actual = narrow_list_count(qs)
                self.assertEqual(actual, expected)
                self.assertEqual(actual, 2 if "forecast_status" in filters else 1 if filters else 3)
                self.assertEqual(len(captured), 1)
                sql = captured[0]["sql"].lower()
                self.assertEqual("workflow_workflowforecast" in sql, bool(filters))
                self.assertIsNone(narrow_list_count(qs[:2]))

        # Fan-out from a related filter still counts each matching order once.
        request = self.request(self.trade, {"q": "all"})
        view = OrderDataTableListView()
        view.setup(request)
        qs = view.get_initial_queryset(request).filter(comments__comment_content__icontains="UF5E")
        self.assertEqual(narrow_list_count(qs), qs.count())

        # Aggregate presets retain the previous count path (including HAVING).
        request = self.request(self.trade, {"q": "gio_complete"})
        view = OrderDataTableListView()
        view.setup(request)
        qs = view.get_initial_queryset(request)
        self.assertIsNotNone(qs.query.group_by)
        self.assertIsNone(narrow_list_count(qs))

    def test_split_join_paths_keep_order_and_remove_only_presentation_joins(self):
        from core.saved_filters import policy_user
        request = self.request(self.trade, {"q": "all"})
        view = OrderDataTableListView()
        view.setup(request)
        view.initialize(request)
        qs = view.optimize_queryset(view.get_initial_queryset(request)).order_by("-order_number")
        page = Paginator(qs, 2).page(1)
        with patch("order.order_list_query.split_list_joins", side_effect=lambda value: value):
            previous = view._prepare_list_page(page, policy_user(self.trade))
        current = view._prepare_list_page(page, policy_user(self.trade))
        self.assertEqual(previous.query.order_by, current.query.order_by)
        self.assertEqual(previous.query.low_mark, current.query.low_mark)
        self.assertEqual(previous.query.high_mark, current.query.high_mark)
        self.assertEqual(set(previous.query.annotations), set(current.query.annotations))
        self.assertIn("item", previous.query.select_related)
        self.assertNotIn("item", current.query.select_related)
        self.assertIn("last_work_flow", current.query.select_related)
        self.assertEqual([o.pk for o in previous], [o.pk for o in current])
        for obj in current:
            with self.assertNumQueries(0):
                self.assertEqual(obj.item.part_number, "UF5E part")
                self.assertEqual(obj.item_trade.part_number, "UF5E replacement")

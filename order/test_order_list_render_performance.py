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
from order.models import GIO, GIOItem, Order, OrderPaymentItem, Packing, PackingItem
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

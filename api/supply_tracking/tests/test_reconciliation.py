"""Owner-run PostgreSQL regressions with synthetic, deliberately distinct party IDs."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from extra_data.models import Customer, CustomerExpert, Item, ItemStockSummary, PurchaseGroup
from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from micmod_base.base import Currency
from micmod_base.models import CustomerRequest, CustomerRequestItem, Month, Quotation, QuotationItem, SaleType
from order.models import (
    GIO, GIOItem, Order, OrderBazar, OrderOrder, Packing, PackingItem,
    PackingSepidarTransfer, PackingSepidarTransferItem, WhReserve,
)


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False,
                   SEPIDAR_CONST_DATA={"central_wh_id": 2, "fiscalyearref": 7})
class TrackingTests(TestCase):
    base = "/api/v1/shop/supply-tracking/"
    mobile = "09000000001"

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.bot = User.objects.create_user(username="synthetic-shop")
        cls.bot.groups.add(Group.objects.get_or_create(name="shop")[0])
        cls.a, cls.b = Customer.objects.bulk_create([
            Customer(title="Tracking A", sepidar_party_id=880001),
            Customer(title="Tracking B", sepidar_party_id=880002),
        ])
        CustomerExpert.objects.create(customer=cls.a, phone=cls.mobile, name="Synthetic",
                                      access_to_shop_info=True)
        cls.currency = Currency.objects.create(title="Rial", title_en="Rial")
        month = Month.objects.create(title="Cash", month=0)
        cls.sale = SaleType.objects.create(number=1, title="Cash", month=month, currency=cls.currency)
        group = PurchaseGroup.objects.create(title="Tracking")
        cls.item = Item.objects.bulk_create([
            Item(part_number="Tracking-Part", sku="880001", purchase_group=group, sepidar_id_0=123)
        ])[0]

    def setUp(self):
        self.api = APIClient()
        self.authorize()

    def authorize(self):
        self.api.credentials(HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(self.bot)))

    def get(self, identity="", expected=200, **params):
        path = self.base + (identity + "/" if identity else "")
        result = self.api.get(path, {"mobile": self.mobile, **params}, HTTP_HOST="localhost")
        self.assertEqual(result.status_code, expected)
        return result.json()

    def line(self, qty=100, customer=None, safe=True, **kwargs):
        factor = Factor.objects.create(is_safe=safe, sale_type=self.sale, currency_ref=self.currency,
                                       creator_user=self.bot, customer_party_id=customer or self.a)
        # Legacy save() manufactures its own wrapper. Seed the historical
        # relationship directly so this fixture only exercises tracking reads.
        return FactorItem.objects.bulk_create([FactorItem(
            factor=factor, goods_code=self.item, quantity=qty, creator_user=self.bot, **kwargs)])[0]

    def order(self, **kwargs):
        return Order.objects.create(item=self.item, quantity=100, creator_user=self.bot, **kwargs)

    def claim(self, fi, qty, **kwargs):
        return FactorItemSupplyLocation.objects.create(fi=fi, quantity=qty, **kwargs)

    def reserve(self, fi, qty, code=2, **kwargs):
        wh = WhReserve.objects.create(item=self.item, quantity=qty, sepidar_wh_code=code,
                                      creator_user=self.bot)
        return self.claim(fi, qty, wh_reserve=wh, wh_code=code, **kwargs)

    def stock(self, qty, code=2):
        return ItemStockSummary.objects.create(item=self.item, stockref=code, fiscalyearref=7, quantity=qty)

    def check_line(self, fi):
        key = f"fi:{fi.pk}"
        row = next(r for r in self.get()["results"] if r["tracking_id"] == key)
        detail = self.get(key)
        for field in ("supply", "statuses", "is_partial"):
            self.assertEqual(row[field], detail["summary"][field])
        self.assertEqual(row["origin"]["id"], fi.factor_id)
        self.assertEqual(row["origin"]["row_id"], fi.pk)
        self.assertEqual(detail["summary"]["origin"]["id"], fi.pk)
        self.assertEqual(row["branches"]["factors"][0]["supply"]["reconciliation"],
                         row["supply"]["reconciliation"])
        self.assertIn("factors", row["documents"])
        self.assertIn("factor", detail["summary"]["documents"])
        self.assertIsNone(row["delivery"]["estimated_delivery_date"])
        return row["supply"]["reconciliation"]

    def test_jwt_roles_on_list_and_detail(self):
        key = f"fi:{self.line().pk}"
        users = get_user_model().objects
        ordinary = users.create_user(username="ordinary")
        staff = users.create_user(username="staff-only", is_staff=True)
        admin = users.create_superuser(username="outside-shop", password=None)
        self.assertFalse(admin.groups.filter(name="shop").exists())

        for user, expected in ((None, 401), (ordinary, 403), (staff, 403),
                               (self.bot, 200), (admin, 200)):
            if user is None:
                self.api.credentials()
            else:
                self.api.credentials(HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(user)))
            for identity in ("", key):
                with self.subTest(user=user, identity=identity):
                    self.get(identity, expected)

        self.authorize()
        self.get(expected=400, mobile="")
        self.assertEqual(self.get(mobile="09000000002")["count"], 0)

    def test_inactive_superuser_denied_with_previously_issued_jwt(self):
        key = f"fi:{self.line().pk}"
        users = get_user_model().objects
        admin = users.create_superuser(username="disabled-admin", password=None)
        self.api.credentials(HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(admin)))
        self.get(key)
        users.filter(pk=admin.pk).update(is_active=False)
        self.get(expected=401)
        self.get(key, 401)

    def test_superuser_keeps_mobile_and_shared_order_scope(self):
        own, other = self.line(40), self.line(60, self.b)
        order = self.order(has_customer_prepaid=True)
        self.claim(own, 40, order=order)
        self.claim(other, 60, order=order)
        packing = Packing.objects.create(shipment_type="air", departure_date=timezone.localdate())
        PackingItem.objects.create(packing=packing, order=order, quantity=30)
        key = f"fi:{own.pk}"
        shop_list = self.get()
        shop_detail = self.get(key)

        admin = get_user_model().objects.create_superuser(username="scoped-admin", password=None)
        self.api.credentials(HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(admin)))
        self.assertEqual(self.get(), shop_list)
        self.assertEqual(self.get(key), shop_detail)
        self.assertEqual([row["tracking_id"] for row in shop_list["results"]], [key])
        self.assertEqual(self.get(**{"filter.invoice.row_id.eq": other.pk})["count"], 0)
        self.get(f"fi:{other.pk}", 404)
        direct = self.get(f"order:{order.pk}")["tree"]
        self.assertEqual(direct["quantity"], 40)
        self.assertIsNone(direct["prepayment"]["has_pre_payment"])
        self.assertEqual(direct["packings"], [])
        self.get(expected=400, mobile="")
        self.get(key, 400, mobile="")
        self.assertEqual(self.get(mobile="09000000002")["count"], 0)
        self.get(key, 404, mobile="09000000002")

    def test_nested_customer_mismatch_and_direct_ids(self):
        request = CustomerRequest.objects.create(customer=self.a, cart_id=91, customer_phone=self.mobile)
        row = CustomerRequestItem.objects.create(cr=request, cart_item_id=92, quantity=100)
        def quote(customer):
            doc = Quotation.objects.bulk_create([Quotation(
                customer_party_id=customer, request_date=timezone.localdate(), sale_type=self.sale,
                currency_ref=self.currency, creator_user=self.bot)])[0]
            return QuotationItem.objects.bulk_create([QuotationItem(
                quotation=doc, customer_request_item=row, goods_code=self.item.sku,
                goods_code_fk=self.item, quantity=100, creator_user=self.bot)])[0]
        own, other = quote(self.a), quote(self.b)
        bad = self.line(customer=self.b, qi=own)
        foreign = self.order(customer_party_id=self.b, qi=own)
        self.assertEqual(self.get()["count"], 1)
        tree = self.get(f"cri:{row.pk}")["tree"]
        self.assertEqual([x["source_id"] for x in tree["children"]], [own.pk])
        self.assertEqual(self.get(f"qi:{own.pk}")["tree"]["children"], [])
        good = self.line(qi=own)
        self.stock(100)
        self.reserve(good, 100)
        for key in (f"cri:{row.pk}", f"qi:{own.pk}", f"fi:{good.pk}"):
            self.assertEqual(self.get(key)["summary"]["supply"]["reconciliation"]["ready"], 100)
        self.assertEqual(self.get()["results"][0]["supply"]["reconciliation"]["ready"], 100)
        for key in (f"qi:{other.pk}", f"fi:{bad.pk}", f"order:{foreign.pk}"):
            self.get(key, 404)

    def test_reserve_and_competing_stock(self):
        fi = self.line()
        self.stock(60)
        self.assertEqual(self.check_line(fi)["ready"], 0)
        claim = self.reserve(fi, 60)
        result = self.check_line(fi)
        self.assertEqual((result["ready"], result["unallocated"]), (60, 40))
        self.assertEqual(sum(r["quantity"] for r in self.get()["results"][0]["statuses"]), 100)
        self.reserve(self.line(customer=self.b), 20)
        self.assertEqual(self.check_line(fi)["ready"], 0)
        WhReserve.objects.filter(pk=claim.wh_reserve_id).update(cancel=True)
        self.assertEqual(self.check_line(fi)["allocated"], 0)

    def test_noncentral_and_converted_partial(self):
        fi = self.line()
        self.stock(100, 5)
        self.reserve(fi, 40, 5)
        self.stock(20)
        source = OrderBazar.objects.create(item=self.item, quantity=60, creator_user=self.bot)
        self.reserve(fi, 60, wh_receipt_quantity=20, original_source_type="bazar_order",
                     original_source_id=source.pk)
        result = self.check_line(fi)
        self.assertEqual((result["allocated"], result["ready"], result["unknown"]), (100, 20, 80))

    def test_mixed_and_canceled_market(self):
        fi = self.line()
        self.reserve(fi, 30)
        bazar = OrderBazar.objects.create(item=self.item, quantity=20, creator_user=self.bot)
        self.claim(fi, 20, order_bazar=bazar)
        self.claim(fi, 50, order=self.order())
        self.assertEqual(self.check_line(fi)["allocated"], 100)
        types = self.get(f"fi:{fi.pk}")["summary"]["supply"]["types"]
        self.assertEqual({x["type"]: x["quantity"] for x in types},
                         {"WAREHOUSE": 30, "DOMESTIC": 20, "FOREIGN": 50})
        OrderBazar.objects.filter(pk=bazar.pk).update(cancel=True)
        self.assertEqual(self.check_line(fi)["unallocated"], 20)

    def test_legacy_wrapper_and_other_customers_link(self):
        base, real = self.order(cancel=True), self.order()
        fi = self.line(safe=False, supply_locations=base)
        other = self.line(customer=self.b, safe=False, supply_locations=base)
        OrderOrder.objects.create(fi=fi, order_base=base, order_rel=real, quantity=60)
        hidden = self.order()
        OrderOrder.objects.create(fi=other, order_base=base, order_rel=hidden, quantity=40)
        self.assertEqual(self.check_line(fi)["unallocated"], 40)
        tree = self.get(f"fi:{fi.pk}")["tree"]
        self.assertEqual([x["source_id"] for x in tree["children"]], [real.pk])
        self.get(f"order:{hidden.pk}", 404)
        self.get(f"order:{base.pk}", 404)

    def test_shared_shipments_and_explicit_partial_receipt(self):
        order = self.order(has_customer_prepaid=True)
        fi = self.line(40)
        other = self.line(60, self.b)
        claim = self.claim(fi, 40, order=order, wh_code=2)
        self.claim(other, 60, order=order, wh_code=2)
        packing = Packing.objects.create(shipment_type="air", departure_date=timezone.localdate())
        row = PackingItem.objects.create(packing=packing, order=order, quantity=30)
        self.get(f"fi:{other.pk}", 404)
        self.assertEqual(self.get()["count"], 1)
        direct = self.get(f"order:{order.pk}")["tree"]
        self.assertEqual(direct["quantity"], 40)
        self.assertIsNone(direct["prepayment"]["has_pre_payment"])
        self.assertEqual(direct["packings"], [])
        self.assertEqual(direct["status_breakdown"][0]["code"], "UNDER_REVIEW")
        transfer = PackingSepidarTransfer.objects.create(
            packing=packing, transfer_type="normal", source_stock_ref=91, destination_stock_ref=2,
            status="success", receipt_id=501, sent_at=timezone.now())
        PackingSepidarTransferItem.objects.create(transfer=transfer, packing_item=row, item_ref=123, quantity=30)
        self.assertEqual(self.check_line(fi)["received"], 0)
        FactorItemSupplyLocation.objects.filter(pk=claim.pk).update(wh_receipt_quantity=20)
        result = self.check_line(fi)
        self.assertEqual((result["received"], result["ready"]), (20, 0))

    def test_unknown_and_overallocation(self):
        fi = self.line()
        self.claim(fi, 40)
        self.assertEqual(self.check_line(fi)["unallocated"], 100)
        self.assertEqual(self.get(f"fi:{fi.pk}")["tree"]["children"], [])
        other = self.line()
        self.claim(other, 70, order=self.order())
        self.claim(other, 60, order=self.order())
        result = self.check_line(other)
        self.assertTrue(result["discrepancy"])
        self.assertEqual(result["unknown"], 100)

    def test_ten_packings_keep_identity_without_counting_gio_twice(self):
        fi = self.line(1000)
        order = Order.objects.create(item=self.item, quantity=1000, creator_user=self.bot)
        self.claim(fi, 1000, order=order)
        gio = GIO.objects.create(gio_date=timezone.localdate())
        GIOItem.objects.create(gio=gio, order=order, quantity=1000)
        for _ in range(10):
            doc = Packing.objects.create(shipment_type="air", departure_date=timezone.localdate())
            PackingItem.objects.create(order=order, packing=doc, quantity=100)
        self.check_line(fi)
        payload = self.get(f"fi:{fi.pk}")
        self.assertEqual(len({p["id"] for p in payload["tree"]["children"][0]["packings"]}), 10)
        self.assertEqual([(s["code"], s["quantity"]) for s in payload["summary"]["statuses"]],
                         [("SHIPPED", 1000)])

    def test_active_order_classes_and_canceled_allocations(self):
        fi = self.line()
        self.claim(fi, 50, order=self.order(is_wh=True))
        self.claim(fi, 25, order=self.order(is_bazar=True))
        self.claim(fi, 25, order=self.order(cancel=True))
        result = self.check_line(fi)
        self.assertEqual((result["allocated"], result["unallocated"], result["ready"]), (75, 25, 0))
        self.assertEqual({x["type"] for x in self.get()["results"][0]["supply"]["types"]},
                         {"WAREHOUSE", "DOMESTIC"})

    def test_independent_order_and_revoked_mapping(self):
        own = self.order(customer_party_id=self.a)
        other = self.order(customer_party_id=self.b)
        self.assertEqual(self.get()["count"], 1)
        self.get(f"order:{other.pk}", 404)
        self.get(f"order:{own.pk}")
        CustomerExpert.objects.filter(customer=self.a).update(access_to_shop_info=False)
        self.assertEqual(self.get()["count"], 0)
        self.get(f"order:{own.pk}", 404)

    def test_no_whole_order_credit_from_receipt_flag_or_packing_overlap(self):
        fi = self.line()
        order = self.order()
        self.claim(fi, 100, order=order)
        gio = GIO.objects.create(gio_date=timezone.localdate())
        GIOItem.objects.create(gio=gio, order=order, quantity=60)
        packing = Packing.objects.create(shipment_type="air", departure_date=timezone.localdate())
        PackingItem.objects.create(order=order, packing=packing, quantity=30)
        rows = self.get(f"fi:{fi.pk}")["summary"]["statuses"]
        self.assertEqual({r["code"]: r["quantity"] for r in rows}, {"SHIPPED": 30, "UNDER_REVIEW": 70})
        Order.objects.filter(pk=order.pk).update(receipt_in_wh=True)
        self.assertEqual(self.check_line(fi)["ready"], 0)
        self.assertEqual(self.get()["results"][0]["statuses"][0]["code"], "UNDER_REVIEW")

    def test_bounded_queries_no_writes_or_external_calls(self):
        fi = self.line()
        self.reserve(fi, 100)
        self.stock(1000)
        with patch("requests.sessions.Session.request", side_effect=AssertionError("network")), \
                patch("order.forecast_service.recalculate", side_effect=AssertionError("forecast")):
            with CaptureQueriesContext(connection) as small:
                self.get()
            for _ in range(8):
                self.reserve(self.line(), 100)
            with CaptureQueriesContext(connection) as large:
                self.assertEqual(self.get()["count"], 9)
            with CaptureQueriesContext(connection) as detail:
                self.get(f"fi:{fi.pk}")
        self.assertLessEqual(len(large), len(small) + 1)
        for query in [*large, *detail]:
            self.assertNotRegex(query["sql"], r"(?i)^\s*(INSERT|UPDATE|DELETE|TRUNCATE|ALTER)\b")

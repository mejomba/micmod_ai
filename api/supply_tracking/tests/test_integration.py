"""Owner-run checks at the intersection of tracking and published allocation rules."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, TransactionTestCase, override_settings

from extra_data.models import CustomerExpert, Item
from factor import test_market_reduction as market
from order.models import Order, OrderBazar, OrderOrder

from . import test_reconciliation as prior


class ShopReads:
    base = prior.TrackingTests.base
    mobile = prior.TrackingTests.mobile
    authorize = prior.TrackingTests.authorize
    get = prior.TrackingTests.get


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False,
                   SEPIDAR_CONST_DATA={"central_wh_id": 2, "fiscalyearref": 7})
class ReservationIntegrationTests(ShopReads, TestCase):
    setUp = prior.TrackingTests.setUp
    line = prior.TrackingTests.line
    stock = prior.TrackingTests.stock
    reserve = prior.TrackingTests.reserve
    claim = prior.TrackingTests.claim
    check_line = prior.TrackingTests.check_line

    @classmethod
    def setUpTestData(cls):
        prior.TrackingTests.setUpTestData.__func__(cls)

    def test_competing_legacy_stock_is_charged_once_without_disclosure(self):
        fi = self.line(60)
        self.reserve(fi, 60)
        stock = self.stock(100)
        received = Order.objects.bulk_create([Order(
            item=self.item, quantity=35, is_wh=True, receipt_in_wh=True, sepidar_wh_code=2)])[0]
        other = self.line(35, customer=self.b, safe=False, supply_locations=received)
        OrderOrder.objects.bulk_create([
            OrderOrder(fi=other, item=self.item, sepidar_wh_code=2, order_rel=received, quantity=35),
            OrderOrder(fi=other, item=self.item, sepidar_wh_code=2, quantity=5),
        ])
        self.assertEqual(Item.reserved_quantities_in_portal([self.item.pk], [2]), {(self.item.pk, 2): 100})
        self.assertEqual(self.check_line(fi)["ready"], 60)
        stock.quantity = 99
        stock.save(update_fields=["quantity"])
        self.assertEqual(self.check_line(fi)["ready"], 0)
        self.assertEqual(self.get(**{"filter.availability.ready.gt": 0})["count"], 0)
        self.get(f"fi:{other.pk}", 404)
        self.get(f"order:{received.pk}", 404)


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class MarketIntegrationTests(ShopReads, TransactionTestCase):
    line = market.MarketReductionTests.line
    sync = market.MarketReductionTests.sync

    def setUp(self):
        market.MarketReductionTests.setUp(self)
        self.bot = get_user_model().objects.create_user(username="synthetic-market-shop")
        self.bot.groups.add(Group.objects.get_or_create(name="shop")[0])
        CustomerExpert.objects.create(customer=self.fi.factor.customer_party_id, phone=self.mobile,
                                      name="Synthetic", access_to_shop_info=True)
        prior.TrackingTests.setUp(self)

    def test_tracking_follows_eligible_market_reduction_and_release(self):
        key = f"fi:{self.fi.pk}"
        params = {"filter.domestic.id.eq": self.order.pk}
        self.sync(500)
        self.assertEqual(OrderBazar.objects.get(pk=self.order.pk).quantity, 500)
        row = self.get(**params)["results"][0]
        self.assertEqual(row["supply"]["types"], [{"type": "DOMESTIC", "quantity": 500}])
        self.assertEqual(row["supply"]["reconciliation"]["unallocated"], 700)
        self.assertEqual(row["supply"], self.get(key)["summary"]["supply"])
        self.service.sync_factor_item(self.fi, [], self.sales)
        self.assertTrue(OrderBazar.objects.full_queryset().get(pk=self.order.pk).is_deleted)
        self.assertEqual(self.get(**params)["count"], 0)
        detail = self.get(key)
        self.assertEqual(detail["tree"]["children"], [])
        self.assertEqual(detail["summary"]["supply"]["reconciliation"]["unallocated"], 1200)

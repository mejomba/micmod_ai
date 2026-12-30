"""Owner-run synthetic PostgreSQL acceptance. Persist forecasts only during setup."""
import json
import os
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from micmod_base.models import CustomerRequest, CustomerRequestItem, Quotation, QuotationItem
from order import test_scheduling_calendar_history as calendar_fixtures
from order.forecast_service import recalculate
from order.models import (
    GIO, GIOItem, Order, OrderBazar, Packing, PackingItem,
    PackingSepidarTransfer, PackingSepidarTransferItem,
)
from order.scheduling_rules import ORDER_STAGES
from order.scheduling_seed import seed_policy
from workflow.models import WorkFlow
from workflow.scheduling.calendars import publish_calendar_version
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from workflow.scheduling.policies import clone_policy
from workflow.scheduling.policy_calendars import attach_central_calendar
from workflow.scheduling.scheduler import publish_configured_policy
from workflow.test_calendar_days import create_version, load

from . import test_reconciliation as prior


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False,
                   SEPIDAR_CONST_DATA={"central_wh_id": 2, "fiscalyearref": 7})
class AvailabilityTests(TestCase):
    # Share the accepted JWT and customer fixtures without inheriting their tests.
    base = prior.TrackingTests.base
    mobile = prior.TrackingTests.mobile
    setUp = prior.TrackingTests.setUp
    authorize = prior.TrackingTests.authorize
    get = prior.TrackingTests.get
    line = prior.TrackingTests.line
    claim = prior.TrackingTests.claim
    reserve = prior.TrackingTests.reserve
    stock = prior.TrackingTests.stock

    @classmethod
    def setUpTestData(cls):
        prior.TrackingTests.setUpTestData.__func__(cls)
        cls.admin = get_user_model().objects.create_superuser(username="timeline-admin", password=None)
        cls.policy, _ = seed_policy("order", user=cls.admin, publish=True)
        seed_policy("packing", user=cls.admin, publish=True)

    def procurement(self, qty=100):
        order = Order.objects.create(item=self.item, quantity=qty, creator_user=self.bot,
                                     production_lead_time=0, transportation_method="air")
        WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(Order),
                                object_id=order.pk, wf_status=3, current_state_name=ORDER_STAGES[0][1],
                                to_user=self.admin)
        return order

    def gio(self, order, qty, weight=10):
        gio = GIO.objects.create(gio_date=timezone.localdate(), manual_weight_kg=weight)
        GIOItem.objects.create(gio=gio, order=order, quantity=qty)
        return gio

    def packed(self, order, qty=100, days=None, destination="2"):
        day = timezone.localdate() + timedelta(days=days) if days is not None else None
        doc = Packing.objects.create(shipment_type="air", estimated_arrive_to_wh_date=day)
        return PackingItem.objects.create(order=order, packing=doc, quantity=qty, wh_destination=destination)

    def timeline(self, fi):
        data = self.get(f"fi:{fi.pk}")["summary"]
        self.assertIsNone(data["delivery"]["estimated_delivery_date"])
        timeline = data["supply"]["availability"]
        rows, summary = timeline["portions"], timeline["summary"]
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        self.assertEqual(sum(r["quantity"] for r in rows), summary["required"])
        self.assertEqual(summary["ready"] + summary["forecasted"] + summary["unknown_timing"],
                         summary["required"])
        self.assertEqual(set(timeline["unknown_portions"]),
                         {r["id"] for r in rows if not r["ready"] and not r["effective_date"]})
        return timeline

    def test_ten_portion_contract(self):
        fi = self.line(1000)
        self.stock(200)
        for _ in range(2):
            self.reserve(fi, 100)
        order = self.procurement(800)
        self.claim(fi, 800, order=order)
        self.gio(order, 800)
        for day in (2, 2, 4, 5, 6, 8, None, None):
            item = self.packed(order, days=day)
            if day:
                recalculate("packing", item.packing_id)
        result = self.timeline(fi)
        listed = self.get()["results"][0]
        self.assertEqual(listed["supply"]["availability"], result)
        self.assertEqual(listed["supply"]["reconciliation"]["unknown"], 800)
        self.assertEqual(listed["branches"]["factors"][0]["supply"]["availability"], result)
        self.assertEqual(len(result["portions"]), 10)
        self.assertEqual(len(result["unknown_portions"]), 2)
        summary = result["summary"]
        self.assertEqual([summary[k] for k in ("required", "ready", "forecasted", "unknown_timing")],
                         [1000, 200, 600, 200])
        self.assertIsNone(summary["first_date"])
        self.assertIsNone(summary["complete_date"])
        events = result["dated_events"]
        self.assertEqual([e["date"] for e in events], [
            (timezone.localdate() + timedelta(days=n)).isoformat() for n in (2, 4, 5, 6, 8)])
        self.assertEqual(summary["next_date"], events[0]["date"])
        self.assertEqual(summary["next_quantity"], 200)
        self.assertEqual([e["cumulative_quantity"] for e in events], [400, 500, 600, 700, 800])
        self.assertEqual({i for e in events for i in e["portion_ids"]},
                         {r["id"] for r in result["portions"] if r["scope"] == "packing"})
        if os.environ.get("SUPPLY_API_SHOW_SYNTHETIC") == "1":
            print(json.dumps(listed["supply"], indent=2, sort_keys=True))

    def test_more_than_ten_with_order_shipment_fallback(self):
        fi = self.line(1200)
        order = self.procurement(1200)
        self.claim(fi, 1200, order=order)
        self.gio(order, 1200)
        packed = [self.packed(order, days=n) for n in range(1, 13)]
        recalculate("order", order.pk)
        recalculate("packing", packed[0].packing_id)
        result = self.timeline(fi)
        self.assertEqual(len(result["dated_events"]), 12)
        self.assertEqual({r["scope"] for r in result["portions"]}, {"order_shipment", "packing"})
        self.assertEqual(result["summary"]["first_date"], result["dated_events"][0]["date"])
        self.assertEqual(result["summary"]["complete_date"], result["dated_events"][-1]["date"])
        WorkflowForecastRefresh.objects.create(workflow_key="packing", object_id=packed[0].packing_id,
                                               reason="synthetic")
        changed = self.timeline(fi)
        self.assertEqual(changed["summary"]["forecasted"], 1100)
        self.assertEqual(sum(r["pending_refresh"] for r in changed["portions"]), 1)

    def test_unknown_then_ready_no_invented_start(self):
        fi = self.line()
        self.assertEqual(self.timeline(fi)["summary"]["unknown_timing"], 100)
        self.stock(100)
        self.reserve(fi, 100)
        result = self.timeline(fi)
        self.assertEqual(result["summary"]["status"], "confirmed")
        self.assertIsNone(result["summary"]["first_date"])
        self.assertIsNone(result["summary"]["complete_date"])
        self.assertFalse(result["unknown_portions"])
        self.assertFalse(result["dated_events"])

    def test_mixed_partial_cancellation_and_discrepancy(self):
        fi = self.line(200)
        self.stock(30)
        self.reserve(fi, 30)
        market = OrderBazar.objects.create(item=self.item, quantity=20, creator_user=self.bot)
        self.claim(fi, 20, order_bazar=market)
        order = self.procurement()
        self.claim(fi, 100, order=order)
        recalculate("order", order.pk)
        result = self.timeline(fi)
        self.assertEqual({r["source"]: r["quantity"] for r in result["portions"]},
                         {"WAREHOUSE": 30, "DOMESTIC": 20, "FOREIGN": 100, None: 50})
        self.assertEqual(result["summary"]["unknown_timing"], 70)
        self.assertTrue(result["summary"]["provisional"])
        OrderBazar.objects.filter(pk=market.pk).update(cancel=True)
        self.assertEqual(sum(p["quantity"] for p in self.timeline(fi)["portions"] if not p["source"]), 70)
        self.claim(fi, 100, order=self.procurement())
        self.assertTrue(self.timeline(fi)["summary"]["discrepancy"])

    def test_order_bound_pending_and_changed_input(self):
        fi = self.line()
        order = self.procurement()
        self.claim(fi, 100, order=order)
        recalculate("order", order.pk)
        result = self.timeline(fi)
        self.assertEqual(result["portions"][0]["scope"], "order_completion_bound")
        self.assertTrue(result["portions"][0]["qualifications"])
        direct = self.get(f"order:{order.pk}")["summary"]["supply"]["availability"]
        self.assertEqual(direct, result)
        Order.objects.filter(pk=order.pk).update(production_lead_time=10)
        self.assertEqual(self.timeline(fi)["summary"]["unknown_timing"], 100)
        WorkflowForecastRefresh.objects.create(workflow_key="order", object_id=order.pk, reason="synthetic")
        self.assertTrue(self.timeline(fi)["portions"][0]["pending_refresh"])

    def test_independent_gios_keep_known_date_when_order_incomplete(self):
        fi = self.line()
        order = self.procurement()
        self.claim(fi, 100, order=order)
        self.gio(order, 40)
        self.gio(order, 60, weight=None)
        recalculate("order", order.pk)
        result = self.timeline(fi)
        self.assertEqual(len(result["portions"]), 2)
        self.assertEqual(result["summary"]["forecasted"], 40)
        self.assertEqual(result["summary"]["unknown_timing"], 60)
        self.assertIsNone(result["summary"]["complete_date"])
        self.assertEqual(result["dated_events"][0]["quantity"], 40)
        self.assertIn("virtual_packing", result["dated_events"][0]["qualifications"])

    def test_partial_receipt_is_not_ready(self):
        fi = self.line()
        order = self.procurement()
        self.gio(order, 100)
        item = self.packed(order, days=5)
        transfer = PackingSepidarTransfer.objects.create(
            packing=item.packing, transfer_type="normal", source_stock_ref=91, destination_stock_ref=2,
            status="success", receipt_id=501, sent_at=timezone.now())
        PackingSepidarTransferItem.objects.create(transfer=transfer, packing_item=item, item_ref=123, quantity=30)
        self.claim(fi, 100, order=order, wh_code=2, wh_receipt_quantity=30)
        recalculate("packing", item.packing_id)
        result = self.timeline(fi)
        self.assertEqual([r["quantity"] for r in result["portions"] if r["received"]], [30])
        self.assertTrue(next(r["receipt_date"] for r in result["portions"] if r["received"]))
        self.assertEqual(result["summary"]["ready"], 0)
        self.assertEqual(result["summary"]["forecasted"], 70)
        self.assertEqual(result["summary"]["unknown_timing"], 30)

    def test_shared_order_no_other_customer_shipments(self):
        fi, other = self.line(40), self.line(60, self.b)
        order = self.procurement()
        self.claim(fi, 40, order=order)
        self.claim(other, 60, order=order)
        self.gio(order, 100)
        item = self.packed(order, 30, days=4)
        recalculate("packing", item.packing_id)
        result = self.timeline(fi)
        self.assertEqual(result["summary"]["unknown_timing"], 40)
        self.assertIsNone(result["portions"][0]["packing_id"])
        self.assertEqual(result, self.get(f"order:{order.pk}")["summary"]["supply"]["availability"])
        self.get(f"fi:{other.pk}", expected=404)

    def test_missing_weight_overdue_and_other_destination(self):
        fi = self.line()
        order = self.procurement()
        self.claim(fi, 100, order=order)
        self.gio(order, 100, weight=None)
        for days, destination in ((None, "2"), (-2, "2"), (2, "3"), (4, "2")):
            item = self.packed(order, 25, days, destination)
            recalculate("packing", item.packing_id)
        result = self.timeline(fi)
        self.assertEqual(result["summary"]["forecasted"], 25)
        self.assertEqual(result["summary"]["unknown_timing"], 75)
        notes = {note for row in result["portions"] for note in row["qualifications"]}
        self.assertTrue({"overdue", "missing_weight", "destination_unverified"} <= notes)

    def test_approved_origin_default_and_conflict(self):
        self.user = self.admin
        history = calendar_fixtures.CalendarHistoryTests
        history.publish_pair(self, history.publish_calendars(self))
        fi = self.line()
        order = self.procurement()
        self.claim(fi, 100, order=order)
        self.gio(order, 100)
        item = self.packed(order)
        recalculate("packing", item.packing_id)
        row = self.timeline(fi)["portions"][0]
        self.assertIn("provisional_china_default", row["qualifications"])
        self.assertEqual(row["forecast_status"], "provisional")
        self.assertTrue(row["effective_date"])
        Packing.objects.filter(pk=item.packing_id).update(origin="China / Hong Kong")
        recalculate("packing", item.packing_id)
        self.assertEqual(self.timeline(fi)["summary"]["unknown_timing"], 100)

    def test_calendar_warning_provisional_and_invalid_pin(self):
        draft = clone_policy(self.policy.pk, user=self.admin)
        version = create_version(self.admin, code="timeline_fixture")
        load(version, self.admin, payload=b"date,is_working_day,description\n2000-01-01,false,Fixture\n",
             start_date="2000-01-01", end_date="2000-01-31")
        published = publish_calendar_version(version.pk, user=self.admin)
        attach_central_calendar(draft.calendars.get(code="working").pk, published.pk, user=self.admin)
        publish_configured_policy(draft.pk, user=self.admin)
        fi = self.line()
        order = self.procurement()
        self.claim(fi, 100, order=order)
        self.gio(order, 100)
        self.packed(order)
        revision, _ = recalculate("order", order.pk)
        row = self.timeline(fi)["portions"][0]
        self.assertEqual(row["forecast_status"], "provisional")
        self.assertIn("calendar_coverage", row["qualifications"])
        self.assertTrue(row["effective_date"])
        with patch("api.supply_tracking.forecast_evidence._policy_pins", return_value={}):
            self.assertEqual(self.timeline(fi)["summary"]["unknown_timing"], 100)
        self.assertTrue(WorkflowForecast.objects.filter(pk=revision.pk, is_current=True).exists())

    def test_request_duplicate_path_and_alternative_quotations(self):
        request = CustomerRequest.objects.create(customer=self.a, cart_id=91, customer_phone=self.mobile)
        row = CustomerRequestItem.objects.create(cr=request, cart_item_id=92, quantity=100)
        self.stock(200)
        for n in (1, 2):
            doc = Quotation.objects.bulk_create([Quotation(
                customer_party_id=self.a, request_date=timezone.localdate(), sale_type=self.sale,
                currency_ref=self.currency, creator_user=self.bot)])[0]
            qi = QuotationItem.objects.bulk_create([QuotationItem(
                quotation=doc, customer_request_item=row, goods_code=self.item.sku,
                goods_code_fk=self.item, quantity=100, creator_user=self.bot)])[0]
            self.reserve(self.line(qi=qi, customer_request_item=row), 100)
            quote = self.get(f"qi:{qi.pk}")["summary"]["supply"]["availability"]
            self.assertEqual(quote["summary"]["ready"], 100)
            parent = self.get(f"cri:{row.pk}")["summary"]["supply"]["availability"]
            self.assertEqual(parent["summary"]["required"], 100)
            self.assertEqual(parent["summary"]["ready"], 100 if n == 1 else 0)
        self.assertEqual(parent["summary"]["status"], "informational")
        self.assertEqual(parent, self.get()["results"][0]["supply"]["availability"])

    def test_batched_list_read_only_growth(self):
        def seed():
            order = self.procurement()
            self.claim(self.line(), 100, order=order)
            self.gio(order, 100)
            item = self.packed(order, days=4)
            recalculate("order", order.pk)
            recalculate("packing", item.packing_id)

        def observe(expected):
            with patch("requests.sessions.Session.request", side_effect=AssertionError("network")), \
                    patch("order.forecast_service.recalculate", side_effect=AssertionError("calculation")), \
                    CaptureQueriesContext(connection) as queries:
                result = self.get()
                self.assertEqual(len(result["results"]), expected)
                for row in result["results"]:
                    self.assertEqual(row["supply"]["availability"]["summary"]["forecasted"], 100)
            for query in queries:
                self.assertNotRegex(query["sql"], r"(?i)^\s*(INSERT|UPDATE|DELETE|TRUNCATE|ALTER)\b")
            return len(queries)

        seed()
        small = observe(1)
        for _ in range(5):
            seed()
        self.assertLessEqual(observe(6), small + 1)

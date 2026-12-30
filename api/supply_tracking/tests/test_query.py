"""Owner-run Shop query contract, including real qualified synthetic timelines."""
import json
import os
from datetime import timedelta
from unittest.mock import patch

from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from factor.models import FactorItem
from micmod_base.models import CustomerRequest, CustomerRequestItem, Quotation, QuotationItem
from order.forecast_service import recalculate
from order.models import OrderBazar, Packing
from workflow.scheduling.models import WorkflowForecastRefresh

from . import test_availability as fixtures


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False,
                   SEPIDAR_CONST_DATA={"central_wh_id": 2, "fiscalyearref": 7})
class TrackingQueryTests(TestCase):
    base = fixtures.AvailabilityTests.base
    mobile = fixtures.AvailabilityTests.mobile
    setUp = fixtures.AvailabilityTests.setUp
    authorize = fixtures.AvailabilityTests.authorize
    get = fixtures.AvailabilityTests.get
    line = fixtures.AvailabilityTests.line
    claim = fixtures.AvailabilityTests.claim
    reserve = fixtures.AvailabilityTests.reserve
    stock = fixtures.AvailabilityTests.stock
    procurement = fixtures.AvailabilityTests.procurement
    gio = fixtures.AvailabilityTests.gio
    packed = fixtures.AvailabilityTests.packed

    @classmethod
    def setUpTestData(cls):
        fixtures.AvailabilityTests.setUpTestData.__func__(cls)

    def ids(self, **params):
        return [r["tracking_id"] for r in self.get(**params)["results"]]

    def quote(self, row=None, customer=None, qty=100):
        doc = Quotation.objects.bulk_create([Quotation(
            customer_party_id=customer or self.a, request_date=timezone.localdate(),
            sale_type=self.sale, currency_ref=self.currency, creator_user=self.bot)])[0]
        return QuotationItem.objects.bulk_create([QuotationItem(
            quotation=doc, customer_request_item=row, goods_code=self.item.sku,
            goods_code_fk=self.item, quantity=qty, creator_user=self.bot,
            supply_date=timezone.localdate() + timedelta(days=7))])[0]

    def test_scoped_four_layer_path_and_products(self):
        request = CustomerRequest.objects.create(customer=self.a, cart_id=91, customer_phone=self.mobile)
        row = CustomerRequestItem.objects.create(cr=request, cart_item_id=92, quantity=200)
        qi, sibling = self.quote(row), self.quote(row)
        fi, other = self.line(qi=qi), self.line(qi=sibling)
        order = self.procurement()
        self.claim(fi, 100, order=order)
        self.claim(other, 100, order=self.procurement())
        params = {
            "filter.request.id.eq": request.pk, "filter.quotation.row_id.eq": qi.pk,
            "filter.invoice.id.eq": fi.factor_id, "filter.order.id.eq": order.pk,
            "filter.order.sku.eq": self.item.sku, "filter.invoice.product_id.eq": self.item.pk,
            "filter.quotation.part_number.contains": "king-pa",
            "filter.quotation.commitment_date.eq": qi.supply_date.isoformat(),
            "filter.invoice.document_type.in": "FACTOR,SUPPLY_ORDER",
            "filter.order.transportation_method.eq": "air",
        }
        self.assertEqual(self.ids(**params), [f"cri:{row.pk}"])
        self.assertEqual(len(self.get(**params)["results"][0]["branches"]["factors"]), 2)
        params["filter.quotation.row_id.eq"] = sibling.pk
        self.assertFalse(self.ids(**params))
        self.assertFalse(self.ids(**{"filter.invoice.row_id.eq": other.pk, "filter.order.id.eq": order.pk}))

    def test_same_order_allocation_and_duplicate_matches(self):
        fi = self.line(110)
        self.claim(fi, 10, order=self.procurement(10))
        bazar = OrderBazar.objects.create(item=self.item, quantity=100, creator_user=self.bot)
        self.claim(fi, 100, order_bazar=bazar)
        self.assertFalse(self.ids(**{"filter.order.supply_type.eq": "FOREIGN",
                                    "filter.order.quantity.gte": 50}))
        self.assertFalse(self.ids(**{"filter.allocation.source.eq": "FOREIGN",
                                    "filter.allocation.quantity.gte": 50}))
        self.assertFalse(self.ids(**{"filter.order.kind.eq": "ORDER",
                                    "filter.availability.portion.quantity.gte": 50}))
        params = {"filter.order.supply_type.in": "DOMESTIC,FOREIGN"}
        self.assertEqual(self.get(**params)["count"], 1)
        self.assertEqual(self.ids(**{"filter.domestic.id.eq": bazar.pk,
                                    "filter.order.kind.eq": "ORDER_BAZAR"}), [f"fi:{fi.pk}"])
        self.assertEqual(self.ids(**{"filter.allocation.source.eq": "DOMESTIC",
                                    "filter.availability.portion.quantity.eq": 100}), [f"fi:{fi.pk}"])

    def test_warehouse_and_reconciled_quantities(self):
        fi = self.line()
        self.stock(60)
        claim = self.reserve(fi, 60)
        self.line(150)
        params = {"filter.warehouse.warehouse_code.eq": 2, "filter.warehouse.id.eq": claim.pk,
                  "filter.allocation.ready.eq": 60, "filter.reconciliation.allocated.eq": 60,
                  "filter.reconciliation.unallocated.eq": 40, "filter.availability.ready.gte": 60,
                  "filter.availability.required.eq": 100, "filter.availability.unknown_timing.lt": 41,
                  "filter.availability.discrepancy.eq": "false"}
        self.assertEqual(self.ids(**params), [f"fi:{fi.pk}"])
        params["filter.availability.portion.unknown_timing.eq"] = "true"
        self.assertFalse(self.ids(**params))

    def test_twelve_portions_same_event_and_complete_response(self):
        fi, order = self.line(1200), self.procurement(1200)
        self.claim(fi, 1200, order=order)
        self.gio(order, 1200)
        rows = [self.packed(order, days=n) for n in range(1, 13)]
        recalculate("order", order.pk)
        first = rows[0].packing.estimated_arrive_to_wh_date.isoformat()
        last = rows[-1].packing.estimated_arrive_to_wh_date.isoformat()
        params = {"filter.availability.portion.packing_id.eq": rows[0].packing_id,
                  "filter.availability.portion.effective_date.eq": first,
                  "filter.availability.event.date.eq": first,
                  "filter.availability.event.quantity.eq": 100,
                  "filter.availability.event.cumulative_quantity.eq": 100,
                  "filter.availability.forecasted.gte": 1200, "filter.availability.first_date.eq": first,
                  "filter.availability.next_date.lte": first, "filter.availability.next_quantity.eq": 100,
                  "filter.availability.complete_date.eq": last,
                  "filter.availability.portion.date_source.eq": "declared",
                  "filter.availability.portion.scope.eq": "order_shipment",
                  "filter.packing.id.eq": rows[0].packing_id}
        result = self.get(**params)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["results"], self.get()["results"])
        data = result["results"][0]["supply"]["availability"]
        self.assertEqual(len(data["portions"]), 12)
        self.assertEqual(len(data["dated_events"]), 12)
        for key, value in (("filter.packing.id.eq", rows[-1].packing_id),
                           ("filter.availability.event.date.eq", last),
                           ("filter.availability.event.cumulative_quantity.eq", 1200)):
            self.assertFalse(self.ids(**{**params, key: value}))
        projected = self.get(**params, **{"fields.summary": "supply", "fields.supply": "availability",
            "fields.availability": "portions,dated_events", "fields.availability.portion": "quantity",
            "fields.availability.event": "quantity"})
        timeline = projected["results"][0]["supply"]["availability"]
        self.assertEqual(set(timeline["portions"][0]), {"id", "quantity"})
        self.assertEqual(set(timeline["dated_events"][0]), {"portion_ids", "quantity", "date"})
        if os.environ.get("SUPPLY_API_SHOW_SYNTHETIC") == "1":
            print(json.dumps(projected, sort_keys=True, indent=2))

    def test_forecast_qualification_and_projection_independent(self):
        fi, order = self.line(), self.procurement()
        self.claim(fi, 100, order=order)
        recalculate("order", order.pk)
        params = {"filter.availability.provisional.eq": "true",
                  "filter.availability.portion.forecast_status.eq": "provisional",
                  "filter.availability.next_date.isnull": "false", "fields.summary": "tracking_id"}
        self.assertEqual(self.get(**params)["results"], [{"tracking_id": f"fi:{fi.pk}"}])
        WorkflowForecastRefresh.objects.create(workflow_key="order", object_id=order.pk, reason="fixture")
        self.assertFalse(self.ids(**params))
        self.assertEqual(self.ids(**{"filter.availability.pending_refresh.eq": "true",
                                    "filter.availability.portion.unknown_timing.eq": "true",
                                    "filter.availability.portion.effective_date.isnull": "true",
                                    "filter.availability.next_date.isnull": "true"}), [f"fi:{fi.pk}"])

    def test_gio_and_packing_conditions_bind_each_document(self):
        fi, order = self.line(), self.procurement()
        self.claim(fi, 100, order=order)
        a = self.gio(order, 10)
        self.gio(order, 90)
        p = self.packed(order, 10)
        q = self.packed(order, 90)
        Packing.objects.filter(pk=q.packing_id).update(packing_number="Box-90", departure_date=timezone.localdate())
        self.assertFalse(self.ids(**{"filter.gio.id.eq": a.pk, "filter.gio.quantity.gt": 50}))
        self.assertFalse(self.ids(**{"filter.packing.id.eq": p.packing_id,
                                    "filter.packing.status.eq": "SHIPPED"}))
        self.assertEqual(self.ids(**{"filter.gio.date.eq": a.gio_date.isoformat(),
                                    "filter.packing.number.contains": "box", "filter.packing.quantity.eq": 90,
                                    "filter.packing.shipment_type.eq": "air",
                                    "filter.packing.departure_date.isnull": "false"}), [f"fi:{fi.pk}"])

    def test_restricted_order_and_cross_customer_filters(self):
        fi, other = self.line(40), self.line(60, self.b)
        order = self.procurement()
        self.claim(fi, 40, order=order)
        self.claim(other, 60, order=order)
        gio = self.gio(order, 100)
        pi = self.packed(order)
        for key, value in (("invoice.id.eq", other.factor_id), ("order.quantity.eq", 60),
                           ("order.created_at.isnull", "false"), ("packing.id.eq", pi.packing_id),
                           ("gio.id.eq", gio.pk), ("availability.portion.packing_id.eq", pi.packing_id)):
            self.assertFalse(self.ids(**{"filter." + key: value, "fields.summary": "tracking_id"}))
        self.assertEqual(self.ids(**{"filter.order.quantity.eq": 40}), [f"fi:{fi.pk}"])
        self.get(f"fi:{other.pk}", 404, **{"fields.detail": "tracking_id"})
        self.assertFalse(self.ids(mobile="09000000002", **{"filter.root.row_id.eq": fi.pk}))

    def test_pagination_after_selection_ordering_and_nulls(self):
        rows = [self.line(q) for q in (10, 40, 30, 20, 10)]
        stamp = timezone.now()
        FactorItem.objects.filter(pk__in=[r.pk for r in rows]).update(created_date=stamp)
        params = {"page_size": 1, "ordering": "-availability.required",
                  "filter.root.quantity.gte": 20, "fields.summary": "quantity"}
        pages = [self.get(page=n, **params) for n in range(1, 5)]
        self.assertEqual([p["count"] for p in pages], [3] * 4)
        self.assertEqual([p["results"][0]["quantity"] for p in pages[:3]], [40, 30, 20])
        self.assertEqual(pages[-1]["results"], [])
        self.assertIn("filter.root.quantity.gte=20", pages[0]["next"])
        self.assertIn("fields.summary=quantity", pages[1]["previous"])
        self.assertEqual(self.ids(), [f"fi:{r.pk}" for r in rows])
        self.assertEqual(self.ids(ordering="root.quantity")[:2], [f"fi:{rows[i].pk}" for i in (0, 4)])
        order = self.procurement(20)
        self.claim(rows[3], 20, order=order)
        recalculate("order", order.pk)
        for sort in ("availability.next_date", "-availability.next_date"):
            self.assertEqual(self.ids(ordering=sort)[0], f"fi:{rows[3].pk}")

    def test_discovery_only_filters_and_unrelated_legacy_parameter(self):
        fi = self.line()
        qi = self.quote()
        self.assertEqual(self.get(), self.get(legacy_client="unchanged"))
        params = {"filter.root.tracking_id.in": f"qi:{qi.pk},fi:{fi.pk}",
                  "filter.root.type.eq": "FACTOR", "filter.root.created_at.eq": timezone.localdate().isoformat(),
                  "fields.summary": "tracking_id"}
        with patch("api.supply_tracking.summary.TrackingSummaryQueryService.build", side_effect=AssertionError):
            self.assertEqual(self.ids(**params), [f"fi:{fi.pk}"])
        self.assertEqual(self.ids(**{"filter.root.number.eq": str(qi.quotation_id),
                                    "filter.root.type.eq": "QUOTATION"}), [f"qi:{qi.pk}"])

    def test_detail_projection_keeps_links_and_restricted_fields(self):
        fi, order = self.line(), self.procurement()
        self.claim(fi, 100, order=order)
        self.gio(order, 100)
        self.packed(order)
        key = f"fi:{fi.pk}"
        full = self.get(key)
        out = self.get(key, **{"fields.summary": "supply", "fields.supply": "reconciliation",
                              "fields.reconciliation": "allocated", "fields.invoice": "quantity",
                              "fields.order": "gios,packings", "fields.gio": "quantity",
                              "fields.packing": "shipment_type", "fields.timeline": "title"})
        self.assertEqual(out["summary"], {"tracking_id": key, "supply": {"reconciliation": {"allocated": 100}}})
        self.assertEqual(set(out["tree"]), {"type", "source_id", "id", "children", "quantity"})
        node = out["tree"]["children"][0]
        self.assertEqual(set(node["gios"][0]), {"id", "quantity"})
        self.assertEqual(set(node["packings"][0]), {"id", "shipment_type"})
        self.assertEqual(out["timeline"][0]["node_id"], node["id"])
        self.assertNotIn("raw", out["timeline"][0])
        self.assertEqual(self.get(key), full)

    def test_omitted_evidence_is_not_loaded(self):
        fi = self.line()
        self.claim(fi, 100, order=self.procurement())
        with patch("api.supply_tracking.summary.Evidence", side_effect=AssertionError), \
                patch("api.supply_tracking.services.SupplyTrackingService._load_events", side_effect=AssertionError):
            self.get(**{"fields.summary": "quantity"})
            self.get(f"fi:{fi.pk}", **{"fields.detail": "summary", "fields.summary": "item,quantity"})

    def test_invalid_queries_and_complexity(self):
        fi = self.line()
        cases = [
            {"filter": "anything"}, {"filter.root.customer.eq": 1}, {"filter.order.price.gt": 1},
            {"filter.invoice.customer__id.eq": 1}, {"filter.packing.raw_state.eq": "secret"},
            {"filter.root.quantity.gte": "NaN"}, {"filter.root.quantity.in": "1,,2"},
            {"filter.root.type.eq": "invalid"}, {"filter.availability.ready.gt": "-1"},
            {"filter.availability.next_date.eq": "2026-02-29"}, {"filter.availability.ready.isnull": "true"},
            {"filter.availability.portion.id.eq": "wrong"}, {"filter.invoice.id.eq": 0},
            {"filter.order.id.contains": "123"}, {"filter.root.number.contains": "ab"},
            {"filter.root.row_id.in": ",".join(str(i) for i in range(1, 27))},
            {"filter.root.quantity.eq": ["1", "2"]}, {"fields.summary": "tracking_id,__dict__"},
            {"fields.order": "number,number"}, {"ordering": "price"}, {"ordering": "--root.created_at"},
            {"filter.root.sku.eq": "x" * 4097},
        ]
        for params in cases:
            with self.subTest(key=next(iter(params))):
                self.assertEqual(self.get(expected=400, **params)["code"], "invalid_query")
        self.get(f"fi:{fi.pk}", 400, **{"filter.root.quantity.lt": 10})

    def test_portions_bind_to_the_selected_invoice(self):
        quote = self.quote(qty=200)
        first, second = self.line(qi=quote), self.line(qi=quote)
        self.stock(100)
        self.reserve(first, 100)
        params = {"filter.availability.portion.ready.eq": "true", "filter.invoice.row_id.eq": first.pk}
        self.assertEqual(self.ids(**params), [f"qi:{quote.pk}"])
        params["filter.invoice.row_id.eq"] = second.pk
        self.assertFalse(self.ids(**params))
        self.assertFalse(self.ids(**{"filter.packing.arrival_date.isnull": "true"}))

    def test_cross_batch_membership_and_discovery_narrowing(self):
        lines = [self.line(q) for q in (100, 30, 60, 10, 50)]
        with patch("api.supply_tracking.selection.BATCH_SIZE", 2):
            result = self.get(page_size=2, ordering="availability.required",
                              **{"filter.availability.required.gte": 20})
            self.assertEqual(result["count"], 4)
            self.assertEqual([r["quantity"] for r in result["results"]], [30, 50])
        with patch("api.supply_tracking.selection.MAX_SCAN", 1):
            self.assertEqual(self.ids(**{"filter.root.id.eq": lines[2].factor_id,
                                        "filter.availability.required.eq": 60}), [f"fi:{lines[2].pk}"])

    def test_scan_budget_is_explicit_and_never_truncates(self):
        fi = self.line()
        self.line()
        with patch("api.supply_tracking.selection.MAX_SCAN", 1):
            self.assertEqual(self.get(expected=400, **{"filter.availability.ready.eq": 0})["code"], "filter_limit")
            self.assertEqual(self.ids(**{"filter.root.row_id.eq": fi.pk,
                                        "filter.availability.ready.eq": 0}), [f"fi:{fi.pk}"])
            self.assertEqual(self.get()["count"], 2)

    def test_filtered_query_growth_and_read_only(self):
        def seed():
            order = self.procurement()
            self.claim(self.line(), 100, order=order)
            self.gio(order, 100)
            self.packed(order)

        def observe(expected):
            with patch("requests.sessions.Session.request", side_effect=AssertionError("network")), \
                    patch("order.forecast_service.recalculate", side_effect=AssertionError("forecast")), \
                    CaptureQueriesContext(connection) as queries:
                result = self.get(**{"filter.packing.quantity.eq": 100,
                                     "filter.availability.portion.unknown_timing.eq": "true"})
            self.assertEqual(result["count"], expected)
            for query in queries:
                self.assertNotRegex(query["sql"], r"(?i)^\s*(INSERT|UPDATE|DELETE|TRUNCATE|ALTER)\b")
            return len(queries)
        seed()
        small = observe(1)
        for _ in range(5):
            seed()
        self.assertLessEqual(observe(6), small + 1)

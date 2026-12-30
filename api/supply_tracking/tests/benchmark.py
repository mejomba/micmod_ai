"""Opt-in owner measurements, outside normal test discovery. Synthetic rows only."""
from statistics import median
from time import perf_counter
from unittest.mock import patch

from django.db import connection
from django.test import TestCase, override_settings

from order.forecast_service import recalculate
from order.models import OrderBazar

from . import test_availability as fixtures


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False,
                   SEPIDAR_CONST_DATA={"central_wh_id": 2, "fiscalyearref": 7})
class TrackingBenchmark(TestCase):
    base = fixtures.AvailabilityTests.base
    mobile = fixtures.AvailabilityTests.mobile
    setUp = fixtures.AvailabilityTests.setUp
    authorize = fixtures.AvailabilityTests.authorize
    line = fixtures.AvailabilityTests.line
    claim = fixtures.AvailabilityTests.claim
    reserve = fixtures.AvailabilityTests.reserve
    stock = fixtures.AvailabilityTests.stock
    procurement = fixtures.AvailabilityTests.procurement
    gio = fixtures.AvailabilityTests.gio
    packed = fixtures.AvailabilityTests.packed

    @classmethod
    def setUpTestData(cls):
        db = connection.settings_dict
        if (connection.vendor, db["HOST"], db["NAME"]) != ("postgresql", "db", "test_portal_test"):
            raise RuntimeError("Dedicated hf001fix test database required")
        fixtures.AvailabilityTests.setUpTestData.__func__(cls)

    def seed(self, index):
        # Ten rows per group, including one over ten portions and one unassigned.
        kind = index % 10
        fi = self.line(1200 if kind == 0 else 100)
        if index == 0:
            self.first_id = fi.pk
        if kind == 0:
            order = self.procurement(1200)
            self.claim(fi, 1200, order=order)
            self.gio(order, 1200)
            for day in range(1, 13):
                self.packed(order, days=day)
            recalculate("order", order.pk)  # Fixture setup only, outside measured requests.
        elif kind <= 5:
            self.reserve(fi, 100)
        elif kind <= 8:
            market = OrderBazar.objects.create(item=self.item, quantity=100, creator_user=self.bot)
            self.claim(fi, 100, order_bazar=market)

    def sample(self, params, count, status):
        queries = 0

        def observe(execute, sql, values, many, context):
            nonlocal queries
            queries += 1
            if sql.lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE", "ALTER", "TRUNCATE"}:
                raise AssertionError("Unexpected write during tracking GET")
            return execute(sql, values, many, context)

        self.authorize()
        with connection.execute_wrapper(observe), patch(
                "order.forecast_service.recalculate", side_effect=AssertionError("GET calculation")):
            start = perf_counter()
            response = self.api.get(self.base, {"mobile": self.mobile, **params}, HTTP_HOST="localhost")
            size = len(response.content)
            elapsed = (perf_counter() - start) * 1000
        self.assertEqual(response.status_code, status)
        data = response.json()
        if status == 400:
            self.assertEqual(data["code"], "filter_limit")
        else:
            self.assertEqual(data["count"], count)
            self.assertEqual(len(data["results"]), min(count, 50))
            for row in data["results"]:
                if row.get("quantity") == 1200 and "supply" in row:
                    self.assertEqual(len(row["supply"]["availability"]["portions"]), 12)
        return elapsed, queries, size

    @patch("requests.sessions.Session.request", side_effect=AssertionError("Outbound HTTP"))
    def test_synthetic_matrix(self, _network):
        self.stock(50000)
        created = 0
        print("roots,case,status,matched,median_ms,max_ms,max_sql,max_bytes", flush=True)
        for n in (50, 100, 200, 500, 501):
            while created < n:
                self.seed(created)
                created += 1
            calculated = {"filter.availability.forecasted.gt": "0", "ordering": "availability.next_date"}
            cases = [
                ("default", {}, n, 200),
                ("document", {"filter.invoice.product_id.eq": self.item.pk}, n, 200),
                ("calculated", calculated, n // 10, 200),
                ("projected", {"fields.summary": "item,quantity"}, n, 200),
                ("calculated_projected", {**calculated, "fields.summary": "quantity"}, n // 10, 200),
            ] if n <= 500 else [
                ("limit", calculated, None, 400),
                ("narrowed", {**calculated, "filter.root.row_id.eq": self.first_id}, 1, 200),
            ]
            for name, params, count, status in cases:
                self.sample(params, count, status)
                times, sql, sizes = zip(*(self.sample(params, count, status) for _ in range(3)))
                print(n, name, status, count, round(median(times), 2), round(max(times), 2),
                      max(sql), max(sizes), sep=",", flush=True)

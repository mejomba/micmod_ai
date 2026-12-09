"""Phase 6A-2b: standalone Bazar counts, native search and permission."""
import json
from datetime import datetime, timezone
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.db import connection
from django.test.utils import CaptureQueriesContext
from order.models import OrderBazar


class BazarFacetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user, cls.inactive = User.objects.bulk_create([
            User(username="uf6b-market"), User(username="uf6b-inactive", is_active=False)])
        cls.rows = OrderBazar.objects.bulk_create([
            OrderBazar(description="UF6B alpha", quantity=10),
            OrderBazar(description="UF6B beta", quantity=10, cancel=True, buy_factor_quantity_in_sepidar=5),
            OrderBazar(description="UF6B gamma", quantity=10, is_over=True, receipt_in_wh=True, buy_factor_quantity_in_sepidar=10),
            OrderBazar(description="UF6B delta", quantity=10, is_over=True, buy_factor_quantity_in_sepidar=15),
            OrderBazar(description="UF6B deleted", quantity=10, is_deleted=True),
        ])
        for row, day in zip(cls.rows, (7, 8, 8, 9, 8)):
            OrderBazar._base_manager.filter(pk=row.pk).update(
                created_date=datetime(2026, 12, day, 12, tzinfo=timezone.utc))

    def setUp(self):
        self.url = reverse("order:bazar.order.list.facets")
        self.client.force_login(self.user)

    def payload(self, filters=None, native=None, groups=None):
        return {"version": 1, "filters": filters or {},
                "native": native if native is not None else {"columns": {"description": "UF6B"}},
                "groups": groups or ["completion", "cancellation", "purchase_coverage", "warehouse_receipt"]}

    def post(self, payload, status=200, client=None):
        response = (client or self.client).post(self.url, json.dumps(payload), content_type="application/json")
        self.assertEqual(response.status_code, status, response.content[:500])
        return response

    def counts(self, result, group):
        return {row["value"]: row["count"] for row in result["facets"][group]["options"]}

    def test_self_exclusion_native_search_and_deleted_scope(self):
        response = self.post(self.payload({"completion": "closed"}))
        result = response.json()
        self.assertEqual(result["page"], "bazar_order_list")
        self.assertEqual(result["matched_count"], 2)
        self.assertEqual(self.counts(result, "completion"), {"open": 2, "closed": 2})
        self.assertEqual(self.counts(result, "cancellation"), {"active": 2, "cancelled": 0})
        self.assertEqual(self.counts(result, "purchase_coverage"), {"remaining": 0, "covered": 2})
        self.assertEqual(self.counts(result, "warehouse_receipt"), {"received": 1, "not_received": 1})
        self.assertIn("no-store", response["Cache-Control"])

    def test_date_range_and_native_global_search(self):
        result = self.post(self.payload({"created_from": "2026-12-08", "created_to": "2026-12-08"})).json()
        self.assertEqual(result["matched_count"], 2)
        self.assertEqual(self.counts(result, "completion"), {"open": 1, "closed": 1})
        self.assertEqual(self.counts(result, "purchase_coverage"), {"remaining": 1, "covered": 1})
        result = self.post(self.payload(native={"search": "UF6B gamma", "columns": {}})).json()
        self.assertEqual(result["matched_count"], 1)

    def test_request_validation_and_access(self):
        for payload in (
            self.payload({"unknown": "x"}),
            self.payload({"created_period": "today", "created_from": "2026-12-08"}),
            self.payload(native={"columns": {"password": "x"}}),
            self.payload(groups=["completion", "completion"]),
            self.payload(groups=["payment"]),
        ):
            self.post(payload, 400)
        self.post(self.payload(native={"columns": {"created_date": "2026"}}), 403)
        self.client.logout()
        self.post(self.payload(), 403)
        self.client.force_login(self.inactive)
        self.post(self.payload(), 403)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.post(self.payload(), 403, client=csrf)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_bounded_query_count(self):
        from django.test import RequestFactory
        from order.bazar_facets import bazar_facets
        request = RequestFactory().post(self.url)
        request.user = self.user
        with CaptureQueriesContext(connection) as captured:
            result = bazar_facets(request, self.payload())
        self.assertEqual(result["matched_count"], 4)
        # One aggregate per facet and one distinct matched count; allow
        # initialization overhead but no per-row queries.
        self.assertLessEqual(len(captured), 10)


    def test_legacy_mode_does_not_change_facet_counts(self):
        baseline = self.post(self.payload({"completion": "closed"})).json()
        result = self.post(self.payload({"completion": "closed", "legacy_mode": "not_complete"})).json()
        self.assertEqual(result, baseline)
        self.post(self.payload({"legacy_mode": "sales_admin"}), 400)

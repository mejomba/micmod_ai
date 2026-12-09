"""Phase 4 saved views: ownership, role changes, validation, dates and persistence."""
from datetime import date
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, SimpleTestCase
from django.urls import reverse
from django.db import IntegrityError, transaction

from core.saved_filter_dates import date_range
from core.saved_filter_models import SavedFilter, SavedFilterPageState


class SavedFilterDateTests(SimpleTestCase):
    def test_calendar_boundaries(self):
        for preset, today, calendar, expected in [
            ("last7", date(2026, 12, 6), "gregorian", ("2026-11-30", "2026-12-06")),
            ("next3", date(2024, 2, 28), "gregorian", ("2024-02-29", "2024-03-02")),
            ("previous_month", date(2024, 3, 1), "gregorian", ("2024-02-01", "2024-02-29")),
            ("week", date(2026, 12, 6), "jalali", ("2026-12-05", "2026-12-11")),
            ("week", date(2026, 12, 6), "gregorian", ("2026-11-30", "2026-12-06")),
            ("month", date(2026, 3, 21), "jalali", ("2026-03-21", "2026-04-20")),
            ("year", date(2026, 3, 21), "jalali", ("2026-03-21", "2027-03-20")),
        ]:
            with self.subTest(preset=preset, calendar=calendar):
                self.assertEqual(tuple(d.isoformat() for d in date_range(preset, today, calendar)), expected)


class SavedFilterApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner, cls.peer, cls.sales, cls.stranger, cls.admin = User.objects.bulk_create([
            User(username="uf-owner"), User(username="uf-peer"), User(username="uf-sales"),
            User(username="uf-stranger"), User(username="uf-admin", is_superuser=True),
        ])
        cls.trade, _ = Group.objects.get_or_create(name="trade_user")
        cls.sales_group, _ = Group.objects.get_or_create(name="sales_user")
        for user in (cls.owner, cls.peer, cls.stranger, cls.admin):
            user.groups.add(cls.trade)
        cls.sales.groups.add(cls.sales_group)

    def setUp(self):
        self.url = reverse("core:saved_filters", args=["order_list"])
        self.client.force_login(self.owner)

    def state(self, filters=None, native=None, relative=None):
        return {"filters": filters if filters is not None else {"q": "all"},
                "native": native if native is not None else {"search": "ABC", "order": [["order_number", "asc"]], "length": 20, "start": 40, "columns": {"order_number": "UF"}},
                "relative": relative or {}}

    def post(self, action, status=200, **payload):
        response = self.client.post(self.url, data=json.dumps({"version": 1, "action": action, **payload}), content_type="application/json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def create(self, name="View", state=None):
        return self.post("create", name=name, state=state or self.state())["id"]

    def test_create_update_rename_duplicate_and_delete(self):
        id_ = self.create()
        self.post("create", 409, name="View", state=self.state())
        self.post("rename", id=id_, name="Renamed")
        self.post("update", id=id_, name="Renamed", state=self.state({"forecast_statuses": ["actual", "missing"]}))
        copy_id = self.post("duplicate", id=id_, name="Copy")["id"]
        self.assertNotEqual(copy_id, id_)
        self.assertEqual(self.post("load", id=copy_id)["state"]["filters"]["forecast_statuses"], ["actual", "missing"])
        self.post("delete", id=id_)
        self.assertFalse(SavedFilter.objects.filter(pk=id_).exists())
        self.assertTrue(SavedFilter.objects.filter(pk=copy_id, owner=self.owner).exists())

    def test_private_idor_even_superuser_and_unknown_page(self):
        id_ = self.create()
        for user in (self.stranger, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).json()["views"], [])
            for act, payload in [("load", {}), ("duplicate", {"name":"stolen"}), ("rename", {"name":"changed"}), ("delete", {}), ("default", {"enabled":True}), ("share", {"recipients":[]})]:
                self.post(act, 404, id=id_, **payload)
        # factor_list became a registered page in Phase 6B-2. Access to
        # its catalog must not grant access to an order_list saved view.
        self.url = reverse("core:saved_filters", args=["factor_list"])
        for user in (self.owner, self.stranger, self.admin):
            self.client.force_login(user)
            catalog = self.client.get(self.url)
            self.assertEqual(catalog.status_code, 200)
            self.assertEqual(catalog.json()["views"], [])
            for act, payload in [("load", {}), ("duplicate", {"name": "cross-page"}),
                                 ("rename", {"name": "changed"}), ("delete", {}),
                                 ("default", {"enabled": True}), ("share", {"recipients": []})]:
                self.post(act, 404, id=id_, **payload)
        self.assertTrue(SavedFilter.objects.filter(pk=id_, owner=self.owner, page="order_list").exists())

        # An actually unregistered page must still fail closed.
        self.url = reverse("core:saved_filters", args=["unregistered_test_page"])
        for user in (self.owner, self.stranger, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.post("load", 403, id=id_)

    def test_explicit_share_read_only_duplicate_revoke_and_recent(self):
        id_ = self.create()
        self.post("share", id=id_, recipients=[self.peer.username])
        self.client.force_login(self.peer)
        data = self.client.get(self.url).json()
        self.assertEqual([x["id"] for x in data["views"]], [id_])
        self.assertFalse(data["views"][0]["owned"])
        self.assertEqual(data["views"][0]["recipients"], [])
        self.post("load", id=id_)
        self.assertEqual(self.client.get(self.url).json()["recent"], [id_])
        self.post("rename", 404, id=id_, name="Not mine")
        copy_id = self.post("duplicate", id=id_, name="My copy")["id"]
        self.client.force_login(self.owner)
        self.post("share", id=id_, recipients=[])
        self.client.force_login(self.peer)
        self.post("load", 404, id=id_)
        self.assertEqual(self.client.get(self.url).json()["recent"], [])
        self.assertTrue(SavedFilter.objects.filter(pk=copy_id, owner=self.peer).exists())

    def test_forbidden_payment_share_and_role_change(self):
        id_ = self.create(state=self.state({"payment_filter": "overdue"}))
        self.post("share", 400, id=id_, recipients=[self.sales.username])
        self.post("share", id=id_, recipients=[self.peer.username])
        self.peer.groups.set([self.sales_group])
        self.client.force_login(self.peer)
        self.assertEqual(self.client.get(self.url).json()["views"], [])
        self.post("load", 400, id=id_)
        self.client.force_login(self.owner)
        self.post("default", id=id_, enabled=True)
        self.owner.groups.set([self.sales_group])
        self.client.force_login(self.owner)
        data = self.client.get(self.url).json()
        self.assertFalse(data["views"][0]["valid"])
        self.assertIsNone(data["initial"]["state"])
        self.post("delete", id=id_)

    def test_default_unique_pin_favorite_and_database_constraint(self):
        first, second = self.create("One"), self.create("Two")
        self.post("default", id=first, enabled=True)
        self.post("favorite", id=first, enabled=True)
        self.post("pin", id=first, enabled=True)
        self.post("default", id=second, enabled=True)
        data = self.client.get(self.url).json()
        self.assertEqual(data["initial"]["id"], second)
        self.assertEqual(data["views"][0]["id"], first)
        self.assertEqual(sum(v["default"] for v in data["views"]), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            SavedFilter.objects.filter(pk=first).update(is_default=True)

    def test_remember_native_state_is_private_concrete_and_default_precedence(self):
        state = self.state({"forecast_from": "2026-12-01", "forecast_to": "2026-12-06"}, relative={"forecast":{"preset":"last7","calendar":"gregorian"}})
        self.post("remember", state=state)
        pref = SavedFilterPageState.objects.get(owner=self.owner, page="order_list")
        self.assertEqual(pref.state["relative"], {})
        self.assertEqual(pref.state["native"]["start"], 40)
        initial = self.client.get(self.url).json()["initial"]
        self.assertEqual(initial["source"], "last")
        self.assertEqual(initial["state"]["native"]["order"], [["order_number", "asc"]])
        id_ = self.create("Default")
        self.post("default", id=id_, enabled=True)
        self.assertEqual(self.client.get(self.url).json()["initial"]["source"], "default")
        self.client.force_login(self.peer)
        self.assertIsNone(self.client.get(self.url).json()["initial"]["state"])

    def test_relative_policy_recomputed_on_load_fixed_state_unchanged(self):
        state = self.state({"forecast_from":"2026-11-30","forecast_to":"2026-12-06"}, relative={"forecast":{"preset":"last7","calendar":"gregorian"}})
        id_ = self.create(state=state)
        with patch("core.saved_filters.portal_today", return_value=date(2026, 12, 10)):
            loaded = self.post("load", id=id_)["state"]
            self.assertEqual(loaded["filters"], {"forecast_from":"2026-12-04","forecast_to":"2026-12-10"})
        self.assertEqual(SavedFilter.objects.get(pk=id_).state["filters"]["forecast_from"], "2026-11-30")

    def test_invalid_json_state_native_and_schema(self):
        for filters in [{"payment_filter":"bad"}, {"forecast_statuses":["bogus"]}, {"q":"my_orders"}, {"unknown":"x"}, {"filter_type":"specific_expert"}, {"forecast_date_presence":"no_date","forecast_from":"2026-12-01"}]:
            self.post("create", 400, name="bad", state=self.state(filters))
        for native in [{"order":[["password","asc"]]}, {"order":[["payment","asc"]]}, {"columns":{"future_payments":"x"}}, {"length":999}, {"length":20,"start":5}]:
            self.post("create", 400, name="bad", state=self.state(native=native))
        self.post("create", 400, name="bad", state=self.state(relative={"forecast":{"preset":"last7","calendar":"gregorian"}}))
        id_ = self.create()
        SavedFilter.objects.filter(pk=id_).update(schema_version=99)
        self.assertFalse(self.client.get(self.url).json()["views"][0]["valid"])
        self.post("load", 400, id=id_)

    def test_csrf_authentication_and_http_method(self):
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(c.get(self.url).status_code, 403)
        c.force_login(self.owner)
        self.assertEqual(c.post(self.url, data=json.dumps({"version":1,"action":"delete","id":"1"}), content_type="application/json").status_code, 403)
        # The global CSRF middleware rejects unsafe methods before the view.
        self.assertEqual(c.put(self.url).status_code, 403)

        # Supply a real CSRF cookie/token pair to reach the HTTP method guard.
        from django.conf import settings
        from django.http import HttpRequest
        from django.middleware.csrf import get_token
        request = HttpRequest()
        token = get_token(request)
        c.cookies[settings.CSRF_COOKIE_NAME] = request.META["CSRF_COOKIE"]
        headers = {settings.CSRF_HEADER_NAME: token}
        method_response = c.put(self.url, **headers)
        self.assertEqual(method_response.status_code, 405)
        self.assertEqual(set(method_response["Allow"].split(", ")), {"GET", "POST"})
        self.assertEqual(c.post(
            self.url,
            data=json.dumps({"version": 1, "action": "remember", "state": self.state()}),
            content_type="application/json",
            **headers,
        ).status_code, 200)

    def test_generic_model_endpoints_cannot_read_or_mutate_saved_filters(self):
        id_ = self.create()
        self.client.force_login(self.stranger)
        for model in ("savedfilter", "SavedFilterPageState", "savedfilter_recipients"):
            response = self.client.get(reverse("core:export_excel"), {"app_label":"core", "model_name":model, "header":"id"})
            self.assertEqual(response.status_code, 403)
        response = self.client.get(reverse("core:select2.base.search", args=["core", "savedfilter", "state"]), {"q":id_})
        self.assertEqual(response.status_code, 403)
        response = self.client.post(reverse("core:delete"), data=json.dumps({"app_label":"core","model":"savedfilter","object_id":id_}), content_type="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertTrue(SavedFilter.objects.filter(pk=id_, owner=self.owner).exists())

    def test_no_public_reverse_accessor_and_no_null_bytes(self):
        self.assertFalse(hasattr(self.owner, "saved_filters"))
        self.assertFalse(hasattr(self.owner, "saved_filter_page_states"))
        self.assertFalse(hasattr(self.owner, "received_saved_filters"))
        self.post("create", 400, name="bad\x00name", state=self.state())
        self.post("create", 400, name="bad", state=self.state(native={"search":"bad\x00query"}))

    def test_initial_contains_last_concrete_even_with_default(self):
        state = self.state({"q":"active"})
        self.post("remember", state=state)
        id_ = self.create("Default")
        self.post("default", id=id_, enabled=True)
        data = self.client.get(self.url).json()["initial"]
        self.assertEqual(data["source"], "default")
        self.assertEqual(data["last"]["filters"], {"q":"active"})
        self.assertEqual(data["last"]["native"]["start"], 40)

    def test_generic_model_guard_preserves_other_models(self):
        from django.core.exceptions import PermissionDenied
        from core.saved_filter_guard import public_model, guard_saved_model_path
        from order.models import Order
        self.assertIs(public_model("order", "Order"), Order)
        self.assertIsNone(guard_saved_model_path(Order, "trade_user__username"))
        for model in ("core.SavedFilter", "core.SavedFilterPageState", "core.SavedFilter_recipients"):
            with self.assertRaises(PermissionDenied):
                public_model(model)

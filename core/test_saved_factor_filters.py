"""Phase 6B-2: invoice page-specific saved-state validation and persistence."""
import json
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from core.saved_filters import FACTOR_PAGE, native_columns, policy_user, validate_state


class SavedFactorFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner, cls.peer, cls.wh = User.objects.bulk_create([
            User(username="uf6b-save-owner"), User(username="uf6b-save-peer"),
            User(username="uf6b-save-wh"),
        ])
        sales = Group.objects.get_or_create(name="sales_user")[0]
        cls.owner.groups.add(sales)
        cls.peer.groups.add(sales)
        cls.wh.groups.add(Group.objects.get_or_create(name="wh_user")[0])

    def setUp(self):
        self.client.force_login(self.owner)
        self.url = reverse("core:saved_filters", args=[FACTOR_PAGE])

    def state(self):
        return {"filters": {"legacy_mode": "include_bazar", "reserved": "yes", "created_period": "month_jalali"},
                "native": {"search": "invoice", "order": [["id", "desc"]],
                           "length": 15, "start": 30, "columns": {"description": "ABC"}},
                "relative": {}}

    def post(self, action, status=200, **payload):
        response = self.client.post(self.url, json.dumps({"version": 1, "action": action, **payload}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, status, response.content[:500])
        return response.json()

    def test_mode_period_native_state_roundtrip_and_default(self):
        state = self.state()
        pk = self.post("create", name="Invoice", state=state)["id"]
        self.post("remember", state=state)
        self.post("default", id=pk, enabled=True)
        self.assertEqual(self.post("load", id=pk)["state"], state)
        initial = self.client.get(self.url).json()["initial"]
        self.assertEqual(initial["id"], pk)
        self.assertEqual(initial["last"], state)
        self.assertEqual(initial["state"], state)
        # A legacy-mode-only saved definition restores exactly that old mode.
        legacy = {"filters": {"legacy_mode": "active"}, "native": state["native"], "relative": {}}
        key = self.post("create", name="Active", state=legacy)["id"]
        self.assertEqual(self.post("load", id=key)["state"], legacy)

    def test_native_allowlist_and_page_sizes(self):
        columns = native_columns(policy_user(self.owner), FACTOR_PAGE)
        self.assertEqual(columns["id"]["wire_name"], "id")
        self.assertNotIn("pk", columns)
        self.assertNotIn("bulk_select", columns)
        for length in (15, 25, 50, -1):
            state = self.state()
            state["native"].update(length=length, start=0)
            self.assertEqual(validate_state(FACTOR_PAGE, self.owner, state)["native"]["length"], length)
        for changes in ({"length": 20}, {"order": [["pk", "desc"]]},
                        {"order": [["bulk_select", "asc"]]}, {"columns": {"bulk_select": "1"}},
                        {"columns": {"sale_type": "X"}}, {"columns": {"estimated_arrive_date": "2026"}}):
            state = self.state()
            state["native"].update(changes)
            self.post("create", 400, name="Invalid", state=state)
        with self.assertRaises(ValueError):
            validate_state("bazar_order_list", self.owner, self.state())

    def test_share_revalidation_and_page_isolation(self):
        pk = self.post("create", name="Invoice", state=self.state())["id"]
        self.post("share", 400, id=pk, recipients=[self.wh.username])
        self.post("share", id=pk, recipients=[self.peer.username])
        self.client.force_login(self.peer)
        self.assertEqual(self.post("load", id=pk)["state"], self.state())
        self.post("delete", 404, id=pk)
        self.assertEqual(self.client.get(reverse("core:saved_filters", args=["bazar_order_list"])).json()["views"], [])
        self.client.force_login(self.owner)
        self.post("share", id=pk, recipients=[])
        self.client.force_login(self.peer)
        self.post("load", 404, id=pk)

    def test_forbidden_modes_and_relative_conflict(self):
        for filters in ({"legacy_mode": "not_delivered_items"},
                        {"created_period": "today", "created_from": "2026-12-08"}):
            state = self.state()
            state["filters"] = filters
            self.post("create", 400, name="Invalid", state=state)
        self.client.force_login(self.wh)
        state = self.state()
        state["filters"] = {"reserved": "yes"}
        self.post("create", 400, name="Invalid", state=state)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 403)

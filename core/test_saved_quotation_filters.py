"""6C-2: quotation saved-view contract, isolated from other pages."""
import json
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from core.saved_filters import QUOTATION_PAGE, native_columns, policy_user, validate_state


class SavedQuotationFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner, cls.peer = User.objects.bulk_create([
            User(username="uf6c-save-owner"), User(username="uf6c-save-peer")])

    def setUp(self):
        self.client.force_login(self.owner)
        self.url = reverse("core:saved_filters", args=[QUOTATION_PAGE])

    def state(self):
        return {"filters": {"legacy_mode": "sales_user", "created_period": "month_jalali",
                            "expiration_period": "next7"},
                "native": {"search": "", "order": [["pk", "desc"]], "length": 6,
                           "start": 12, "columns": {"pk": "123"}}, "relative": {}}

    def post(self, action, status=200, **payload):
        response = self.client.post(self.url, json.dumps({"version": 1, "action": action, **payload}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, status, response.content[:500])
        return response.json()

    def test_symbolic_period_default_and_remember(self):
        state = self.state()
        pk = self.post("create", name="Quotation", state=state)["id"]
        self.post("remember", state=state)
        self.post("default", id=pk, enabled=True)
        self.assertEqual(self.post("load", id=pk)["state"], state)
        initial = self.client.get(self.url).json()["initial"]
        self.assertEqual(initial["state"], state)
        self.assertEqual(initial["last"], state)

    def test_native_visible_pk_and_page_sizes(self):
        cols = native_columns(policy_user(self.owner), QUOTATION_PAGE)
        self.assertEqual(cols["pk"]["wire_name"], "pk")
        for key in ("id", "bulk_select", "factor_create"):
            self.assertNotIn(key, cols)
        for length in (6, 10, 15, 50, -1):
            state = self.state()
            state["native"].update(length=length, start=0)
            self.assertEqual(validate_state(QUOTATION_PAGE, self.owner, state)["native"], state["native"])
        for bad in ({"length": 25}, {"order": [["id", "asc"]]}, {"columns": {"id": "1"}},
                    {"columns": {"bulk_select": "1"}}):
            state = self.state()
            state["native"].update(start=0, **bad)
            self.post("create", 400, name="Invalid", state=state)

    def test_shared_read_only_revoke(self):
        pk = self.post("create", name="Shared", state=self.state())["id"]
        self.post("share", id=pk, recipients=[self.peer.username])
        self.client.force_login(self.peer)
        self.assertEqual(self.post("load", id=pk)["state"], self.state())
        self.post("delete", 404, id=pk)
        self.client.force_login(self.owner)
        self.post("share", id=pk, recipients=[])
        self.client.force_login(self.peer)
        self.post("load", 404, id=pk)

    def test_hidden_mode_and_conflict_rejected(self):
        for filters in ({"legacy_mode": "pay"},
                        {"expiration_period": "next7", "expiration_to": "2026-12-08"},
                        {"expiration_presence": "no_expiration", "expiration_period": "next7"}):
            state = self.state()
            state["filters"] = filters
            self.post("create", 400, name="Invalid", state=state)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 403)


    def test_create_and_duplicate_return_visible_personal_catalog(self):
        # The client must be able to display a newly created view directly
        # from POST, without pinning it or loading a different page.
        state = self.state()
        result = self.post("create", name="My quotation", state=state)
        pk = result["id"]
        personal = next(view for view in result["views"] if view["id"] == pk)
        self.assertEqual(personal["name"], "My quotation")
        self.assertTrue(personal["owned"] and personal["valid"])
        self.assertFalse(personal["pinned"])
        duplicate = self.post("duplicate", id=pk, name="Personal copy")
        self.assertTrue(any(v["id"] == duplicate["id"] and v["owned"] and v["valid"]
                            for v in duplicate["views"]))
        self.assertEqual({v["id"] for v in self.client.get(self.url).json()["views"]},
                         {pk, duplicate["id"]})
        self.post("delete", id=pk)
        self.assertEqual([v["id"] for v in self.client.get(self.url).json()["views"]],
                         [duplicate["id"]])
        self.client.force_login(self.peer)
        self.assertEqual(self.client.get(self.url).json()["views"], [])

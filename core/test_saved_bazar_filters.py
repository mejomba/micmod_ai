"""6A-2a: page-specific persistence using the existing private saved-view API."""
import json
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from core.saved_filters import validate_state
from core.saved_filter_models import SavedFilterPageState


class SavedBazarFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner, cls.peer = get_user_model().objects.bulk_create([
            get_user_model()(username="saved-bazar-owner"),
            get_user_model()(username="saved-bazar-peer"),
        ])

    def setUp(self):
        self.client.force_login(self.owner)
        self.url = reverse("core:saved_filters", args=["bazar_order_list"])

    def state(self):
        return {"filters": {"completion": "closed", "purchase_coverage": "covered"},
                "native": {"search": "SKU", "order": [["pk", "desc"]],
                           "length": 25, "start": 50, "columns": {"item__part_number": "IC"}},
                "relative": {}}

    def post(self, action, status=200, **payload):
        response = self.client.post(self.url, json.dumps({"version": 1, "action": action, **payload}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def test_create_default_and_remember_native(self):
        state = self.state()
        pk = self.post("create", name="Market", state=state)["id"]
        self.post("remember", state=state)
        self.post("default", id=pk, enabled=True)
        data = self.client.get(self.url).json()
        self.assertEqual(data["initial"]["id"], pk)
        self.assertEqual(data["initial"]["last"]["native"]["length"], 25)
        self.assertEqual(data["initial"]["state"]["native"]["order"], [["id", "desc"]])
        self.assertEqual(SavedFilterPageState.objects.get(owner=self.owner,page="bazar_order_list").state["native"]["start"], 50)

    def test_page_specific_validation(self):
        for changes in ({"length":20}, {"columns":{"created_date":"2026"}},
                        {"columns":{"order_number":"X"}}, {"order":[["forecast_delay","asc"]]},
                        {"order":[["id","asc"],["pk","desc"]]}):
            state = self.state()
            state["native"].update(changes)
            self.post("create", 400, name="Invalid", state=state)
        state = self.state()
        state["relative"] = {"forecast":{"preset":"last7","calendar":"gregorian"}}
        self.post("create", 400, name="Invalid", state=state)
        state = self.state()
        state["filters"] = {"q":"all"}
        self.post("create", 400, name="Invalid", state=state)
        state = {"filters":{}, "native":{"length":25}, "relative":{}}
        with self.assertRaises(ValueError):
            validate_state("order_list", self.owner, state)

    def test_share_revoke_and_page_isolation(self):
        pk = self.post("create", name="Market", state=self.state())["id"]
        self.post("share", id=pk, recipients=[self.peer.username])
        other = reverse("core:saved_filters", args=["order_list"])
        self.assertEqual(self.client.get(other).json()["views"], [])
        self.client.force_login(self.peer)
        self.assertEqual(self.post("load", id=pk)["state"]["filters"]["completion"], "closed")
        self.post("delete", 404, id=pk)
        self.client.force_login(self.owner)
        self.post("share", id=pk, recipients=[])
        self.client.force_login(self.peer)
        self.post("load", 404, id=pk)

    def test_anonymous_access_denied(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_fixed_and_symbolic_creation_dates_roundtrip(self):
        for filters in ({"created_period": "month_jalali"},
                        {"created_from": "2026-12-01", "created_to": "2026-12-08"}):
            state = self.state()
            state["filters"].update(filters)
            pk = self.post("create", name=next(iter(filters)), state=state)["id"]
            self.assertEqual(self.post("load", id=pk)["state"]["filters"], state["filters"])
        state = self.state()
        state["filters"].update({"created_period": "today", "created_from": "2026-12-08"})
        self.post("create", 400, name="Conflict", state=state)


    def test_legacy_metadata_roundtrip_and_role_validation(self):
        state = self.state()
        state["filters"]["legacy_mode"] = "not_complete"
        pk = self.post("create", name="Legacy compatibility", state=state)["id"]
        self.assertEqual(self.post("load", id=pk)["state"]["filters"], state["filters"])
        state["filters"]["legacy_mode"] = "sales_admin"
        self.post("create", 400, name="Forbidden mode", state=state)


    def test_group_restricted_saved_mode_and_recipient_revalidation(self):
        from django.contrib.auth.models import Group
        sales_admin = Group.objects.get_or_create(name="sales_admin")[0]
        self.owner.groups.add(sales_admin)
        state = self.state()
        state["filters"]["legacy_mode"] = "sales_admin"
        pk = self.post("create", name="Manager compatibility", state=state)["id"]
        self.assertEqual(self.post("load", id=pk)["state"]["filters"]["legacy_mode"], "sales_admin")
        # A recipient without the exact group cannot receive this saved mode.
        self.post("share", 400, id=pk, recipients=[self.peer.username])
        self.peer.groups.add(sales_admin)
        self.post("share", id=pk, recipients=[self.peer.username])
        self.client.force_login(self.peer)
        self.assertEqual(self.post("load", id=pk)["state"]["filters"]["legacy_mode"], "sales_admin")
        self.peer.groups.remove(sales_admin)
        self.assertEqual(self.client.get(self.url).json()["views"], [])
        self.post("load", 400, id=pk)
        self.client.force_login(self.owner)
        self.owner.groups.remove(sales_admin)
        views = self.client.get(self.url).json()["views"]
        self.assertEqual(len(views), 1)
        self.assertFalse(views[0]["valid"])
        self.post("load", 400, id=pk)

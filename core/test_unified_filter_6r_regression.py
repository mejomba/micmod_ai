"""6R-6 cross-page regression. No browser or production database assumptions."""
import json
from types import SimpleNamespace
from unittest.mock import patch

from ajax_datatable.views import AjaxDatatableView
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.http import QueryDict
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import translation

from core import test_unified_filter_6r_reference as legacy
from core.saved_filters import native_columns, page_spec, policy_user, validate_filters
from factor.unified_factor_filters import factor_page, validate_request as validate_factor
from factor.views import FactorListDatatable
from micmod_base.unified_quotation_filters import quotation_page, validate_request as validate_quotation
from micmod_base.views import QuotationListDatatable
from order.unified_bazar_filters import bazar_page, apply_bazar_filters
from order.unified_order_filters import order_page, validate_order_request
from order.models import OrderBazar
from order.views import BazarOrderDataTableListView, OrderDataTableListView


class UnifiedFilterCrossPagePresentationTests(SimpleTestCase):
    def test_simple_table_column_contracts_match_pinned_reference(self):
        for role in ("sales", "trade", "mac", "bazar", "accounting", "office", "wh", "store", None):
            for admin in (False, True):
                for language in ("fa", "en"):
                    for old, new in (
                        (legacy.LegacyBazarColumns, BazarOrderDataTableListView),
                        (legacy.LegacyFactorColumns, FactorListDatatable),
                        (legacy.LegacyQuotationColumns, QuotationListDatatable),
                    ):
                        with self.subTest(role=role, admin=admin, language=language, page=new.__name__):
                            request = RequestFactory().get("/")
                            request.LANGUAGE_CODE = language
                            request.user = SimpleNamespace(base_group=role, is_superuser=admin)
                            before, after = old(), new()
                            before.setup(request)
                            after.setup(request)
                            with translation.override(language), patch.object(
                                AjaxDatatableView, "get_column_defs", lambda view, req: view.column_defs
                            ):
                                self.assertEqual(after.get_column_defs(request), before.get_column_defs(request))
                            # Earlier accepted Bazar typo correction des -> desc.
                            expected_order = [["id", "desc"]] if new is BazarOrderDataTableListView else before.initial_order
                            self.assertEqual(after.initial_order, expected_order)
                            for attr in ("length_menu", "search_values_separator", "render_row_details_template_name"):
                                self.assertEqual(getattr(after, attr), getattr(before, attr))

    def test_template_routes_and_markers_are_page_local(self):
        from django.template.loader import get_template
        from django.urls import resolve
        cases = (
            ("order/list.html", "uf_order_version", "order:order.list.datatable", OrderDataTableListView),
            ("order/bazar_list.html", "uf_bazar_version", "order:bazar.order.list.datatable", BazarOrderDataTableListView),
            ("factor/partial/list_datatable.html", "uf_factor_version", "factor:factor.list.datatable", FactorListDatatable),
            ("micmod-base/quotation/list_datatable.html", "uf_quotation_version", "micmod_base:quotation.list.datatable", QuotationListDatatable),
        )
        for template, marker, route, view in cases:
            with self.subTest(page=template):
                source = get_template(template).template.source
                self.assertIs(resolve(reverse(route)).func.view_class, view)
                for other in cases:
                    if other[1] != marker:
                        self.assertNotIn(other[1], source)
                # The main Order template delegates transport to its controller.
                if view is not OrderDataTableListView:
                    self.assertIn(marker, source)
                    self.assertIn(route, source)


class UnifiedFilterCrossPageIsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.bulk_create([User(username="uf6r-cross-sales")])[0]
        cls.user.groups.add(Group.objects.get_or_create(name="sales_user")[0])

    def test_schema_wire_and_saved_page_isolation(self):
        from core.unified_filters import FilterValidationError
        user = self.user
        specs = (
            (order_page(user), "q", "all"),
            (bazar_page(user), "purchase_coverage", "remaining"),
            (factor_page(user), "reserved", "yes"),
            (quotation_page(user), "expiration_presence", "has_expiration"),
        )
        self.assertEqual([spec.key for spec, _, _ in specs],
                         ["order_list", "bazar_order_list", "factor_list", "quotation_list"])
        for spec, key, value in specs:
            self.assertEqual(spec.validate(user, {key: value}), {key: value})
            for other, foreign_key, foreign_value in specs:
                if spec.key != other.key:
                    with self.subTest(page=spec.key, foreign=other.key):
                        with self.assertRaises(FilterValidationError):
                            spec.validate(user, {foreign_key: foreign_value})
        self.assertTrue(validate_order_request(user, QueryDict("uf_order_version=1&uf.reserved=yes")))
        result, errors = apply_bazar_filters(user, OrderBazar.objects.none(),
                                             QueryDict("uf_bazar_version=1&uf.reserved=yes"))
        self.assertTrue(errors)
        self.assertFalse(result.exists())
        for validate, query in (
            (validate_factor, "uf_factor_version=1&uf.purchase_coverage=remaining"),
            (validate_quotation, "uf_quotation_version=1&uf.reserved=yes"),
        ):
            with self.assertRaises(FilterValidationError):
                validate(user, QueryDict(query))
        policy = policy_user(user)
        for spec, key, value in specs:
            self.assertEqual(validate_filters(spec.key, policy, {key: value}), {key: value})
        with self.assertRaises(PermissionDenied):
            page_spec("unregistered_test_page", policy)

    def test_all_supported_saved_catalogs_are_mutually_isolated(self):
        self.client.force_login(self.user)
        states = {
            "order_list": {"q": "all"},
            "bazar_order_list": {"legacy_mode": "not_complete", "completion": "open"},
            "factor_list": {"legacy_mode": "active", "reserved": "yes"},
            "quotation_list": {"legacy_mode": "sales_user", "expiration_presence": "has_expiration"},
        }
        def post(page, action, **data):
            return self.client.post(reverse("core:saved_filters", args=[page]),
                                    json.dumps({"version": 1, "action": action, **data}),
                                    content_type="application/json")
        ids = {}
        for page, filters in states.items():
            state = {"filters": filters, "native": {}, "relative": {}}
            response = post(page, "create", name="Same name", state=state)
            self.assertEqual(response.status_code, 200, response.content[:500])
            ids[page] = response.json()["id"]
            self.assertEqual(post(page, "load", id=ids[page]).json()["state"]["filters"], filters)
        for page, pk in ids.items():
            catalog = self.client.get(reverse("core:saved_filters", args=[page]))
            self.assertEqual(catalog.status_code, 200)
            self.assertEqual([str(v["id"]) for v in catalog.json()["views"]], [str(pk)])
            for other, foreign_pk in ids.items():
                if page != other:
                    with self.subTest(page=page, foreign=other):
                        self.assertEqual(post(page, "load", id=foreign_pk).status_code, 404)
                        self.assertEqual(post(page, "delete", id=foreign_pk).status_code, 404)
        self.assertEqual(self.client.get(reverse("core:saved_filters", args=["unregistered_test_page"])).status_code, 403)

    def test_actual_initialize_wire_id_and_native_contracts(self):
        # Real DataTables initialize dispatch, no row rendering or middleware.
        # Saved allowlists are deliberately narrower than native search.
        user = self.user
        for page, view, route, visible_id in (
            ("order_list", OrderDataTableListView, "order:order.list.datatable", "pk"),
            ("bazar_order_list", BazarOrderDataTableListView, "order:bazar.order.list.datatable", "pk"),
            ("factor_list", FactorListDatatable, "factor:factor.list.datatable", "id"),
            ("quotation_list", QuotationListDatatable, "micmod_base:quotation.list.datatable", "pk"),
        ):
            with self.subTest(page=page):
                request = RequestFactory().post(reverse(route), {"action": "initialize"})
                request.user = user
                response = view.as_view()(request)
                self.assertEqual(response.status_code, 200)
                cols = json.loads(response.content)["columns"]
                by_name = {col["name"]: col for col in cols}
                self.assertEqual(len(by_name), len(cols))
                self.assertIn(visible_id, by_name)
                self.assertTrue(by_name[visible_id]["visible"])
                if page in ("factor_list", "quotation_list"):
                    hidden_id = "pk" if page == "factor_list" else "id"
                    self.assertIn(hidden_id, by_name)
                    self.assertFalse(by_name[hidden_id]["visible"])
                    self.assertFalse(by_name["bulk_select"]["searchable"])
                    self.assertFalse(by_name["bulk_select"]["orderable"])
                for name, col in native_columns(policy_user(user), page).items():
                    self.assertIn(col["wire_name"], by_name, name)
                    self.assertEqual(col["searchable"], by_name[col["wire_name"]]["searchable"], name)
                    self.assertEqual(col["orderable"], by_name[col["wire_name"]]["orderable"], name)

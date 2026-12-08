from types import SimpleNamespace
from django.http import QueryDict
from django.test import SimpleTestCase

from .order_list_access import visible_order_filters
from .unified_order_filters import LEGACY_Q, schema_for_order, validate_order_request


class UnifiedOrderFilterTests(SimpleTestCase):
    def user(self, role="sales", admin=False):
        return SimpleNamespace(base_group=role, is_superuser=admin, is_authenticated=True)

    def errors(self, query="", role="sales", admin=False):
        return validate_order_request(self.user(role, admin), QueryDict("uf_order_version=1&" + query))


    def test_initial_sort_directions_are_valid_for_saved_filters(self):
        from .views import OrderDataTableListView
        from core.saved_filters import validate_native
        view = OrderDataTableListView()
        self.assertEqual(view.initial_order, [["created_date", "desc"]])
        for role in ("sales", "trade", "mac", "bazar", "accounting"):
            with self.subTest(role=role):
                order = view.get_initial_order(SimpleNamespace(user=self.user(role)))
                expected = ([["pay_operator_date", "desc"], ["buy_operator_date", "desc"]]
                            if role == "mac" else [["created_date", "desc"]])
                self.assertEqual(order, expected)
                self.assertEqual(validate_native({"order": order})["order"], expected)

    def test_role_schema_and_quick_choices(self):
        for role in ("sales", "trade", "mac", "bazar", "accounting"):
            for admin in (False, True):
                user = self.user(role, admin)
                schema = schema_for_order(user)
                keys = {f["key"] for f in schema["fields"]}
                self.assertEqual(schema["quickChoices"], [k for k, _ in visible_order_filters(user)])
                self.assertEqual("payment_filter" in keys, admin or role == "trade")
                self.assertEqual("forecast_status" in keys, role != "bazar")

    def test_legacy_q_and_combined_filters(self):
        for mode in LEGACY_Q:
            self.assertEqual(self.errors("q=" + mode), {})
        self.assertEqual(self.errors("q=my_orders&filter_type=my_orders"), {})
        self.assertEqual(self.errors("q=active&filter_type=specific_expert&filter_value=7&forecast_status=missing&payment_filter=due_until&payment_end=2026-12-06", "trade"), {})

    def test_invalid_values_and_dependencies(self):
        cases = [
            ("q=unknown", "q"), ("q=active&q=all", "q"),
            ("filter_type=specific_expert", "filter_value"),
            ("filter_type=specific_expert&filter_value=-1", "filter_value"),
            ("filter_type=my_orders&filter_value=7", "filter_type"),
            ("forecast_from=2026-12-07&forecast_to=2026-12-06", "forecast_to"),
            ("forecast_from=2026-02-29", "forecast_from"),
            ("payment_filter=date_range&payment_end=2026-12-06", "payment_start"),
            ("payment_filter=overdue&payment_end=2026-12-06", "payment_end"),
            ("payment_filter=date_range&payment_start=2026-12-07&payment_end=2026-12-06", "payment_end"),
        ]
        for query, key in cases:
            with self.subTest(query=query):
                self.assertIn(key, self.errors(query, "trade"))

    def test_forbidden_fields_and_native_params(self):
        self.assertIn("payment_filter", self.errors("payment_filter=scheduled"))
        self.assertIn("forecast_status", self.errors("forecast_status=missing", "bazar"))
        self.assertEqual(self.errors("draw=2&start=0&length=20&search%5Bvalue%5D=abc&export_fields%5B%5D=sku"), {})
        self.assertIn("_", self.errors("uf.bad=1"))

    def test_legacy_and_version(self):
        user = self.user()
        self.assertEqual(validate_order_request(user, QueryDict("q=old_unknown")), {})
        self.assertIn("_", validate_order_request(user, QueryDict("uf_order_version=2")))
        self.assertIn("_", validate_order_request(user, QueryDict("uf_order_version=1&uf_order_version=1")))
        user.is_authenticated = False
        self.assertEqual(validate_order_request(user, QueryDict("uf_order_version=1")), {"_": "forbidden"})

    def test_pilot_template_role_visibility_and_unique_controls(self):
        from django.template.loader import render_to_string
        from django.test import RequestFactory
        from .order_list_access import can_view_order_payments
        for role, admin in [('trade', False), ('sales', False), ('sales', True), ('bazar', False)]:
            user = self.user(role, admin)
            request = RequestFactory().get('/order/list/')
            request.user = user
            html = render_to_string('order/partial/unified_order_filters.html', {
                'order_filter_schema': schema_for_order(user),
                'order_list_filters': visible_order_filters(user),
                'can_view_order_payments': can_view_order_payments(user),
            }, request=request)
            with self.subTest(role=role, admin=admin):
                self.assertEqual(html.count('id="uofApply"'), 1)
                self.assertEqual(html.count('id="order-filter-schema"'), 1)
                self.assertEqual(html.count('id="tradePaymentPanel"'), int(admin or role == 'trade'))
                self.assertEqual(html.count('id="forecast-status"'), int(role != 'bazar'))
                self.assertEqual(html.count('id="uofQuick"'), int(bool(visible_order_filters(user))))
                self.assertIn('value="تایید نهایی بازرگانی"', html)

    def test_pilot_uses_inline_non_modal_panel_and_new_payment_selector(self):
        from django.template.loader import render_to_string
        from django.test import RequestFactory
        user = self.user('trade')
        request = RequestFactory().get('/order/list/')
        request.user = user
        html = render_to_string('order/partial/unified_order_filters.html', {
            'order_filter_schema': schema_for_order(user),
            'order_list_filters': visible_order_filters(user),
            'can_view_order_payments': True,
        }, request=request)
        self.assertIn('aria-controls="uofPanel"', html)
        self.assertIn('id="uofPanel" class="uof-panel" role="region"', html)
        self.assertNotIn('uofBackdrop', html)
        self.assertNotIn('aria-modal=', html)
        self.assertNotIn('data-payment-mode=', html)
        self.assertNotIn('id="tradePaymentApply"', html)
        self.assertEqual(html.count('id="uofPaymentMode"'), 1)
        for key in ('scheduled', 'overdue', 'today', 'due_until', 'date_range'):
            self.assertIn('value="' + key + '"', html)
        for field in ('tradePaymentStart', 'tradePaymentEnd', 'tradePaymentStartJalali',
                      'tradePaymentEndJalali', 'tradePaymentFilterError'):
            self.assertEqual(html.count('id="' + field + '"'), 1)

    def test_expert_is_discoverable_and_searchable_in_every_role(self):
        from django.template.loader import render_to_string
        from django.test import RequestFactory
        for role, admin in [('trade', False), ('sales', False), ('bazar', False), ('mac', True)]:
            user = self.user(role, admin)
            request = RequestFactory().get('/order/list/')
            request.user = user
            html = render_to_string('order/partial/unified_order_filters.html', {
                'order_filter_schema': schema_for_order(user),
                'order_list_filters': visible_order_filters(user),
                'can_view_order_payments': admin or role == 'trade',
            }, request=request)
            with self.subTest(role=role, admin=admin):
                for field in ('uofExpertMode', 'uofExpertSearch',
                              'expertSelect', 'stageSelect', 'uofExpertStatus', 'uofExpertRetry'):
                    self.assertEqual(html.count('id="' + field + '"'), 1)
                self.assertNotIn('id="uofExpertShortcut"', html)
                self.assertNotIn('id="filterType"', html)
                self.assertNotIn('name="uof-expert-mode"', html)
                panel = html.split('id="uofPanel"', 1)[1]
                self.assertIn('<select id="uofExpertMode" data-uof-field="filter_type"', panel)
                expert_mode = panel.split('id="uofExpertMode"', 1)[1].split('</select>', 1)[0]
                for mode in ('', 'my_orders', 'specific_expert'):
                    self.assertIn('<option value="' + mode + '"', expert_mode)
                self.assertIn('data-uof-field="filter_value"', html)
                self.assertIn('data-uof-field="filter_stage"', html)
                self.assertNotIn('form-select-sm', html)

    def test_phase3_multichoice_validation_and_role_scope(self):
        for query in (
            "forecast_statuses=estimated&forecast_statuses=missing",
            "forecast_statuses%5B%5D=actual&forecast_statuses%5B%5D=missing",
            "forecast_date_presence=has_date&forecast_from=2026-12-01",
        ):
            self.assertEqual(self.errors(query, "trade"), {})
        for query, key in (
            ("forecast_statuses=bogus", "forecast_statuses"),
            ("forecast_status=actual&forecast_statuses=estimated", "forecast_statuses"),
            ("forecast_statuses=actual&forecast_statuses%5B%5D=estimated", "forecast_statuses"),
            ("forecast_date_presence=no_date&forecast_to=2026-12-06", "forecast_date_presence"),
            ("forecast_date_presence=bogus", "forecast_date_presence"),
        ):
            self.assertIn(key, self.errors(query, "trade"))
        for query, key in (
            ("forecast_statuses=actual", "forecast_statuses"),
            ("forecast_date_presence=has_date", "forecast_date_presence"),
        ):
            self.assertIn(key, self.errors(query, "bazar"))

    def test_phase3_date_and_multi_controls_respect_role(self):
        from django.template.loader import render_to_string
        from django.test import RequestFactory
        for role in ("trade", "sales", "bazar"):
            user = self.user(role)
            request = RequestFactory().get("/order/list/")
            request.user = user
            html = render_to_string("order/partial/unified_order_filters.html", {
                "order_filter_schema": schema_for_order(user),
                "order_list_filters": visible_order_filters(user),
                "can_view_order_payments": role == "trade",
            }, request=request)
            for id_ in ("uofForecastMulti", "uofForecastPresence", "uofForecastPreset", "forecast-fromJalali", "forecast-toJalali"):
                self.assertEqual(html.count('id="' + id_ + '"'), int(role != "bazar"))
            self.assertEqual(html.count('id="uofPaymentPreset"'), int(role == "trade"))

    def test_phase5c_facet_controls_follow_role_visibility(self):
        from django.template.loader import render_to_string
        from django.test import RequestFactory
        from django.urls import reverse
        from .order_list_access import can_view_order_payments
        for role, admin in (("trade", False), ("sales", False), ("bazar", False),
                            ("mac", True), ("sales", True)):
            user = self.user(role, admin)
            request = RequestFactory().get("/order/list/")
            request.user = user
            html = render_to_string("order/partial/unified_order_filters.html", {
                "order_filter_schema": schema_for_order(user),
                "order_list_filters": visible_order_filters(user),
                "can_view_order_payments": can_view_order_payments(user),
            }, request=request)
            with self.subTest(role=role, admin=admin):
                self.assertIn('data-facets-url="' + reverse("order:order.list.facets") + '"', html)
                self.assertEqual(html.count('id="uofFacetStatus"'), 1)
                self.assertEqual(html.count('id="uofFacetRetry"'), 1)
                self.assertEqual(html.count('id="uofFacetRefresh"'), 1)
                self.assertEqual(html.count('id="uofFacetTimestamp"'), 1)
                self.assertEqual(html.count('id="uofPaymentFacetActions"'), int(admin or role == "trade"))
                for mode in ("scheduled", "overdue", "today"):
                    self.assertEqual(html.count('data-uof-payment-facet="' + mode + '"'),
                                     int(admin or role == "trade"))

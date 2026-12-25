"""Regression tests for the actual HTTP status of portal error pages."""
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase

from _keenthemes.views import SystemView
from _keenthemes.urls import handler404, handler500


class SystemErrorStatusTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get('/missing/')

    def test_configured_not_found_handler_returns_http_404(self):
        # Isolate response construction from the Metronic layout; the
        # milestone-history Client tests exercise the full rendered page.
        with patch.object(SystemView, 'get_context_data', return_value={}):
            response = handler404(self.request, exception=Exception('missing'))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.template_name, ['pages/system/not-found.html'])

    def test_configured_server_error_handler_returns_http_500(self):
        with patch.object(SystemView, 'get_context_data', return_value={}):
            response = handler500(self.request)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.template_name, ['pages/system/error.html'])

    def test_unconfigured_system_view_keeps_default_status(self):
        with patch.object(SystemView, 'get_context_data', return_value={}):
            response = SystemView.as_view()(self.request)
        self.assertEqual(response.status_code, 200)

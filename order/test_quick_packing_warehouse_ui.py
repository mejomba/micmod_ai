"""Warehouse Packing presentation, input defaults, and submission lock regressions."""
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class QuickPackingWarehouseUiTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.html = (
            Path(settings.BASE_DIR) / 'order/templates/order/packing/quick_packing_create.html'
        ).read_text(encoding='utf-8')

    def test_warehouse_header_shows_readonly_logistics_and_separate_finance(self):
        self.assertIn('<div class="packing-meta-grid pk-warehouse-meta-grid"', self.html)
        warehouse_header = self.html.split('class="packing-meta-grid pk-warehouse-meta-grid"', 1)[1]
        warehouse_header = warehouse_header.split('{% else %}', 1)[0]

        # Viewer-only logistics stay in the header; target currency moved
        # into the separate permission-gated financial section.
        viewer_condition = '{% if is_read_only_view and not is_warehouse_stage %}'
        self.assertIn(viewer_condition, warehouse_header)
        before_viewer, rest = warehouse_header.split(viewer_condition, 1)
        viewer_only, after_viewer = rest.split('{% endif %}', 1)
        warehouse_only = before_viewer + after_viewer

        fields = [
            'packing_number_label', 'packing_shipment_type_label',
            'packing_bl_number_label', 'packing_bl_date',
            'packing_transportation_company', 'packing_header_description_label',
        ]
        for key in fields:
            with self.subTest(key=key):
                self.assertIn('data-key="' + key + '"', warehouse_only)

        viewer_keys = (
            'packing_origin', 'packing_destination',
            'packing_estimated_start_shipping_date',
            'packing_estimated_arrive_central_wh_date',
        )
        for key in viewer_keys:
            with self.subTest(viewer_key=key):
                self.assertIn('data-key="' + key + '"', viewer_only)
                self.assertNotIn('data-key="' + key + '"', warehouse_only)

        self.assertNotIn('data-key="currency"', warehouse_header)
        # Locate the explicit permission gate immediately before the FX section.
        self.assertRegex(self.html, r'{% if can_view_prices %}\s*<section id="pk-currency-fx"')
        fx = self.html.split('<section id="pk-currency-fx"', 1)[1].split('</section>', 1)[0]
        self.assertIn('data-key="packing_currency_label"', fx)
        self.assertIn('packing_object.currency', fx)
        self.assertNotIn('<input', warehouse_header)
        self.assertNotIn('<textarea', warehouse_header)
        self.assertNotIn('<select', warehouse_header)
        self.assertIn('iter_packing_document_groups', self.html)

    def test_warehouse_dates_default_to_jalali_and_can_be_switched(self):
        self.assertIn("const initialCalendar = isWarehouseStage ? 'jalali' : savedCalendar;", self.html)
        self.assertIn('data-packing-readonly-date="{{ packing_object.bl_date|date:', self.html)
        self.assertIn("fa-IR-u-ca-persian-nu-latn", self.html)
        self.assertIn('updatePackingReadonlyHeaderDates(root);', self.html)
        self.assertIn('updatePackingReadonlyHeaderDates(document);', self.html)

    def test_warehouse_editor_has_received_damaged_and_destination_fields(self):
        markup = self.html.split('<div class="pk-row-editor-fields">', 1)[1]
        warehouse = markup.split('{% if not is_warehouse_stage or is_superuser %}', 1)[0]
        self.assertIn('name="existing-{{ packing_item.pk }}-wh_receipt_quantity"', warehouse)
        self.assertIn('name="existing-{{ packing_item.pk }}-ruined_quantity"', warehouse)
        self.assertIn('name="existing-{{ packing_item.pk }}-wh_destination"', warehouse)
        self.assertNotIn('name="existing-{{ packing_item.pk }}-quantity"', warehouse)
        self.assertIn("packing_item.wh_receipt_quantity|default_if_none:''", warehouse)

    def test_warehouse_opens_all_editors_by_default(self):
        self.assertIn('if (isWarehouseStage) {', self.html)
        self.assertIn("document.querySelectorAll('.pk-row-edit-button').forEach", self.html)
        self.assertIn("editor.hidden = false;", self.html)
        self.assertIn("field.disabled = false;", self.html)

    def test_warehouse_non_superuser_still_has_receipt_fields(self):
        self.assertIn('{% if is_warehouse_stage or is_superuser %}', self.html)
        self.assertIn('{% if not is_warehouse_stage or is_superuser %}', self.html)

    def test_double_click_protection_covers_save_and_workflow(self):
        self.assertIn('let packingRequestPending = false;', self.html)
        self.assertIn('if (packingRequestPending) return;', self.html)
        self.assertIn('setPackingRequestPending(true);', self.html)
        self.assertIn('setPackingRequestPending(false);', self.html)

    def test_warehouse_header_is_immutable_even_if_posted(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from order.views import QuickPackingView

        view = QuickPackingView()
        view.request = SimpleNamespace(user=Mock(is_superuser=False))
        view._workflow_constraint = Mock(return_value={
            'form_state': 8,
            'wf_access': True,
            'form_constraint': [{} for _ in range(10)],
        })
        view._is_warehouse_stage = Mock(return_value=True)
        with patch.object(view, 'form_class') as form_class:
            view._build_form(
                packing_obj=Mock(),
                data={
                    'packing_number': 'TAMPERED',
                    'shipment_type': 'air',
                    'bl_number': 'TAMPERED',
                    'bl_date': '2026-10-27',
                    'transportation_company': 'TAMPERED',
                    'description': 'TAMPERED',
                },
            )

        passed = form_class.call_args.kwargs
        for name in (
            'packing_number', 'shipment_type', 'bl_number', 'bl_date',
            'transportation_company', 'description',
            'currency', 'origin', 'destination',
        ):
            with self.subTest(name=name):
                self.assertNotIn(name, passed['allowed_fields'])
                self.assertNotIn(name, passed['only_show'])
        self.assertIn('file_1', passed['allowed_fields'])

    def test_superuser_has_union_of_all_safe_header_fields(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from order.views import QuickPackingView
        from order.forms import PackingSafeForm

        view = QuickPackingView()
        view.request = SimpleNamespace(user=Mock(is_superuser=True))
        view._workflow_constraint = Mock(return_value={
            'form_state': 8, 'wf_access': True,
            'form_constraint': [{'read': ['__all__']} for _ in range(10)],
        })
        view._is_warehouse_stage = Mock(return_value=True)
        with patch.object(view, 'form_class') as form_class:
            view._build_form(packing_obj=Mock())
        kwargs = form_class.call_args.kwargs
        expected = set(PackingSafeForm.field_layout) | {
            'file_' + str(i) for i in range(1, 12)
        } | {'currency_exchange_rates'}
        self.assertEqual(set(kwargs['allowed_fields']), expected)
        self.assertEqual(kwargs['only_show'], [])

    def test_legacy_header_wh_destination_not_in_superuser_form(self):
        # The legacy model field has obsolete (2, 3) choices, but actual
        # destination options come from Packing.sepidar_wh_map.
        from order.forms import PackingSafeForm
        self.assertNotIn('wh_destination', PackingSafeForm.field_layout)
        self.assertIn('name="warehouse_destination"', self.html)
        self.assertIn('name="existing-{{ packing_item.pk }}-wh_destination"', self.html)

    def test_superuser_header_and_receipt_fields_are_rendered(self):
        self.assertIn(
            '{% if is_read_only_view or is_warehouse_stage and not is_superuser %}',
            self.html,
        )
        self.assertIn(
            '{% else %}\n                                    <div class="packing-meta-grid">',
            self.html,
        )
        self.assertIn('{% if is_superuser %}', self.html)
        self.assertIn('form form.departure_date form.arrival_date', self.html)
        self.assertIn('name="existing-{{ packing_item.pk }}-wh_receipt_quantity"', self.html)

    def test_warehouse_destination_bulk_and_per_item_controls_exist(self):
        self.assertIn('id="pk-warehouse-bulk-destination"', self.html)
        self.assertIn('name="warehouse_destination"', self.html)
        self.assertIn('pk-item-warehouse-destination', self.html)
        self.assertIn('bulkWarehouseDestination?.addEventListener', self.html)
        self.assertIn('warehouse_options', self.html)

    def test_only_three_packing_destinations_are_allowed(self):
        from order.models import Order, Packing
        from order.views import QuickPackingView

        self.assertEqual(
            QuickPackingView._warehouse_choices(),
            [('2', 'انبار مرکزی'), ('73', 'انبار رسالت'),
             ('42', 'انبار کالای معیوب')],
        )
        self.assertIn(5, Order.sepidar_wh_map)  # unchanged main warehouse catalog
        for value in ('2', '73', '42'):
            self.assertEqual(QuickPackingView._parse_wh_destination(value), value)
        for value in ('5', '91', '999999'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                QuickPackingView._parse_wh_destination(value)
        self.assertEqual(set(Packing.sepidar_wh_map), {2, 73, 42})

    def test_sepidar_send_requires_valid_saved_warehouse_rows(self):
        self.assertIn('id="pk-central-receipt-guidance"', self.html)
        self.assertIn('id="pk-sepidar-send"', self.html)
        self.assertIn('function warehouseRowsReady()', self.html)
        self.assertIn('button.disabled = !ready || packingRequestPending', self.html)
        self.assertIn('guidance.hidden = ready;', self.html)
        self.assertIn('packing_received_quantity_help', self.html)
        self.assertIn('packing_damaged_quantity_help', self.html)


"""Shared sales-editor historical RMB presentation and regression tests."""
import json
import re
from copy import deepcopy
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django import forms
from django.template.loader import render_to_string
from django.test import SimpleTestCase

from factor.sale_conditions import normalize_sale_conditions
from factor.templatetags.sale_rmb_tags import sale_document_rmb_rate
from inquiry.historical_rmb import HistoricalRMBRate

DAY = date(2026, 11, 30)
EDITOR = 'factor/partial/sale_conditions_editor.html'
LOOKUP = 'factor.templatetags.sale_rmb_tags.document_rmb_rate'
ROOT = Path(__file__).resolve().parents[1]
CONDITIONS = [
    {'type': 'cash', 'amount': '0.6', 'is_system': True, 'input_mode': 'amount',
     'payment_amount': '600', 'percentage': '60', 'input_value': '600',
     'base_total': '1000', 'Check Collection Date': None, 'Receipt Date': None},
    {'type': 'check', 'amount': '0.4', 'input_mode': 'amount', 'payment_amount': '400',
     'percentage': '40', 'input_value': '400',
     'Check Collection Date': '2026-11-30 00:00:00+00',
     'Receipt Date': '2026-12-10 00:00:00+00'},
]


class EditorForm(forms.Form):
    sale_type_multi_condition = forms.JSONField(required=False, widget=forms.HiddenInput)
    sale_type = forms.ChoiceField(choices=[('1', 'Cash'), ('53', 'چندشرطی')], required=False)


class SaleDocumentRMBRenderTests(SimpleTestCase):
    def make_form(self, *, sale_type_id=53, read_only=False, pk=7, include_sale_type=True):
        data = deepcopy(CONDITIONS)
        form = EditorForm(initial={'sale_type_multi_condition': data, 'sale_type': sale_type_id})
        form.instance = SimpleNamespace(pk=pk, sale_type_id=sale_type_id,
                                        created_date=DAY if pk else None,
                                        sale_type_multi_condition=data)
        if read_only:
            for field in form.fields.values():
                field.disabled = True
        if not include_sale_type:
            form.fields.pop('sale_type')
        return form

    def render(self, form, result, document_type='factor'):
        with patch(LOOKUP, return_value=result) as lookup:
            html = render_to_string(EDITOR, {'form': form, 'sac_document_type': document_type})
            lookup.assert_called_once_with(form.instance)
        return html

    def test_factor_and_quotation_editable_and_read_only(self):
        for kind in ('factor', 'quotation'):
            for readonly in (True, False):
                with self.subTest(kind=kind, readonly=readonly):
                    form = self.make_form(read_only=readonly)
                    html = self.render(form, HistoricalRMBRate(DAY, DAY, Decimal('185000.1234'), 'available'), kind)
                    self.assertIn('data-rmb-status="available"', html)
                    self.assertIn('185,000.1234', html)
                    self.assertIn('sac_rmb_' + kind + '_date', html)
                    self.assertIn('1405/09/09', html)
                    self.assertIn('2026/11/30', html)
                    self.assertLess(html.index('class="sac-rmb-strip"'), html.index('</summary>'))
                    self.assertLess(html.index('</summary>'), html.index('id="sac-system-row"'))
                    self.assertEqual(html.count('class="sac-rmb-strip"'), 1)
                    self.assertNotIn(' open', html[html.index('<details'):html.index('>', html.index('<details'))])
                    # The payment summary's innerHTML is replaced by the
                    # existing JS. The RMB strip must be its sibling.
                    self.assertLess(html.index('</div>', html.index('id="sac-collapsed-summary"')),
                                    html.index('class="sac-rmb-strip"'))
                    self.assertIn('data-editable="' + ('0' if readonly else '1') + '"', html)
                    # Verify the original hidden payload remains the same.
                    payload = re.search(r'<script id="sac-initial-data" type="application/json">(.*?)</script>', html, re.S)
                    self.assertIsNotNone(payload)
                    parsed = json.loads(payload.group(1))
                    if isinstance(parsed, str):
                        parsed = json.loads(parsed)
                    self.assertEqual(parsed, CONDITIONS)
                    self.assertEqual(form.instance.sale_type_multi_condition, CONDITIONS)

    def test_original_timestamp_survives_legacy_view_formatting(self):
        form = self.make_form()
        form.instance.created_date = '05/09/09-12:00'
        result = HistoricalRMBRate(DAY, DAY, Decimal('185000'), 'available')
        with patch(LOOKUP, return_value=result) as lookup:
            html = render_to_string(EDITOR, {'form': form, 'sac_document_type': 'quotation',
                                             'sac_created_date': DAY})
            lookup.assert_called_once_with(form.instance, created_date=DAY)
        self.assertIn('185,000', html)
        self.assertEqual(form.instance.created_date, '05/09/09-12:00')

    def test_fallback_keeps_both_dates_and_no_editable_controls(self):
        rate = HistoricalRMBRate(DAY, date(2026, 11, 28), Decimal('182000'), 'fallback')
        form = self.make_form()
        with patch(LOOKUP, return_value=rate):
            context = sale_document_rmb_rate(form)
        self.assertEqual(context['rate_text'], '182,000')
        self.assertEqual(context['recorded']['en'], '2026/11/28')
        html = render_to_string('factor/partial/sale_document_rmb_rate.html', context)
        self.assertIn('sac_rmb_fallback', html)
        self.assertIn('2026/11/28', html)
        self.assertIn('2026/11/30', html)
        self.assertNotRegex(html, r'<(?:input|select|button)\b')

    def test_all_missing_statuses_never_show_zero_as_rate(self):
        for status in ('pending', 'unavailable', 'missing_date', 'error'):
            with self.subTest(status=status):
                html = self.render(self.make_form(), HistoricalRMBRate(
                    requested_date=DAY if status != 'missing_date' else None, status=status))
                self.assertIn('data-rmb-status="' + status + '"', html)
                self.assertIn('data-key="sac_rmb_' + status + '"', html)
                self.assertNotIn('class="sac-rmb-number"', html)

    def test_unsaved_switch_to_multi_has_rate_ready(self):
        form = self.make_form(sale_type_id=1, pk=None)
        result = HistoricalRMBRate(DAY, DAY, Decimal('100'), 'available', is_provisional=True)
        html = self.render(form, result)
        self.assertIn('data-initial-multi="0"', html)
        self.assertIn('data-rmb-provisional="1"', html)
        self.assertIn('data-key="sac_rmb_provisional"', html)

    def test_readonly_alternate_multi_condition_id_keeps_rate(self):
        # The existing JS recognizes the selected Persian title even when
        # the select is disabled and the ID differs from 53.
        form = self.make_form(sale_type_id=99, read_only=True)
        form.fields['sale_type'].choices = [('99', 'چندشرطی')]
        result = HistoricalRMBRate(DAY, DAY, Decimal('100'), 'available')
        html = self.render(form, result)
        self.assertIn('data-rmb-status="available"', html)
        self.assertLess(html.index('class="sac-rmb-strip"'), html.index('</summary>'))

    def test_read_only_non_multi_without_sale_type_edit_does_not_query(self):
        form = self.make_form(sale_type_id=1, read_only=True, include_sale_type=False)
        with patch(LOOKUP) as lookup:
            html = render_to_string(EDITOR, {'form': form})
        lookup.assert_not_called()
        self.assertNotIn('class="sac-rmb-strip"', html)

    def test_presentation_error_preserves_editor(self):
        form = self.make_form()
        with patch(LOOKUP, side_effect=ValueError('example failure')), self.assertLogs(
                'factor.templatetags.sale_rmb_tags', level='ERROR'):
            html = render_to_string(EDITOR, {'form': form})
        self.assertIn('data-rmb-status="error"', html)
        self.assertIn('id="sac-system-row"', html)
        self.assertIn('id="sac-initial-data"', html)

    def test_existing_condition_validation_and_amounts_unchanged(self):
        terms = deepcopy(CONDITIONS)
        normalized = normalize_sale_conditions(terms)
        self.assertEqual(normalized, CONDITIONS)
        self.assertEqual(terms, CONDITIONS)

    def test_translation_keys_and_existing_document_includes(self):
        template = (ROOT / 'factor/templates/factor/partial/sale_document_rmb_rate.html').read_text(encoding='utf-8')
        keys = set(re.findall(r'data-key="(sac_rmb_[^"]+)"', template))
        self.assertEqual(len(keys), 11)
        for language in ('fa', 'en'):
            dictionary = json.loads((ROOT / ('assets/lang/' + language + '.json')).read_text(encoding='utf-8'))
            self.assertTrue(all(dictionary.get(key) for key in keys))
        for path in ('factor/templates/factor/factor.html',
                     'micmod_base/templates/micmod-base/quotation/view.html'):
            self.assertIn(EDITOR, (ROOT / path).read_text(encoding='utf-8'))


    def test_legacy_factor_conditions_above_item_headers_without_ajax_duplicate(self):
        templates = ROOT / 'factor/templates/factor'
        parent = (templates / 'factor.html').read_text(encoding='utf-8')
        include = "{% include 'factor/partial/sale_conditions_editor.html' %}"
        # Saved factor paths delegate to the respective item template. The
        # quotation-selection path retains its own single persistent editor,
        # outside the AJAX replacement container.
        self.assertEqual(parent.count(include), 1)
        self.assertEqual(parent.count("sac_inline=True"), 3)
        self.assertLess(parent.index("id_select_quotation_for_factor"), parent.index(include))
        self.assertLess(parent.index(include), parent.index('id="ajax_quotation_items"'))
        self.assertIn("{% include 'factor/factor_item.html' with form_s=form_s quotation=quotation sac_inline=True %}", parent)
        self.assertIn("{% include 'factor/wh_factor_items.html' with form_s=form_s quotation=quotation sac_inline=True %}", parent)
        for name in ('factor_item.html', 'wh_factor_items.html'):
            with self.subTest(template=name):
                source = (templates / name).read_text(encoding='utf-8')
                self.assertEqual(source.count(include), 1)
                self.assertRegex(source, r"\{% if sac_inline %\}\s*" + re.escape(include) + r"\s*\{% endif %\}")
                self.assertLess(source.index('id="factor-header"'), source.index(include))
                self.assertLess(source.index(include), source.index('<!-- items header -->'))
                self.assertLess(source.index('<!-- items header -->'), source.index('id="sortable-container"'))

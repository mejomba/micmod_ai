"""HOTFIX-001: quotation import and the safe Factor form boundary."""
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.http import Http404
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from extra_data.models import Customer
from micmod_base.base import Currency
from micmod_base.models import Month, Quotation, SaleType
from .forms import FactorEditForm, FactorModelForm
from .models import Factor, FactorItem, FactorItemSupplyLocation
from .views import SafeFactorView, prefactor_json


class ImportTests(SimpleTestCase):
    def payload(self, official, description='HF', payment_method='6,2 Month'):
        row = NS(pk=8, goods_code_fk=NS(pk=9, part_number='HF'), quantity=2,
                 final_price=1000, discount_per_item=50)
        quotation = NS(pk=1, payment_method=payment_method, description=description,
                       is_official=official, self_discount=5,
                       customer_party_id=NS(sepidar_party_id=7), currency_ref=NS(pk=1),
                       sale_type=NS(pk=53), sale_type_multi_condition=[{'type': 'cash'}],
                       quotation=NS(all=lambda: [row]))
        request = RequestFactory().get('/factor/prefactor/1/json/')
        request.user = NS(is_authenticated=True)
        with patch.object(Quotation.objects, 'get_access_object'), patch(
                'factor.views.get_object_or_404', return_value=quotation):
            return json.loads(prefactor_json(request, 1).content)

    def test_official(self):
        self.assertIs(self.payload(True).get('is_official'), True)

    def test_unofficial(self):
        self.assertIs(self.payload(False).get('is_official'), False)

    def test_empty_description(self):
        for value in (None, ''):
            self.assertEqual(self.payload(False, value)['description'], '')

    def test_pricing_choice_json(self):
        for value in ('0,Cash', '3,1 Month', '6,2 Month', '9,3 Month', '12,4 Month', '', None):
            with self.subTest(value=value):
                self.assertEqual(self.payload(True, payment_method=value)['payment_method'], value or '')

    def test_other_fields(self):
        data = self.payload(True)
        self.assertEqual(data['rows'], [dict(goods_id=9, part_number_show='HF',
                                             quantity=2, price=1000, discount_per_item=50, qi=8)])
        self.assertEqual(data['sale_type_multi_condition'], [{'type': 'cash'}])
        self.assertEqual([data[k] for k in ('customer_party_id', 'currency_ref',
                         'sale_type', 'description', 'self_discount')], [7, 1, 53, 'HF', 5])

    def test_anonymous_redirect(self):
        request = RequestFactory().get('/factor/prefactor/1/json/', HTTP_HOST='localhost')
        request.user = NS(is_authenticated=False)
        self.assertEqual(prefactor_json(request, 1).status_code, 302)

    def test_detail_and_fallback_create_links(self):
        template = Path(__file__).resolve().parents[1] / 'micmod_base/templates/micmod-base/quotation/view.html'
        html = template.read_text()
        link = '''href="{% url 'factor:safe.factor.view' %}?q_id={{ form.instance.pk }}" target="_blank"'''
        self.assertEqual(html.count(link), 2)
        self.assertIn("{% url 'factor:factor.view' factor.pk %}", html)

    def test_datatable_create_links(self):
        from micmod_base.views import QuotationListDatatable

        for pk in (8301, 8302):
            row = {}
            source = MagicMock(pk=pk, id=pk, last_work_flow=None, customer_party_id=None, cancel=False)
            with patch('micmod_base.views.render_quotation_inquiry_timing'), patch('micmod_base.views.to_jalali_date'):
                QuotationListDatatable().customize_row(row, source)
            self.assertIn(f'href="/factor/view/safe/?q_id={pk}" target="_blank"', row['factor_create'])
            self.assertIn('ki-plus-circle', row['factor_create'])

    def test_no_role(self):
        view = SafeFactorView()
        view.request = NS(user=NS(get_all_permissions=lambda: set()))
        with self.assertRaises(PermissionDenied):
            view._get_factor_allowed_fields()


class FactorSaveTests(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(title='HF001', sepidar_party_id=77)

        self.currency = Currency.objects.create(title='HF', title_en='HF')
        self.sale = SaleType.objects.create(number=1, title='HF', currency=self.currency,
                                            month=Month.objects.create(title='HF'))

    def save_form(self, checked, quotation=None, description="", payment_method=None, **kwargs):
        data = {'description': description, 'customer_party_id': '77', 'sale_type': self.sale.pk,
                'currency_ref': self.currency.pk, 'q': quotation.pk if quotation else ''}
        if payment_method is not None:
            data['payment_method'] = payment_method
        if checked:
            data['is_official'] = 'on'
        post = RequestFactory().post('/factor/view/safe/', data).POST
        form = FactorEditForm(data=post, allowed_fields=[
            'customer_party_id', 'is_official', 'description', 'payment_method', 'q', 'sale_type', 'currency_ref'], **kwargs)
        self.assertTrue(form.is_valid(), form.errors)
        return Factor.objects.get(pk=form.save().pk)

    def test_checked(self):
        self.assertTrue(self.save_form(True).is_official)

    def test_unchecked_without_quotation(self):
        self.assertFalse(self.save_form(False).is_official)

    def test_display_only_ignores_forged_change(self):
        obj = self.save_form(False)
        self.assertFalse(self.save_form(True, instance=obj, only_show=['is_official']).is_official)

    def test_linked_selection_reload_and_manual_override(self):
        owner = get_user_model().objects.create_user(username='hf-owner')
        for official in (True, False):
            source = Quotation.objects.create(
                customer_party_id=self.customer, currency_ref=self.currency, sale_type=self.sale,
                creator_user=owner, is_official=official, request_date=date(2026, 1, 1))
            request = RequestFactory().get(f'/factor/prefactor/{source.pk}/json/')
            request.user = owner
            selected = json.loads(prefactor_json(request, source.pk).content)['is_official']
            self.assertIs(selected, official)
            for checked in (selected, not selected):
                saved = self.save_form(checked, source)
                self.assertEqual(saved.q_id, source.pk)
                self.assertIs(saved.is_official, checked)
                reopened = FactorEditForm(instance=saved, allowed_fields=['is_official', 'q'])
                self.assertIs(reopened['is_official'].value(), checked)
                self.assertNotIn('q', reopened.fields)
            source.refresh_from_db()
            self.assertIs(source.is_official, official)

    def test_linked_description_round_trip(self):
        owner = get_user_model().objects.create_user(username='hf-description')
        source = Quotation.objects.create(
            creator_user=owner, customer_party_id=self.customer, currency_ref=self.currency,
            sale_type=self.sale, description='Alpha', request_date=date(2026, 1, 1))
        for value in (source.description, 'manual', ''):
            saved = self.save_form(False, source, description=value)
            self.assertEqual(saved.description or '', value)
            reopened = FactorEditForm(instance=saved, allowed_fields=['description'])
            self.assertEqual(reopened['description'].value() or '', value)
        source.refresh_from_db()
        self.assertEqual(source.description, 'Alpha')

    def test_display_only_description_rejects_forged_edit(self):
        saved = self.save_form(False, description='original')
        result = self.save_form(False, instance=saved, description='forged', only_show=['description'])
        self.assertEqual(result.description, 'original')

    def test_linked_pricing_round_trip(self):
        owner = get_user_model().objects.create_user(username='hf-pricing')
        source = Quotation.objects.create(
            creator_user=owner, customer_party_id=self.customer, currency_ref=self.currency,
            sale_type=self.sale, payment_method='0,Cash', request_date=date(2026, 1, 1))
        request = RequestFactory().get(f'/factor/prefactor/{source.pk}/json/')
        request.user = owner
        imported = json.loads(prefactor_json(request, source.pk).content)['payment_method']
        self.assertEqual(imported, '0,Cash')
        for value in (imported, '12,4 Month', ''):
            saved = self.save_form(False, source, payment_method=value)
            self.assertEqual(saved.payment_method or '', value)
            reopened = FactorEditForm(instance=saved, allowed_fields=['payment_method'])
            self.assertEqual(reopened['payment_method'].value() or '', value)
        source.refresh_from_db()
        self.assertEqual(source.payment_method, imported)

    def test_display_only_pricing_ignores_forgery(self):
        obj = self.save_form(False, payment_method='9,3 Month')
        saved = self.save_form(False, instance=obj, payment_method='0,Cash', only_show=['payment_method'])
        self.assertEqual(saved.payment_method, '9,3 Month')

    def test_invalid_pricing_code(self):
        post = RequestFactory().post('/factor/view/safe/', {'payment_method': 'Cash'}).POST
        form = FactorEditForm(data=post, allowed_fields=['payment_method'])
        self.assertTrue(form.has_error('payment_method', 'invalid_choice'))

    def test_legacy_reopen(self):
        saved = self.save_form(True)
        legacy = FactorModelForm(instance=saved)
        self.assertIs(legacy['is_official'].value(), True)
        self.assertEqual(legacy.fields['is_official'].widget.attrs['onchange'],
                         'factor_calculate_price_all_rows()')

    def test_sales_create_widget(self):
        view = SafeFactorView()
        view.request = NS(user=NS(get_all_permissions=lambda: {'factor.cp_factor_sales'}))
        view.state_index = 0
        edit, hidden, show = view._get_factor_allowed_fields()
        form = FactorEditForm(allowed_fields=edit, allowed_hidden=hidden, only_show=show)
        self.assertIn('type="checkbox"', str(form['is_official']))
        self.assertIn('data-on-select="prefactorSelected"', str(form['q']))
        self.assertIn('<select', str(form['payment_method']))
        self.assertEqual(form['payment_method'].value(), '6,2 Month')
        self.assertFalse(form.fields['payment_method'].required)
        unlinked = self.save_form(False, payment_method=form['payment_method'].value())
        self.assertIsNone(unlinked.q_id)
        self.assertEqual(unlinked.payment_method, '6,2 Month')
        self.assertIn('<textarea', str(form['description']))
        self.assertEqual(form['description'].auto_id, 'id_description')
        self.assertTrue(form['tax'].is_hidden)

    def test_out_of_scope_quotation_does_not_disclose_status(self):
        owner = get_user_model().objects.create_user(username='hf-source')
        outsider = get_user_model().objects.create_user(username='hf-other')
        source = Quotation.objects.create(
            creator_user=owner, customer_party_id=self.customer, currency_ref=self.currency,
            sale_type=self.sale, is_official=True, request_date=date(2026, 1, 1))
        request = RequestFactory().get(f'/factor/prefactor/{source.pk}/json/')
        request.user = outsider
        with self.assertRaises(Http404):
            prefactor_json(request, source.pk)


class QuotationNavigationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='navigation-sales')
        currency = Currency.objects.create(title='HF', title_en='HF')
        customer = Customer.objects.create(title='Navigation', sepidar_party_id=77)
        self.source = Quotation.objects.create(
            currency_ref=currency, customer_party_id=customer,
            creator_user=self.user, request_date=date(2026, 1, 1),
            sale_type=SaleType.objects.create(
                number=1, title='Navigation', currency=currency, month=Month.objects.create(title='HF')))
        self.url = reverse('factor:safe.factor.view')
        self.view = SafeFactorView()
        self.view.object = None

    def context(self, params, allowed=('q',)):
        from core.views import BaseView

        self.view.request = RequestFactory().get(self.url, params)
        self.view.request.user = self.user
        form = FactorEditForm(allowed_fields=allowed)
        with patch.object(BaseView, 'get_context_data', return_value={'form': form}), patch.object(
                self.view, '_build_item_formset'):
            return self.view.get_context_data()

    def test_initial_get_marks_only_authorized_source_without_writes(self):
        models = (Factor, FactorItem, FactorItemSupplyLocation)
        before = [model.objects.count() for model in models]
        self.assertNotIn('data-initial-quotation', str(self.context({})['form']['q']))
        context = self.context({'q_id': self.source.pk})
        self.assertIn(f'data-initial-quotation="{self.source.pk}"', str(context['form']['q']))
        self.assertFalse(context['form']['q'].value())
        self.assertFalse(context['allow_next'])
        self.assertEqual([model.objects.count() for model in models], before)

    def test_invalid_missing_record_and_out_of_scope(self):
        for value in ('', 'invalid', '0', '-1', '9' * 40, [1, 2], self.source.pk + 100):
            with self.subTest(value=value), self.assertRaises(Http404):
                self.context({'q_id': value})
        with self.assertRaises(PermissionDenied):
            self.context({'q_id': self.source.pk}, allowed=())
        self.user = get_user_model().objects.create_user(username='navigation-outsider')
        with self.assertRaises(Http404):
            self.context({'q_id': self.source.pk})

    def test_mixed_navigation_does_not_run_legacy_lookup(self):
        for key in ('pk', 'from', 'view_name'):
            request = RequestFactory().get(self.url, {'q_id': self.source.pk, key: '1'})
            with self.assertRaises(Http404):
                self.view.dispatch(request)

    def test_navigation_requires_explicit_draft_and_authorized_selection(self):
        url = f'{self.url}?q_id={self.source.pk}'
        for data, error in (({}, PermissionDenied), ({'next': '1'}, PermissionDenied),
                            ({'draft': '1', 'send_factor_to_sepidar': '1'}, PermissionDenied),
                            ({'draft': '1', 'q': self.source.pk + 100}, Http404)):
            request = RequestFactory().post(url, data)
            request.user = self.user
            self.view.request = request
            with self.assertRaises(error):
                self.view.post(request)
        self.assertFalse(Factor.objects.exists())

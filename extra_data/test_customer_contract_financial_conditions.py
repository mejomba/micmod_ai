"""Regression tests for financial contract fields and filters."""
from datetime import date
from decimal import Decimal
import json

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory, SimpleTestCase, TestCase

from extra_data.customer_contract_filters import filter_customers_by_contract
from extra_data.forms import CustomerContractForm
from extra_data.models import Customer, CustomerContract
from extra_data.views import CustomerContractView, CustomerDataTableView
from files.models import File


TODAY = date(2026, 11, 30)
START = date(2026, 1, 1)
END = date(2027, 1, 1)


def contract(customer, **kwargs):
    data = dict(customer=customer, contract_type='A', description='Original',
                contract_date=START, contract_due_date=END)
    data.update(kwargs)
    return CustomerContract.objects.create(**data)


class ContractModelFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = Customer.objects.create(title='Financial conditions tests')

    def payload(self, **kwargs):
        data = dict(customer=str(self.customer.pk), contract_type='A',
                    contract_date='1405-09-01', contract_due_date='1406-09-01',
                    description='Original', financial_contract_type='unknown',
                    has_currency_adjustment='', has_delay_adjustment='')
        data.update(kwargs)
        return data

    def test_defaults_and_legacy_fields(self):
        for kind in ('A', 'B', 'C'):
            obj = contract(self.customer, contract_type=kind)
            self.assertEqual(obj.contract_type, kind)
            self.assertEqual(obj.description, 'Original')
            self.assertEqual(obj.financial_contract_type, 'unknown')
            for name in ('has_currency_adjustment', 'currency_change_percent',
                         'has_delay_adjustment', 'delay_change_percent', 'delay_days'):
                self.assertIsNone(getattr(obj, name))

    def test_all_financial_types_and_active_clauses(self):
        for kind in ('rial', 'foreign', 'unknown'):
            obj = contract(self.customer, financial_contract_type=kind,
                           has_currency_adjustment=True, currency_change_percent=Decimal('120.25'),
                           has_delay_adjustment=True, delay_change_percent=Decimal('2.50'), delay_days=30)
            obj.full_clean()
            obj.refresh_from_db()
            self.assertEqual(obj.currency_change_percent, Decimal('120.25'))
            self.assertEqual(obj.delay_change_percent, Decimal('2.50'))
            self.assertEqual(obj.delay_days, 30)

    def test_model_rejects_bad_active_values(self):
        for values in (
            {'has_currency_adjustment': True},
            {'has_currency_adjustment': True, 'currency_change_percent': 0},
            {'has_currency_adjustment': True, 'currency_change_percent': -1},
            {'has_delay_adjustment': True},
            {'has_delay_adjustment': True, 'delay_change_percent': 1, 'delay_days': 0},
            {'has_delay_adjustment': True, 'delay_change_percent': 1, 'delay_days': -1},
        ):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                CustomerContract(customer=self.customer, contract_type='A', description='Test', **values).full_clean()

    def test_partial_save_clears_inactive_values(self):
        obj = contract(self.customer, has_currency_adjustment=True, currency_change_percent=5,
                       has_delay_adjustment=True, delay_change_percent=2, delay_days=10)
        obj.has_currency_adjustment = None
        obj.has_delay_adjustment = False
        obj.save(update_fields=['has_currency_adjustment', 'has_delay_adjustment'])
        obj.refresh_from_db()
        self.assertIsNone(obj.has_currency_adjustment)
        self.assertIs(obj.has_delay_adjustment, False)
        self.assertIsNone(obj.currency_change_percent)
        self.assertIsNone(obj.delay_change_percent)
        self.assertIsNone(obj.delay_days)

    def test_database_rejects_invalid_direct_updates(self):
        obj = contract(self.customer)
        for values in (
            {'financial_contract_type': 'bad'},
            {'has_currency_adjustment': True},
            {'has_currency_adjustment': True, 'currency_change_percent': 0},
            {'has_currency_adjustment': None, 'currency_change_percent': 5},
            {'has_currency_adjustment': False, 'currency_change_percent': 5},
            {'has_delay_adjustment': True, 'delay_change_percent': 1},
            {'has_delay_adjustment': True, 'delay_change_percent': 1, 'delay_days': 0},
            {'has_delay_adjustment': None, 'delay_change_percent': 1, 'delay_days': 30},
            {'has_delay_adjustment': False, 'delay_days': 30},
        ):
            with self.subTest(values=values), self.assertRaises(IntegrityError), transaction.atomic():
                CustomerContract.objects.filter(pk=obj.pk).update(**values)

    def test_create_and_edit_three_states(self):
        form = CustomerContractForm(data=self.payload(
            financial_contract_type='rial', has_currency_adjustment='True',
            currency_change_percent='10.25', has_delay_adjustment='True',
            delay_change_percent='2.50', delay_days='30'))
        self.assertTrue(form.is_valid(), form.errors.as_json())
        obj = form.save()
        self.assertEqual(obj.currency_change_percent, Decimal('10.25'))
        self.assertEqual(obj.delay_change_percent, Decimal('2.50'))
        self.assertEqual(obj.delay_days, 30)
        for flag, state in (('False', False), ('', None)):
            edited = CustomerContractForm(instance=obj, data=self.payload(
                financial_contract_type='foreign', has_currency_adjustment=flag,
                currency_change_percent='10.25', has_delay_adjustment=flag,
                delay_change_percent='2.50', delay_days='30'))
            self.assertTrue(edited.is_valid(), edited.errors.as_json())
            edited.save()
            obj.refresh_from_db()
            self.assertIs(obj.has_currency_adjustment, state)
            self.assertIs(obj.has_delay_adjustment, state)
            self.assertIsNone(obj.currency_change_percent)
            self.assertIsNone(obj.delay_change_percent)
            self.assertIsNone(obj.delay_days)

    def test_edit_preserves_document_and_attachment(self):
        obj = contract(self.customer, contract_type='C')
        attachment = File.objects.create(content_object=obj, path='test/contract.pdf', group=1)
        form = CustomerContractForm(instance=obj, data=self.payload(contract_type='C', financial_contract_type='foreign'))
        self.assertTrue(form.is_valid(), form.errors.as_json())
        form.save()
        obj.refresh_from_db()
        self.assertEqual(obj.contract_type, 'C')
        self.assertEqual(obj.description, 'Original')
        self.assertEqual(obj.customer_id, self.customer.pk)
        self.assertTrue(obj.files.filter(pk=attachment.pk).exists())

    def test_form_rejects_bad_values(self):
        for changes, field in (
            ({'has_currency_adjustment': 'True'}, 'currency_change_percent'),
            ({'has_currency_adjustment': 'True', 'currency_change_percent': '-1'}, 'currency_change_percent'),
            ({'has_currency_adjustment': 'True', 'currency_change_percent': '0'}, 'currency_change_percent'),
            ({'has_currency_adjustment': 'True', 'currency_change_percent': 'NaN'}, 'currency_change_percent'),
            ({'has_delay_adjustment': 'True', 'delay_days': '30'}, 'delay_change_percent'),
            ({'has_delay_adjustment': 'True', 'delay_change_percent': '2.5'}, 'delay_days'),
            ({'has_delay_adjustment': 'True', 'delay_change_percent': '2.5', 'delay_days': '0'}, 'delay_days'),
            ({'has_delay_adjustment': 'True', 'delay_change_percent': '2.5', 'delay_days': '1.5'}, 'delay_days'),
            ({'has_currency_adjustment': 'invalid'}, 'has_currency_adjustment'),
            ({'financial_contract_type': 'invalid'}, 'financial_contract_type'),
            ({'customer': ''}, 'customer'),
        ):
            with self.subTest(changes=changes):
                form = CustomerContractForm(data=self.payload(**changes))
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_inactive_invalid_payload_discarded(self):
        form = CustomerContractForm(data=self.payload(
            has_currency_adjustment='False', currency_change_percent='bad',
            has_delay_adjustment='', delay_change_percent='-1', delay_days='1.5'))
        self.assertTrue(form.is_valid(), form.errors.as_json())
        obj = form.save()
        self.assertIsNone(obj.currency_change_percent)
        self.assertIsNone(obj.delay_change_percent)
        self.assertIsNone(obj.delay_days)

    def test_ajax_invalid_response_has_errors_and_does_not_save(self):
        form = CustomerContractForm(data=self.payload(has_currency_adjustment='True'))
        self.assertFalse(form.is_valid())
        response = CustomerContractView().form_invalid(form)
        self.assertEqual(response.status_code, 400)
        self.assertIn('currency_change_percent', json.loads(response.content)['errors'])
        self.assertFalse(CustomerContract.objects.filter(customer=self.customer).exists())

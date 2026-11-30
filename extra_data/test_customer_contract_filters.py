"""Customer financial contract queryset, view and template regression tests."""
from datetime import date
from decimal import Decimal
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, SimpleTestCase, TestCase

from extra_data.customer_contract_filters import filter_customers_by_contract
from extra_data.models import Customer, CustomerContract
from extra_data.views import CustomerContractView, CustomerDataTableView
from extra_data.test_customer_contract_financial_conditions import contract, TODAY


class ContractFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a, cls.b, cls.c, cls.d, cls.e, cls.f, cls.g = [
            Customer.objects.create(title='Contract filter ' + letter) for letter in 'ABCDEFG']
        contract(cls.a, financial_contract_type='foreign', has_currency_adjustment=False,
                 has_delay_adjustment=False)
        contract(cls.a, financial_contract_type='rial', has_currency_adjustment=True,
                 currency_change_percent=10, has_delay_adjustment=True,
                 delay_change_percent=Decimal('2.50'), delay_days=30)
        for _ in range(2):
            contract(cls.b, financial_contract_type='foreign', has_currency_adjustment=True,
                     currency_change_percent=5, has_delay_adjustment=True,
                     delay_change_percent=1, delay_days=15, contract_due_date=TODAY)
        contract(cls.c, contract_due_date=date(2026, 11, 29))
        contract(cls.d, financial_contract_type='foreign', has_currency_adjustment=True,
                 currency_change_percent=8, is_deleted=True)
        contract(cls.f, contract_date=None, contract_due_date=None)
        contract(cls.g, financial_contract_type='foreign', contract_date=date(2027, 2, 1),
                 contract_due_date=date(2027, 3, 1))

    def ids(self, **filters):
        data = {'contract-' + key: val for key, val in filters.items()}
        return list(filter_customers_by_contract(Customer.objects.all(), data, today=TODAY)
                    .order_by('pk').values_list('pk', flat=True))

    def assert_customers(self, expected, **filters):
        self.assertEqual(self.ids(**filters), sorted(c.pk for c in expected))

    def test_no_filter_preserves_all_customers(self):
        self.assert_customers([self.a, self.b, self.c, self.d, self.e, self.f, self.g])
        self.assert_customers([self.a, self.b, self.c, self.d, self.e, self.f, self.g], currency='')

    def test_financial_type(self):
        self.assert_customers([self.a, self.b, self.g], financial_type='foreign')
        self.assert_customers([self.a], financial_type='rial')
        self.assert_customers([self.c, self.f], financial_type='unknown')

    def test_currency_three_states(self):
        self.assert_customers([self.a, self.b], currency='yes')
        self.assert_customers([self.a], currency='no')
        self.assert_customers([self.c, self.f, self.g], currency='unknown')

    def test_delay_three_states(self):
        self.assert_customers([self.a, self.b], delay='yes')
        self.assert_customers([self.a], delay='no')
        self.assert_customers([self.c, self.f, self.g], delay='unknown')

    def test_numeric_filters_are_inclusive_and_match_active_clauses(self):
        self.assert_customers([self.a, self.b], currency_min='5', currency_max='10')
        self.assert_customers([self.b], currency_min='5', currency_max='5')
        self.assert_customers([self.a], delay_percent='2.50', delay_days='30')
        self.assert_customers([], currency='no', currency_min='1')
        self.assert_customers([], delay='unknown', delay_days='30')

    def test_one_contract_must_match_and_no_duplicates(self):
        self.assert_customers([self.b], financial_type='foreign', currency='yes')
        self.assert_customers([], financial_type='foreign', delay_days='30')
        self.assert_customers([self.b], financial_type='foreign', currency='yes', validity='valid')

    def test_validity_boundaries_and_incomplete_dates(self):
        self.assert_customers([self.a, self.b], validity='valid')
        self.assert_customers([self.c], validity='expired')
        self.assert_customers([], financial_type='unknown', validity='valid')

    def test_invalid_filters_fail_closed(self):
        for data in ({'currency_min': '11', 'currency_max': '5'}, {'delay_days': '1.5'},
                     {'currency_min': 'NaN'}, {'currency': 'invalid'}, {'delay_percent': '-1'}):
            with self.subTest(data=data):
                self.assert_customers([], **data)

    def test_queryset_scope_is_preserved(self):
        filtered = filter_customers_by_contract(Customer.objects.filter(pk=self.a.pk),
                      {'contract-currency': 'yes'}, today=TODAY)
        self.assertEqual(list(filtered.values_list('pk', flat=True)), [self.a.pk])

    def test_datatable_passes_post_filters_to_queryset(self):
        request = RequestFactory().post('/extra_data/customer/datatable/', {
            'contract-financial_type': 'foreign', 'contract-currency': 'yes'})
        view = CustomerDataTableView()
        view.request = request
        self.assertEqual(list(view.get_initial_queryset(request).values_list('pk', flat=True)), [self.b.pk])


class ContractViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = Customer.objects.create(title='Contract view tests')
        cls.admin = get_user_model().objects.create_superuser(username='contract-test-admin', password='test')
        cls.regular = get_user_model().objects.create_user(username='contract-test-regular', password='test')

    def request(self, user, **changes):
        data = dict(customer=str(self.customer.pk), contract_type='A',
                    contract_date='1405-09-01', contract_due_date='1406-09-01',
                    description='View contract', financial_contract_type='foreign',
                    has_currency_adjustment='True', currency_change_percent='7.50',
                    has_delay_adjustment='False')
        data.update(changes)
        req = RequestFactory().post('/extra_data/customer/contract/create/', data)
        req.user = user
        req.session = {}
        req._messages = FallbackStorage(req)
        return req

    def test_authorized_ajax_create_and_update(self):
        response = CustomerContractView.as_view()(self.request(self.admin))
        self.assertEqual(response.status_code, 200)
        self.assertIs(json.loads(response.content)['res'], True)
        obj = CustomerContract.objects.get(customer=self.customer)
        self.assertEqual(obj.currency_change_percent, Decimal('7.50'))
        response = CustomerContractView.as_view()(self.request(
            self.admin, has_currency_adjustment='', financial_contract_type='rial'), pk=obj.pk)
        self.assertEqual(response.status_code, 200)
        self.assertIs(json.loads(response.content)['res'], True)
        obj.refresh_from_db()
        self.assertIsNone(obj.has_currency_adjustment)
        self.assertIsNone(obj.currency_change_percent)
        self.assertEqual(obj.financial_contract_type, 'rial')

    def test_invalid_ajax_post_does_not_create(self):
        response = CustomerContractView.as_view()(self.request(self.admin, currency_change_percent=''))
        self.assertEqual(response.status_code, 400)
        self.assertIn('currency_change_percent', json.loads(response.content)['errors'])
        self.assertFalse(CustomerContract.objects.filter(customer=self.customer).exists())

    def test_permission_denied_for_user_without_contract_permissions(self):
        with self.assertRaises(PermissionDenied):
            CustomerContractView.as_view()(self.request(self.regular))
        self.assertFalse(CustomerContract.objects.filter(customer=self.customer).exists())


class ContractAccessAndTemplateTests(SimpleTestCase):
    def test_anonymous_cannot_access_customer_datatable(self):
        request = RequestFactory().post('/extra_data/customer/datatable/')
        request.user = AnonymousUser()
        response = CustomerDataTableView.as_view()(request)
        self.assertEqual(response.status_code, 302)

    def test_form_template_handles_errors_and_no_timer(self):
        from django.template.loader import get_template
        source = get_template('extra_data/customer_contract.html').template.source
        self.assertIn('data-dependent="currency"', source)
        self.assertIn('data-dependent="delay"', source)
        self.assertIn('xhr.responseJSON', source)
        self.assertIn('data.res === true', source)
        self.assertNotIn('setInterval', source)

    def test_filter_template_preserves_ajax_and_profile_states(self):
        from django.template.loader import get_template
        source = get_template('extra_data/customer_list.html').template.source
        self.assertIn('preXhr.dt', source)
        self.assertIn('ajax.reload()', source)
        self.assertIn('contract-filter-loading', source)
        profile = get_template('extra_data/customer.html').template.source
        self.assertIn('contract.get_financial_contract_type_display', profile)
        self.assertIn('contract.has_currency_adjustment is None', profile)
        self.assertIn('contract.has_delay_adjustment is None', profile)


    def test_filter_and_table_share_horizontal_padding(self):
        from django.template.loader import get_template
        source = get_template('extra_data/customer_list.html').template.source
        wrapper = source.index('id="customer-list-content"')
        panel = source.index('<details class="border rounded p-3 bg-white mt-3 mb-4"', wrapper)
        table = source.index('<div class="table-responsive">', panel)
        self.assertLess(wrapper, panel)
        self.assertLess(panel, table)
        self.assertNotIn('class="table-responsive p-2"', source[wrapper:])

    def test_adjustment_status_selects_have_scoped_padding(self):
        from django.template.loader import get_template
        source = get_template('extra_data/customer_contract.html').template.source
        self.assertIn('#customer-contract-form select[name="has_currency_adjustment"]', source)
        self.assertIn('#customer-contract-form select[name="has_delay_adjustment"]', source)
        self.assertIn('padding: 0.6rem 0.85rem;', source)
        self.assertIn('padding-inline-end: 2rem;', source)
        self.assertIn('min-height: 42px;', source)

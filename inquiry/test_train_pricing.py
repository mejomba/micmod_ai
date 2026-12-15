from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from datetime import datetime, timezone
from django.template.loader import get_template
from micmod_base.models import QuotationItem
from transportation.models import TradeTransportationMethod
from extra_data.models import PriceSettings, PurchaseGroup, Item
from inquiry.models import InquiryResult
from inquiry.models import PriceInquiryResult
from extra_data.models import CalculationMethod
from inquiry.views import inquiry_price_amount, append_default_train_price


class TrainPricingTests(TestCase):
    def fixture(self, rate=12, country='CHN', calculation=CalculationMethod.Old):
        obj = SimpleNamespace(
            price_settings=SimpleNamespace(train_transportation_cost=rate, free_rmb_rate=100, calculation_method=calculation),
            supplier=SimpleNamespace(country=country),
            sku=SimpleNamespace(purchase_group=SimpleNamespace(train_transportation=2)),
            weight=500,
            select_title=PriceInquiryResult.select_title,
        )
        return obj

    def test_old_calculation(self):
        obj = self.fixture()
        result = PriceInquiryResult._add_default_train_cost(obj, {'sea': {'price': 9}})
        self.assertAlmostEqual(result['train']['price'], 0.12)
        self.assertEqual(result['train']['duration'], '12-14 هفته')
        self.assertEqual(result['sea'], {'price': 9})

    def test_train_duration_matches_sea(self):
        for method in ('train', 'TRAIN', 'sea'):
            self.assertEqual(PriceInquiryResult.select_title(method), '12-14 هفته')
        self.assertEqual(PriceInquiryResult.select_title('air'), '3-5 هفته')
        self.assertEqual(PriceInquiryResult.select_title('express'), '2-3 هفته')

    def test_new_calculation(self):
        obj = self.fixture(calculation=CalculationMethod.New)
        result = PriceInquiryResult._add_default_train_cost(obj, {})
        self.assertEqual(result['train']['price'], 12)

    def test_unconfigured_rate_omits_train(self):
        for rate in (None, -1):
            self.assertNotIn('train', PriceInquiryResult._add_default_train_cost(self.fixture(rate=rate), {}))

    def test_train_available_independent_of_supplier_country(self):
        for country in ('CHN', 'HKG', 'IRI', None):
            for calculation, expected in ((CalculationMethod.Old, 0.12), (CalculationMethod.New, 12)):
                with self.subTest(country=country, calculation=calculation):
                    obj = self.fixture(country=country, calculation=calculation)
                    result = PriceInquiryResult._add_default_train_cost(obj, {})
                    self.assertAlmostEqual(result['train']['price'], expected)

    def test_train_available_without_supplier_in_any_currency(self):
        for currency in ('RMB', 'Dollar', 'Rial'):
            with self.subTest(currency=currency):
                obj = self.fixture()
                obj.supplier = None
                obj.currency_type = SimpleNamespace(c_get=lambda *args: currency)
                result = PriceInquiryResult._add_default_train_cost(obj, {})
                self.assertAlmostEqual(result['train']['price'], 0.12)

    def test_explicit_method_preserved(self):
        result = {'train': {'price': 17}}
        self.assertEqual(PriceInquiryResult._add_default_train_cost(self.fixture(), result)['train']['price'], 17)

    def test_numeric_snapshot(self):
        self.assertEqual(inquiry_price_amount({'train': {'price': 12}}, 'train'), 12)
        self.assertIsNone(inquiry_price_amount({}, 'train'))
        self.assertEqual(inquiry_price_amount({'sea': 8}, 'sea'), 8)


    def test_train_choices_and_nullable_snapshots(self):
        self.assertIn('TRAIN', dict(TradeTransportationMethod._meta.get_field('method').choices))
        self.assertTrue(PriceSettings._meta.get_field('train_transportation_cost').null)
        self.assertEqual(PurchaseGroup._meta.get_field('train_transportation').default, 1)
        self.assertEqual(Item._meta.get_field('train_extra_cost_percentage').default, 0)
        for i in range(1, 4):
            self.assertTrue(InquiryResult._meta.get_field(f'train_transportation_cost_{i}').null)

    def test_quotation_price_method_uses_dynamic_json(self):
        qi = QuotationItem(price_method='train', price_json=[{'type': 'train', 'unique_title': 'train', 'value': 12}])
        self.assertEqual(qi.get_price_method_type, 'train')

    @patch('inquiry.views.to_jalali', return_value='1405/09/24')
    @patch('inquiry.views.to_jalali_date', return_value='1405/09/24')
    def test_price_list_includes_train_once_and_snapshots(self, *_):
        price = SimpleNamespace(
            pk=1, last_update_date=datetime(2026, 12, 15, tzinfo=timezone.utc),
            lead_time=None, variant_show='', select_title=PriceInquiryResult.select_title,
            rial_final_price={'train': {'price': 100}},
            rial_final_price_new_order={'train': {'price': 110}},
            rmb_final_price={'train': {'price': 2}},
        )
        item = {'price_list': [], 'rmb_final_price': price.rmb_final_price}
        append_default_train_price(item, price, 2)
        append_default_train_price(item, price, 2)
        self.assertEqual(len(item['price_list']), 1)
        self.assertEqual(item['price_list'][0]['type'], 'train')
        self.assertEqual(item['price_list'][0]['title'], '12-14 هفته')
        self.assertEqual(item['price_list'][0]['value'], 2)
        self.assertEqual(item['train_prices']['rial_final_price_new_order'], 110)

    def test_price_list_omits_unconfigured_train(self):
        item = {'price_list': [], 'rial_final_price': {'sea': {'price': 42}}}
        append_default_train_price(item, None, 1)
        self.assertEqual(item['price_list'], [])
        self.assertEqual(item['train_prices'], {})


    @patch('inquiry.models.Currency.objects.filter')
    def test_final_price_uses_independent_train_percentages(self, currency_filter):
        currency_filter.return_value.first.return_value = object()
        settings = SimpleNamespace(
            office_cost_percentage=10, delivery_in_china=False,
            get_discount_based_price=lambda price: -5,
            get_discount_based_quantity=lambda qty: -3,
            get_discount_based_customer=lambda grade: -2,
            get_discount_based_payment_method=lambda method, currency: -2,
            max_discount_for_final_step=-10, interest_percentage=20,
            express_extra_percent=0, air_extra_percent=0, sea_extra_percent=5,
            train_extra_percent=4,
        )
        obj = SimpleNamespace(
            price_settings=settings,
            custom_properties={'quantity_': 100, 'customer_grade_': 'A',
                               'payment_method_': 'cash', 'currency_': 2},
            transportations_cost={
                'train': {'price': 10, 'duration': '12-14 هفته', 'method': 'train'},
                'sea': {'price': 6, 'duration': '12-14 هفته', 'method': 'sea'},
                'custom rail': {'price': 10, 'duration': '12-14 هفته', 'method': 'TRAIN'},
            },
            sku=SimpleNamespace(extra_cost_percentage=0, express_extra_cost_percentage=0,
                                air_extra_cost_percentage=0, sea_extra_cost_percentage=30,
                                train_extra_cost_percentage=8),
            effective_rmb_price=100, rmb_price=100, customs_cost=0,
            extra_data=SimpleNamespace(),
        )
        result = PriceInquiryResult.rmb_final_price_(obj)
        base = 100 * 1.10 * 0.95
        self.assertAlmostEqual(result['train']['price'], (base + 10) * 1.10 * 1.08 * 0.93 * 1.04)
        self.assertAlmostEqual(result['custom rail']['price'], result['train']['price'])
        self.assertAlmostEqual(result['sea']['price'], (base + 6) * 1.10 * 1.30 * 0.93 * 1.05)

    def test_legacy_quotation_without_train_keeps_its_price_method(self):
        qi = QuotationItem(price_method='air', price_json=[{'type': 'air', 'unique_title': 'air', 'value': 15}])
        self.assertEqual(qi.get_price_method_type, 'air')
        self.assertEqual(len(qi.price_json), 1)

    def test_sales_fourth_tab_exposes_train_item_and_purchase_group_costs(self):
        template = get_template('inquiry/partial/for_sales_inquery/extra_data_tabs.html')
        fourth_tab = template.template.source.split('id="kt_tab_pane_4"', 1)[1]
        admin_content = fourth_tab.split('{% if request.user|has_group:"total_admin" %}', 1)[1]
        trade_content = admin_content.split('{% if trade_price %}', 1)[1]
        self.assertIn('rma_key="train_extra_cost_percentage" rma_value=sku.train_extra_cost_percentage', trade_content)
        self.assertIn('rma_key="train_transportation" rma_value=real_sku.purchase_group.train_transportation', trade_content)
        for method in ('sea', 'air', 'express'):
            self.assertIn(f'rma_key="{method}_extra_cost_percentage"', trade_content)
            self.assertIn(f'rma_key="{method}_transportation"', trade_content)

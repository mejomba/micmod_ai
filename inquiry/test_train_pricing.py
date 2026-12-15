from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from datetime import datetime, timezone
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
        self.assertEqual(result['sea'], {'price': 9})

    def test_new_calculation(self):
        obj = self.fixture(calculation=CalculationMethod.New)
        result = PriceInquiryResult._add_default_train_cost(obj, {})
        self.assertEqual(result['train']['price'], 12)

    def test_unconfigured_and_non_china(self):
        for obj in (self.fixture(rate=None), self.fixture(country='HKG')):
            self.assertNotIn('train', PriceInquiryResult._add_default_train_cost(obj, {}))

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
        self.assertEqual(item['price_list'][0]['value'], 2)
        self.assertEqual(item['train_prices']['rial_final_price_new_order'], 110)

    def test_price_list_omits_unconfigured_train(self):
        item = {'price_list': [], 'rial_final_price': {'sea': {'price': 42}}}
        append_default_train_price(item, None, 1)
        self.assertEqual(item['price_list'], [])
        self.assertEqual(item['train_prices'], {})

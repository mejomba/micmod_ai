from types import SimpleNamespace
from unittest import TestCase
from inquiry.models import PriceInquiryResult
from extra_data.models import CalculationMethod
from inquiry.views import inquiry_price_amount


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

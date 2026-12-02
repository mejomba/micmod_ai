"""Regression coverage for the legacy single-item pricing endpoint."""
import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from inquiry import views


class QuotationSelectedPriceRegressionTests(SimpleTestCase):
    def test_selected_market_price_repeatedly_returns_correct_item(self):
        day = datetime(2026, 1, 1)
        remote = SimpleNamespace(
            code='123', itemid=42, title='Product', f_date_cust=day,
            f_fee_cust=0, f_qty_cust=0, quotation_date=day,
            quotation_fee=0, quotation_qty=0, f_qty_all=0,
            min_price=0, avg_price=0, max_price=0, stock_qty=10,
            stock_res_qty=2,
        )
        local = SimpleNamespace(batch_count=1, count_in_box=10,
                                count_in_main_box=100, parent=None)
        setting = SimpleNamespace(pk=11)
        prices = {
            '101': SimpleNamespace(pk=101, is_valid_time=True, price_settings=setting,
                                   bazar_price=125, price_update_date=day,
                                   bazar_expire_date=day, last_update_date=day,
                                   variant_show='', set_discount_params=Mock()),
            '102': SimpleNamespace(pk=102, is_valid_time=True, price_settings=setting,
                                   bazar_price=275, price_update_date=day,
                                   bazar_expire_date=day, last_update_date=day,
                                   variant_show='', set_discount_params=Mock()),
        }

        def find_price(*args, **kwargs):
            return SimpleNamespace(first=lambda: prices.get(str(kwargs['pk'])))

        with patch.object(views.sepidar_item, 'get_item', return_value=[remote]), \
                patch.object(views.Item.objects, 'filter', return_value=SimpleNamespace(first=lambda: local)), \
                patch.object(views.PriceInquiryResult.objects, 'filter', side_effect=find_price), \
                patch.object(views, 'to_jalali', return_value='1404-10-11'), \
                patch.object(views, 'to_jalali_date', return_value='1404-10-11'):
            for code, expected, quantity, payment in (
                    ('101', 125, '5', '0,2'), ('102', 275, '10', '0,3'),
                    ('101', 125, '5', '0,2')):
                with self.subTest(code=code, quantity=quantity, payment=payment):
                    request = RequestFactory().get('/inquiry/item_list/', {
                        'q': '123', 'party_id': '1', 'trade_price_code': '-1',
                        'bazar_price_code': code, 'id_currency_ref': '1',
                        'id_payment_method': payment, 'id_customer_grade': '0,4',
                        'id_market_grade': '5', 'quantity': quantity,
                    })
                    response = views.get_item(request)
                    self.assertEqual(response.status_code, 200)
                    payload = json.loads(response.content)
                    self.assertEqual(payload['total_count'], 1)
                    item = payload['items'][0]
                    self.assertEqual(item['id'], '123')
                    self.assertEqual(item['goods_price_market'], expected)
                    self.assertEqual(item['stock_qty'], 10)
                    self.assertEqual(item['stock_qty_res'], 2)
                    self.assertNotIn('stock_details', item)
                    self.assertTrue(any(p['iqref'] == int(code) and p['value'] == expected
                                        for p in item['price_list']))
                    prices[code].set_discount_params.assert_called_with(
                        quantity=quantity, customer_grade='4',
                        payment_method=payment.split(',')[-1],
                        currency='1', price_setting=setting)

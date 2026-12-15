"""Packaging quantities shown below the SafeOrderView price inquiry panel."""
from types import SimpleNamespace

from django.template.loader import render_to_string
from django.test import SimpleTestCase
from django.utils.html import strip_tags
from django.utils.translation import override

from extra_data.models import Item
from order.models import Order


class OrderDetailPackagingTests(SimpleTestCase):
    def render_counts(self, item):
        with override('en'):
            html = render_to_string('order/partial/order_packaging_counts.html', {
                'packaging_item': item,
            })
        return ' '.join(strip_tags(html).split())

    def test_three_counts_in_existing_order(self):
        item = SimpleNamespace(batch_count=10, count_in_box=100, count_in_main_box=1000)
        self.assertEqual(self.render_counts(item),
                         'تعداد در بسته 10 تعداد در جعبه 100 تعداد در کارتن اصلی 1000')

    def test_zero_and_null_are_distinct(self):
        item = SimpleNamespace(batch_count=0, count_in_box=None, count_in_main_box=0)
        self.assertEqual(self.render_counts(item),
                         'تعداد در بسته 0 تعداد در جعبه - تعداد در کارتن اصلی 0')

    def test_missing_item(self):
        self.assertEqual(self.render_counts(None),
                         'تعداد در بسته - تعداد در جعبه - تعداد در کارتن اصلی -')

    def test_uses_final_item_without_mixing_sale_and_trade_counts(self):
        sale = Item(batch_count=10, count_in_box=20, count_in_main_box=30)
        trade = Item(batch_count=40, count_in_box=None, count_in_main_box=60)
        order = Order(item=sale, item_trade=trade)
        self.assertEqual(self.render_counts(order.final_item),
                         'تعداد در بسته 40 تعداد در جعبه - تعداد در کارتن اصلی 60')
        order.item_trade = None
        self.assertEqual(self.render_counts(order.final_item),
                         'تعداد در بسته 10 تعداد در جعبه 20 تعداد در کارتن اصلی 30')

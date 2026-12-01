"""Compare batched reservations with the exact legacy query against the portal DB."""
from django.db.models import Sum
from django.test import TestCase, SimpleTestCase
from unittest.mock import patch

from extra_data.models import Item, PurchaseGroup
from order.models import Order, OrderOrder
from sepidar.models import Item as SepidarItem


class QuotationStockORMTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        group = PurchaseGroup.objects.create(title='Quotation stock test')
        cls.a, cls.b = Item.objects.bulk_create([
            Item(sku='991000001', part_number='Quotation stock A', purchase_group=group),
            Item(sku='991000002', part_number='Quotation stock B', purchase_group=group),
        ])
        cls.receipt, cls.cancelled, cls.unassigned = Order.objects.bulk_create([
            Order(item=cls.a, is_wh=True, receipt_in_wh=True, sepidar_wh_code=2, quantity=10),
            Order(item=cls.a, is_wh=True, receipt_in_wh=True, sepidar_wh_code=2, quantity=20, cancel=True),
            Order(item=cls.a, is_wh=True, receipt_in_wh=True, quantity=4),
        ])
        OrderOrder.objects.bulk_create([
            OrderOrder(item=cls.a, sepidar_wh_code=2, quantity=10, order_rel=cls.receipt),
            OrderOrder(item=cls.a, sepidar_wh_code=2, quantity=3, order_rel=cls.cancelled),
            OrderOrder(item=cls.a, sepidar_wh_code=40, quantity=7, order_rel=cls.receipt),
            OrderOrder(item=cls.b, sepidar_wh_code=2, quantity=5, order_rel=cls.receipt),
            OrderOrder(item=cls.b, sepidar_wh_code=40, quantity=-2),
        ])

    def legacy(self, item, wh_code):
        receipts = Order.objects.filter(
            item=item, is_wh=True, receipt_in_wh=True, sepidar_wh_code=wh_code,
            is_deleted=False, factor_items__factor__sepidar_id__isnull=True,
            cancel=False, is_kasri=False,
        )
        quantity = receipts.aggregate(total=Sum('quantity'))['total'] or 0
        links = OrderOrder.objects.filter(
            sepidar_wh_code__isnull=False, sepidar_wh_code=wh_code, item=item,
            fi__factor__sepidar_id__isnull=True,
        ).exclude(order_rel_id__in=receipts.values_list('id', flat=True))
        return max(0, quantity + (links.aggregate(total=Sum('quantity'))['total'] or 0))

    def test_batch_matches_legacy_and_uses_two_queries(self):
        with self.assertNumQueries(2):
            result = Item.reserved_counts_in_portal([self.a.pk, self.b.pk])
        for item in (self.a, self.b):
            for code in (2, 40, 85):
                self.assertEqual(result.get(item.pk, {}).get(str(code), 0), self.legacy(item, code))
        self.assertEqual(result[self.a.pk]['2'], 13)
        self.assertEqual(result[self.a.pk]['40'], 7)
        self.assertEqual(result[self.b.pk]['2'], 5)
        self.assertEqual(result[self.b.pk]['40'], 0)

    def test_unassigned_receipt_legacy_call(self):
        self.assertEqual(self.a.reserved_count_in_portal(None), self.legacy(self.a, None))
        self.assertEqual(self.a.reserved_count_in_portal(None), 4)


class SepidarItemSearchSQLTests(SimpleTestCase):
    def test_search_values_are_parameters(self):
        term = "X' OR 1=1 --"
        with patch.object(SepidarItem.objects, 'raw') as raw:
            SepidarItem.get_items(term, '--1')
        sql = raw.call_args.args[0]
        self.assertNotIn(term, sql)
        self.assertEqual(raw.call_args.kwargs['params'], [-1, -1, -1, '%'+term+'%', '%'+term+'%'])
        self.assertEqual(sql.count('%s'), 5)

    def test_numeric_search_union_parameters(self):
        with patch.object(SepidarItem.objects, 'raw') as raw:
            SepidarItem.get_items('123', '42')
        self.assertEqual(raw.call_args.kwargs['params'], [42,42,42,'123',42,42,42,'%123%','%123%'])
        self.assertEqual(raw.call_args.args[0].count('%s'), 9)

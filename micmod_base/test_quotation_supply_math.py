from datetime import date, timedelta
from decimal import Decimal
import unittest

from factor.services.supply_schedule import Allocation, ExpectedPortion, project_line
from micmod_base.quotation_supply_math import compose_quote, lead_days


class QuotationSupplyMathTests(unittest.TestCase):
    today = date(2026, 11, 30)

    def entry(self, qty, allocations):
        return {'result': project_line(qty, allocations, self.today),
                'details': [{'allocation': allocation} for allocation in allocations]}

    def test_lead_zero_and_exact_ranges(self):
        for text, expected in [('0', 0), (0, 0), ('10 days', 10), ('2-3 weeks', 21),
                               ('۲ تا ۳ روز', None), ('۲-۳ روز', 3), ('5-12 days', 12)]:
            with self.subTest(text=text):
                self.assertEqual(lead_days(text), expected)

    def test_missing_and_ambiguous_lead(self):
        for value in (None, '', 'unknown', '-1', '3-2 days', '2-3', '2 months',
                      '2.5 days', 'ready soon', True, 99999):
            with self.subTest(value=value):
                self.assertIsNone(lead_days(value))

    def test_no_invoice_never_means_ready(self):
        result, reason = compose_quote(100, [], self.today)
        self.assertIsNone(reason)
        self.assertEqual((result.confirmed, result.unknown, result.unallocated), (0, 100, 100))
        self.assertIsNone(result.complete_date)

    def test_combine_exact_allocations_across_invoices(self):
        first = self.today + timedelta(days=3)
        last = self.today + timedelta(days=7)
        a = Allocation('1', 'warehouse', Decimal(40), Decimal(40))
        b = Allocation('2', 'foreign', Decimal(30), expected=(ExpectedPortion(Decimal(30),first,'order'),))
        c = Allocation('3', 'foreign', Decimal(30), expected=(ExpectedPortion(Decimal(30),last,'order'),))
        result, reason = compose_quote(100, [(40,self.entry(40,[a])),
            (60,self.entry(60,[b,c]))], self.today)
        self.assertIsNone(reason)
        self.assertEqual((result.confirmed,result.next_quantity,result.next_date,result.complete_date),
                         (40,30,first,last))

    def test_unallocated_part_does_not_inherit_date(self):
        day = self.today + timedelta(days=5)
        allocation = Allocation('1','foreign',Decimal(40),expected=(ExpectedPortion(Decimal(40),day,'order'),))
        result, _ = compose_quote(100, [(40,self.entry(40,[allocation]))],self.today)
        self.assertEqual((result.unallocated,result.unknown),(60,60))
        self.assertIsNone(result.complete_date)

    def test_withhold_conflicting_or_unverified_invoice(self):
        bad = Allocation('1','warehouse',Decimal(20),Decimal(20),discrepancy=True)
        for entry in ({'result': None}, self.entry(20,[bad])):
            result, reason = compose_quote(100,[(20,entry)],self.today)
            self.assertIsNone(result)
            self.assertEqual(reason,'unverified_invoice')

    def test_invoice_quantity_over_quote_even_without_allocations(self):
        result, reason = compose_quote(100,[(101,self.entry(101,[]))],self.today)
        self.assertIsNone(result)
        self.assertEqual(reason,'allocation_discrepancy')

    def test_duplicate_allocation_is_not_credited(self):
        a = Allocation('same','warehouse',Decimal(20),Decimal(20))
        with self.assertRaises(ValueError):
            compose_quote(100,[(20,self.entry(20,[a])),(20,self.entry(20,[a]))],self.today)

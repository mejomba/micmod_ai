from datetime import date, timedelta
from decimal import Decimal
import unittest

from factor.services.supply_schedule import Allocation, ExpectedPortion, project_line, order_completion_portion

TODAY = date(2026, 11, 30)
D3 = TODAY + timedelta(days=3)
D7 = TODAY + timedelta(days=7)


class SupplyScheduleTests(unittest.TestCase):
    def test_three_sources(self):
        result = project_line(1000, [Allocation('w', 'warehouse', 400, 400),
            Allocation('a', 'foreign', 300, expected=(ExpectedPortion(300, D3, 'verified allocation'),)),
            Allocation('b', 'foreign', 300, expected=(ExpectedPortion(300, D7, 'verified allocation'),))], TODAY)
        self.assertEqual((result.confirmed, result.remaining, result.unknown), (400, 600, 0))
        self.assertEqual((result.first_available, result.next_date, result.next_quantity, result.complete_date), (TODAY, D3, 300, D7))
        self.assertEqual(result.sources['foreign']['allocated'], 600)

    def test_unreserved_stock_not_counted(self):
        result = project_line(100, [], TODAY)
        self.assertEqual((result.confirmed, result.unallocated, result.unknown), (0, 100, 100))
        self.assertIsNone(result.complete_date)

    def test_reservation_unverified(self):
        result = project_line(100, [Allocation('w', 'warehouse', 100)], TODAY)
        self.assertEqual(result.confirmed, 0)
        self.assertIsNone(result.first_available)

    def test_shared_order_without_attribution(self):
        result = project_line(300, [Allocation('a','foreign',300,source_ref='order-1')], TODAY)
        self.assertEqual(result.unknown, 300)
        self.assertIsNone(result.complete_date)
        self.assertEqual(order_completion_portion(300, 1000, 1000, D7, coverage_verified=False), ())

    def test_order_complete_bound_only_allocated_share(self):
        portions = order_completion_portion(300, 1000, 1000, D7, coverage_verified=True)
        self.assertEqual(portions[0].quantity, 300)
        self.assertEqual(portions[0].day, D7)
        self.assertEqual(order_completion_portion(300, 1100, 1000, D7, coverage_verified=True), ())

    def test_partial_market_without_date(self):
        result = project_line(100, [Allocation('a','market',100,confirmed=30)], TODAY)
        self.assertEqual((result.confirmed,result.remaining,result.unknown), (30,70,70))
        self.assertIsNone(result.complete_date)

    def test_partial_timeline_not_full_date(self):
        result = project_line(100, [Allocation('a','foreign',60,expected=(ExpectedPortion(60,D3,'stored'),))], TODAY)
        self.assertEqual((result.next_quantity,result.unknown,result.unallocated), (60,40,40))
        self.assertIsNone(result.complete_date)

    def test_overdue_not_ready(self):
        result = project_line(100,[Allocation('a','foreign',100,expected=(ExpectedPortion(100,TODAY-timedelta(days=1),'stored'),))],TODAY)
        self.assertEqual(result.confirmed,0)
        self.assertIsNone(result.next_date)
        self.assertIn('overdue_forecast',result.notes)

    def test_overallocation_fails_closed(self):
        result = project_line(100,[Allocation('a','warehouse',80,80),Allocation('b','foreign',50)],TODAY)
        self.assertEqual(result.status,'discrepancy')
        self.assertEqual(result.confirmed,0)
        self.assertIsNone(result.complete_date)

    def test_forecast_quantity_exceeds_share(self):
        result = project_line(100,[Allocation('a','foreign',100,30,(ExpectedPortion(100,D3,'stored'),))],TODAY)
        self.assertEqual(result.status,'discrepancy')
        self.assertFalse(result.timeline)

    def test_ready_and_zero(self):
        for qty in (0,100):
            result = project_line(qty,[Allocation('a','warehouse',qty,qty)],TODAY)
            self.assertEqual(result.status,'ready')
            self.assertEqual(result.complete_date,TODAY)

    def test_same_day_portions(self):
        result = project_line(50,[Allocation('a','foreign',20,expected=(ExpectedPortion(20,D3,'order 1'),)),Allocation('b','market',30,expected=(ExpectedPortion(30,D3,'order 2'),))],TODAY)
        self.assertEqual(result.next_quantity,50)
        self.assertEqual(result.complete_date,D3)

    def test_decimal_and_invalid(self):
        result = project_line('0.3',[Allocation('a','warehouse','0.1','0.1'),Allocation('b','market','0.2','0.2')],TODAY)
        self.assertEqual(result.confirmed,Decimal('0.3'))
        for invalid in ('NaN','Infinity',-1):
            with self.assertRaises(ValueError): project_line(invalid,[],TODAY)
        with self.assertRaises(ValueError): project_line(100,[Allocation('a','market',50),Allocation('a','foreign',50)],TODAY)

    def test_unverified_source_fails_closed(self):
        result = project_line(100,[Allocation('a','warehouse',30,30),Allocation('b','unverified',70)],TODAY)
        self.assertEqual(result.status,'discrepancy')
        self.assertEqual(result.confirmed,0)
        self.assertIsNone(result.complete_date)

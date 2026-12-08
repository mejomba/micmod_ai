from datetime import date, datetime, timedelta, timezone as utc_timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase, SimpleTestCase, override_settings
from django.utils import timezone

from micmod_base.base import Currency
from .currency_history import TEHRAN
from .models import CurrencyAmount
from .historical_rmb import document_rmb_rate, historical_rmb_rate

DAY = date(2026, 11, 30)
TODAY = DAY + timedelta(days=5)


@override_settings(USE_TZ=True)
class HistoricalRMBRateTests(TestCase):
    def setUp(self):
        self.rmb = Currency.objects.create(title='Yuan', title_en='RMB')
        self.usd = Currency.objects.create(title='Dollar', title_en='USD')

    def at(self, day=DAY, hour=12):
        return timezone.make_aware(datetime.combine(day, datetime.min.time()).replace(hour=hour), TEHRAN)

    def add(self, value, timestamp, currency=None, deleted=False):
        # Bulk insert bypasses BaseModel logging and user-dependent save hooks.
        row = CurrencyAmount(currency=currency or self.rmb, open_rate=Decimal(value),
                             created_date=timestamp, is_deleted=deleted)
        return CurrencyAmount.objects.bulk_create([row])[0]

    def read(self, day=DAY):
        return historical_rmb_rate(day, today=TODAY)

    def test_latest_valid_rate_in_day_with_pk_tie_break(self):
        self.add('100', self.at(hour=8))
        self.add('200.1234', self.at(hour=10))
        self.add('201.2345', self.at(hour=10))
        self.add('999', self.at(hour=11), deleted=True)
        self.add('999', self.at(hour=12), self.usd)
        self.add('0', self.at(hour=13))
        self.add('-1', self.at(hour=14))
        self.add('999', None)
        self.add('999', self.at(DAY + timedelta(days=1), hour=0))
        with self.assertNumQueries(1):
            result = self.read()
        self.assertEqual(result.status, 'available')
        self.assertEqual(result.rate, Decimal('201.2345'))
        self.assertEqual(result.rate_date, DAY)
        self.assertFalse(result.is_fallback)

    def test_previous_rate_and_actual_date_without_future_leak(self):
        old = DAY - timedelta(days=2)
        self.add('120', self.at(old))
        self.add('999', self.at(DAY + timedelta(days=1)))
        result = self.read()
        self.assertEqual((result.status, result.rate, result.rate_date, result.requested_date),
                         ('fallback', Decimal('120'), old, DAY))
        self.assertTrue(result.is_fallback)

    def test_no_valid_rate(self):
        self.add('50', self.at(), self.usd)
        self.add('0', self.at())
        self.add('80', self.at(DAY + timedelta(days=1)))
        result = self.read()
        self.assertEqual(result.status, 'unavailable')
        self.assertIsNone(result.rate)
        self.assertIsNone(result.rate_date)

    def test_future_then_reopening_after_rate_recorded(self):
        self.add('100', self.at())
        future = TODAY + timedelta(days=1)
        with self.assertNumQueries(0):
            self.assertEqual(self.read(future).status, 'pending')
        self.add('200', self.at(future))
        self.assertEqual(historical_rmb_rate(future, today=future).rate, Decimal('200'))

    @patch('requests.sessions.Session.request')
    def test_no_external_source_or_document_write(self, external):
        self.add('120', self.at())
        document = SimpleNamespace(pk=11, created_date=self.at(), currency_amount=999,
                                   sale_type_multi_condition=[{'type': 'cash', 'amount': '1'}])
        before = dict(document.__dict__)
        with self.assertNumQueries(1):
            result = document_rmb_rate(document, today=TODAY)
        self.assertEqual(result.rate, Decimal('120'))
        self.assertEqual(document.__dict__, before)
        external.assert_not_called()

    def test_no_stale_cache_after_rate_correction(self):
        row = self.add('100', self.at())
        self.assertEqual(self.read().rate, Decimal('100'))
        CurrencyAmount.objects.filter(pk=row.pk).update(open_rate=Decimal('123.4567'))
        self.assertEqual(self.read().rate, Decimal('123.4567'))

    def test_tehran_boundary_and_own_document_date(self):
        # 20:30 UTC is midnight in Tehran on the following day.
        before = datetime(2026, 11, 29, 20, 29, tzinfo=utc_timezone.utc)
        after = datetime(2026, 11, 29, 20, 30, tzinfo=utc_timezone.utc)
        self.add('100', before)
        self.add('200', after)
        quotation = SimpleNamespace(pk=1, created_date=before)
        factor = SimpleNamespace(pk=2, created_date=after, q=quotation)
        self.assertEqual(document_rmb_rate(quotation, today=TODAY).rate, Decimal('100'))
        result = document_rmb_rate(factor, today=TODAY)
        self.assertEqual(result.requested_date, DAY)
        self.assertEqual(result.rate, Decimal('200'))
        self.assertEqual(factor.created_date, after)
        self.assertEqual(quotation.created_date, before)

    def test_new_and_missing_date(self):
        self.add('100', self.at(TODAY))
        result = document_rmb_rate(SimpleNamespace(pk=None, created_date=None), today=TODAY)
        self.assertTrue(result.is_provisional)
        self.assertEqual((result.requested_date, result.rate), (TODAY, Decimal('100')))
        with self.assertNumQueries(0):
            missing = document_rmb_rate(SimpleNamespace(pk=1, created_date=None), today=TODAY)
        self.assertEqual(missing.status, 'missing_date')
        self.assertFalse(missing.is_provisional)


class HistoricalRMBFailureTests(SimpleTestCase):
    @patch('inquiry.historical_rmb.CurrencyAmount.objects.filter', side_effect=RuntimeError('test failure'))
    def test_query_failure_is_read_only_error(self, query):
        with self.assertLogs('inquiry.historical_rmb', level='ERROR'):
            result = historical_rmb_rate(DAY, today=TODAY)
        self.assertEqual(result.status, 'error')
        self.assertIsNone(result.rate)
        self.assertEqual(result.requested_date, DAY)
        query.assert_called_once()

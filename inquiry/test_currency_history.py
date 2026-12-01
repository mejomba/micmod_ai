from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from micmod_base.base import Currency
from .models import CurrencyAmount, MarketCurrencyDailyRate
from .currency_history import compare_history, sync_history
from .tgju_history import DailyRate, HistoryError, parse_html, parse_row, parse_date, symbol_for

DAY = date(2026, 11, 30)
ROW = ['450,900', '448,300', '450,900', '448,400', '6700', '1.49%', '2026/11/30', '1405/09/09']


class TGJUParserTests(SimpleTestCase):
    def test_daily_archive_and_dates(self):
        html = '<table class="history-table"><tr>' + ''.join('<td>%s</td>' % x for x in ROW) + '</tr></table>'
        row = parse_html(html)[0]
        self.assertEqual(row.day, DAY)
        self.assertEqual(row.closing, Decimal('448400'))
        self.assertEqual(parse_date('۱۴۰۵/۰۹/۰۹'), DAY)

    def test_reject_bad_date_and_ohlc(self):
        for index, value in [(7, '1405/09/08'), (3, '0'), (3, '999999')]:
            row = ROW.copy()
            row[index] = value
            with self.assertRaises(HistoryError):
                parse_row(row)

    @override_settings(TGJU_CURRENCY_SYMBOLS={'test': 'price_gbp', 'bad': 'https://example.com'})
    def test_mapping(self):
        self.assertEqual(symbol_for(Currency(title_en='RMB')), 'price_cny')
        self.assertEqual(symbol_for(Currency(title_en='test')), 'price_gbp')
        self.assertIsNone(symbol_for(Currency(title_en='bad')))


class CurrencyHistoryTests(TestCase):
    def setUp(self):
        self.currency = Currency.objects.create(title='Yuan', title_en='RMB')
        self.symbol = 'price_cny'

    def rate(self, closing):
        return DailyRate(DAY, Decimal('100'), Decimal('90'), Decimal('200'), Decimal(closing))

    @patch('inquiry.currency_history.fetch_history')
    def test_missing_refresh_and_source_isolation(self, fetch):
        fetch.return_value = [self.rate('120')]
        self.assertEqual(sync_history(self.currency, self.symbol, DAY, DAY, 'missing')['created'], 1)
        fetch.return_value = [self.rate('130')]
        self.assertEqual(sync_history(self.currency, self.symbol, DAY, DAY, 'missing')['unchanged'], 1)
        self.assertEqual(MarketCurrencyDailyRate.objects.get().closing, Decimal('120'))
        self.assertEqual(sync_history(self.currency, self.symbol, DAY, DAY, 'refresh')['updated'], 1)
        self.assertEqual(MarketCurrencyDailyRate.objects.get().closing, Decimal('130'))
        self.assertFalse(CurrencyAmount.objects.filter(currency=self.currency).exists())

    @patch('inquiry.currency_history.fetch_history', side_effect=HistoryError('unavailable'))
    def test_failure_does_not_change_storage(self, fetch):
        with self.assertRaises(HistoryError):
            sync_history(self.currency, self.symbol, DAY, DAY, 'refresh')
        self.assertFalse(MarketCurrencyDailyRate.objects.exists())

    def test_latest_portal_record_and_carried_dates(self):
        from django.conf import settings
        from .currency_history import TEHRAN
        def at(hour):
            value = datetime(2026, 11, 29, hour)
            return timezone.make_aware(value, TEHRAN) if settings.USE_TZ else value
        CurrencyAmount.objects.create(currency=self.currency, open_rate=100, created_date=at(10))
        CurrencyAmount.objects.create(currency=self.currency, open_rate=120, created_date=at(11))
        CurrencyAmount.objects.create(currency=self.currency, open_rate=200, created_date=at(12), is_deleted=True)
        MarketCurrencyDailyRate.objects.create(currency=self.currency, symbol=self.symbol, day=DAY,
                                                opening=100, low=90, high=130, closing=100)
        self.assertIsNone(compare_history(self.currency, self.symbol, DAY, DAY)['rows'][0]['portal'])
        row = compare_history(self.currency, self.symbol, DAY, DAY, effective=True)['rows'][0]
        self.assertTrue(row['carried'])
        self.assertEqual(row['portal'], Decimal('120'))
        self.assertEqual(row['percent'], Decimal('20.00'))

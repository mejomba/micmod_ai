from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from micmod_base.base import Currency
from .models import CurrencyAmount, MarketCurrencyDailyRate
from .currency_history import compare_history, sync_history
from .tgju_history import DailyRate, HistoryError, parse_html, parse_row, parse_date, symbol_for, fetch_history

DAY = date(2026, 11, 30)
ROW = ['450,900', '448,300', '450,900', '448,400', '6700', '1.49%', '2026/11/30', '1405/09/09']


class TGJUParserTests(SimpleTestCase):
    def test_daily_archive_and_dates(self):
        html = '<table class="history-table"><tr>' + ''.join('<td>%s</td>' % x for x in ROW) + '</tr></table>'
        row = parse_html(html)[0]
        self.assertEqual(row.day, DAY)
        self.assertEqual(row.high, Decimal('450900'))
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
        for alias in ('RMB', 'CNY', 'yuan'):
            with self.subTest(alias=alias):
                self.assertEqual(symbol_for(Currency(title_en=alias)), 'transfer_cny')
        self.assertEqual(symbol_for(Currency(title_en='USD')), 'price_dollar_rl')
        self.assertEqual(symbol_for(Currency(title_en='EUR')), 'price_eur')
        self.assertEqual(symbol_for(Currency(title_en='AED')), 'price_aed')
        self.assertEqual(symbol_for(Currency(title_en='test')), 'price_gbp')
        self.assertIsNone(symbol_for(Currency(title_en='bad')))


class CurrencyHistoryTests(TestCase):
    def setUp(self):
        self.currency = Currency.objects.create(title='Yuan', title_en='RMB')
        self.symbol = 'transfer_cny'

    def rate(self, closing, high='200'):
        return DailyRate(DAY, Decimal('100'), Decimal('90'), Decimal(high), Decimal(closing))

    @patch('inquiry.currency_history.fetch_history')
    def test_missing_refresh_and_source_isolation(self, fetch):
        fetch.return_value = [self.rate('120')]
        self.assertEqual(sync_history(self.currency, self.symbol, DAY, DAY, 'missing')['created'], 1)
        fetch.return_value = [self.rate('130', '210')]
        self.assertEqual(sync_history(self.currency, self.symbol, DAY, DAY, 'missing')['unchanged'], 1)
        self.assertEqual(MarketCurrencyDailyRate.objects.get().closing, Decimal('120'))
        self.assertEqual(MarketCurrencyDailyRate.objects.get().high, Decimal('200'))
        self.assertEqual(compare_history(self.currency, self.symbol, DAY, DAY)['rows'][0]['market'], Decimal('200'))
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(sync_history(self.currency, self.symbol, DAY, DAY, 'refresh')['updated'], 1)
        self.assertEqual(MarketCurrencyDailyRate.objects.get().closing, Decimal('130'))
        self.assertEqual(MarketCurrencyDailyRate.objects.get().high, Decimal('210'))
        self.assertEqual(compare_history(self.currency, self.symbol, DAY, DAY)['rows'][0]['market'], Decimal('210'))
        self.assertFalse(CurrencyAmount.objects.filter(currency=self.currency).exists())

    @patch('inquiry.currency_history.fetch_history')
    def test_remittance_does_not_reuse_or_overwrite_cash_history(self, fetch):
        old = MarketCurrencyDailyRate.objects.create(currency=self.currency, symbol='price_cny', day=DAY,
                                                     opening=100, low=90, high=130, closing=100)
        self.assertIsNone(compare_history(self.currency, self.symbol, DAY, DAY)['rows'][0]['market'])
        fetch.return_value = [self.rate('120')]
        self.assertEqual(sync_history(self.currency, self.symbol, DAY, DAY, 'missing')['created'], 1)
        fetch.assert_called_once_with('transfer_cny', DAY, DAY)
        self.assertEqual(compare_history(self.currency, self.symbol, DAY, DAY)['rows'][0]['market'], Decimal('200'))
        old.refresh_from_db()
        self.assertEqual(old.high, Decimal('130'))
        self.assertEqual(MarketCurrencyDailyRate.objects.count(), 2)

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
        self.assertEqual(row['market'], Decimal('130'))
        self.assertEqual(row['delta'], Decimal('-10'))
        self.assertEqual(row['percent'], Decimal('-7.69'))
        self.assertEqual(compare_history(self.currency, self.symbol, DAY, DAY, effective=True)['mean_percent'], Decimal('-7.69'))

    @patch('inquiry.currency_history.fetch_history')
    def test_existing_daily_high_drives_actual_comparison_without_fetch(self, fetch):
        from django.conf import settings
        from .currency_history import TEHRAN
        ts = datetime(2026, 11, 30, 12)
        if settings.USE_TZ:
            ts = timezone.make_aware(ts, TEHRAN)
        CurrencyAmount.objects.create(currency=self.currency, open_rate=150, created_date=ts)
        MarketCurrencyDailyRate.objects.create(currency=self.currency, symbol=self.symbol, day=DAY,
                                                opening=100, low=90, high=200, closing=120)
        result = compare_history(self.currency, self.symbol, DAY, date(2026, 12, 1))
        first, missing = result['rows']
        self.assertEqual(first['portal'], Decimal('150'))
        self.assertEqual(first['market'], Decimal('200'))
        self.assertEqual([first[key] for key in ('opening', 'low', 'high', 'closing')],
                         [Decimal('100'), Decimal('90'), Decimal('200'), Decimal('120')])
        self.assertTrue(all(missing[key] is None for key in ('opening', 'low', 'high', 'closing')))
        self.assertEqual(first['delta'], Decimal('-50'))
        self.assertEqual(first['percent'], Decimal('-25.00'))
        self.assertIsNone(missing['market'])
        self.assertIsNone(missing['percent'])
        self.assertEqual(result['mean_percent'], Decimal('-25.00'))
        self.assertEqual(result['matched_count'], 1)
        self.assertEqual(MarketCurrencyDailyRate.objects.get().closing, Decimal('120'))
        self.assertEqual(CurrencyAmount.objects.get(currency=self.currency).open_rate, Decimal('150'))
        fetch.assert_not_called()

    @patch('inquiry.currency_history.fetch_history')
    def test_all_market_rate_bases_use_existing_ohlc_without_fetch(self, fetch):
        from django.conf import settings
        from .currency_history import TEHRAN
        ts = datetime(2026, 11, 30, 12)
        if settings.USE_TZ:
            ts = timezone.make_aware(ts, TEHRAN)
        CurrencyAmount.objects.create(currency=self.currency, open_rate=150, created_date=ts)
        MarketCurrencyDailyRate.objects.create(currency=self.currency, symbol=self.symbol, day=DAY,
                                                opening=100, low=90, high=200, closing=120)
        for basis, market, delta, pct in (
            ('opening', '100', '50', '50.00'),
            ('low', '90', '60', '66.67'),
            ('high', '200', '-50', '-25.00'),
            ('closing', '120', '30', '25.00'),
        ):
            with self.subTest(basis=basis):
                result = compare_history(self.currency, self.symbol, DAY, DAY, market_rate=basis)
                row = result['rows'][0]
                self.assertEqual(row['market'], Decimal(market))
                self.assertEqual([row[key] for key in ('opening', 'low', 'high', 'closing')],
                                 [Decimal('100'), Decimal('90'), Decimal('200'), Decimal('120')])
                self.assertEqual(row['delta'], Decimal(delta))
                self.assertEqual(row['percent'], Decimal(pct))
                self.assertEqual(result['mean_percent'], Decimal(pct))
                self.assertEqual(result['matched_count'], 1)
        with self.assertRaises(ValueError):
            compare_history(self.currency, self.symbol, DAY, DAY, market_rate='fetched_at')
        fetch.assert_not_called()


class TGJUFetchTests(SimpleTestCase):
    def response(self, *, payload=None, html='', status=200):
        response = MagicMock(status_code=status, text=html)
        response.json.return_value = payload
        return response

    @patch('inquiry.tgju_history.time.sleep')
    @patch('inquiry.tgju_history.requests.Session')
    def test_paginated_history_and_filter_parameters(self, session, sleep):
        client = session.return_value.__enter__.return_value
        older = ['100', '90', '120', '110', '10', '10%', '2026/11/29', '1405/09/08']
        client.get.side_effect = [
            self.response(html='<html></html>'),
            self.response(payload={'data': [ROW], 'recordsFiltered': 2}),
            self.response(payload={'data': [older], 'recordsFiltered': 2}),
        ]
        rows = fetch_history('transfer_cny', date(2026, 11, 29), DAY)
        self.assertEqual([r.day for r in rows], [date(2026, 11, 29), DAY])
        archive = 'https://www.tgju.org/profile/transfer_cny/history'
        self.assertEqual(client.get.call_args_list[0].args[0], archive)
        for call in client.get.call_args_list[1:]:
            self.assertEqual(call.args[0], 'https://api.tgju.org/v1/market/indicator/summary-table-data/transfer_cny')
            self.assertEqual(call.kwargs['headers']['Referer'], archive)
        params = client.get.call_args_list[2].kwargs['params']
        self.assertEqual(params['start'], 1)
        self.assertEqual(params['from'], '1405/09/08')
        self.assertEqual(params['to'], '1405/09/09')

    @patch('inquiry.tgju_history.requests.Session')
    def test_refuses_http_block(self, session):
        client = session.return_value.__enter__.return_value
        client.get.return_value = self.response(status=403)
        with self.assertRaises(HistoryError):
            fetch_history('transfer_cny', DAY, DAY)
        self.assertEqual(client.get.call_count, 1)

    @patch('inquiry.tgju_history.requests.Session')
    def test_invalid_symbol_does_not_make_network_request(self, session):
        for symbol in ('transfer_cny/../price_cny', 'transfer_other', 'https://example.com', None):
            with self.subTest(symbol=symbol), self.assertRaises(HistoryError):
                fetch_history(symbol, DAY, DAY)
        session.assert_not_called()

    @patch('inquiry.tgju_history.requests.Session')
    def test_html_short_range_no_ajax(self, session):
        client = session.return_value.__enter__.return_value
        client.get.return_value = self.response(html='<table class="history-table"><tr>' +
            ''.join('<td>%s</td>' % cell for cell in ROW) + '</tr></table>')
        self.assertEqual(fetch_history('transfer_cny', DAY, DAY)[0].closing, Decimal('448400'))
        self.assertEqual(client.get.call_count, 1)


class CurrencyHistoryFormTests(TestCase):
    def setUp(self):
        self.currency = Currency.objects.create(title='Yuan', title_en='RMB')

    def make_form(self, start='1405/09/08', end='1405/09/09'):
        from .currency_history_views import CurrencyHistoryForm
        return CurrencyHistoryForm({'currency': self.currency.pk, 'start': start,
                                    'end': end, 'basis': 'actual'})

    @patch('inquiry.currency_history_views.market_today', return_value=DAY)
    def test_calendar_widget_and_manual_dates(self, today):
        from django import forms
        form = self.make_form('۱۴۰۵/۰۹/۰۸', '1405-09-09')
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['end'], DAY)
        for name in ('start', 'end'):
            self.assertIs(type(form.fields[name].widget), forms.TextInput)
            markup = str(form[name])
            self.assertIn('history-jalali-picker', markup)
            self.assertNotIn('jalali_date-date', markup)
            self.assertNotIn('hasDatepicker', markup)
        self.assertNotIn('django_jalali', str(form.media))
        self.assertEqual(form['end'].value(), '1405-09-09')
        self.assertTrue(self.make_form('2026-11-29', '2026-11-30').is_valid())

    @patch('inquiry.currency_history_views.market_today', return_value=DAY)
    def test_market_rate_form_defaults_and_validation(self, today):
        from .currency_history_views import CurrencyHistoryForm
        original = self.make_form()
        self.assertTrue(original.is_valid(), original.errors)
        self.assertEqual(original.cleaned_data['market_rate'], 'high')
        self.assertEqual(original['market_rate'].value(), 'high')
        for choice in ('opening', 'low', 'high', 'closing'):
            form = CurrencyHistoryForm({**original.data, 'market_rate': choice})
            self.assertTrue(form.is_valid(), form.errors)
            self.assertEqual(form.cleaned_data['market_rate'], choice)
        for choice in ('fetched_at', ''):
            form = CurrencyHistoryForm({**original.data, 'market_rate': choice})
            self.assertFalse(form.is_valid())
            self.assertIn('market_rate', form.errors)

    @patch('inquiry.currency_history_views.market_today', return_value=DAY)
    def test_range_validation_preserved(self, today):
        self.assertFalse(self.make_form('1405/09/09', '1405/09/08').is_valid())
        self.assertFalse(self.make_form('1405/09/09', '1405/09/10').is_valid())
        self.assertFalse(self.make_form('1395/01/01', '1405/09/09').is_valid())
        self.assertFalse(self.make_form('1405/07/31', '1405/09/09').is_valid())


class CurrencyHistoryViewTests(TestCase):
    def setUp(self):
        from types import SimpleNamespace
        from django.test import RequestFactory
        self.factory = RequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, is_superuser=True)
        self.currency = Currency.objects.create(title='Yuan', title_en='RMB')
        self.values = {'currency': self.currency.pk, 'start': '1405/09/08',
                       'end': '1405/09/09', 'basis': 'effective', 'market_rate': 'closing'}

    @patch('inquiry.currency_history_views.market_today', return_value=DAY)
    @patch('inquiry.currency_history_views.sync_history')
    @patch('inquiry.currency_history_views.render')
    def test_comparison_preserves_range_without_sync(self, render, sync, today):
        from .currency_history_views import currency_history_view
        MarketCurrencyDailyRate.objects.create(currency=self.currency, symbol='transfer_cny', day=DAY,
                                                opening=100, low=90, high=200, closing=120)
        request = self.factory.get('/currency_amount/history/', self.values)
        request.user = self.user
        currency_history_view(request)
        sync.assert_not_called()
        context = render.call_args.args[2]
        self.assertEqual(context['form']['start'].value(), self.values['start'])
        self.assertEqual(context['form']['end'].value(), self.values['end'])
        self.assertEqual(context['sync_fields']['start'], self.values['start'])
        self.assertEqual(context['sync_fields']['end'], self.values['end'])
        self.assertEqual(context['sync_fields']['basis'], 'effective')
        self.assertEqual(len(context['rows']), 2)
        self.assertEqual(context['rows'][-1]['market'], Decimal('120'))
        self.assertEqual(context['sync_fields']['market_rate'], 'closing')
        self.assertEqual(context['market_rate_label_key'], 'currency_history_market_rate_closing')
        self.assertEqual(context['symbol'], 'transfer_cny')
        self.assertEqual(context['source_url'], 'https://www.tgju.org/profile/transfer_cny/history')

    @patch('inquiry.currency_history_views.market_today', return_value=DAY)
    @patch('inquiry.currency_history_views.cache.add', return_value=True)
    @patch('inquiry.currency_history_views.messages.success')
    @patch('inquiry.currency_history_views.sync_history',
           return_value={'created': 0, 'updated': 0, 'unchanged': 0})
    def test_sync_redirect_preserves_range_and_basis(self, sync, success, cache_add, today):
        from urllib.parse import parse_qs, urlsplit
        from .currency_history_views import currency_history_view
        request = self.factory.post('/currency_amount/history/', {**self.values, 'mode': 'refresh'})
        request.user = self.user
        response = currency_history_view(request)
        self.assertEqual(response.status_code, 302)
        query = parse_qs(urlsplit(response.url).query)
        self.assertEqual(query, {key: [str(value)] for key, value in self.values.items()})
        sync.assert_called_once_with(self.currency, 'transfer_cny', date(2026, 11, 29), DAY, 'refresh')
        self.assertFalse(CurrencyAmount.objects.filter(currency=self.currency).exists())


class CurrencyHistoryPermissionTests(SimpleTestCase):
    def setUp(self):
        from django.test import RequestFactory
        self.factory = RequestFactory()

    def user(self, *, accounting=False, superuser=False, staff=False):
        from types import SimpleNamespace
        groups = MagicMock()
        groups.filter.return_value.exists.return_value = accounting
        groups.values_list.return_value = [('accounting_user',)] if accounting else [('sales_user',)]
        return SimpleNamespace(is_authenticated=True, is_superuser=superuser,
                               is_staff=staff, groups=groups)

    def test_non_accounting_and_staff_cannot_read_or_sync(self):
        from django.core.exceptions import PermissionDenied
        from .currency_history_views import currency_history_view
        for user in (self.user(), self.user(staff=True)):
            for method in ('get', 'post'):
                with self.subTest(method=method, staff=user.is_staff):
                    request = getattr(self.factory, method)('/currency_amount/history/')
                    request.user = user
                    with patch('inquiry.currency_history_views.compare_history') as compare, \
                         patch('inquiry.currency_history_views.sync_history') as sync:
                        with self.assertRaises(PermissionDenied):
                            currency_history_view(request)
                        compare.assert_not_called()
                        sync.assert_not_called()

    def test_accounting_and_superuser_share_page_and_link_access(self):
        from accounts.templatetags.accounts_tag import has_group
        from .currency_history_views import can_sync
        for user in (self.user(accounting=True), self.user(superuser=True)):
            self.assertTrue(can_sync(user))
            self.assertTrue(has_group(user, 'accounting_user'))
        self.assertFalse(has_group(self.user(staff=True), 'accounting_user'))

    def test_anonymous_redirects_to_login(self):
        from django.contrib.auth.models import AnonymousUser
        from .currency_history_views import currency_history_view
        request = self.factory.get('/currency_amount/history/')
        request.user = AnonymousUser()
        self.assertEqual(currency_history_view(request).status_code, 302)

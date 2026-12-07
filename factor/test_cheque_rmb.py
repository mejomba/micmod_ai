"""Cheque RMB date lookup, scoped grant and read-only regression tests."""
import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from django.core import signing

from factor.cheque_rmb import (SALT, MAX_DATES, MAX_AGE, editor_config,
                               cheque_rmb_rates, receipt_day)
from inquiry.currency_history import TEHRAN
from inquiry.historical_rmb import HistoricalRMBRate
from inquiry.models import CurrencyAmount
from micmod_base.base import Currency

DAY = date(2026, 11, 30)
TODAY = date(2026, 12, 6)


def user(pk=1, permission='factor.view_factor', active=True, authenticated=True):
    return SimpleNamespace(pk=pk, is_authenticated=authenticated, is_active=active,
                           has_perm=lambda p: p == permission)


def grant(account, kind='factor'):
    return signing.dumps({'user': str(account.pk), 'kind': kind}, salt=SALT)


def request_for(values, account=None, token=None, method='get'):
    account = account or user()
    params = {'receipt': values}
    factory = RequestFactory()
    request = getattr(factory, method)('/factor/sale-conditions/cheque-rmb-rates/',
                                       params, HTTP_X_SAC_RMB_TOKEN=token or '')
    request.user = account
    return request


class ChequeRMBEndpointTests(SimpleTestCase):
    def test_strict_dates(self):
        for value in ('2026-2-01', '2026-02-30', '1405/09/13', '2026-11-30T00:00:00Z',
                      '9999-12-31', '', '2026-11-30 '):
            with self.subTest(value=value), self.assertRaises(ValueError):
                receipt_day(value)
        self.assertEqual(receipt_day('2024-02-29'), date(2024, 2, 29))

    @patch('factor.cheque_rmb.historical_rmb_rate')
    def test_batch_dedup_and_calendar_rollover(self, lookup):
        lookup.side_effect = lambda day: HistoricalRMBRate(day, day, Decimal('461300.1254'), 'available')
        account = user()
        response = cheque_rmb_rates(request_for(
            ['2026-11-30', '2026-11-30', '2026-12-31', '2024-02-29'], account, grant(account)))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)['rates']
        self.assertEqual(len(data), 3)
        self.assertEqual(data['2026-11-30']['basis']['en'], '2026/12/01')
        self.assertEqual(data['2026-12-31']['basis']['en'], '2027/01/01')
        self.assertEqual(data['2024-02-29']['basis']['en'], '2024/03/01')
        self.assertEqual(data['2026-11-30']['rate'], '461,300.1254')
        self.assertEqual([call.args[0] for call in lookup.call_args_list],
                         [date(2026, 12, 1), date(2027, 1, 1), date(2024, 3, 1)])
        self.assertIn('no-store', response['Cache-Control'])

    @patch('factor.cheque_rmb.historical_rmb_rate')
    def test_access_denied_before_any_rate_lookup(self, lookup):
        allowed = user()
        valid = grant(allowed)
        for account, token in (
            (allowed, ''), (allowed, valid + 'bad'),
            (user(pk=2), valid), (user(permission=None), valid),
            (user(active=False), valid), (user(authenticated=False), valid),
            (allowed, grant(allowed, 'quotation')),
        ):
            with self.subTest(account=account, token=token):
                self.assertEqual(cheque_rmb_rates(request_for(['2026-11-30'], account, token)).status_code, 403)
        with patch('django.core.signing.time.time', return_value=1000):
            old = grant(allowed)
        with patch('django.core.signing.time.time', return_value=1000 + MAX_AGE + 1):
            self.assertEqual(cheque_rmb_rates(request_for(['2026-11-30'], allowed, old)).status_code, 403)
        lookup.assert_not_called()

    @patch('factor.cheque_rmb.historical_rmb_rate')
    def test_invalid_batch_and_post_do_not_query(self, lookup):
        account = user()
        token = grant(account)
        for values in ([], ['2026-11-30', 'not-a-date'], ['2026-11-30'] * (MAX_DATES + 1)):
            self.assertEqual(cheque_rmb_rates(request_for(values, account, token)).status_code, 400)
        self.assertEqual(cheque_rmb_rates(request_for(['2026-11-30'], account, token, 'post')).status_code, 405)
        lookup.assert_not_called()

    def test_editor_grant_requires_correct_model_and_permission(self):
        for kind, model, perm in (
            ('factor', 'factor.factor', 'factor.view_factor'),
            ('quotation', 'micmod_base.quotation', 'micmod_base.view_quotation'),
        ):
            account = user(permission=perm)
            request = request_for([], account)
            instance = SimpleNamespace(_meta=SimpleNamespace(label_lower=model))
            with patch('factor.cheque_rmb.reverse', return_value='/rates'):
                config = editor_config(request, instance, kind)
                self.assertIsNotNone(config)
                self.assertEqual(signing.loads(config['token'], salt=SALT),
                                 {'user': str(account.pk), 'kind': kind})
                self.assertIn('sac_cheque_rmb_title', config['labels']['fa'])
                self.assertIsNone(editor_config(request, instance, 'invalid'))
                self.assertIsNone(editor_config(request, SimpleNamespace(), kind))
                self.assertIsNone(editor_config(request_for([], user(permission=None)), instance, kind))


@override_settings(USE_TZ=True)
class ChequeRMBIntegrationTests(TestCase):
    def setUp(self):
        self.rmb = Currency.objects.create(title='Yuan', title_en='RMB')
        self.usd = Currency.objects.create(title='Dollar', title_en='USD')
        self.account = user(permission='micmod_base.view_quotation')
        self.token = grant(self.account, 'quotation')

    def add(self, day, rate, currency=None, deleted=False):
        stamp = timezone.make_aware(datetime.combine(day, datetime.min.time()), TEHRAN)
        CurrencyAmount.objects.bulk_create([CurrencyAmount(
            currency=currency or self.rmb, open_rate=Decimal(rate),
            created_date=stamp, is_deleted=deleted)])

    @patch('inquiry.historical_rmb.market_today', return_value=TODAY)
    @patch('requests.sessions.Session.request')
    def test_real_lookup_next_day_fallback_future_and_no_external(self, external, today):
        self.add(DAY, '100')
        self.add(DAY + timedelta(days=1), '200.1254')
        self.add(DAY + timedelta(days=2), '999', self.usd)
        self.add(DAY + timedelta(days=2), '900', deleted=True)
        self.add(DAY + timedelta(days=3), '300')
        values = [DAY.isoformat(), (DAY + timedelta(days=1)).isoformat(),
                  TODAY.isoformat(), (DAY - timedelta(days=3)).isoformat()]
        with self.assertNumQueries(3):
            response = cheque_rmb_rates(request_for(values, self.account, self.token))
        data = json.loads(response.content)['rates']
        self.assertEqual(data[values[0]]['status'], 'available')
        self.assertEqual(data[values[0]]['rate'], '200.1254')
        self.assertEqual(data[values[1]]['status'], 'fallback')
        self.assertEqual(data[values[1]]['basis']['en'], '2026/12/02')
        self.assertEqual(data[values[1]]['recorded']['en'], '2026/12/01')
        self.assertEqual(data[values[2]]['status'], 'pending')
        self.assertIsNone(data[values[2]]['rate'])
        self.assertEqual(data[values[3]]['status'], 'unavailable')
        self.assertIsNone(data[values[3]]['rate'])
        external.assert_not_called()

"""Read the public TGJU history table; no credentials or private API access."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
import re
import time

import jdatetime
import requests
from django.conf import settings

DEFAULT_SYMBOLS = {
    'rmb': 'transfer_cny', 'cny': 'transfer_cny', 'yuan': 'transfer_cny',
    'dollar': 'price_dollar_rl', 'usd': 'price_dollar_rl',
    'ero': 'price_eur', 'eur': 'price_eur', 'euro': 'price_eur',
    'emirates dirham': 'price_aed', 'aed': 'price_aed',
}
DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')
HISTORY_URL = 'https://www.tgju.org/profile/{}/history'
TABLE_URL = 'https://api.tgju.org/v1/market/indicator/summary-table-data/{}'


class HistoryError(Exception):
    pass


def valid_symbol(symbol):
    # The yuan remittance series is distinct from the cash-market price series.
    return isinstance(symbol, str) and bool(re.fullmatch(r'(?:price_[a-z0-9_]{1,60}|transfer_cny)', symbol))


def symbol_for(currency):
    mapping = dict(DEFAULT_SYMBOLS)
    mapping.update({str(k).strip().lower(): v for k, v in
                    getattr(settings, 'TGJU_CURRENCY_SYMBOLS', {}).items()})
    symbol = mapping.get(currency.title_en.strip().lower())
    return symbol if valid_symbol(symbol) else None


def normalize(value):
    return str(value).translate(DIGITS).replace('\u200f', '').replace('\u200e', '').strip()


def parse_date(value):
    raw = normalize(value).replace('-', '/')
    if not re.fullmatch(r'\d{4}/\d{1,2}/\d{1,2}', raw):
        raise ValueError('Invalid date')
    year, month, day = map(int, raw.split('/'))
    if 1300 <= year < 1600:
        return jdatetime.date(year, month, day).togregorian()
    if 1900 <= year < 2200:
        return date(year, month, day)
    raise ValueError('Invalid year')


def jalali(day):
    return jdatetime.date.fromgregorian(date=day).strftime('%Y/%m/%d')


def price(value):
    try:
        result = Decimal(normalize(value).replace(',', '').replace('٬', '').replace('٫', '.'))
        if not result.is_finite() or result <= 0 or result >= 10**14 or result.as_tuple().exponent < -4:
            raise ValueError
        return result
    except (InvalidOperation, ValueError):
        raise HistoryError('Invalid TGJU price')


@dataclass(frozen=True)
class DailyRate:
    day: date
    opening: Decimal
    low: Decimal
    high: Decimal
    closing: Decimal


def parse_row(row):
    if not isinstance(row, (list, tuple)) or len(row) != 8:
        raise HistoryError('Unexpected TGJU history columns')
    try:
        day = parse_date(row[6])
        if parse_date(row[7]) != day:
            raise ValueError('Inconsistent dates')
    except (ValueError, TypeError) as exc:
        raise HistoryError('Invalid TGJU history date') from exc
    opening, low, high, closing = map(price, row[:4])
    if not (low <= opening <= high and low <= closing <= high):
        raise HistoryError('Invalid TGJU OHLC range')
    return DailyRate(day, opening, low, high, closing)


class HistoryTableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.row = None
        self.cell = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            if self.depth:
                self.depth += 1
            elif 'history-table' in dict(attrs).get('class', '').split():
                self.depth = 1
        if self.depth == 1:
            if tag == 'tr':
                self.row = []
            elif tag == 'td' and self.row is not None:
                self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.depth == 1:
            if tag == 'td' and self.cell is not None and self.row is not None:
                self.row.append(''.join(self.cell).strip())
                self.cell = None
            elif tag == 'tr' and self.row is not None:
                if self.row:
                    self.rows.append(self.row)
                self.row = None
        if tag == 'table' and self.depth:
            self.depth -= 1


def parse_html(html):
    parser = HistoryTableParser()
    parser.feed(html)
    if not parser.rows:
        raise HistoryError('TGJU history table not found')
    return [parse_row(row) for row in parser.rows]


def collect_unique(rows):
    by_day = {}
    for row in rows:
        if row.day in by_day and by_day[row.day] != row:
            raise HistoryError('Conflicting TGJU daily rates')
        by_day[row.day] = row
    return by_day


def _get(session, url, **kwargs):
    try:
        response = session.get(url, timeout=(5, 12), allow_redirects=False, **kwargs)
        if response.status_code != 200:
            raise HistoryError('TGJU returned HTTP %s' % response.status_code)
        return response
    except requests.RequestException as exc:
        raise HistoryError('TGJU connection failed') from exc


def fetch_history(symbol, start, end):
    """Fetch complete requested window or fail; never silently save a partial response.

    The HTML archive covers recent days. Older windows use the public website's
    DataTables transport (not a subscribed API). No authentication bypass.
    """
    if not valid_symbol(symbol) or start > end:
        raise HistoryError('Invalid history request')
    if (end - start).days > 1826:
        raise HistoryError('History range is limited to five years')
    url = HISTORY_URL.format(symbol)
    with requests.Session() as session:
        session.headers.update({'User-Agent': 'MicmodPortal/1.0 (currency history)',
                                'Accept': 'text/html, application/json'})
        # The public archive is also a useful independent format check.
        response = _get(session, url)
        try:
            recent = collect_unique(parse_html(response.text))
        except HistoryError:
            recent = {}
        today = datetime.now(ZoneInfo('Asia/Tehran')).date()
        # The public archive normally ends on the most recent completed session.
        # A trailing holiday/today is left blank, not interpreted as a zero rate.
        recent_end = max(recent) if recent else None
        tail_is_recent = recent_end is not None and today - timedelta(days=3) <= recent_end <= today and end <= today
        if recent and min(recent) <= start <= recent_end and (recent_end >= end or tail_is_recent):
            return [recent[d] for d in sorted(recent) if start <= d <= end]
        # Request all rows in the selected window, respecting pagination.
        page_size = 250
        offset = 0
        all_rows = {}
        expected_count = None
        for page in range(10):
            params = {'lang': 'fa', 'draw': page + 1, 'start': offset,
                      'length': page_size, 'search': '', 'order_col': '',
                      'order_dir': '', 'from': jalali(start), 'to': jalali(end),
                      'convert_to_ad': 1}
            for i in range(8):
                prefix = 'columns[%s]' % i
                params.update({prefix + '[data]': i, prefix + '[name]': '',
                               prefix + '[searchable]': 'true', prefix + '[orderable]': 'true',
                               prefix + '[search][value]': '', prefix + '[search][regex]': 'false'})
            response = _get(session, TABLE_URL.format(symbol), params=params,
                            headers={'Accept': 'application/json', 'Referer': url,
                                     'Origin': 'https://www.tgju.org'})
            try:
                payload = response.json()
                raw_rows = payload['data']
                if not isinstance(raw_rows, list):
                    raise ValueError
                count = int(payload['recordsFiltered'])
                if count < 0:
                    raise ValueError
            except (ValueError, KeyError, TypeError) as exc:
                raise HistoryError('Unexpected TGJU history response') from exc
            if expected_count is not None and count != expected_count:
                raise HistoryError('TGJU row count changed during pagination')
            expected_count = count
            parsed = collect_unique(parse_row(row) for row in raw_rows)
            if len(parsed) != len(raw_rows) or set(parsed) & set(all_rows):
                raise HistoryError('TGJU returned duplicate pages')
            if any(not start <= day <= end for day in parsed):
                raise HistoryError('TGJU ignored the requested date filter')
            all_rows.update(parsed)
            offset += len(raw_rows)
            if offset > count:
                raise HistoryError('Inconsistent TGJU row count')
            if offset == count:
                if any(start <= d <= end and d not in all_rows for d in recent):
                    raise HistoryError('TGJU history omitted dates visible in its archive')
                return [all_rows[d] for d in sorted(all_rows)]
            if not raw_rows:
                raise HistoryError('Incomplete TGJU history')
            time.sleep(0.25)
        raise HistoryError('TGJU pagination limit reached')

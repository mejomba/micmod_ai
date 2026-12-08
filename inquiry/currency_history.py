from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import CurrencyAmount, MarketCurrencyDailyRate
from .tgju_history import fetch_history, jalali, HistoryError

TEHRAN = ZoneInfo('Asia/Tehran')
DEFAULT_MARKET_RATE = 'high'
MARKET_RATE_FIELDS = ('opening', 'low', 'high', 'closing')


def market_today():
    return datetime.now(TEHRAN).date()


def sync_history(currency, symbol, start, end, mode):
    if mode not in ('missing', 'refresh'):
        raise ValueError('Invalid sync mode')
    fetch_start, fetch_end = start, end
    if mode == 'missing':
        saved = set(MarketCurrencyDailyRate.objects.filter(currency=currency, symbol=symbol,
                    day__range=(start, end)).values_list('day', flat=True))
        missing = [start + timedelta(days=i) for i in range((end - start).days + 1)
                   if start + timedelta(days=i) not in saved]
        if not missing:
            return {'created': 0, 'updated': 0, 'unchanged': len(saved)}
        # Request only the envelope of uncovered calendar days. Weekends may
        # still require a lookup; previously stored observations remain immutable.
        fetch_start, fetch_end = missing[0], missing[-1]
    rows = fetch_history(symbol, fetch_start, fetch_end)
    if not rows:
        return {'created': 0, 'updated': 0, 'unchanged': 0}
    # Serialize writers for the same currency; network IO happens before the lock.
    counts = dict(created=0, updated=0, unchanged=0)
    with transaction.atomic():
        type(currency).objects.select_for_update().get(pk=currency.pk)
        for row in rows:
            if not start <= row.day <= end:
                raise HistoryError('TGJU date outside requested range')
            values = dict(opening=row.opening, low=row.low, high=row.high, closing=row.closing)
            obj, created = MarketCurrencyDailyRate.objects.get_or_create(
                currency=currency, symbol=symbol, day=row.day, defaults=values)
            if created:
                counts['created'] += 1
            elif mode == 'refresh':
                for key, value in values.items():
                    setattr(obj, key, value)
                obj.save(update_fields=[*values, 'fetched_at'])
                counts['updated'] += 1
            else:
                counts['unchanged'] += 1
    return counts


def _boundary(day):
    result = datetime.combine(day, time.min)
    return timezone.make_aware(result, TEHRAN) if settings.USE_TZ else result


def _local_day(value):
    if timezone.is_aware(value):
        return timezone.localtime(value, TEHRAN).date()
    return value.date()


def compare_history(currency, symbol, start, end, effective=False, *, market_rate=DEFAULT_MARKET_RATE):
    """Compare the portal rate to the selected TGJU OHLC field per Tehran date."""
    if market_rate not in MARKET_RATE_FIELDS:
        raise ValueError('Invalid TGJU market rate basis')
    qs = CurrencyAmount.objects.filter(currency=currency, is_deleted=False,
                                       created_date__isnull=False, open_rate__gt=0)
    portal = {}
    for timestamp, rate in qs.filter(created_date__gte=_boundary(start),
                                      created_date__lt=_boundary(end + timedelta(days=1))).order_by(
                                          'created_date', 'pk').values_list('created_date', 'open_rate'):
        portal[_local_day(timestamp)] = rate
    market_qs = MarketCurrencyDailyRate.objects.filter(currency=currency, symbol=symbol,
                                                        day__range=(start, end))
    market = {obj.day: obj for obj in market_qs}
    previous = None
    if effective:
        seed = qs.filter(created_date__lt=_boundary(start)).order_by('-created_date', '-pk').first()
        if seed:
            previous = (_local_day(seed.created_date), seed.open_rate)
    rows = []
    differences = []
    day = start
    while day <= end:
        actual = portal.get(day)
        if actual is not None:
            previous = (day, actual)
        internal = actual if actual is not None else (previous[1] if effective and previous else None)
        market_obj = market.get(day)
        # The validated selection changes only the comparison, not stored OHLC.
        external = getattr(market_obj, market_rate) if market_obj else None
        delta = internal - external if internal is not None and external is not None else None
        percent = delta * 100 / external if delta is not None else None
        if percent is not None:
            differences.append(percent)
        # Include every stored OHLC value for independent chart series.
        # The market field remains the selected basis for the comparison table.
        ohlc = {field: getattr(market_obj, field) if market_obj else None
                for field in MARKET_RATE_FIELDS}
        rows.append(dict(day=day.isoformat(), jalali=jalali(day),
                         portal=internal, market=external, delta=delta, **ohlc,
                         percent=percent.quantize(Decimal('.01')) if percent is not None else None,
                         carried=actual is None and internal is not None,
                         portal_day=previous[0].isoformat() if internal is not None and previous else None))
        day += timedelta(days=1)
    return {'rows': rows, 'market_count': len(market), 'portal_count': len(portal),
            'matched_count': len(differences),
            'mean_percent': (sum(differences) / len(differences)).quantize(Decimal('.01')) if differences else None,
            'last_sync': max((obj.fetched_at for obj in market.values()), default=None)}

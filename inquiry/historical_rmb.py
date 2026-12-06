"""Read-only historical RMB information for sales documents.

The date is a Tehran calendar day, not the timestamp of a payment or sale.
No operational rate, document field, or external market data is changed.
"""
import logging
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

from .currency_history import _boundary, _local_day, market_today
from .models import CurrencyAmount

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HistoricalRMBRate:
    requested_date: Optional[date] = None
    rate_date: Optional[date] = None
    rate: Optional[Decimal] = None
    status: str = 'missing_date'
    is_provisional: bool = False
    currency: str = 'RMB'
    unit: str = 'IRR/RMB'

    @property
    def is_fallback(self):
        return self.status == 'fallback'


def historical_rmb_rate(day, *, today=None):
    """Select one portal rate at or before the end of day, without caching.

    RMB is the established Currency.title_en in the portal. A case-insensitive
    match avoids assuming a deployment-specific primary key.
    """
    result = HistoricalRMBRate(requested_date=day)
    if day is None:
        return result
    try:
        if day > (today if today is not None else market_today()):
            return replace(result, status='pending')
        record = (CurrencyAmount.objects.filter(
            currency__title_en__iexact='RMB', is_deleted=False,
            created_date__isnull=False, open_rate__gt=0,
            created_date__lt=_boundary(day + timedelta(days=1)),
        ).order_by('-created_date', '-pk')
          .values_list('created_date', 'open_rate').first())
        if record is None:
            return replace(result, status='unavailable')
        timestamp, rate = record
        rate_day = _local_day(timestamp)
        return replace(result, rate=rate, rate_date=rate_day,
                       status='available' if rate_day == day else 'fallback')
    except Exception:
        logger.exception('Could not read historical RMB rate for %s', day)
        return replace(result, status='error')


def document_rmb_rate(document, *, today=None, created_date=None):
    """Use only the document's own creation date; never its linked document."""
    try:
        today = today if today is not None else market_today()
        # Some legacy document views format the instance timestamp in-place.
        created = created_date if created_date is not None else getattr(document, 'created_date', None)
        if isinstance(created, datetime):
            return historical_rmb_rate(_local_day(created), today=today)
        if isinstance(created, date):
            return historical_rmb_rate(created, today=today)
        if not getattr(document, 'pk', None):
            return replace(historical_rmb_rate(today, today=today), is_provisional=True)
        return HistoricalRMBRate()
    except Exception:
        logger.exception('Could not determine document creation day for historical RMB')
        return HistoricalRMBRate(status='error')

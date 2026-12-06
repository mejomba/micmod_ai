"""Presentation-only historical rate for the existing sales editor."""
import logging
from datetime import date

import jdatetime
from django import template

from inquiry.historical_rmb import HistoricalRMBRate, document_rmb_rate

register = template.Library()
logger = logging.getLogger(__name__)


def date_labels(day):
    if day is None:
        return {'fa': '—', 'en': '—'}
    return {
        'fa': jdatetime.date.fromgregorian(date=day).strftime('%Y/%m/%d'),
        'en': day.strftime('%Y/%m/%d'),
    }


@register.inclusion_tag('factor/partial/sale_document_rmb_rate.html')
def sale_document_rmb_rate(form, document_type='factor', created_date=None):
    # The existing editor determines visibility (including the selected sale
    # type's label). A disabled select can still show a multi-condition editor.
    # Do not independently suppress its rate merely because the PK differs.
    # Only skip a non-multi instance with no sale type field at all.
    instance = form.instance
    sale_type = form.fields.get('sale_type')
    if instance.sale_type_id != 53 and sale_type is None:
        return {'show': False}
    try:
        result = (document_rmb_rate(instance, created_date=created_date)
                  if isinstance(created_date, date) else document_rmb_rate(instance))
        # CurrencyAmount stores 4 decimal places. Preserve all meaningful digits;
        # format Decimal directly, never convert to a JavaScript Number or float.
        rate_text = format(result.rate, ',f') if result.rate is not None else '—'
        if '.' in rate_text:
            rate_text = rate_text.rstrip('0').rstrip('.')
        return {
            'show': True,
            'document_type': document_type,
            'result': result,
            'rate_text': rate_text,
            'requested': date_labels(result.requested_date),
            'recorded': date_labels(result.rate_date),
        }
    except Exception:
        # A presentation/conversion failure must not block the sales editor.
        logger.exception('Could not render historical RMB rate for document %s',
                         getattr(instance, 'pk', None))
        return {
            'show': True, 'document_type': document_type,
            'result': HistoricalRMBRate(status='error'),
            'rate_text': '—', 'requested': date_labels(None),
            'recorded': date_labels(None),
        }


@register.simple_tag(takes_context=True)
def sale_cheque_rmb_config(context, form, document_type='factor'):
    from factor.cheque_rmb import editor_config
    return editor_config(context.get('request'), form.instance, document_type)

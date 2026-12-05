"""Presentation-only historical rate for the existing sales editor."""
import jdatetime
from django import template

from inquiry.historical_rmb import document_rmb_rate

register = template.Library()


def date_labels(day):
    if day is None:
        return {'fa': '—', 'en': '—'}
    return {
        'fa': jdatetime.date.fromgregorian(date=day).strftime('%Y/%m/%d'),
        'en': day.strftime('%Y/%m/%d'),
    }


@register.inclusion_tag('factor/partial/sale_document_rmb_rate.html')
def sale_document_rmb_rate(form, document_type='factor'):
    # Do not query for a permanently hidden, non-multi-condition editor.
    # An editable sale type can reveal it client-side without a second request.
    instance = form.instance
    sale_type = form.fields.get('sale_type')
    if instance.sale_type_id != 53 and (sale_type is None or sale_type.disabled):
        return {'show': False}
    result = document_rmb_rate(instance)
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

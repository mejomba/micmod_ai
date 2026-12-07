"""Read-only RMB lookup for dates selected in an authorized sales editor."""
import re
from datetime import date, timedelta

import jdatetime
from django.core import signing
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from inquiry.historical_rmb import historical_rmb_rate
from translator import get_text

SALT = 'factor.sale-cheque-rmb.v1'
MAX_AGE = 12 * 60 * 60
MAX_DATES = 101
PERMISSIONS = {
    'factor': ('factor.view_factor', 'factor.add_factor', 'factor.change_factor',
               'factor.delete_factor', 'factor.factor_send_or_delivery_factor'),
    'quotation': ('micmod_base.view_quotation', 'micmod_base.add_quotation',
                  'micmod_base.change_quotation', 'micmod_base.delete_quotation'),
}
LABEL_KEYS = (
    'sac_cheque_rmb_title', 'sac_cheque_rmb_basis', 'sac_rmb_recorded_date',
    'sac_rmb_unit', 'sac_rmb_pending', 'sac_rmb_unavailable', 'sac_rmb_error',
    'sac_cheque_rmb_missing', 'sac_cheque_rmb_loading', 'sac_cheque_rmb_fallback',
)


def permitted(user, kind):
    return bool(user and user.is_authenticated and user.is_active
                and any(user.has_perm(p) for p in PERMISSIONS.get(kind, ())))


def editor_config(request, instance, kind):
    """Issue a short-lived user-bound grant only from an already-rendered editor.

    The grant is for a currency/date lookup, not for accessing a document.
    No document IDs, customer data or payment data are exposed by the endpoint.
    """
    expected_model = {'factor': 'factor.factor', 'quotation': 'micmod_base.quotation'}.get(kind)
    if (request is None or expected_model is None
            or getattr(getattr(instance, '_meta', None), 'label_lower', None) != expected_model
            or not permitted(request.user, kind)):
        return None
    token = signing.dumps({'user': str(request.user.pk), 'kind': kind}, salt=SALT)
    return {
        'url': reverse('factor:cheque-rmb-rates'),
        'token': token,
        'labels': {lang: {key: get_text(key, lang) for key in LABEL_KEYS}
                   for lang in ('fa', 'en')},
    }


def receipt_day(value):
    # The existing editor stores the selected calendar day as YYYY-MM-DD
    # (UTC date component). Do not reinterpret it as a timestamp.
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise ValueError('Invalid receipt date')
    day = date.fromisoformat(value)
    if not 1800 <= day.year <= 2400:
        raise ValueError('Receipt date outside supported calendar range')
    return day


def labels(day):
    return None if day is None else {
        'fa': jdatetime.date.fromgregorian(date=day).strftime('%Y/%m/%d'),
        'en': day.strftime('%Y/%m/%d'),
    }


def cheque_rate(day):
    result = historical_rmb_rate(day + timedelta(days=1))
    value = format(result.rate, ',f') if result.rate is not None else None
    if value is not None and '.' in value:
        value = value.rstrip('0').rstrip('.')
    return {
        'status': result.status,
        'rate': value,
        'basis': labels(result.requested_date),
        'recorded': labels(result.rate_date),
    }


@never_cache
@require_GET
def cheque_rmb_rates(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Authentication required'}, status=403)
    try:
        grant = signing.loads(request.headers.get('X-SAC-RMB-Token', ''),
                              salt=SALT, max_age=MAX_AGE)
        if (not isinstance(grant, dict) or grant.get('user') != str(request.user.pk)
                or grant.get('kind') not in PERMISSIONS
                or not permitted(request.user, grant['kind'])):
            raise signing.BadSignature('Invalid grant')
    except (signing.BadSignature, TypeError, ValueError):
        return JsonResponse({'error': 'Permission denied'}, status=403)
    values = request.GET.getlist('receipt')
    if not values or len(values) > MAX_DATES:
        return JsonResponse({'error': 'Invalid date count'}, status=400)
    try:
        days = {value: receipt_day(value) for value in values}
    except ValueError:
        return JsonResponse({'error': 'Invalid receipt date'}, status=400)
    # One lookup per distinct date; no reads/writes of Factor/Quotation rows.
    return JsonResponse({'rates': {key: cheque_rate(day) for key, day in days.items()}})

"""Scoped, no-store AJAX quotation supply fragments."""
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from factor.supply_schedule_views import MAX_BATCH, REASONS, STATUS, number
from order.forecast_presentation import display_date, display_datetime, is_farsi, label, METHODS
from .models import Quotation
from .quotation_supply_read import load_quotation_supply

ISSUES = {**REASONS,
    'cancelled_quotation': ('پیش‌فاکتور لغو شده است.', 'Quotation cancelled.'),
    'unverified_invoice': ('ارتباط ردیف فاکتور، کالا، مشتری یا شواهد تأمین قابل تطبیق نیست.',
                           'Linked invoice, item, customer or supply evidence cannot be reconciled.'),
    'existing_order': ('سفارش مرتبط وجود دارد؛ سناریوی سفارش جدید محاسبه نشد.',
                       'A related order exists; no new-order scenario calculated.'),
    'missing_inquiry': ('استعلام خارجی معتبر و فعال برای این کالا موجود نیست.',
                        'No active, matching foreign inquiry.'),
    'expired_inquiry': ('اعتبار استعلام کافی نیست.', 'Inquiry validity has expired or is unverified.'),
    'missing_lead': ('زمان تولید مشخص و قابل تبدیل به روز نیست.', 'Production lead time is missing or ambiguous.'),
    'missing_method': ('روش حمل مشخص یا یکتا نیست.', 'Transport method is missing or ambiguous.'),
    'preview_unavailable': ('سیاست فعال یا پیش‌بینی یکتای معتبر وجود ندارد.',
                            'No eligible policy or single valid forecast.'),
}


def presentation(entry, fa):
    result = entry['result']
    ctx = {'fa': fa, 'reason': label(ISSUES, entry['reason'], fa) if entry['reason'] else None,
           'scenario_reason': label(ISSUES, entry['scenario_reason'], fa) if entry['scenario_reason'] else None,
           'result': None, 'stock': None, 'scenario': None, 'direct_orders': []}
    if result:
        conflict = result.status == 'discrepancy'
        ctx['result'] = dict(required=number(result.required),
            allocated=number(result.allocated), confirmed='—' if conflict else number(result.confirmed),
            remaining='—' if conflict else number(result.remaining),
            reserved=number(result.sources['warehouse']['allocated']),
            reserved_ready='—' if conflict else number(result.sources['warehouse']['confirmed']),
            foreign=number(result.sources['foreign']['allocated']),
            market=number(result.sources['market']['allocated']),
            unallocated=number(result.unallocated), unknown=number(result.unknown),
            status=label(STATUS, result.status, fa), conflict=conflict,
            complete=display_date(result.complete_date, fa),
            first=display_date(result.first_available, fa),
            next_date=display_date(result.next_date, fa),
            next_quantity=number(result.next_quantity) if result.next_date else '—',
            conditional=bool(result.timeline))
        ctx['timeline'] = [{'quantity': number(p.quantity), 'date': display_date(p.day, fa)}
                           for p in result.timeline]
    if entry['stock']:
        ctx['stock'] = {'quantity': number(entry['stock']['quantity']),
                        'at': display_datetime(entry['stock']['at'], fa)}
    if entry['scenario']:
        scenario = entry['scenario']
        ctx['scenario'] = {'date': display_date(scenario['date'], fa), 'quantity': number(scenario['quantity']),
                           'lead': scenario['lead'], 'method': label(METHODS, scenario['method'], fa),
                           'policy': scenario['policy'], 'assumptions': bool(scenario['assumptions'])}
    ctx['direct_orders'] = [{'quantity': number(order['quantity']), 'date': display_date(order['date'], fa)}
                            for order in entry['direct_orders']]
    return ctx


@login_required
@require_GET
@never_cache
def quotation_supply_schedule(request, pk):
    user = request.user
    if not user.is_active or not (user.has_perm('micmod_base.view_quotation') or
                                  user.has_perm('micmod_base.change_quotation')):
        return HttpResponseForbidden()
    quotation = get_object_or_404(Quotation.objects.get_access_object(user, q='all', lst=False)
                                  .filter(is_deleted=False), pk=pk)
    raw = request.GET.get('ids', '').split(',')
    if len(raw) > MAX_BATCH or any(not v.isascii() or not v.isdecimal() or len(v)>19 for v in raw):
        return JsonResponse({'error': 'invalid_ids'}, status=400)
    ids = {int(v) for v in raw}
    if not ids or min(ids)<=0 or max(ids)>9223372036854775807:
        return JsonResponse({'error': 'invalid_ids'}, status=400)
    fa = is_farsi(request)
    rows = load_quotation_supply(quotation, user, ids)
    fragments = {str(pk): render_to_string('micmod-base/quotation/partial/supply_schedule_result.html',
                                            presentation(row, fa)) for pk, row in rows.items()}
    response = JsonResponse({'rows': fragments})
    response['Cache-Control'] = 'private, no-store, max-age=0'
    return response

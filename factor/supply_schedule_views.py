"""Read-only, scoped AJAX fragments for saved invoice-line supply."""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache

from factor.models import Factor
from factor.services.supply_schedule_read import load_invoice_supply
from order.forecast_presentation import is_farsi, display_date, display_datetime, label

MAX_BATCH = 100
SOURCES = {'warehouse':('رزرو انبار','Warehouse reservation'),
           'foreign':('سفارش خارجی','Foreign order'),
           'market':('سفارش بازار','Market order'),
           'unverified':('منبع نامعتبر','Unverified source')}
STATUS = {'ready':('تأمین کامل','Fully supplied'), 'partial':('تأمین جزئی','Partially supplied'),
          'conditional':('پیش‌بینی مشروط','Conditional forecast'), 'unknown':('نامشخص','Unknown'),
          'discrepancy':('مغایرت تخصیص','Allocation discrepancy')}
REASONS = {
    'cancelled_invoice':('فاکتور لغو شده است.','Invoice cancelled.'),
    'posted_invoice':('فاکتور در سپیدار ثبت شده؛ رزرو جاری یا تحویل مشتری از این داده‌ها قابل استنباط نیست.',
                      'Invoice posted to Sepidar; current reservation or customer delivery cannot be inferred.'),
    'legacy_line':('ردیف از ساختار قدیمی تأمین استفاده می‌کند؛ تخصیص قابل تطبیق نیست.',
                   'Legacy supply structure; allocations cannot be reconciled here.'),
    'legacy_or_unreconciled_order':('ارتباط قدیمی یا تخصیص غیرقابل تطبیق سفارش.',
                                    'Legacy or unreconciled order allocation.'),
    'invalid_item':('کالای ردیف نامعتبر یا حذف‌شده است.','Invalid or deleted line item.'),
    'invalid_quantity':('مقدار نامعتبر یا ثبت‌نشده است.','Invalid or missing quantity.'),
    'invalid_source':('منبع تخصیص نامعتبر است.','Invalid allocation source.'),
    'invalid_order':('سفارش لغو شده، حذف شده یا نامعتبر است.','Cancelled, deleted or invalid order.'),
    'invalid_reservation':('رزرو انبار نامعتبر یا لغوشده است.','Invalid or cancelled reservation.'),
    'reservation_quantity_mismatch':('مقدار رزرو با تخصیص برابر نیست.','Reservation and allocation quantities differ.'),
    'reservation_pool_conflict':('رزروها با موجودی ثبت‌شده قابل تطبیق نیستند.',
                                 'Reservations cannot be reconciled with recorded stock.'),
    'stock_snapshot_missing':('موجودی محلی ثبت نشده؛ آمادگی تأیید نشده است.',
                              'No local stock snapshot; availability is unverified.'),
    'portal_reservation':('رزرو معتبر بر اساس آخرین موجودی محلی ثبت‌شده.',
                          'Valid reservation against the last recorded local stock.'),
    'partial_attributed_receipt':('رسید جزئی منتسب به همین ردیف؛ مازاد رزرو تأیید نشده است.',
                                  'Partial receipt attributed to this row; excess reservation unverified.'),
    'receipt_quantity_mismatch':('مقدار یا انبار رسید قابل تطبیق نیست.','Receipt quantity or warehouse mismatch.'),
    'order_claim_conflict':('مجموع تخصیص‌ها، کالا یا رسید سفارش مغایرت دارد.',
                            'Order allocation, item or receipt discrepancy.'),
    'order_coverage_unknown':('پوشش تخصیص‌های باقیمانده یا سهم رسید جزئی احراز نشده است.',
                              'Remaining claim coverage or partial-receipt attribution is unverified.'),
    'attributed_receipt':('رسید منتسب به همین ردیف، نه کل سفارش.','Receipt attributed to this row, not the entire order.'),
    'forecast_refresh_pending':('پیش‌بینی در صف به‌روزرسانی است.','Forecast refresh pending.'),
    'forecast_unavailable':('پیش‌بینی معتبر رسید کامل موجود نیست.','No valid complete-receipt forecast.'),
    'forecast_coverage_unknown':('پوشش مقادیر پیش‌بینی با سفارش فعلی قابل تطبیق نیست.',
                                  'Forecast quantities cannot be reconciled with the current order.'),
    'overdue_forecast':('تاریخ پیش‌بینی گذشته است؛ آمادگی امروز فرض نمی‌شود.',
                        'Forecast overdue; availability today is not assumed.'),
    'order_complete_receipt':('کران مشروط بر اساس رسید کامل سفارش، نه زمان دقیق سهم مشتری.',
                              'Conditional complete-order receipt bound, not an exact customer allocation date.'),
    'concurrent_change':('تخصیص هم‌زمان تغییر کرد؛ دوباره بارگذاری کنید.','Allocation changed; reload the schedule.'),
    'allocation_discrepancy':('مغایرت تخصیص؛ مقادیر تأمین و تاریخ‌ها قابل اتکا نیستند.',
                              'Allocation discrepancy; readiness and dates are withheld.'),
    'forecast_exceeds_allocation':('مقدار پیش‌بینی بیشتر از سهم تخصیص است.','Forecast exceeds allocated share.'),
    'overallocated_line':('مجموع تخصیص بیشتر از تعداد ردیف است.','Total allocation exceeds line quantity.'),
    'unallocated_quantity':('بخشی از تعداد ردیف بدون تخصیص است.','Part of the line has no allocation.'),
    'unknown_supply_date':('تاریخ بخشی از تعداد ردیف نامشخص است.','Some quantities have no verified supply date.'),
    'conditional_forecast':('تمام تاریخ‌های آینده مشروط هستند.','All future dates are conditional.'),
}


def number(value):
    text = format(value, ',f')
    return text.rstrip('0').rstrip('.') if '.' in text else text


def presentation(entry, fa):
    result = entry['result']
    ctx = {'fa':fa, 'reason':label(REASONS,entry['reason'],fa) if entry['reason'] else None,
           'summary':None, 'details':[], 'notes':[]}
    if result is None:
        return ctx
    conflict = result.status == 'discrepancy'
    ctx['summary'] = dict(
        required=number(result.required), allocated=number(result.allocated),
        confirmed='—' if conflict else number(result.confirmed),
        remaining='—' if conflict else number(result.remaining),
        unallocated=number(result.unallocated), unknown=number(result.unknown),
        first=display_date(result.first_available,fa), next_date=display_date(result.next_date,fa),
        next_quantity=number(result.next_quantity) if result.next_date else '—',
        complete=display_date(result.complete_date,fa), status=label(STATUS,result.status,fa),
        conflict=conflict, conditional=bool(result.timeline), ready_now=bool(result.confirmed))
    ctx['notes'] = [label(REASONS,n,fa) for n in result.notes]
    ctx['sources'] = [{'title':label(SOURCES,k,fa),'allocated':number(v['allocated']),
                       'confirmed':'—' if conflict else number(v['confirmed'])}
                      for k,v in result.sources.items() if k != 'unverified' or v['allocated']]
    for detail in entry['details']:
        a = detail['allocation']
        ctx['details'].append(dict(
            source=label(SOURCES,a.source,fa), allocated=number(a.quantity),
            confirmed='—' if conflict else number(a.confirmed),
            expected=[] if conflict else [{'quantity':number(p.quantity),'day':display_date(p.day,fa),
                                            'basis':label(REASONS,p.basis,fa)} for p in a.expected],
            issue=label(REASONS,detail['issue'],fa) if detail['issue'] else '—',
            ref=detail['ref'],url=detail['url'],
            stock_at=display_datetime(detail['stock_at'],fa) if detail['stock_at'] else None))
    return ctx


@login_required
@require_GET
@never_cache
def invoice_supply_schedule(request, pk):
    user = request.user
    if not user.is_active or not (user.has_perm('factor.view_factor') or user.has_perm('factor.change_factor')):
        return HttpResponseForbidden()
    factor = get_object_or_404(Factor.objects.get_access_object(user,q='all',lst=False).filter(is_deleted=False),pk=pk)
    raw = request.GET.get('ids','').split(',')
    if len(raw) > MAX_BATCH or any(not v.isascii() or not v.isdecimal() or len(v)>19 for v in raw):
        return JsonResponse({'error':'invalid_ids'},status=400)
    ids = {int(v) for v in raw}
    if not ids or min(ids)<=0 or max(ids)>9223372036854775807:
        return JsonResponse({'error':'invalid_ids'},status=400)
    fa = is_farsi(request)
    rows = load_invoice_supply(factor,user,ids)
    # No unrelated invoice row IDs, competing customer data or policy snapshots
    # are included. Unknown IDs are silently omitted.
    fragments = {str(pk):render_to_string('factor/partial/supply_schedule_result.html',
                                         presentation(row,fa)) for pk,row in rows.items()}
    response = JsonResponse({'rows':fragments})
    response['Cache-Control'] = 'private, no-store, max-age=0'
    return response

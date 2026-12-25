"""Phase 11A: read-only Quick GIO planning, based on stored milestone forecasts."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from math import isfinite

from django.contrib.contenttypes.models import ContentType
from django.db.models import (Case, When, Value, F, Q, Sum, Count, Subquery,
                              OuterRef, FloatField, BooleanField, DateTimeField)
from django.db.models.functions import Coalesce, Greatest, TruncDate
from django.utils import timezone

from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast
from .models import Order, GIOItem, PackingItem
from .scheduling_milestones import GIO_ENTRY, allocation_quantities, ORDER_HISTORY_STAGES
from .scheduling_rules import (GIO_REGISTRATION_STAGES, PACKING_ALLOCATION_STAGE,
                               TARGET, stage_state)
from .forecast_presentation import display_date, label, STATUSES, stage_label

GIO_STAGE = PACKING_ALLOCATION_STAGE  # existing forecast-stage contract
STAGE_FIELD = 'last_work_flow__current_state_name'
SORTS = {'date': ('planning_at', 'pk'), 'order': ('order_number', 'pk'),
         'quantity': ('-remaining_gio', 'pk'), 'stage': (STAGE_FIELD, 'pk'),
         'supplier': ('supplier_name', 'pk'), 'date_desc': ('-planning_at', 'pk')}


def can_plan(user):
    return bool(user.is_authenticated and user.is_active and
                user.has_perm('order.view_order') and
                user.has_perm('workflow.view_workflowforecast'))


def order_access_scope(user):
    """Order object visibility, including the additional MAC restriction."""
    if not user.is_authenticated or not user.is_active:
        return Order.objects.none()
    qs = Order.objects.get_access_object(user, lst=False)
    if not user.is_superuser and user.base_group == 'mac':
        qs = qs.filter(Q(buy_operator='mac') | Q(pay_operator='mac'))
    return qs


def scoped_orders(user, *, include_cancelled=False):
    """Same document scope as milestone history; exclude non-trade orders."""
    qs = order_access_scope(user).filter(is_deleted=False, is_wh=False, is_bazar=False)
    # Only the read-only centre explicitly opts in for cancellation review.
    return qs if include_cancelled else qs.filter(cancel=False,sales_admin_cancel=False)


def _sum(model, filters):
    rows = model._base_manager.filter(order_id=OuterRef('pk'), **filters)
    return Coalesce(Subquery(rows.order_by().values('order_id').annotate(
        total=Sum('quantity')).values('total')[:1], output_field=FloatField()),
        Value(0.0))


def allocation_queryset(qs):
    """SQL counterpart of allocation_quantities, for filtering/counting before paging.

    Separate correlated aggregates avoid multiplying GIO and Packing rows.
    Legacy consumption includes deleted GIO rows conservatively.
    """
    # final_quantity uses the first truthy value, not the first non-null value.
    qs = qs.annotate(effective_quantity=Case(
        When(Q(quantity_mac__isnull=False) & ~Q(quantity_mac=0), then=F('quantity_mac')),
        When(Q(quantity_trade__isnull=False) & ~Q(quantity_trade=0), then=F('quantity_trade')),
        default=Coalesce('quantity', Value(0.0)), output_field=FloatField()),
        active_gio=_sum(GIOItem, {'is_deleted':False, 'gio__is_deleted':False}),
        legacy_gio=_sum(GIOItem, {}),
        active_packing=_sum(PackingItem, {'is_deleted':False, 'packing__is_deleted':False}),
    ).annotate(
        remaining_gio=Greatest(F('effective_quantity')-F('active_gio'), Value(0.0)),
        selection_capacity=Greatest(F('effective_quantity')-F('legacy_gio'), Value(0.0)),
    ).annotate(
        allocation_problem=Case(
            When(Q(active_packing__gt=F('active_gio')) |
                 Q(active_gio__gt=F('effective_quantity')) |
                 Q(active_packing__gt=F('effective_quantity')) |
                 ~Q(legacy_gio=F('active_gio')), then=Value(True)),
            default=Value(False), output_field=BooleanField()),
        # Registration eligibility and the historical physical-stage readiness
        # projection are independent. The latter is revised in Phase 1B/1C.
        gio_registration_eligible=Case(
            When(Q(**{STAGE_FIELD+'__in':GIO_REGISTRATION_STAGES}) & Q(is_over=False) &
                 Q(remaining_gio__gt=0, selection_capacity__gt=0) &
                 Q(active_packing__lte=F('active_gio')) &
                 Q(active_gio__lte=F('effective_quantity')) &
                 Q(active_packing__lte=F('effective_quantity')), then=Value(True)),
            default=Value(False), output_field=BooleanField()),
        ready=Case(
            When(Q(**{STAGE_FIELD:GIO_STAGE}) &
                 Q(remaining_gio__gt=0, selection_capacity__gt=0) &
                 Q(active_packing__lte=F('active_gio')) &
                 Q(active_gio__lte=F('effective_quantity')) &
                 Q(active_packing__lte=F('effective_quantity')), then=Value(True)),
            default=Value(False), output_field=BooleanField()),
    )
    return qs


def ready_orders(user):
    return allocation_queryset(scoped_orders(user)).filter(gio_registration_eligible=True)


def _valid_quantity(requested, label='GIO'):
    try:
        amount = float(requested)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f'Invalid {label} quantity.')
    if not isfinite(amount) or amount <= 0:
        raise ValueError(f'Invalid {label} quantity.')
    return amount


def validate_gio_order(order, user=None):
    """Current registration-stage and document-scope gate; never a forecast."""
    if (order.is_deleted or order.cancel or order.sales_admin_cancel or
            order.is_wh or order.is_bazar or order.is_over or
            not order.last_work_flow_id or
            order.last_work_flow.current_state_name not in GIO_REGISTRATION_STAGES):
        raise ValueError('Order is not available for GIO.')
    if user is not None and not scoped_orders(user).filter(pk=order.pk).exists():
        raise ValueError('Order is not available for GIO.')


def validate_new_allocation(order, user, requested, gio=None):
    """Live gate, independent of forecast. Caller must lock Order for writes."""
    amount = _valid_quantity(requested)
    validate_gio_order(order, user)
    gio_rows = GIOItem._base_manager.filter(order=order).values_list(
        'quantity', 'is_deleted', 'gio__is_deleted')
    packing_rows = PackingItem._base_manager.filter(order=order).values_list(
        'quantity', 'is_deleted', 'packing__is_deleted')
    allocation = allocation_quantities(order.final_quantity, gio_rows, packing_rows,
        at_gio_stage=order.last_work_flow.current_state_name == PACKING_ALLOCATION_STAGE,
        gio_registration_eligible=True)
    if amount > allocation['ready_gio_quantity']:
        raise ValueError('Quantity exceeds live GIO capacity.')
    if gio is not None:
        if gio.is_deleted:
            raise ValueError('GIO is not available.')
        valid, error = order.validate_for_gio(amount, gio)
        if not valid:
            raise ValueError(error)
    return amount


def validate_gio_release(order_id, amount):
    """Under the Order lock, reject a release that creates or increases a deficit."""
    amount = Decimal(str(amount))
    if amount.is_finite() and amount <= 0:
        return
    gio = GIOItem.objects.filter(order_id=order_id, gio__is_deleted=False)
    packed = PackingItem.objects.filter(order_id=order_id, packing__is_deleted=False)
    message = 'GIO reduction would leave already packed quantity without GIO.'
    try:
        gio_total = sum(Decimal(str(value or 0)) for value in gio.values_list('quantity', flat=True))
        packed_total = sum(Decimal(str(value or 0)) for value in packed.values_list('quantity', flat=True))
        if (not amount.is_finite() or not Decimal(gio_total).is_finite()
                or not Decimal(packed_total).is_finite() or gio_total - amount < packed_total):
            raise ValueError(message)
    except ArithmeticError as exc:
        raise ValueError(message) from exc


def validate_gio_item_change(order, user, requested, gio, previous=None):
    """Standalone/legacy row change. Lock both affected orders in the caller.

    An unchanged row is historical evidence, not a new allocation. A move or
    increase must requalify. A reduction must preserve already packed units.
    """
    amount = _valid_quantity(requested)
    if gio is None or gio.is_deleted:
        raise ValueError('GIO is not available.')
    same_order = bool(previous and previous.pk and not previous.is_deleted
                      and previous.order_id == order.pk)
    same_parent = bool(same_order and previous.gio_id == gio.pk)
    old_amount = float(previous.quantity or 0) if same_order else 0
    if user is not None and not scoped_orders(user).filter(pk=order.pk).exists():
        raise ValueError('Order is not available for GIO.')
    if same_parent and amount == old_amount:
        return amount
    if not same_parent or amount > old_amount:
        validate_gio_order(order, user)
    if previous and previous.pk and not previous.is_deleted and previous.order_id and not same_order:
        source = previous.order
        if user is not None and not scoped_orders(user).filter(pk=source.pk).exists():
            raise ValueError('Previous order is not available for GIO.')
        validate_gio_release(source.pk, previous.quantity or 0)
    if same_order and amount < old_amount:
        validate_gio_release(order.pk, Decimal(str(old_amount)) - Decimal(str(amount)))
    duplicates = GIOItem._base_manager.filter(gio=gio, order=order, is_deleted=False)
    if previous and previous.pk:
        duplicates = duplicates.exclude(pk=previous.pk)
    if duplicates.exists():
        raise ValueError('Duplicate order in GIO.')
    delta = amount - old_amount
    if delta > 0:
        validate_new_allocation(order, user, delta, gio if not same_order else None)
    return amount


def planning_queryset(user):
    if not can_plan(user):
        return allocation_queryset(Order.objects.none())
    qs = allocation_queryset(scoped_orders(user)).filter(
        remaining_gio__gt=0).exclude(**{STAGE_FIELD:'مرحله نهایی'})
    ct = ContentType.objects.get_for_model(Order)
    forecasts = WorkflowForecast.objects.filter(content_type=ct,
        object_id=OuterRef('pk'), is_current=True).order_by('-revision')
    gio = forecasts.filter(target_stage=GIO_ENTRY, target_event='entry')
    packing = forecasts.filter(target_stage='order.first_packing_readiness', target_event='entry')
    receipt = forecasts.filter(target_stage=TARGET, target_event='exit')
    qs = qs.annotate(
        gio_at=Subquery(gio.values('effective_estimated_at')[:1]),
        gio_initial=Subquery(gio.values('initial_estimated_at')[:1]),
        gio_status=Subquery(gio.values('forecast_status')[:1]),
        packing_at=Subquery(packing.values('effective_estimated_at')[:1]),
        receipt_at=Subquery(receipt.values('effective_estimated_at')[:1]),
        supplier_name=Coalesce('supplier_mac__title', 'supplier_trade__title'),
        final_sku=Case(When(item_trade__isnull=False, then=F('item_trade__sku')),
                       default=F('item__sku')),
        final_part=Case(When(item_trade__isnull=False, then=F('item_trade__part_number')),
                        default=F('item__part_number')),
    ).annotate(
        # An old actual milestone is not a new forecast after a return.
        planning_at=Case(When(gio_status__in=['estimated','provisional','declared'],
                              then=F('gio_at')),
                         default=Value(None), output_field=DateTimeField()),
    ).annotate(planning_day=TruncDate('planning_at'), initial_day=TruncDate('gio_initial'))
    return qs


def flags(today):
    unknown = Q(ready=False, planning_at__isnull=True)
    overdue = Q(ready=False, planning_day__lt=today)
    slipped = Q(ready=False, planning_day__gt=F('initial_day'))
    return unknown, overdue | slipped


def filter_planning(qs, cleaned, today):
    for key, field in [('supplier','supplier_name'), ('brand','brand__title'),
                       ('stage',STAGE_FIELD), ('trade_user','trade_user__username'),
                       ('assignee','last_work_flow__to_user__username')]:
        if cleaned.get(key):
            qs = qs.filter(**{field+'__icontains':cleaned[key]})
    if cleaned.get('transport'):
        qs = qs.filter(transportation_method=cleaned['transport'])
    if cleaned.get('search'):
        term = cleaned['search']
        qs = qs.filter(Q(order_number__icontains=term) | Q(final_sku__icontains=term) |
                       Q(final_part__icontains=term))
    start, end = cleaned.get('date_from'), cleaned.get('date_to')
    period = cleaned.get('period')
    if period in ('today','tomorrow','3','7','14'):
        start = today + timedelta(days=1) if period == 'tomorrow' else today
        end = start if period in ('today','tomorrow') else today + timedelta(days=int(period))
    if start or end:
        dates = Q(ready=False, planning_at__isnull=False)
        if start:
            dates &= Q(planning_day__gte=start)
        if end:
            dates &= Q(planning_day__lte=end)
        if (not start or start <= today) and (not end or end >= today):
            dates |= Q(ready=True)
        qs = qs.filter(dates)
    unknown, delayed = flags(today)
    if cleaned.get('delayed'):
        qs = qs.filter(delayed)
    if cleaned.get('incomplete'):
        qs = qs.filter(unknown | Q(gio_status='incomplete'))
    return qs


def summary(qs, today):
    unknown, delayed = flags(today)
    def within(days):
        return Q(ready=False, planning_day__gte=today,
                 planning_day__lte=today+timedelta(days=days))
    return qs.aggregate(ready_count=Count('pk', filter=Q(ready=True)),
        within3=Count('pk', filter=within(3)), within7=Count('pk', filter=within(7)),
        attention=Count('pk', filter=unknown | delayed | Q(allocation_problem=True)),
        unknown=Count('pk', filter=unknown))


def page_rows(page, today, fa):
    """Fetch workflow history once for the visible page, never per row."""
    orders = list(page.object_list)
    events = defaultdict(list)
    ct = ContentType.objects.get_for_model(Order)
    for event in WorkFlow.objects.filter(content_type=ct, object_id__in=[o.pk for o in orders]
                                         ).order_by('object_id','created_date','pk'):
        events[event.object_id].append(event)
    for o in orders:
        state = stage_state(events[o.pk], ORDER_HISTORY_STAGES, 'order')
        day = o.planning_day
        distance = 0 if o.ready else (day-today).days if day else None
        delayed = not o.ready and bool(day and (day < today or (o.initial_day and day > o.initial_day)))
        reasons = {
            None: ('پیش‌بینی هنوز ذخیره نشده است.', 'No stored forecast yet.'),
            'actual': ('تاریخ واقعی ورود قبلی، مجوز ورود فعلی نیست.',
                       'Previous actual entry does not establish current readiness.'),
            'incomplete': ('اطلاعات لازم برای پیش‌بینی کامل نیست.', 'Forecast inputs are incomplete.'),
            'cancelled': ('نسخه ذخیره‌شده لغوشده است.', 'The stored revision is cancelled.'),
        }
        reason = reasons.get(o.gio_status, ('تاریخ معتبر در نسخه ذخیره‌شده موجود نیست.',
                                            'No valid date in the stored revision.'))
        yield dict(order=o, stage=stage_label(o.last_work_flow.current_state_name if o.last_work_flow else None,fa),
                   assignee=o.last_work_flow.to_user.username if o.last_work_flow and o.last_work_flow.to_user else '—',
                   stage_days=(today-timezone.localdate(state.entered_at)).days if state.entered_at else None,
                   gio_date=('اکنون' if fa else 'Now') if o.ready else display_date(o.planning_at,fa),
                   packing_date=display_date(o.packing_at,fa),
                   receipt_date=display_date(o.receipt_at,fa),
                   distance=distance, delayed=delayed, reason=reason[0 if fa else 1],
                   status=('آماده ثبت' if fa else 'Ready now') if o.ready else label(STATUSES,o.gio_status or 'missing',fa) if day else
                          ('نامشخص' if fa else 'Unknown'))

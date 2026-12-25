"""Phase 11B: live Packing balances and stored, conditional planning dates."""
from datetime import timedelta
from math import isfinite

from django.contrib.contenttypes.models import ContentType
from django.db.models import (BooleanField, Case, CharField, Count, DateField,
                              DateTimeField, F, FloatField, OuterRef, Q, Subquery, Value, When)
from django.db.models.functions import Coalesce, Greatest, Least, TruncDate
from extra_data.models import ItemWeight
from workflow.scheduling.models import WorkflowForecast

from .forecast_presentation import display_date, label, STATUSES, stage_label, METHODS
from .gio_planning import (GIO_STAGE, STAGE_FIELD, _sum, allocation_queryset,
                           can_plan, scoped_orders)
from .models import Order, GIOItem, PackingItem
from .scheduling_milestones import GIO_ENTRY
from .scheduling_rules import PACKING_ALLOCATION_STAGE

VALID_FORECASTS = ('estimated', 'provisional', 'declared')
SORTS = {'order': ('order_number', 'pk'), 'quantity': ('-remaining_packing', 'pk'),
         'stage': (STAGE_FIELD, 'pk'), 'supplier': ('supplier_name', 'pk')}


def packing_capacity_queryset(qs):
    """SQL equivalent of the allocation service, including legacy validator caps."""
    qs = allocation_queryset(qs).annotate(
        validator_gio=_sum(GIOItem, {'is_deleted': False}),
        validator_packed=_sum(PackingItem, {'is_deleted': False}),
        remaining_packing=Greatest(F('effective_quantity')-F('active_packing'), Value(0.0)),
    ).annotate(
        packing_problem=Case(
            When(Q(active_packing__gt=F('active_gio')) |
                 Q(active_gio__gt=F('effective_quantity')) |
                 Q(active_packing__gt=F('effective_quantity')) |
                 ~Q(validator_gio=F('active_gio')) |
                 ~Q(validator_packed=F('active_packing')) |
                 ~Q(legacy_gio=F('active_gio')), then=Value(True)),
            default=Value(False), output_field=BooleanField()),
        packing_ready_quantity=Case(
            When(Q(**{STAGE_FIELD:PACKING_ALLOCATION_STAGE}) & Q(is_over=False) &
                 Q(active_packing__lte=F('active_gio')) &
                 Q(active_gio__lte=F('effective_quantity')) &
                 Q(active_packing__lte=F('effective_quantity')),
                 then=Least(
                     Greatest(Least(F('effective_quantity'),F('active_gio'))-F('active_packing'),Value(0.0)),
                     Greatest(Least(F('effective_quantity'),F('validator_gio'))-F('validator_packed'),Value(0.0)))),
            default=Value(0.0), output_field=FloatField()),
    ).annotate(
        future_quantity=Greatest(F('remaining_packing')-F('packing_ready_quantity'),Value(0.0)),
    )
    return qs


def validate_new_packing_allocation(order, user, requested):
    """New rows only, inside the caller's transaction with Order locked."""
    try:
        amount = float(requested)
    except (TypeError, ValueError, OverflowError):
        raise ValueError('Invalid Packing quantity.')
    if not isfinite(amount) or amount <= 0:
        raise ValueError('Invalid Packing quantity.')
    scope = scoped_orders(user) if user is not None else Order.objects.filter(
        is_deleted=False, is_wh=False, is_bazar=False, cancel=False,
        sales_admin_cancel=False, is_over=False)
    row = packing_capacity_queryset(scope).filter(pk=order.pk).first()
    if row is None or row.packing_ready_quantity <= 0:
        raise ValueError('Order is not currently available for Packing.')
    if amount > row.packing_ready_quantity:
        raise ValueError('Quantity exceeds live Packing capacity.')
    return amount


def planning_queryset(user, today):
    if not can_plan(user):
        return Order.objects.none()
    qs = packing_capacity_queryset(scoped_orders(user)).filter(
        Q(remaining_packing__gt=0) | Q(packing_problem=True)
    ).exclude(**{STAGE_FIELD:'مرحله نهایی'})
    ct = ContentType.objects.get_for_model(Order)
    forecasts = WorkflowForecast.objects.filter(content_type=ct, object_id=OuterRef('pk'),
        is_current=True, target_event='entry').order_by('-revision')
    gio = forecasts.filter(target_stage=GIO_ENTRY)
    first = forecasts.filter(target_stage='order.first_packing_readiness')
    full = forecasts.filter(target_stage='order.full_packing_readiness')
    # An observation of earlier ready capacity is not a future forecast after
    # allocation changes or a workflow return. Never substitute it for a date.
    def future(rows):
        return rows.filter(forecast_status__in=VALID_FORECASTS).filter(
            Q(context_snapshot__result__ready_now__isnull=True) |
            ~Q(context_snapshot__result__ready_now=True))
    first_future, full_future = future(first), future(full)
    weights = ItemWeight.objects.filter(sku_id=OuterRef('final_item_id'),
        creator_user__isnull=False).order_by('-editor_user__groups__name','-created_date','-pk')
    qs = qs.annotate(
        final_item_id=Coalesce('item_trade_id','item_id'),
        final_sku=Case(When(item_trade__isnull=False,then=F('item_trade__sku')),default=F('item__sku')),
        final_part=Case(When(item_trade__isnull=False,then=F('item_trade__part_number')),default=F('item__part_number')),
        supplier_name=Coalesce('supplier_mac__title','supplier_trade__title'),
        gio_at=Subquery(gio.filter(forecast_status__in=VALID_FORECASTS).values('effective_estimated_at')[:1]),
        gio_actual=Subquery(gio.filter(forecast_status='actual').values('actual_at')[:1]),
        first_status=Subquery(first_future.values('forecast_status')[:1]),
        full_status=Subquery(full_future.values('forecast_status')[:1]),
        first_at=Subquery(first_future.values('effective_estimated_at')[:1]),
        full_at=Subquery(full_future.values('effective_estimated_at')[:1]),
        first_initial=Subquery(first_future.values('initial_estimated_at')[:1]),
        full_initial=Subquery(full_future.values('initial_estimated_at')[:1]),
        unit_weight=Subquery(weights.values('weight')[:1],output_field=FloatField()),
    ).annotate(
        planning_at=Case(
            When(future_quantity__lte=0,then=Value(None)),
            When(packing_problem=True,then=Value(None)),
            When(packing_ready_quantity__gt=0,then=F('full_at')),
            default=Coalesce('first_at','full_at'),output_field=DateTimeField()),
        initial_at=Case(
            When(packing_ready_quantity__gt=0,then=F('full_initial')),
            When(first_at__isnull=False,then=F('first_initial')),
            default=F('full_initial'),output_field=DateTimeField()),
        computed_weight=F('unit_weight')*F('remaining_packing'),
    ).annotate(
        planning_day=Case(
            When(Q(future_quantity__lte=0)&Q(packing_ready_quantity__gt=0),then=Value(today)),
            default=TruncDate('planning_at'),output_field=DateField()),
        initial_day=TruncDate('initial_at'),
    )
    return qs


def conditions(today):
    ready = Q(packing_ready_quantity__gt=0,future_quantity__lte=0)
    partial = Q(packing_ready_quantity__gt=0,future_quantity__gt=0)
    wait = Q(packing_ready_quantity__lte=0,ready=True)
    delayed = Q(future_quantity__gt=0) & (Q(planning_day__lt=today)|Q(planning_day__gt=F('initial_day')))
    incomplete = Q(packing_problem=True) | (Q(future_quantity__gt=0)&(Q(planning_at__isnull=True)|Q(full_at__isnull=True)))
    return ready, partial, wait, delayed, incomplete


def filter_planning(qs, cleaned, today):
    for key, field in [('supplier','supplier_name'),('brand','brand__title'),('stage',STAGE_FIELD),
                       ('trade_user','trade_user__username'),('assignee','last_work_flow__to_user__username')]:
        if cleaned.get(key):
            qs = qs.filter(**{field+'__icontains':cleaned[key]})
    if cleaned.get('transport'):
        qs = qs.filter(transportation_method=cleaned['transport'])
    if cleaned.get('search'):
        term = cleaned['search']
        qs = qs.filter(Q(order_number__icontains=term)|Q(final_sku__icontains=term)|Q(final_part__icontains=term))
    start,end = cleaned.get('date_from'),cleaned.get('date_to')
    period = cleaned.get('period')
    if period in ('today','tomorrow','3','7','14'):
        start = today+timedelta(days=1) if period=='tomorrow' else today
        end = start if period in ('today','tomorrow') else today+timedelta(days=int(period))
    if start:
        qs = qs.filter(planning_day__gte=start)
    if end:
        qs = qs.filter(planning_day__lte=end)
    ready,partial,wait,delayed,incomplete = conditions(today)
    states = {'ready':ready,'partial':partial,'wait':wait,'future':Q(packing_ready_quantity__lte=0,planning_at__isnull=False)&~wait,
              'delayed':delayed,'incomplete':incomplete}
    if cleaned.get('status') in states:
        qs = qs.filter(states[cleaned['status']])
    if cleaned.get('delayed'):
        qs = qs.filter(delayed)
    if cleaned.get('incomplete'):
        qs = qs.filter(incomplete)
    return qs


def summary(qs,today):
    ready,partial,wait,delayed,incomplete = conditions(today)
    return qs.aggregate(ready=Count('pk',filter=ready),partial=Count('pk',filter=partial),
        waiting=Count('pk',filter=wait),within3=Count('pk',filter=Q(future_quantity__gt=0,planning_day__gte=today,planning_day__lte=today+timedelta(days=3))),
        within7=Count('pk',filter=Q(future_quantity__gt=0,planning_day__gte=today,planning_day__lte=today+timedelta(days=7))),
        attention=Count('pk',filter=delayed|incomplete))


def page_rows(page,today,fa):
    for o in page.object_list:
        live = o.packing_ready_quantity
        future = o.future_quantity
        day = o.planning_day
        delayed = bool(future and day and (day<today or (o.initial_day and day>o.initial_day)))
        incomplete = bool(o.packing_problem or (future and (not o.planning_at or not o.full_at)))
        if live and future:
            status = ('آمادگی جزئی','Partially ready')
        elif live:
            status = ('آماده Packing','Ready for Packing')
        elif o.ready:
            status = ('آماده GIO؛ منتظر ثبت','Ready for GIO; awaiting registration')
        elif day:
            status = ('نزدیک به آمادگی','Upcoming')
        else:
            status = ('اطلاعات ناقص','Incomplete')
        first = ('اکنون','Now')[not fa] if live else display_date(None if o.packing_problem else o.first_at,fa)
        full = ('اکنون','Now')[not fa] if live and not future else display_date(None if o.packing_problem else o.full_at,fa)
        at_gio = o.last_work_flow and o.last_work_flow.current_state_name==GIO_STAGE
        gio = (display_date(o.gio_actual,fa) if o.gio_actual else ('مرحله GIO','GIO stage')[not fa]) if at_gio else display_date(o.gio_at,fa)
        yield dict(order=o,status=status[not fa],first_date=first,full_date=full,gio_date=gio,
                   first_status=label(STATUSES,o.first_status,fa) if not live and o.first_at and not o.packing_problem else '',
                   full_status=label(STATUSES,o.full_status,fa) if future and o.full_at and not o.packing_problem else '',
                   distance=(day-today).days if day else None,delayed=delayed,incomplete=incomplete,
                   assignee=o.last_work_flow.to_user.username if o.last_work_flow and o.last_work_flow.to_user else '—',
                   stage=stage_label(o.last_work_flow.current_state_name if o.last_work_flow else None,fa),
                   transport=label(METHODS,o.transportation_method,fa))

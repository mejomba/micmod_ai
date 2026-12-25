"""Phase 13B-2: live trade capacity and independently scoped stored dates.

No operational write, forecast calculation or permission to create documents.
Apply only to an already authorized document queryset from the centre.
"""
from datetime import timedelta

from django.contrib.contenttypes.models import ContentType
from django.db.models import Case, DateTimeField, Exists, F, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce, TruncDate

from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .gio_planning import STAGE_FIELD
from .packing_planning import packing_capacity_queryset
from .scheduling_rules import ORDER_STAGES
from .packing_transport_schedule import STAGES
from .milestone_history import choices

# Labels describe current workflow or capacity, not permission to register.
TRADE_VIEWS = {
    'order': {
        'gio_ready': ('آماده ثبت GIO','GIO capacity now','gio_stage_entry'),
        'gio_near': ('نزدیک به GIO (۷ روز)','Upcoming GIO (7 days)','gio_stage_entry'),
        'packing_ready': ('آماده کامل پکینگ','Fully ready for Packing','full_packing_readiness'),
        'packing_partial': ('آماده بخشی از پکینگ','Partly ready for Packing','first_packing_readiness'),
        'packing_near': ('آمادگی آتی پکینگ (۷ روز)','Upcoming Packing (7 days)','full_packing_readiness'),
        'awaiting_gio': ('در مرحله GIO؛ منتظر ثبت','At GIO; awaiting registration','full_gio_registration'),
        'order_attention': ('نیازمند بررسی عملیات یا موعد','Operational / milestone review','complete_receipt'),
    },
    'packing': {
        'handover': ('در مرحله تحویل شرکت حمل','At carrier handover','shipping_entry'),
        'shipping': ('در مرحله حمل','In shipping stage','complete_receipt'),
        'customs': ('اسناد و مراحل گمرکی','Documents / customs stages','complete_receipt'),
        'warehouse': ('در مرحله انبار','At warehouse stage','complete_receipt'),
        'receipt_near': ('رسید کامل احتمالی تا ۷ روز','Expected complete receipt (7 days)','complete_receipt'),
        'packing_attention': ('نیازمند بررسی مرحله یا موعد','Stage / milestone review','complete_receipt'),
    },
}
CAPACITY_COLUMNS = ('order_qty','gio_qty','packed_qty','gio_capacity','packing_capacity','packing_remaining','gio_remaining','allocation_check')
VALID = ('estimated','provisional','declared')
# Exact legacy labels recognized by Packing.normalize_workflow_state_name.
HANDOVER = (STAGES[1], 'DEP')
SHIPPING = (STAGES[2], 'arrive')
CUSTOMS = STAGES[3:8] + ('10%', 'اظهار گمرکی', 'ترخیص گمرک')
WAREHOUSE = (STAGES[8],)
ACTIVE_PACKING = (STAGES[0], 'پیش نویس', 'پیشنویس') + HANDOVER + SHIPPING + CUSTOMS + WAREHOUSE
OPEN_ORDER = Q(is_over=False, **{STAGE_FIELD+'__in': tuple(row[1] for row in ORDER_STAGES)})
PRE_GIO = Q(**{STAGE_FIELD+'__in': tuple(row[1] for row in ORDER_STAGES[:-1])})


def stored_future(qs, kind, key, *, readiness=False):
    target,event = choices(kind,False)[key]['target']
    forecast = WorkflowForecast.objects.filter(
        content_type=ContentType.objects.get_for_model(qs.model),
        object_id=OuterRef('pk'), target_stage=target, target_event=event,
        is_current=True, forecast_status__in=VALID, actual_at__isnull=True,
        effective_estimated_at__isnull=False)
    if readiness:
        # A previous observation of live capacity is not a forecast of the
        # remaining capacity after quantities or workflow have changed.
        forecast = forecast.filter(Q(context_snapshot__result__ready_now__isnull=True) |
                                   ~Q(context_snapshot__result__ready_now=True))
    return Subquery(forecast.order_by('-revision').values('effective_estimated_at')[:1],
                    output_field=DateTimeField())


def fresh(qs, kind):
    jobs = WorkflowForecastRefresh.objects.filter(workflow_key=kind,object_id=OuterRef('pk'))
    return qs.annotate(trade_queued=Exists(jobs)).filter(trade_queued=False)


def filter_trade(qs, kind, filters, today):
    view = filters.get('trade_view')
    if view and view not in TRADE_VIEWS[kind]:
        raise ValueError('Trade view not permitted for document type')
    if kind == 'order':
        # Reuse the Phase 11B SQL balances, including the Phase 11A GIO
        # validator caps. Ordinary reports need not calculate these columns.
        if view or set(filters.get('columns') or ()) & set(CAPACITY_COLUMNS):
            qs = packing_capacity_queryset(qs)
        if not view:
            return qs
        sound = Q(packing_problem=False)
        if view == 'gio_ready':
            return qs.filter(OPEN_ORDER, sound, ready=True)
        if view == 'packing_ready':
            return qs.filter(OPEN_ORDER,sound,packing_ready_quantity__gt=0,future_quantity__lte=0)
        if view == 'packing_partial':
            return qs.filter(OPEN_ORDER,sound,packing_ready_quantity__gt=0,future_quantity__gt=0)
        if view == 'awaiting_gio':
            return qs.filter(OPEN_ORDER,sound,ready=True,packing_ready_quantity__lte=0)
        if view == 'gio_near':
            qs = fresh(qs.filter(OPEN_ORDER,PRE_GIO,sound,remaining_gio__gt=0,
                                 selection_capacity__gt=0),kind)
            qs = qs.annotate(trade_day=TruncDate(stored_future(qs,kind,'gio_stage_entry')))
            return qs.filter(trade_day__range=(today,today+timedelta(days=7)))
        if view == 'packing_near':
            qs = fresh(qs.filter(OPEN_ORDER,sound,future_quantity__gt=0),kind)
            qs = qs.annotate(trade_first=stored_future(qs,kind,'first_packing_readiness',readiness=True),
                             trade_full=stored_future(qs,kind,'full_packing_readiness',readiness=True))
            qs = qs.annotate(trade_day=TruncDate(Case(
                When(packing_ready_quantity__gt=0,then=F('trade_full')),
                default=Coalesce('trade_first','trade_full'),output_field=DateTimeField())))
            return qs.filter(trade_day__range=(today,today+timedelta(days=7)))
        if view == 'order_attention':
            # Milestone review is evaluated after the centre's current
            # forecast annotations. Include open or ambiguous active orders.
            return qs.filter(is_over=False).exclude(**{STAGE_FIELD:'مرحله نهایی'})
    elif view:
        stage = STAGE_FIELD+'__in'
        if view in ('handover','shipping','customs','warehouse'):
            return qs.filter(**{stage: {'handover':HANDOVER,'shipping':SHIPPING,
                                       'customs':CUSTOMS,'warehouse':WAREHOUSE}[view]})
        if view == 'receipt_near':
            qs = fresh(qs.filter(**{stage:ACTIVE_PACKING}),kind)
            qs = qs.annotate(trade_day=TruncDate(stored_future(qs,kind,'complete_receipt')))
            return qs.filter(trade_day__range=(today,today+timedelta(days=7)))
        if view == 'packing_attention':
            return qs.exclude(**{STAGE_FIELD: STAGES[-1]})
    return qs


def attention_filter(qs, kind, view, today):
    """Selected milestone diagnostics, without guessing missing actual dates."""
    issue = (Q(sc_queued=True) | Q(sc_valid_day__isnull=True) |
             Q(sc_status__in=VALID,sc_actual_at__isnull=True,sc_day__lt=today) |
             Q(sc_valid_day__gt=F('sc_initial_day')))
    if kind == 'order' and view == 'order_attention':
        return qs.filter(Q(packing_problem=True) | ~OPEN_ORDER |
                         ((Q(remaining_gio__gt=0) | Q(remaining_packing__gt=0)) & issue) |
                         (Q(sc_status__in=VALID) & issue))
    if kind == 'packing' and view == 'packing_attention':
        return qs.filter(issue | ~Q(**{STAGE_FIELD+'__in':ACTIVE_PACKING}))
    return qs


def capacity_values(obj, fa):
    if not hasattr(obj,'effective_quantity'):
        return {}
    # Balances are still visible during discrepancies, but do not advertise
    # disputed quantities as ready. Capacity is a read-only indication.
    conflict = obj.packing_problem
    open_order = not obj.is_over and not getattr(obj,'sc_closed',False) and not getattr(obj,'sc_cancelled',False)
    return {
        'order_qty': obj.effective_quantity,
        'gio_qty': obj.active_gio,
        'packed_qty': obj.active_packing,
        'gio_capacity': min(obj.selection_capacity,obj.remaining_gio) if obj.ready and not conflict and open_order else 0,
        'packing_capacity': obj.packing_ready_quantity if not conflict and open_order else 0,
        'packing_remaining': obj.remaining_packing,
        'gio_remaining': obj.remaining_gio,
        'allocation_check': ('مغایرت تخصیص','Allocation discrepancy')[not fa] if conflict else '—',
    }

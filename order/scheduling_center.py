"""Phase 13: read-only, scoped operational scheduling centre."""
from datetime import timedelta

from django.contrib.contenttypes.models import ContentType
from django.db.models import (BooleanField, Case, Count, DateField, Exists, F, OuterRef, Q, Subquery, Value, When)
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone

from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .gio_planning import scoped_orders
from .scheduling_center_sales import filter_sales_orders, annotate_sales_customers
from .scheduling_center_trade import filter_trade, attention_filter
from .scheduling_center_management import annotate_management
from .scheduling_center_receipts import annotate_receipt_snapshot
from .milestone_history import choices
from .models import Order, Packing, GIO, GIOItem, PackingItem
from .packing_transport_schedule import STAGES, has_global_schedule_access, visible_schedule_packings

VALID = ('estimated', 'provisional', 'declared')
FACETS = ('all', 'actual', 'within3', 'within7', 'overdue', 'slipped', 'unknown', 'queued')
SORTS = ('date', 'date_desc', 'variance', 'document', 'updated', 'stage_age')


def permitted_kinds(user):
    if not user.is_authenticated or not user.is_active or not user.has_perm('workflow.view_workflowforecast'):
        return ()
    return tuple(kind for kind in ('order', 'packing') if user.has_perm('order.view_' + kind))


def document_queryset(user, kind, filters, *, packing_pk=None):
    if kind not in permitted_kinds(user):
        raise ValueError('Document type not permitted')
    if kind == 'order':
        lifecycle = filters.get('lifecycle')
        cancelled = Q(cancel=True)|Q(sales_admin_cancel=True)
        closed = Q(is_over=True)|Q(last_work_flow__current_state_name='مرحله نهایی')
        qs = scoped_orders(user,include_cancelled=lifecycle=='cancelled')
        if lifecycle=='cancelled':
            qs = qs.filter(cancelled)
        elif lifecycle=='closed':
            qs = qs.filter(closed)
        elif lifecycle=='open':
            qs = qs.exclude(closed)
        qs = qs.annotate(sc_cancelled=Case(When(cancelled,then=Value(True)),
            default=Value(False),output_field=BooleanField()),
            sc_closed=Case(When(closed,then=Value(True)),default=Value(False),output_field=BooleanField()),
            document_number=F('order_number'),
            final_sku=Case(When(item_trade__isnull=False, then=F('item_trade__sku')), default=F('item__sku')),
            final_part=Case(When(item_trade__isnull=False, then=F('item_trade__part_number')), default=F('item__part_number')),
            supplier_name=Coalesce('supplier_mac__title', 'supplier_trade__title'),
            transport=F('transportation_method'))
        for key, field in (('supplier','supplier_name'), ('brand','brand__title'), ('trade_user','trade_user__username')):
            if filters.get(key):
                qs = qs.filter(**{field+'__icontains': filters[key]})
        if filters.get('sku'):
            qs = qs.filter(final_sku__iexact=filters['sku'])
        if filters.get('category'):
            qs = qs.filter(Q(item_trade__isnull=False, item_trade__purchase_group__title__icontains=filters['category']) |
                           Q(item_trade__isnull=True, item__purchase_group__title__icontains=filters['category']))
        qs = filter_sales_orders(qs, user, filters)
        if 'customers' in (filters.get('columns') or ()):
            qs = annotate_sales_customers(qs,user)
        if filters.get('gio_id'):
            gios = GIO.objects.none()
            if user.has_perm('order.view_gio'):
                gios = GIO.objects.get_access_object(user,lst=False).filter(pk=filters['gio_id'],is_deleted=False)
            qs = qs.filter(Exists(GIOItem.objects.filter(order_id=OuterRef('pk'),is_deleted=False,
                gio_id__in=gios.order_by().values('pk'),quantity__gt=0)))
        if filters.get('packing_id'):
            packings = Packing.objects.none()
            if user.has_perm('order.view_packing'):
                packings = document_queryset(user,'packing',{},packing_pk=filters['packing_id'])
            qs = qs.filter(Exists(PackingItem.objects.filter(order_id=OuterRef('pk'),is_deleted=False,
                packing_id__in=packings.order_by().values('pk'),quantity__gt=0)))
        search = Q(document_number__icontains=filters['search']) | Q(final_sku__icontains=filters['search']) | Q(final_part__icontains=filters['search']) if filters.get('search') else Q()
    else:
        qs = Packing.objects.filter(is_deleted=False).annotate(
            document_number=F('packing_number'), transport=F('shipment_type'),
            sc_cancelled=Value(False,output_field=BooleanField()))
        if packing_pk is not None:
            qs = qs.filter(pk=packing_pk)
        search = Q(document_number__icontains=filters['search']) | Q(bl_number__icontains=filters['search']) if filters.get('search') else Q()
    if filters.get('search'):
        term = filters['search']
        if term.isascii() and term.isdecimal() and len(term) <= 18:
            search |= Q(pk=int(term))
        qs = qs.filter(search)
    if filters.get('transport'):
        qs = qs.filter(transport=filters['transport'])
    if filters.get('stage'):
        qs = qs.filter(last_work_flow__current_state_name__icontains=filters['stage'])
    if filters.get('assignee'):
        qs = qs.filter(last_work_flow__to_user__username__icontains=filters['assignee'])
    if kind == 'packing' and not has_global_schedule_access(user):
        # Match existing instance authorization; no global access from a model
        # permission alone. Evaluate only candidates narrowed by document filters.
        allowed = [obj.pk for obj in visible_schedule_packings(user, qs.only('pk').iterator(chunk_size=200))]
        qs = qs.filter(pk__in=allowed)
    return qs


def workload_scope(qs,kind,milestone,mode):
    """Same active/planned selection for dashboard and centre drill-down."""
    if not mode:
        return qs
    if mode not in ('active','forecast'):
        raise ValueError('Invalid workload scope')
    if kind=='order':
        qs = qs.filter(sc_closed=False,sc_cancelled=False)
    else:
        qs = qs.exclude(last_work_flow__current_state_name=STAGES[-1])
    if mode=='forecast':
        target,event = choices(kind,False)[milestone]['target']
        observed = WorkflowForecast.objects.filter(content_type=ContentType.objects.get_for_model(qs.model),
            object_id=OuterRef('pk'),target_stage=target,target_event=event,is_current=True,
            context_snapshot__result__ready_now=True)
        qs = qs.filter(sc_status__in=VALID,sc_actual_at__isnull=True,
            sc_valid_day__isnull=False,sc_queued=False,sc_cancelled=False).filter(~Exists(observed))
    return qs


def annotated_queryset(user, kind, milestone, filters, *, today=None):
    today = today or timezone.localdate()
    qs = filter_trade(document_queryset(user, kind, filters), kind, filters, today)
    target, event = choices(kind, False)[milestone]['target']
    forecast = WorkflowForecast.objects.filter(content_type=ContentType.objects.get_for_model(qs.model),
        object_id=OuterRef('pk'), target_stage=target, target_event=event, is_current=True)
    job = WorkflowForecastRefresh.objects.filter(workflow_key=kind, object_id=OuterRef('pk'))
    fields = {'effective_at':'effective_estimated_at', 'initial_at':'initial_estimated_at',
              'actual_at':'actual_at', 'declared_at':'declared_at',
              'calculated_at':'calculated_estimated_at', 'status':'forecast_status',
              'source':'forecast_source', 'recorded_at':'calculated_at', 'revision':'revision',
              'policy_version':'policy_version', 'backfill':'initial_is_backfill'}
    qs = qs.annotate(**{'sc_'+key: Subquery(forecast.values(field)[:1]) for key,field in fields.items()},
                     sc_queued=Exists(job)).annotate(sc_day=TruncDate('sc_effective_at'),
                        sc_initial_day=TruncDate('sc_initial_at'), sc_actual_day=TruncDate('sc_actual_at'))
    qs = qs.annotate(sc_valid_day=Case(
        When(sc_status='actual', sc_actual_at__isnull=False, then=F('sc_day')),
        When(sc_status__in=VALID, sc_actual_at__isnull=True, sc_queued=False, sc_cancelled=False, then=F('sc_day')),
        default=Value(None), output_field=DateField()))
    if filters.get('date_from'):
        qs = qs.filter(sc_valid_day__gte=filters['date_from'])
    if filters.get('date_to'):
        qs = qs.filter(sc_valid_day__lte=filters['date_to'])
    if filters.get('status') == 'missing':
        qs = qs.filter(sc_status__isnull=True)
    elif filters.get('status'):
        qs = qs.filter(sc_status=filters['status'])
    if filters.get('source'):
        qs = qs.filter(sc_source=filters['source'])
    qs = attention_filter(qs, kind, filters.get('trade_view'), today)
    qs = annotate_management(qs,kind,filters,today)
    qs = annotate_receipt_snapshot(qs,kind,filters)
    return workload_scope(qs,kind,milestone,filters.get('workload_scope'))


def facet_conditions(today):
    actual = Q(sc_status='actual', sc_actual_at__isnull=False, sc_day__isnull=False)
    planned = Q(sc_status__in=VALID, sc_actual_at__isnull=True, sc_day__isnull=False)
    fresh = planned & Q(sc_queued=False,sc_cancelled=False)
    return {
        'all': Q(),
        'actual': actual,
        'within3': fresh & Q(sc_day__range=(today,today+timedelta(days=3))),
        'within7': fresh & Q(sc_day__range=(today,today+timedelta(days=7))),
        'overdue': fresh & Q(sc_day__lt=today),
        'slipped': (actual | fresh) & Q(sc_initial_day__isnull=False, sc_day__gt=F('sc_initial_day')),
        'unknown': Q(sc_valid_day__isnull=True),
        'queued': Q(sc_queued=True),
    }


def summary(qs, today):
    return qs.aggregate(**{key: Count('pk', filter=condition) if key != 'all' else Count('pk')
                           for key,condition in facet_conditions(today).items()})


def selected_queryset(qs, filters, today):
    qs = qs.filter(facet_conditions(today)[filters.get('facet') or 'all'])
    sort = filters.get('sort') or 'date'
    if sort == 'date':
        ordering = F('sc_valid_day').asc(nulls_last=True)
    elif sort == 'date_desc':
        ordering = F('sc_valid_day').desc(nulls_last=True)
    elif sort == 'variance':
        qs = qs.annotate(sc_variance=F('sc_valid_day')-F('sc_initial_day'))
        ordering = F('sc_variance').desc(nulls_last=True)
    elif sort == 'stage_age':
        ordering = F('mg_stage_age').desc(nulls_last=True)
    elif sort == 'updated':
        ordering = F('sc_recorded_at').desc(nulls_last=True)
    else:
        ordering = F('document_number').asc(nulls_last=True)
    return qs.order_by(ordering,'pk')


def dates_and_flags(obj, today):
    actual = obj.sc_status == 'actual' and obj.sc_actual_at is not None and obj.sc_day is not None
    valid = obj.sc_status in VALID and obj.sc_actual_at is None and obj.sc_day is not None and not obj.sc_queued and not getattr(obj,'sc_cancelled',False)
    comparable = actual or valid
    day = obj.sc_day if comparable else None
    delta = (day-obj.sc_initial_day).days if day and obj.sc_initial_day else None
    distance = (day-today).days if valid else None
    return {'actual': actual, 'valid': valid, 'day': day, 'delta': delta,
            'distance': distance, 'overdue': distance is not None and distance < 0,
            'queued': obj.sc_queued}

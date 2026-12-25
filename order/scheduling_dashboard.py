"""14A: bounded, scoped workload summaries. No operational writes or recompute."""
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db.models import Case, Count, Exists, F, FloatField, OuterRef, Q, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce, Least
from extra_data.models import ItemWeight
from .models import PackingItem
from .scheduling_center import annotated_queryset, facet_conditions, workload_scope
from .scheduling_center_trade import filter_trade
from .scheduling_profile import phase
from .scheduling_profile_detail import detail_span, timed_iterator

MAX_DOCUMENTS = 10000
ZERO = Decimal(0)
LIVE = {'order': ('gio_ready','packing_ready','packing_partial'),
        'packing': ('handover','shipping','customs','warehouse')}


class WorkloadLimit(ValueError):
    pass


def number(value):
    if value is None or isinstance(value,bool):
        return None
    try:
        n = Decimal(str(value))
    except (InvalidOperation,TypeError,ValueError):
        return None
    return n if n.is_finite() and n>=0 else None


@dataclass
class Totals:
    count: int = 0
    quantity: Decimal = ZERO
    weight: Decimal = ZERO
    quantity_unknown: int = 0
    weight_unknown: int = 0

    def add(self,quantity,weight,quantity_unknown=False,weight_unknown=False):
        self.count += 1
        qty,kg = number(quantity),number(weight)
        if qty is not None:
            self.quantity += qty
        if kg is not None:
            self.weight += kg
        self.quantity_unknown += int(quantity_unknown or qty is None)
        self.weight_unknown += int(weight_unknown or kg is None)

    def merge(self,other):
        for key in ('count','quantity','weight','quantity_unknown','weight_unknown'):
            setattr(self,key,getattr(self,key)+getattr(other,key))


def order_quantity():
    return Case(When(Q(quantity_mac__isnull=False)&~Q(quantity_mac=0),then=F('quantity_mac')),
        When(Q(quantity_trade__isnull=False)&~Q(quantity_trade=0),then=F('quantity_trade')),
        default=F('quantity'),output_field=FloatField())


def measure_rows(qs,kind,capacity=None):
    """One bounded streamed query per cohort; no per-document ORM calls.

    Order weight uses the same ItemWeight priority as planning_read, with
    deterministic tie break. Packing net weight is row total, never multiplied.
    Quantities/weights describe current documents, not historical event amounts.
    """
    if kind=='order':
        with detail_span('build_ms'):
            qs = qs.annotate(d_item=Coalesce('item_trade_id','item_id'),
                d_quantity=capacity if capacity is not None else order_quantity())
            weight = ItemWeight.objects.filter(sku_id=OuterRef('d_item'),creator_user__isnull=False,
                sku__is_deleted=False).order_by('-editor_user__groups__name','-created_date','-pk')
            qs = qs.annotate(d_unit=Subquery(weight.values('weight')[:1]))
            rows = qs.order_by('pk').values_list('sc_valid_day','d_quantity','d_unit')[:MAX_DOCUMENTS+1]
        for index,(day,raw_qty,raw_unit) in enumerate(timed_iterator(rows.iterator(chunk_size=500))):
            if index==MAX_DOCUMENTS:
                raise WorkloadLimit
            qty,unit = number(raw_qty),number(raw_unit)
            if qty is None or qty<=0:
                yield day,None,None,True,True
            else:
                yield day,qty,qty*unit if unit is not None else None,False,unit is None
        return

    with detail_span('build_ms'):
        lines = PackingItem.objects.filter(packing_id=OuterRef('pk'),is_deleted=False)
        valid_qty = Q(quantity__gt=0,quantity__lt=float('inf'))
        valid_weight = Q(net_weight_kg__gte=0,net_weight_kg__lt=float('inf'))
        def amount(field,condition):
            return Subquery(lines.filter(condition).order_by().values('packing_id').annotate(
                total=Sum(field)).values('total')[:1],output_field=FloatField())
        qs = qs.annotate(d_qty=amount('quantity',valid_qty),
            d_weight=amount('net_weight_kg',valid_weight),
            d_bad_qty=Exists(lines.exclude(valid_qty)),
            d_bad_weight=Exists(lines.exclude(valid_weight)))
        rows = qs.order_by('pk').values_list('sc_valid_day','d_qty','d_weight','d_bad_qty','d_bad_weight')[:MAX_DOCUMENTS+1]
    for index,row in enumerate(timed_iterator(rows.iterator(chunk_size=500))):
        if index==MAX_DOCUMENTS:
            raise WorkloadLimit
        yield row


def window(qs,kind,start,end,step):
    days = {}
    total = Totals()
    for day,qty,weight,qty_unknown,weight_unknown in measure_rows(qs,kind):
        if day is None or not start<=day<=end:
            # Date filters are shared with the centre; do not silently count
            # a document outside the requested interval.
            raise ValueError('Unexpected workload day')
        bucket = start+timedelta(days=((day-start).days//step)*step)
        days.setdefault(bucket,Totals()).add(qty,weight,qty_unknown,weight_unknown)
        total.add(qty,weight,qty_unknown,weight_unknown)
    rows = []
    cursor = start
    while cursor<=end:
        rows.append(dict(start=cursor,end=min(cursor+timedelta(days=step-1),end),
                         totals=days.get(cursor,Totals())))
        cursor += timedelta(days=step)
    return total,rows


def workload(user,kind,milestone,filters,today,horizon,step):
    if horizon not in (7,14,30) or step not in (1,7):
        raise ValueError('Invalid horizon or grouping')
    with phase('scope'):
        base = annotated_queryset(user,kind,milestone,{**filters,'columns':['document']},today=today)
        active = workload_scope(base,kind,milestone,'active')
        planned = workload_scope(base,kind,milestone,'forecast')
    conditions = facet_conditions(today)
    future_end = today+timedelta(days=horizon-1)
    past_start = today-timedelta(days=horizon-1)
    future = planned.filter(sc_valid_day__range=(today,future_end))
    past = base.filter(conditions['actual'],sc_valid_day__range=(past_start,today))
    with phase('planned'):
        planned_total,planned_rows = window(future,kind,today,future_end,step)
    with phase('actual'):
        actual_total,actual_rows = window(past,kind,past_start,today,step)
    # Unknown and queue may overlap; these are not mutually exclusive totals.
    with phase('reviews'):
        reviews = active.aggregate(unknown=Count('pk',filter=conditions['unknown']),
                                   queued=Count('pk',filter=conditions['queued']))
        reviews['overdue'] = planned.filter(conditions['overdue']).count()
    live = []
    for key in LIVE[kind]:
        with phase('live_'+key):
            with detail_span('build_ms'):
                selected = filter_trade(active,kind,{'trade_view':key},today)
                capacity = None
                if kind=='order':
                    capacity = Least('selection_capacity','remaining_gio') if key=='gio_ready' else F('packing_ready_quantity')
            totals = Totals()
            for _,qty,weight,bad_qty,bad_weight in measure_rows(selected,kind,capacity):
                totals.add(qty,weight,bad_qty,bad_weight)
            live.append(dict(key=key,totals=totals))
    return dict(planned_total=planned_total,planned_rows=planned_rows,
        actual_total=actual_total,actual_rows=actual_rows,live=live,reviews=reviews,
        future_end=future_end,past_start=past_start)

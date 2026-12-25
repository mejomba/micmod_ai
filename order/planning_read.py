"""Batch read path for planning tables. Operational write rules are unchanged."""
from collections import Counter
from datetime import timedelta
from types import SimpleNamespace

from django.contrib.contenttypes.models import ContentType
from django.db.models import Case, F, Q, Sum, When, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone

from extra_data.models import ItemWeight
from workflow.scheduling.models import WorkflowForecast
from . import gio_planning as gio, packing_planning as packing
from .models import Order, GIOItem, PackingItem
from .scheduling_milestones import GIO_ENTRY
from .scheduling_rules import TARGET

VALID = ('estimated','provisional','declared')
TEXT_FIELDS = ('supplier','brand','stage','trade_user','assignee','transport','search')


def candidates(user, mode, filters, today):
    # IN removes duplicates introduced by permission joins. Apply cheap text
    # predicates before reading allocation and forecast rows.
    scope=gio.scoped_orders(user).exclude(**{gio.STAGE_FIELD:'مرحله نهایی'}).order_by().values('pk')
    qs=Order.objects.filter(pk__in=Subquery(scope)).annotate(
        supplier_name=Coalesce('supplier_mac__title','supplier_trade__title'),
        final_sku=Case(When(item_trade__isnull=False,then=F('item_trade__sku')),default=F('item__sku')),
        final_part=Case(When(item_trade__isnull=False,then=F('item_trade__part_number')),default=F('item__part_number')),
        final_item_id=Coalesce('item_trade_id','item_id'))
    return (gio if mode=='gio' else packing).filter_planning(qs,
        {k:filters.get(k) for k in TEXT_FIELDS},today)


def allocation_totals(model, parent, scope):
    active=Q(is_deleted=False,**{parent+'__is_deleted':False})
    rows=model._base_manager.filter(order_id__in=Subquery(scope)).order_by().values('order_id').annotate(
        active=Sum('quantity',filter=active),
        validator=Sum('quantity',filter=Q(is_deleted=False)),
        legacy=Sum('quantity'))
    return {r['order_id']:tuple(float(r[k] or 0) for k in ('active','validator','legacy'))
            for r in rows.iterator(chunk_size=2000)}


def day(value):
    return (timezone.localdate(value) if timezone.is_aware(value) else value.date()) if value else None


def forecasts(scope):
    ct=ContentType.objects.get_for_model(Order)
    qs=WorkflowForecast.objects.filter(content_type=ct,is_current=True,object_id__in=Subquery(scope)).filter(
        Q(target_event='entry',target_stage__in=(GIO_ENTRY,'order.first_packing_readiness','order.full_packing_readiness')) |
        Q(target_event='exit',target_stage=TARGET)).order_by()
    result={}
    for r in qs.values('object_id','target_stage','target_event','forecast_status',
            'effective_estimated_at','initial_estimated_at','actual_at',
            'context_snapshot__result__ready_now').iterator(chunk_size=2000):
        result.setdefault(r['object_id'],{})[(r['target_stage'],r['target_event'])]=r
    return result


def valid(row):
    return row if row and row['forecast_status'] in VALID and row['context_snapshot__result__ready_now'] is not True else {}


def attach(row, g, p, fs, mode, today):
    """Mirror SQL capacity rules, including conservative legacy caps."""
    o=SimpleNamespace(**row)
    o.brand=SimpleNamespace(title=row['brand__title']) if row['brand__title'] else None
    name=row[gio.STAGE_FIELD]
    username=row['last_work_flow__to_user__username']
    o.last_work_flow=SimpleNamespace(current_state_name=name,
        to_user=SimpleNamespace(username=username) if username else None) if row['last_work_flow_id'] else None
    o.effective_quantity=float(row['quantity_mac'] or row['quantity_trade'] or row['quantity'] or 0)
    o.active_gio,vg,lg=g
    o.active_packing,vp,_=p
    q,ag,ap=o.effective_quantity,o.active_gio,o.active_packing
    o.remaining_gio=max(0,q-ag)
    o.selection_capacity=max(0,q-lg)
    discrepancy=ap>ag or ag>q or ap>q
    o.allocation_problem=discrepancy or lg!=ag
    stage_ok=name==gio.GIO_STAGE and not discrepancy
    o.ready=stage_ok and o.remaining_gio>0 and o.selection_capacity>0
    gr=fs.get((GIO_ENTRY,'entry'),{})
    first=fs.get(('order.first_packing_readiness','entry'),{})
    full=fs.get(('order.full_packing_readiness','entry'),{})
    receipt=fs.get((TARGET,'exit'),{})
    o.gio_status=gr.get('forecast_status')
    o.gio_at=gr.get('effective_estimated_at') if o.gio_status in VALID else None
    o.gio_actual=gr.get('actual_at') if o.gio_status=='actual' else None
    o.gio_initial=gr.get('initial_estimated_at')
    o.packing_at=first.get('effective_estimated_at')
    o.receipt_at=receipt.get('effective_estimated_at')
    if mode=='gio':
        if o.remaining_gio<=0:
            return None
        o.planning_at=o.gio_at
        o.planning_day=day(o.planning_at)
        o.initial_day=day(o.gio_initial)
        return o
    o.remaining_packing=max(0,q-ap)
    o.packing_problem=discrepancy or vg!=ag or vp!=ap or lg!=ag
    if o.remaining_packing<=0 and not o.packing_problem:
        return None
    o.packing_ready_quantity=min(max(0,min(q,ag)-ap),max(0,min(q,vg)-vp)) if stage_ok and not row.get('is_over', False) else 0
    o.future_quantity=max(0,o.remaining_packing-o.packing_ready_quantity)
    first,full=valid(first),valid(full)
    o.first_at,o.full_at=first.get('effective_estimated_at'),full.get('effective_estimated_at')
    o.first_status,o.full_status=first.get('forecast_status'),full.get('forecast_status')
    o.planning_at=None if o.future_quantity<=0 or o.packing_problem else (
        o.full_at if o.packing_ready_quantity>0 else o.first_at or o.full_at)
    o.planning_day=today if o.future_quantity<=0 and o.packing_ready_quantity>0 else day(o.planning_at)
    o.initial_day=day(full.get('initial_estimated_at') if o.packing_ready_quantity>0 or o.first_at is None
        else first.get('initial_estimated_at'))
    return o


def flags(o,mode,today):
    d=o.planning_day
    if mode=='gio':
        unknown=not o.ready and o.planning_at is None
        delayed=not o.ready and bool(d and (d<today or (o.initial_day and d>o.initial_day)))
        return dict(ready=bool(o.ready),unknown=unknown,delayed=delayed,
            incomplete=unknown or o.gio_status=='incomplete',
            attention=unknown or delayed or o.allocation_problem,
            within3=not o.ready and bool(d and today<=d<=today+timedelta(days=3)),
            within7=not o.ready and bool(d and today<=d<=today+timedelta(days=7)))
    ready=o.packing_ready_quantity>0 and o.future_quantity<=0
    partial=o.packing_ready_quantity>0 and o.future_quantity>0
    wait=o.packing_ready_quantity<=0 and o.ready
    delayed=o.future_quantity>0 and bool(d and (d<today or (o.initial_day and d>o.initial_day)))
    incomplete=o.packing_problem or (o.future_quantity>0 and (o.planning_at is None or o.full_at is None))
    return dict(ready=ready,partial=partial,wait=wait,
        future=o.packing_ready_quantity<=0 and o.planning_at is not None and not wait,
        delayed=delayed,incomplete=incomplete,attention=delayed or incomplete,
        within3=o.future_quantity>0 and bool(d and today<=d<=today+timedelta(days=3)),
        within7=o.future_quantity>0 and bool(d and today<=d<=today+timedelta(days=7)))


def matches(o,f,mode,today,filters):
    start,end=filters.get('date_from'),filters.get('date_to')
    period=filters.get('period')
    if period in ('today','tomorrow','3','7','14'):
        start=today+timedelta(days=1) if period=='tomorrow' else today
        end=start if period in ('today','tomorrow') else today+timedelta(days=int(period))
    if start or end:
        d=today if mode=='gio' and o.ready else o.planning_day
        if not d or (start and d<start) or (end and d>end):
            return False
    if filters.get('status') and not f.get(filters['status'],False):
        return False
    return all(not filters.get(k) or f[k] for k in ('delayed','incomplete'))


def load(user,mode,today,filters):
    qs=candidates(user,mode,filters,today)
    scope=qs.order_by().values('pk')
    g=allocation_totals(GIOItem,'gio',scope)
    p=allocation_totals(PackingItem,'packing',scope)
    fs=forecasts(scope)
    fields=('pk','order_number','quantity','quantity_mac','quantity_trade','brand__title',
            'supplier_name','final_sku','final_part','final_item_id','transportation_method',
            'last_work_flow_id',gio.STAGE_FIELD,'last_work_flow__to_user__username','is_over')
    result=[]
    totals=Counter()
    facet=filters.get('facet')
    for row in qs.order_by().values(*fields).iterator(chunk_size=2000):
        pk=row['pk']
        o=attach(row,g.get(pk,(0,0,0)),p.get(pk,(0,0,0)),fs.get(pk,{}),mode,today)
        if o is None:
            continue
        f=flags(o,mode,today)
        if not matches(o,f,mode,today,filters):
            continue
        totals.update(k for k,v in f.items() if v)
        if facet and facet!='all' and not f.get(facet,False):
            continue
        if mode=='gio' and not facet and o.ready:
            continue
        result.append(o)
    keys=('ready','within3','within7','attention','unknown') if mode=='gio' else ('ready','partial','wait','within3','within7','attention')
    stats={('ready_count' if mode=='gio' and k=='ready' else 'waiting' if k=='wait' else k):totals[k] for k in keys}
    sort=filters.get('sort') or 'date'
    if sort in ('date','date_desc'):
        result.sort(key=lambda o:(o.planning_day is None,
            (o.planning_day.toordinal() if sort=='date' else -o.planning_day.toordinal()) if o.planning_day else 0,o.pk))
    elif sort=='quantity':
        result.sort(key=lambda o:(-(o.remaining_gio if mode=='gio' else o.remaining_packing),o.pk))
    else:
        attr={'order':'order_number','stage':gio.STAGE_FIELD,'supplier':'supplier_name'}[sort]
        result.sort(key=lambda o:((getattr(o,attr) or '').casefold(),o.pk))
    return result,stats


def add_page_weights(page):
    ids={o.final_item_id for o in page.object_list if o.final_item_id}
    weights={}
    if ids:
        qs=ItemWeight.objects.filter(sku_id__in=ids,creator_user__isnull=False).order_by(
            'sku_id','-editor_user__groups__name','-created_date','-pk')
        for item,weight in qs.values_list('sku_id','weight'):
            weights.setdefault(item,weight)
    for o in page.object_list:
        o.unit_weight=weights.get(o.final_item_id)
        o.computed_weight=o.unit_weight*o.remaining_packing if o.unit_weight is not None else None

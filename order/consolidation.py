"""Phase 11C. Read-only comparison of live capacity and conditional additional load.

Never use a first-readiness event to assign an unverified future quantity.
Weights are calculated with the same validity rules as GIO; a full GIO manual
override is a document-level value and cannot be apportioned to orders.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.db.models import Case, F, FloatField, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce, TruncDate

from extra_data.models import ItemWeight
from . import gio_planning, packing_planning
from .forecast_presentation import METHODS, label
from .gio_weight import _number, summarize_weights

ZERO = Decimal(0)
GROUPS = ('supplier', 'transport', 'brand')


def candidate_rows(user, mode, today, filters):
    """One SQL projection, no per-order or per-GIO database reads."""
    if mode == 'gio':
        qs = gio_planning.planning_queryset(user)
        qs = gio_planning.filter_planning(qs, filters, today)
        fields = ('ready','remaining_gio','selection_capacity','allocation_problem','planning_day')
    elif mode == 'packing':
        qs = packing_planning.planning_queryset(user,today)
        qs = packing_planning.filter_planning(qs, filters, today)
        qs = qs.annotate(first_day=TruncDate('first_at'),full_day=TruncDate('full_at'))
        fields = ('packing_ready_quantity','future_quantity','packing_problem',
                  'active_gio','active_packing','validator_gio','validator_packed',
                  'effective_quantity','first_day','full_day')
    else:
        raise ValueError('Invalid planning mode')
    # Same item and weight precedence as Order.final_item and Item.weight.
    # Deleted items are unknown (as in GIO.get_weight_summary).
    qs = qs.annotate(
        plan_item_id=Coalesce('item_trade_id','item_id'),
        plan_supplier_id=Coalesce('supplier_mac_id','supplier_trade_id'),
        plan_brand_title=F('brand__title'),
    )
    weights = ItemWeight.objects.filter(sku_id=OuterRef('plan_item_id'),
        creator_user__isnull=False).order_by('-editor_user__groups__name','-created_date','-pk')
    qs = qs.annotate(plan_unit_weight=Case(
        When(Q(item_trade__isnull=False,item_trade__is_deleted=False) |
             Q(item_trade__isnull=True,item__isnull=False,item__is_deleted=False),
             then=Subquery(weights.values('weight')[:1],output_field=FloatField())),
        default=Value(None),output_field=FloatField()))
    # Access scopes may use distinct(); no joins to allocation rows.
    return qs.order_by('pk').values('pk','plan_supplier_id','supplier_name',
        'brand_id','plan_brand_title','transportation_method','plan_unit_weight',*fields
        ).distinct().iterator(chunk_size=1000)


def amount(value):
    return _number(value) or ZERO


def quantities(row, mode, today, deadline):
    """Return (ready, additional, remaining excluded, reason).
    
    Dates are inclusive local calendar days. Overdue dates are not treated as
    promises for the selected horizon. For Packing, first readiness can only
    contribute the amount already GIO'd but unavailable due to stage; the
    remaining unregistered quantity needs full readiness.
    """
    def within(day):
        return day is not None and today <= day <= deadline

    if mode == 'gio':
        remaining = amount(row['remaining_gio'])
        ready = min(remaining,amount(row['selection_capacity'])) if row['ready'] else ZERO
        pending = remaining-ready
        if not pending:
            return ready,ZERO,ZERO,'problem' if row['allocation_problem'] else None
        if row['allocation_problem'] or row['ready']:
            return ready,ZERO,pending,'problem'
        day = row['planning_day']
        if within(day):
            return ready,pending,ZERO,None
        return ready,ZERO,pending,'unknown' if day is None else 'overdue' if day<today else 'later'

    ready = amount(row['packing_ready_quantity'])
    pending = amount(row['future_quantity'])
    if not pending:
        return ready,ZERO,ZERO,'problem' if row['packing_problem'] else None
    if row['packing_problem']:
        return ready,ZERO,pending,'problem'
    full,first = row['full_day'],row['first_day']
    if within(full):
        return ready,pending,ZERO,None
    # First readiness alone is an event, not a quantity forecast. Existing GIO
    # evidence can bound the amount that might become selectable at entry.
    existing = min(
        max(ZERO,min(amount(row['effective_quantity']),amount(row['active_gio']))-amount(row['active_packing'])),
        max(ZERO,min(amount(row['effective_quantity']),amount(row['validator_gio']))-amount(row['validator_packed'])))
    additional = min(pending,max(ZERO,existing-ready)) if within(first) else ZERO
    remaining = pending-additional
    reason = None if not remaining else ('unknown' if full is None else 'overdue' if full<today else 'later')
    return ready,additional,remaining,reason


@dataclass
class Totals:
    ready_orders: int = 0
    added_orders: int = 0
    distinct_orders: int = 0
    overlap_orders: int = 0
    ready_qty: Decimal = ZERO
    added_qty: Decimal = ZERO
    ready_weight: Decimal = ZERO
    added_weight: Decimal = ZERO
    ready_missing: int = 0
    added_missing: int = 0
    missing_rows: int = 0
    unknown_orders: int = 0
    overdue_orders: int = 0
    problem_orders: int = 0
    later_orders: int = 0
    excluded_qty: Decimal = ZERO

    def add(self, row, ready, added, excluded, reason):
        self.ready_orders += int(ready>0)
        self.added_orders += int(added>0)
        self.distinct_orders += int(ready>0 or added>0)
        self.overlap_orders += int(ready>0 and added>0)
        self.ready_qty += ready
        self.added_qty += added
        # Same finite, nonnegative weight rules (zero can be explicit).
        # No quantity means no missing weight for that side.
        missing = False
        for side,qty in [('ready',ready),('added',added)]:
            if qty<=0:
                continue
            weight = summarize_weights([(row['pk'],qty,row['plan_unit_weight'])])
            if weight.missing_row_ids:
                setattr(self,side+'_missing',getattr(self,side+'_missing')+1)
                missing = True
            else:
                setattr(self,side+'_weight',getattr(self,side+'_weight')+weight.known_weight_kg)
        self.missing_rows += int(missing)
        self.excluded_qty += excluded
        if reason:
            name = reason+'_orders'
            setattr(self,name,getattr(self,name)+1)

    @property
    def ready_known_weight(self):
        return None if self.ready_orders and self.ready_missing==self.ready_orders else self.ready_weight

    @property
    def added_known_weight(self):
        return None if self.added_orders and self.added_missing==self.added_orders else self.added_weight

    @property
    def combined_known_weight(self):
        if self.distinct_orders and self.missing_rows==self.distinct_orders:
            return None
        return self.ready_weight+self.added_weight

    @property
    def combined_qty(self):
        return self.ready_qty+self.added_qty


def group_key(row,group,fa):
    unknown = 'نامشخص' if fa else 'Unknown'
    if group=='supplier':
        return row['plan_supplier_id'],row['supplier_name'] or unknown
    if group=='brand':
        return row['brand_id'],row['plan_brand_title'] or unknown
    method=row['transportation_method']
    return method or None,label(METHODS,method,fa) if method else unknown


def compare(rows,mode,today,days,group,fa=False):
    """Stream one row per order and aggregate once, keeping only group totals."""
    if mode not in ('gio','packing') or group not in GROUPS or not 0<=days<=90:
        raise ValueError('Invalid comparison')
    deadline=today+timedelta(days=days)
    total,groups=Totals(),defaultdict(Totals)
    for row in rows:
        ready,added,excluded,reason=quantities(row,mode,today,deadline)
        total.add(row,ready,added,excluded,reason)
        key=group_key(row,group,fa)
        groups[key].add(row,ready,added,excluded,reason)
    result=[dict(name=key[1],totals=value) for key,value in groups.items()]
    result.sort(key=lambda g:(-g['totals'].added_qty,-g['totals'].ready_qty,g['name'].casefold()))
    return total,result,deadline

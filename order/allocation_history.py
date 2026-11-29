"""Read-only access to transactional allocation evidence.

A missing event is not proof that an allocation did not exist. IDs and
timestamps record write order, not global commit order. Consumers must
reconcile against live allocations and handle incomplete pre-migration
history before deriving actual first/full registration milestones.
"""
from django.db.models import Q

from .models import GIOItem, PackingItem, OrderAllocationEvent


def allocation_events_for_order(order_id):
    """Include parent and reassignment history, even for deleted/moved rows.

    Parent deletion/restoration can change active quantities without touching
    any child. Read events for all parents referenced by current rows or
    either side of historical item events. No operational writes or queueing.
    """
    direct = OrderAllocationEvent.objects.filter(
        Q(old_order_id=order_id) | Q(new_order_id=order_id))
    gio_ids = set(GIOItem._base_manager.filter(order_id=order_id).values_list('gio_id', flat=True))
    packing_ids = set(PackingItem._base_manager.filter(order_id=order_id).values_list('packing_id', flat=True))
    for kind, before, after in direct.filter(kind__in=('gio_item', 'packing_item')).values_list(
            'kind', 'before', 'after').iterator(chunk_size=500):
        key, parent_ids = ('gio_id', gio_ids) if kind == 'gio_item' else ('packing_id', packing_ids)
        for state in (before, after):
            if state and state.get(key) is not None:
                parent_ids.add(state[key])
    return OrderAllocationEvent.objects.filter(
        Q(old_order_id=order_id) | Q(new_order_id=order_id)
        | Q(kind='gio', subject_id__in=gio_ids)
        | Q(kind='packing', subject_id__in=packing_ids)
    ).order_by('id')


# The following fields must agree with migration 0147's selected snapshots.
ORDER_FIELDS = ('quantity', 'quantity_trade', 'quantity_mac', 'is_deleted',
                'is_wh', 'is_bazar', 'cancel', 'sales_admin_cancel', 'is_over')
ITEM_FIELDS = {
    'gio_item': ('order_id', 'gio_id', 'quantity', 'is_deleted'),
    'packing_item': ('order_id', 'packing_id', 'quantity', 'is_deleted'),
}


def _order_view(key, state, order_id):
    if state is None:
        return None
    if key[0] in ITEM_FIELDS and state.get('order_id') != order_id:
        return None
    return state


def _totals(states, order_id):
    from decimal import Decimal
    from .scheduling_rules import quantity
    order = states.get(('order', order_id))
    if order is None:
        return Decimal(0), Decimal(0), Decimal(0)
    required = quantity(order.get('quantity_mac') or order.get('quantity_trade') or order.get('quantity'))
    totals = {'gio_item': Decimal(0), 'packing_item': Decimal(0)}
    for (kind, _), row in states.items():
        if kind not in totals or row is None or row.get('is_deleted') or row.get('order_id') != order_id:
            continue
        parent_kind = 'gio' if kind == 'gio_item' else 'packing'
        parent = states.get((parent_kind, row.get(parent_kind + '_id')))
        if parent is not None and not parent.get('is_deleted'):
            totals[kind] += quantity(row.get('quantity'))
    return required, totals['gio_item'], totals['packing_item']


def replay_registration_evidence(order_id, events, live):
    """Replay visible transaction groups, never a partially written group.

    Baseline comes from the first before-image (or an unchanged live row).
    For legacy orders, first-ever registration is unknowable. A transition
    from incomplete to complete after capture began can still be evidenced.
    Reject broken chains, interleaved transactions, and live mismatches.
    The date is the final relevant DB write in a group, not commit time.
    """
    from itertools import groupby
    names = ('first_gio_registration', 'full_gio_registration',
             'first_packing_registration', 'full_packing_registration')
    empty = dict.fromkeys(names)
    events = sorted(events, key=lambda event: event.pk)
    states = {key: value for key, value in live.items() if value is not None}
    seen = set()
    for event in events:
        key = (event.kind, event.subject_id)
        if key not in seen:
            seen.add(key)
            old = _order_view(key, event.before, order_id)
            if old is None:
                states.pop(key, None)
            else:
                states[key] = old
    order_key = ('order', order_id)
    origin_known = order_key not in states and any(
        event.kind == 'order' and event.subject_id == order_id and event.operation == 'INSERT'
        for event in events)
    if origin_known and any(kind in ITEM_FIELDS for kind, _ in states):
        return dict(dates=empty, reconciled=False, origin_known=True,
                    reason='An allocation predates the captured order creation.')
    dates = empty.copy()
    prior = _totals(states, order_id)
    groups_seen = set()
    last_time = None
    for txid, group in groupby(events, key=lambda event: event.transaction_id):
        if txid in groups_seen:
            return dict(dates=empty, reconciled=False, origin_known=origin_known,
                        reason='Interleaved allocation transactions; historical threshold order is uncertain.')
        groups_seen.add(txid)
        group = list(group)
        when = max(event.recorded_at for event in group)
        if last_time is not None and min(event.recorded_at for event in group) < last_time:
            return dict(dates=empty, reconciled=False, origin_known=origin_known,
                        reason='Allocation event write ordering is uncertain.')
        last_time = when
        for event in group:
            key = (event.kind, event.subject_id)
            before = _order_view(key, event.before, order_id)
            after = _order_view(key, event.after, order_id)
            if states.get(key) != before:
                return dict(dates=empty, reconciled=False, origin_known=origin_known,
                            reason='Allocation before-image does not match replay state.')
            if after is None:
                states.pop(key, None)
            else:
                states[key] = after
        current = _totals(states, order_id)
        for index, kind in ((1, 'gio'), (2, 'packing')):
            first_key = 'first_' + kind + '_registration'
            full_key = 'full_' + kind + '_registration'
            if origin_known and dates[first_key] is None and prior[index] == 0 and current[index] > 0:
                dates[first_key] = when
            full_before = prior[0] > 0 and prior[index] == prior[0]
            full_after = current[0] > 0 and current[index] == current[0]
            if not full_after:
                dates[full_key] = None
            elif not full_before or prior[0] != current[0]:
                # Includes a change to the required quantity. This is a
                # completion-threshold event, not necessarily a new item.
                dates[full_key] = when
        prior = current
    if states != {key: value for key, value in live.items() if value is not None}:
        return dict(dates=empty, reconciled=False, origin_known=origin_known,
                    reason='Allocation event history does not reconcile to current rows.')
    return dict(dates=dates, reconciled=True, origin_known=origin_known, reason=None)


def registration_evidence(order, *, as_of):
    """Load current and historical relevant snapshots for a locked order."""
    from .models import GIO, Packing, Order
    events = list(allocation_events_for_order(order.pk).filter(recorded_at__lte=as_of))
    live = {}
    state = Order._base_manager.filter(pk=order.pk).values(*ORDER_FIELDS).first()
    if state is not None:
        live[('order', order.pk)] = state
    parents = {'gio': set(), 'packing': set()}
    for kind, model, parent_kind in (
        ('gio_item', GIOItem, 'gio'), ('packing_item', PackingItem, 'packing'),
    ):
        parent_field = parent_kind + '_id'
        for row in model._base_manager.filter(order_id=order.pk).values('pk', *ITEM_FIELDS[kind]):
            pk = row.pop('pk')
            live[(kind, pk)] = row
            parents[parent_kind].add(row[parent_field])
    for event in events:
        if event.kind in parents:
            parents[event.kind].add(event.subject_id)
        elif event.kind in ITEM_FIELDS:
            parent_kind = 'gio' if event.kind == 'gio_item' else 'packing'
            for state in (event.before, event.after):
                if state and state.get(parent_kind + '_id') is not None:
                    parents[parent_kind].add(state[parent_kind + '_id'])
    for kind, model in (('gio', GIO), ('packing', Packing)):
        for row in model._base_manager.filter(pk__in=parents[kind]).values('pk', 'is_deleted'):
            live[(kind, row['pk'])] = {'is_deleted': row['is_deleted']}
    return replay_registration_evidence(order.pk, events, live)

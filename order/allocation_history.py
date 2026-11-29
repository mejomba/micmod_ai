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

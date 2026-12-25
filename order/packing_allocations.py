"""Shared Order locks and construction for operational Packing writers."""

from .models import Order, PackingItem
from .packing_planning import validate_new_packing_allocation


def lock_orders(order_ids):
    """Call inside the writer transaction, after locking its parent document(s)."""
    return {
        order.pk: order for order in Order._base_manager.select_for_update()
        .filter(pk__in=order_ids).order_by('pk')
    }


def validate_new_row(packing, order, user, quantity):
    quantity = validate_new_packing_allocation(order, user, quantity)
    valid, error = order.validate_for_packing(quantity, packing)
    if not valid:
        raise ValueError(error)
    return quantity


def create_packing_item(packing, order, quantity, request, **fields):
    """Create the same actual row for Quick entry and proposal confirmation."""
    if 'brand' not in fields:
        fields['brand'] = order.brand.title if order.brand_id else None
    row = PackingItem(
        packing=packing, order=order, quantity=quantity,
        part_number=getattr(order.final_item, 'part_number', None),
        price=float(order.final_price or 0),
        net_weight_kg=float(order.final_weight or 0) * quantity,
        creator_user=request.user, editor_user=request.user, **fields,
    )
    row.extra_data.request = request
    row.save()
    return row


def active_packing_rows(packing, order_id):
    return packing.packing_item_rel.filter(order_id=order_id, is_deleted=False)

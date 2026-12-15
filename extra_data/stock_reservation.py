"""Shared legacy reservation sources; no access/quantity policy changes."""
from django.db.models import Exists, OuterRef, Sum


def reservation_sources(**filters):
    # Keep one filter() for the reverse factor join, including its legacy
    # multiplicity and IS NULL behavior for orders without a factor item.
    from order.models import Order, OrderOrder
    receipts = Order.objects.filter(
        **filters, is_wh=True, receipt_in_wh=True, is_deleted=False,
        factor_items__factor__sepidar_id__isnull=True, cancel=False, is_kasri=False)
    allocations = OrderOrder.objects.filter(
        **filters, sepidar_wh_code__isnull=False, fi__factor__sepidar_id__isnull=True)
    return receipts, allocations


def reserved_total(receipt, allocation):
    result = (allocation or 0) + (receipt or 0)
    return 0 if not result or result < 0 else result


def reserved_for_item(item, warehouse):
    receipts, allocations = reservation_sources(item=item, sepidar_wh_code=warehouse)
    excluded = receipts.values_list("id", flat=True)
    receipt = receipts.aggregate(total=Sum("quantity"))["total"]
    allocation = allocations.exclude(order_rel_id__in=excluded).aggregate(total=Sum("quantity"))["total"]
    return reserved_total(receipt, allocation)


def grouped_reservations(item_ids, warehouses):
    """Two aggregate queries, preserving legacy per-item/warehouse exclusion.

    item_ids is a trusted queryset expression (or bounded list), not user SQL.
    """
    if not warehouses:
        return {}
    receipts, allocations = reservation_sources(
        item_id__in=item_ids, sepidar_wh_code__in=warehouses)
    overlap = receipts.filter(pk=OuterRef("order_rel_id"),
                              item_id=OuterRef("item_id"),
                              sepidar_wh_code=OuterRef("sepidar_wh_code"))
    def totals(qs):
        return {(pk, code): total for pk, code, total in qs.order_by().values(
            "item_id", "sepidar_wh_code").annotate(total=Sum("quantity")).values_list(
            "item_id", "sepidar_wh_code", "total")}
    first = totals(receipts)
    second = totals(allocations.filter(~Exists(overlap)))
    return {key: reserved_total(first.get(key), second.get(key)) for key in first.keys() | second.keys()}

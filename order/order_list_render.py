"""Request-local metrics for an already materialized, bounded order-list page.

Never use this for filtering, payment/export, or operational receipt logic.
No model property overrides, persistent caches or writes.
"""
from math import isfinite

from django.db.models import OuterRef, Subquery, Sum

from extra_data.models import Item, ItemWeight
from .models import GIOItem, PackingItem


def hydrate_order_list_metrics(rows, using):
    """Populate only presentation attributes on the supplied page objects.

    The default related managers of PackingItem, GIOItem and ItemWeight
    exclude soft-deleted rows. Keep those same manager predicates here.
    """
    if not rows:
        return
    order_ids = {row.pk for row in rows}
    # One grouped SQL SUM, using the same quantity and active-row predicate as
    # Order.packing_info. Presence of a group also gives related exists().
    receipts = dict(PackingItem.objects.using(using).filter(order_id__in=order_ids)
                    .order_by().values('order_id')
                    .annotate(received=Sum('wh_receipt_quantity'))
                    .values_list('order_id', 'received'))
    missing_gio = {row.pk for row in rows if not hasattr(row, '_list_gio_links')}
    gio_ids = set()
    if missing_gio:
        gio_ids = set(GIOItem.objects.using(using).filter(order_id__in=missing_gio)
                      .order_by().values_list('order_id', flat=True).distinct())

    # Preserve Item.weight's exact eligibility and ordering (including the
    # database's NULL ordering). Do not substitute latest-PK or creator role.
    item_ids = {row.item_trade_id or row.item_id for row in rows}
    item_ids.discard(None)
    latest_weight = ItemWeight.objects.using(using).filter(
        sku_id=OuterRef('pk'), creator_user__isnull=False,
    ).order_by('-editor_user__groups__name', '-created_date').values('weight')[:1]
    weights = dict(Item._base_manager.using(using).filter(pk__in=item_ids)
                   .order_by().annotate(list_weight=Subquery(latest_weight))
                   .values_list('pk', 'list_weight')) if item_ids else {}

    for row in rows:
        row._list_has_packing = row.pk in receipts
        links = getattr(row, '_list_gio_links', None)
        row._list_has_gio = bool(links) if links is not None else row.pk in gio_ids

        # final_total_weight uses final_item (trade replacement first),
        # final_quantity (MAC > trade > sales), round(..., 4), and 0 on error.
        try:
            row._list_total_weight = round(weights.get(row.item_trade_id or row.item_id)
                                           * row.final_quantity, 4)
        except (TypeError, ValueError, OverflowError):
            row._list_total_weight = 0

        # The bazar rule is special and does not depend on packing rows.
        # Keep cancelled orders' dependent-order calculation and unusual
        # quantities on the original property path. Only the two booleans
        # used by this table are prepared, not the public packing_info tuple.
        quantity = row.final_quantity
        if row.is_bazar:
            _, received, final_quantity = row.packing_info
            row._list_arrival_flags = (received == final_quantity,
                                       0 < received < final_quantity)
        elif not row.cancel and quantity > 0 and isfinite(quantity):
            total = receipts.get(row.pk) or 0
            # The original aggregate also computes a percentage; do not
            # bypass its exceptional/non-finite cases.
            if isfinite(total) and isfinite(total / quantity * 100):
                received = int(total)
                row._list_arrival_flags = (received == quantity,
                                           0 < received < quantity)


def list_total_weight(row):
    if hasattr(row, '_list_total_weight'):
        return row._list_total_weight
    return row.final_total_weight


def list_arrival_flags(row):
    if hasattr(row, '_list_arrival_flags'):
        return row._list_arrival_flags
    return row.is_all_arrival is True, row.is_partial_arrival


def list_has_packing(row):
    if hasattr(row, '_list_has_packing'):
        return row._list_has_packing
    return row.packing_item_order.exists()


def list_has_gio(row):
    if hasattr(row, '_list_has_gio'):
        return row._list_has_gio
    return row.gio_items.exists()

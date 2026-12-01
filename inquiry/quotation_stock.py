"""Read-only stock enrichment for quotation item search."""
import logging
from math import isfinite

from extra_data.models import Item

logger = logging.getLogger(__name__)


def can_view_quotation_stock(user):
    # Same model permission strategy as QuotationsView / BaseView.test_func.
    return user.is_authenticated and any(
        user.has_perm('micmod_base.' + action + '_quotation')
        for action in ('view', 'add', 'change', 'delete')
    )


def can_view_reserve_documents(user):
    # Match the model permissions used by FactorView.
    return user.is_authenticated and any(
        user.has_perm('factor.' + action + '_factor')
        for action in ('view', 'add', 'change', 'delete', 'factor_send_or_delivery')
    )


def empty_details(status, item=None):
    return {'status': status, 'total_stock': None, 'total_portal_reserved': None,
            'total_free': None, 'warehouses': [], 'portal_item_pk': item.pk if item else None}


def stock_details(item, snapshot, reservations):
    from order.models import Order

    quantities = item.free_qty_dict(stock_snapshot=snapshot, reservations=reservations,
                                    include_zero_reserved=True)
    if not isinstance(quantities, dict):
        return empty_details('unavailable', item)
    names = {str(code): name for code, name in Order.sepidar_wh_map.items()}
    for key in snapshot.get(str(item.sku), {}):
        code, name = key.split('__', 1)
        if name:
            names[code] = name
    rows = []
    for code, values in sorted(quantities.items(), key=lambda entry: int(entry[0])):
        stock, free = values['sepidar'], values['free']
        if not all(isfinite(n) for n in (stock, free)):
            raise ValueError('Invalid stock quantity')
        rows.append({'warehouse_code': int(code), 'warehouse_name': names.get(code, code),
                     'stock': stock, 'portal_reserved': stock - free, 'free': free})
    return {'status': 'available', 'portal_item_pk': item.pk, 'warehouses': rows,
            'total_stock': sum(row['stock'] for row in rows),
            'total_portal_reserved': sum(row['portal_reserved'] for row in rows),
            'total_free': sum(row['free'] for row in rows)}


def attach_stock_details(targets):
    """Enrich response dictionaries without modifying any existing fields."""
    eligible = {}
    for result, item, local in targets:
        if local or (item is not None and not item.sepidar_id_0):
            result['stock_details'] = empty_details('not_registered', item)
        elif item is None:
            result['stock_details'] = empty_details('unavailable')
        else:
            eligible[item.pk] = item
    if not eligible:
        return
    try:
        snapshot = Item.stock_quantity_snapshot()
        if not isinstance(snapshot, dict):
            raise ValueError('Invalid Sepidar stock snapshot')
        reservations = Item.reserved_counts_in_portal(list(eligible))
    except Exception:
        logger.exception('Quotation stock enrichment failed')
        for result, item, local in targets:
            if not local and item is not None and item.pk in eligible:
                result['stock_details'] = empty_details('error', item)
        return
    for result, item, local in targets:
        if local or item is None or item.pk not in eligible:
            continue
        try:
            result['stock_details'] = stock_details(item, snapshot, reservations.get(item.pk, {}))
        except Exception:
            logger.exception('Quotation stock enrichment failed for item %s', item.pk)
            result['stock_details'] = empty_details('error', item)

"""One page-local read for the three legacy Item weight properties."""
from django.db.models import OuterRef, Subquery

from extra_data.models import Item, ItemWeight


def load_page_weights(ids):
    if not ids:
        return {}
    # Use the same default manager, non-null creator filter and order as
    # Item.weight / wh_last_weight / trade_last_weight. No new tie-breaking
    # policy; equal order keys remain unspecified as in the original property.
    base = ItemWeight.objects.filter(sku_id=OuterRef("pk"), creator_user__isnull=False)
    final = base.order_by("-editor_user__groups__name", "-created_date")
    warehouse = base.filter(creator_user__groups__name="wh_user").order_by("-id")
    trade = base.filter(creator_user__groups__name="trade_user").order_by("-id")
    rows = (Item.objects.filter(pk__in=ids).order_by().annotate(
        page_final_weight=Subquery(final.values("weight")[:1]),
        page_wh_weight=Subquery(warehouse.values("weight")[:1]),
        page_trade_weight=Subquery(trade.values("weight")[:1]))
        .values_list("pk", "page_final_weight", "page_wh_weight", "page_trade_weight"))
    return {pk: (final_weight, wh_weight, trade_weight)
            for pk, final_weight, wh_weight, trade_weight in rows}

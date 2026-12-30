"""One customer boundary for discovery, explicit IDs and descendant hydration."""
from django.db.models import F, Q
from django.db.models.functions import Coalesce

from factor.models import FactorItem, FactorItemSupplyLocation
from factor.services.supply_schedule_read import FOREIGN_ORIGINS
from micmod_base.models import CustomerRequestItem, QuotationItem
from order.models import Order, OrderOrder


def requests(ids):
    return CustomerRequestItem.objects.filter(
        cr__is_deleted=False, cr__customer__pk__in=ids, cr__customer__is_deleted=False)


def quotations(ids):
    return QuotationItem.objects.filter(
        Q(quotation__customer_request=None) | Q(
            quotation__customer_request__is_deleted=False,
            quotation__customer_request__customer=F("quotation__customer_party_id")),
        Q(customer_request_item=None) | Q(
            customer_request_item__is_deleted=False,
            customer_request_item__cr__is_deleted=False,
            customer_request_item__cr__customer=F("quotation__customer_party_id")),
        quotation__is_deleted=False, quotation__customer_party_id__pk__in=ids,
        quotation__customer_party_id__is_deleted=False)


def invoices(ids):
    # All four customer FKs target sepidar_party_id. Compare customer PKs
    # explicitly so an internal PK cannot be mistaken for a party number.
    return FactorItem.objects.alias(
        owner_pk=Coalesce("factor__customer_party_id__pk", "factor__q__customer_party_id__pk")
    ).filter(
        Q(factor__customer_request=None) | Q(
            factor__customer_request__is_deleted=False,
            factor__customer_request__customer__pk=F("owner_pk")),
        Q(factor__q__customer_request=None) | Q(
            factor__q__customer_request__is_deleted=False,
            factor__q__customer_request__customer__pk=F("owner_pk")),
        Q(factor__q=None) | Q(factor__q__is_deleted=False,
                              factor__q__customer_party_id__pk=F("owner_pk")),
        Q(qi=None) | Q(qi__in=quotations(ids), qi__quotation__customer_party_id__pk=F("owner_pk"),
                        qi__goods_code_fk=F("goods_code")),
        Q(customer_request_item=None) | Q(customer_request_item__in=requests(ids),
                                          customer_request_item__cr__customer__pk=F("owner_pk")),
        factor__is_deleted=False, owner_pk__in=ids)


def independent_orders(ids):
    """Orders without an allocation must have a consistent customer lineage."""
    return Order.objects.alias(
        owner_pk=Coalesce("customer_party_id__pk", "qi__quotation__customer_party_id__pk",
                          "customer_request_item__cr__customer__pk")
    ).filter(
        Q(qi=None) | Q(qi__in=quotations(ids), qi__quotation__customer_party_id__pk=F("owner_pk")),
        Q(customer_request_item=None) | Q(customer_request_item__in=requests(ids),
                                          customer_request_item__cr__customer__pk=F("owner_pk")),
        owner_pk__in=ids,
    ).exclude(
        Q(order_fis__isnull=False) | Q(factor_items__isnull=False) |
        Q(order_rel_items__isnull=False) | Q(order_base_items__isnull=False) |
        Q(pk__in=FactorItemSupplyLocation.objects.filter(
            original_source_type__in=FOREIGN_ORIGINS, original_source_id__isnull=False
        ).values("original_source_id")))


def linked_invoices(ids, order_ids):
    links = OrderOrder.objects.filter(order_rel_id__in=order_ids)
    return invoices(ids).filter(
        Q(pk__in=FactorItemSupplyLocation.objects.filter(order_id__in=order_ids).values("fi_id")) |
        Q(supply_locations_id__in=order_ids) | Q(pk__in=links.values("fi_id")) |
        Q(supply_locations_id__in=links.values("order_base_id")))

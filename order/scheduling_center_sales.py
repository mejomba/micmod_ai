"""Sales relationships in the scheduling centre; never attribute whole orders."""
from django.db.models import Exists, F, OuterRef, Q
from django.db.models.functions import Coalesce

from factor.models import Factor, FactorItemSupplyLocation
from micmod_base.models import Quotation

SALES_FILTERS = ('customer', 'factor_id', 'quotation_id', 'sales_creator')
FOREIGN_ORIGINS = ('order', 'foreign')


def visible_invoices(user):
    if not user.is_authenticated or not user.is_active or not (
            user.has_perm('factor.view_factor') or user.has_perm('factor.change_factor')):
        return Factor.objects.none()
    return Factor.objects.get_access_object(user, q='all', lst=False).filter(
        is_deleted=False, cancel=False)


def visible_quotations(user):
    if not user.is_authenticated or not user.is_active or not (
            user.has_perm('micmod_base.view_quotation') or user.has_perm('micmod_base.change_quotation')):
        return Quotation.objects.none()
    return Quotation.objects.get_access_object(user, q='all', lst=False).filter(
        is_deleted=False, cancel=False)


def customer_condition(term, prefix='', *, invoice=False):
    """Match the invoice customer first, then its existing quotation fallback."""
    def match(path):
        result = Q(**{path+'__title__icontains': term})
        if term.isascii() and term.isdecimal() and len(term) <= 18:
            result |= Q(**{path+'_id': int(term)})
        return result
    primary = prefix+'customer_party_id'
    condition = match(primary)
    if invoice:
        condition |= Q(**{primary+'__isnull': True}) & match(prefix+'q__customer_party_id')
    return condition


def filter_sales_orders(qs, user, filters):
    """Intersect the existing Order scope with independently scoped sales evidence.

    Modern allocations (including converted reservations) and matching direct
    quotation links are relationships only. A matching order is not a promise
    that any of its total quantity is allocated to the selected customer.
    """
    if not any(filters.get(key) for key in SALES_FILTERS):
        return qs
    invoices = visible_invoices(user)
    quotes = visible_quotations(user)
    customer = filters.get('customer')
    creator = filters.get('sales_creator')
    if customer:
        invoices = invoices.filter(customer_condition(customer, invoice=True))
        quotes = quotes.filter(customer_condition(customer))
    if creator:
        invoices = invoices.filter(creator_user__username__icontains=creator)
        quotes = quotes.filter(creator_user__username__icontains=creator)
    if filters.get('factor_id'):
        invoices = invoices.filter(pk=filters['factor_id'])
    if filters.get('quotation_id'):
        quotes = quotes.filter(pk=filters['quotation_id'])

    qs = qs.annotate(sc_item_id=Coalesce('item_trade_id', 'item_id'))
    claims = FactorItemSupplyLocation.objects.filter(
        is_deleted=False, fi__is_deleted=False,
        fi__factor_id__in=invoices.order_by().values('pk'),
        fi__goods_code_id=OuterRef('sc_item_id'),
        quantity__gt=0, order_bazar__isnull=True,
    ).filter(
        Q(order_id=OuterRef('pk'), wh_reserve__isnull=True) |
        Q(order__isnull=True, wh_reserve__isnull=False,
          wh_reserve__is_deleted=False, wh_reserve__cancel=False,
          wh_reserve__item_id=OuterRef('sc_item_id'),
          original_source_type__in=FOREIGN_ORIGINS, original_source_id=OuterRef('pk'))
    )
    if filters.get('quotation_id'):
        claims = claims.filter(
            fi__qi__is_deleted=False, fi__qi__quotation_id__in=quotes.order_by().values('pk'),
            fi__qi__goods_code_fk_id=OuterRef('sc_item_id'),
        ).annotate(invoice_customer=Coalesce('fi__factor__customer_party_id_id',
                                            'fi__factor__q__customer_party_id_id')).filter(
            Q(invoice_customer=F('fi__qi__quotation__customer_party_id_id')) |
            Q(invoice_customer__isnull=True, fi__qi__quotation__customer_party_id__isnull=True))
    qs = qs.annotate(sc_sales_claim=Exists(claims))
    related = Q(sc_sales_claim=True)
    # Both document filters must match the SAME allocation. A bare direct
    # quotation FK must not make an unrelated invoice match.
    if not filters.get('factor_id'):
        related |= Q(qi__is_deleted=False,
                     qi__quotation_id__in=quotes.order_by().values('pk'),
                     qi__goods_code_fk_id=F('sc_item_id'))
    return qs.filter(related)

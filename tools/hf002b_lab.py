"""Owner-only Stage B replacement fixtures and read-only checks for the existing lab."""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from extra_data.models import Item
from factor.forms import FactorItemForm
from factor.models import Factor, FactorItem, FactorItemSupplyLocation
from factor.services.supply import attach_supply
from micmod_base.models import Quotation, QuotationItem
from order.models import OrderBazar
from sepidar.models import SepidarItemStock
from tools.hf002_lab import guard


ITEM_PK = 778251
PART = 'HF002-B2-PN'
STOCK_REF = 778291
QUOTATIONS = range(8501, 8506)
TITLES = {8502: 'HF002-B2-shared', 8503: 'HF002-B2-shared', 8504: 'HF002-B2-free', 8505: 'HF002-B2-paid'}
LINK = [{'(990295, 99295)': [9902951, 200]}]


def _preflight():
    guard()
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    # Preserve the failed edit as evidence. Never repair its product or reservation.
    FactorItemSupplyLocation.objects.get(
        fi_id=63, fi__factor_id=64, fi__goods_code_id=2, fi__goods_code__sku='778201',
        order_bazar_id=10, order_bazar__item_id=2, order_bazar__quantity=1000, quantity=1000)


def _product():
    item = Item.objects.get(pk=ITEM_PK, sku=str(ITEM_PK), part_number=PART, sepidar_id_0=STOCK_REF)
    assert Item.objects.get(sku=item.sku).pk == item.pk
    assert FactorItemForm.base_fields['goods_code'].clean(item.sku).pk == item.pk
    assert item.sepidar_id == STOCK_REF
    return item


def prepare():
    _preflight()
    users = get_user_model().objects
    sales = users.get(username='hf001sales', is_active=True, is_superuser=False)
    assert sales.has_perm('factor.cp_factor_item_sales')
    users.get(username='hf001denied', is_active=True, is_superuser=False)
    users.get(username='hf002badmin', is_active=True, is_superuser=True)
    users.get(username='hf002bbuyer', is_active=True, is_superuser=False, groups__name='bazar_user')
    source = Quotation.objects.get(pk=8301, creator_user=sales, customer_party_id_id=77001, sale_type_id=53)
    original = source.quotation.get().goods_code_fk
    assert (original.pk, original.part_number, original.sepidar_id_0) == (2, 'HF02-A', 778201)
    if SepidarItemStock.objects.using('sepidar').filter(itemref_id=STOCK_REF).exists():
        raise RuntimeError('Synthetic stock reference already in use')
    with transaction.atomic():
        if (Item.objects.full_queryset(Q(pk=ITEM_PK) | Q(sku=str(ITEM_PK)) | Q(part_number=PART)
                                      | Q(sepidar_id_0=STOCK_REF)).exists()
                or Quotation.objects.full_queryset(pk__in=QUOTATIONS).exists()
                or OrderBazar.objects.full_queryset(order_title__startswith='HF002-B2-').exists()):
            raise RuntimeError('Fixture collision. Preserve existing records and inspect before continuing.')
        # Explicit insert keeps both identifier conventions without Item.save() resetting the sequence.
        Item.objects.bulk_create([Item(pk=ITEM_PK, sku=str(ITEM_PK), part_number=PART, title=PART,
                                       sepidar_id_0=STOCK_REF, purchase_group=original.purchase_group,
                                       creator_user=sales, editor_user=sales)])
        item = _product()
        for pk in QUOTATIONS:
            quotation = Quotation(pk=pk, customer_party_id=source.customer_party_id, request_date=timezone.localdate(),
                                  sale_type=source.sale_type, currency_ref=source.currency_ref, creator_user=sales,
                                  description=f'HF002-B2-{pk}', payment_method='0,Cash', is_official=False,
                                  self_discount=0, sale_type_multi_condition=[{
                                      'type': 'cash', 'amount': '0.25', 'percentage': '25', 'input_mode': 'percent',
                                      'input_value': '25', 'payment_amount': '300000',
                                      'Receipt Date': '2027-02-01T00:00:00Z'}])
            Quotation.objects.bulk_create([quotation])
            QuotationItem.objects.bulk_create([QuotationItem(
                quotation=quotation, goods_code=item.sku, goods_code_fk=item, quantity=1200,
                final_price=1000, discount_per_item=0, creator_user=sales)])
        orders = []
        for label in ('shared', 'free', 'paid', 'received'):
            paid = label == 'paid'
            order = OrderBazar.objects.create(
                order_title='HF002-B2-' + label, item=item, creator_user=sales, quantity=1000,
                receipt_in_wh=label == 'received', buy_factors=LINK if paid else [],
                buy_factor_quantity_in_sepidar=200 if paid else None)
            orders.append(order)
        assert QuotationItem.objects.filter(quotation_id__in=QUOTATIONS, goods_code=item.sku,
                                            goods_code_fk=item).count() == len(QUOTATIONS)
        line = FactorItem(goods_code=item, quantity=1200, discount_per_item=0)
        attach_supply([line])
        assert not line.supply['warehouses'] and not line.supply['foreign_orders']
        assert {entry['id'] for entry in line.supply['market_orders']} == {
            order.pk for order in orders if not order.receipt_in_wh}
    print('Stage B2 fixtures committed', item.pk, item.sku, item.sepidar_id_0, list(QUOTATIONS))
    for order in orders:
        print(order.order_title, order.pk, order.order_number)


def check(qid, allocated, total, required=1200):
    _preflight()
    assert qid in QUOTATIONS
    item = _product()
    factor = Factor.objects.get(q_id=qid, creator_user__username='hf001sales', is_safe=True)
    assert not factor.cancel and factor.sepidar_id is None and factor.description == f'HF002-B2-{qid}'
    fi = factor.factoritem_set.get()
    assert fi.quantity == required and fi.goods_code_id == item.pk
    assert fi.qi_id == QuotationItem.objects.get(quotation_id=qid, goods_code=item.sku, goods_code_fk=item).pk
    row = FactorItemSupplyLocation.objects.get(fi=fi)
    order = row.order_bazar
    assert order.item_id == fi.goods_code_id and (row.quantity, order.quantity) == (allocated, total)
    assert not row.wh_reserve_id and not row.order_id and not order.receipt_in_wh
    assert not order.purchase_attempt_lines.exists()
    assert order.buy_factors == (LINK if qid == 8505 else [])
    assert order.buy_factor_quantity_in_sepidar == (200 if qid == 8505 else None)
    if qid == 8501:
        assert not order.order_title and order.order_bazar_fis.count() == 1
        if total == 500:
            assert order.change_logs.filter(action=2, creator_user__username='hf001sales',
                                            diff_json__fields__quantity=[500, 1000]).exists()
    else:
        assert order.order_title == TITLES[qid]
    received = OrderBazar.objects.get(order_title='HF002-B2-received', item=item, receipt_in_wh=True, quantity=1000)
    assert not received.order_bazar_fis.exists()
    print('IDENTITY', qid, factor.pk, fi.pk, row.pk, order.pk, order.order_number)
    print('PASS line, allocation, order', fi.quantity, row.quantity, order.quantity)

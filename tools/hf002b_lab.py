"""Owner-only Stage B synthetic fixtures and read-only checks for the existing lab."""
from getpass import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.utils import timezone

from factor.models import Factor, FactorItemSupplyLocation
from micmod_base.models import Quotation, QuotationItem
from order.models import OrderBazar
from tools.hf002_lab import guard


TITLES = {8402: 'HF002-B-shared', 8403: 'HF002-B-shared', 8404: 'HF002-B-free', 8405: 'HF002-B-paid'}
LINK = [{'(990285, 99285)': [9902851, 200]}]


def prepare():
    guard()
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    users = get_user_model().objects
    sales = users.get(username='hf001sales', is_active=True, is_superuser=False)
    assert sales.has_perm('factor.cp_factor_item_sales')
    users.get(username='hf001denied', is_active=True, is_superuser=False)
    source = Quotation.objects.get(pk=8301, creator_user=sales, customer_party_id_id=77001, sale_type_id=53)
    item = source.quotation.get().goods_code_fk
    assert (item.part_number, item.sepidar_id_0) == ('HF02-A', 778201)
    ids = range(8401, 8406)
    if (Quotation.objects.full_queryset(pk__in=ids).exists()
            or OrderBazar.objects.full_queryset(order_title__startswith='HF002-B-').exists()
            or users.filter(username__in=['hf002badmin', 'hf002bbuyer']).exists()):
        raise RuntimeError('Existing Stage B data. Preserve it and review before continuing.')
    passwords = [getpass(f'Private lab password for {name}: ') for name in ('hf002badmin', 'hf002bbuyer')]
    if min(map(len, passwords)) < 16 or passwords[0] == passwords[1]:
        raise RuntimeError('Use distinct private lab passwords of at least 16 characters')
    with transaction.atomic():
        admin = users.create_superuser(username='hf002badmin', password=passwords[0])
        buyer = users.create_user(username='hf002bbuyer', password=passwords[1], sepidar_code=778285)
        buyer.groups.add(Group.objects.get_or_create(name='bazar_user')[0])
        assert admin.is_active and admin.is_superuser and buyer.is_active and not buyer.is_superuser
        for pk in ids:
            quotation = Quotation(pk=pk, customer_party_id=source.customer_party_id, request_date=timezone.localdate(),
                                  sale_type=source.sale_type, currency_ref=source.currency_ref, creator_user=sales,
                                  description=f'HF002-B-{pk}', payment_method='0,Cash', is_official=False,
                                  self_discount=0, sale_type_multi_condition=[{
                                      'type': 'cash', 'amount': '0.25', 'percentage': '25', 'input_mode': 'percent',
                                      'input_value': '25', 'payment_amount': '300000',
                                      'Receipt Date': '2027-02-01T00:00:00Z'}])
            Quotation.objects.bulk_create([quotation])
            QuotationItem.objects.bulk_create([QuotationItem(
                quotation=quotation, goods_code=item.sku, goods_code_fk=item, quantity=1200,
                final_price=1000, discount_per_item=0, creator_user=sales)])
        for label in ('shared', 'free', 'paid', 'received'):
            paid = label == 'paid'
            order = OrderBazar.objects.create(
                order_title='HF002-B-' + label, item=item, creator_user=sales, quantity=1000,
                receipt_in_wh=label == 'received', buy_factors=LINK if paid else [],
                buy_factor_quantity_in_sepidar=200 if paid else None)
            print(order.order_title, order.pk, order.order_number)
    print('Stage B fixtures committed')


def check(qid, allocated, total, required=1200):
    guard()
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    assert qid in range(8401, 8406)
    factor = Factor.objects.get(q_id=qid, creator_user__username='hf001sales', is_safe=True)
    assert not factor.cancel and factor.sepidar_id is None and factor.description == f'HF002-B-{qid}'
    fi = factor.factoritem_set.get()
    assert fi.quantity == required and fi.goods_code.sepidar_id_0 == 778201
    row = FactorItemSupplyLocation.objects.get(fi=fi)
    order = row.order_bazar
    assert order.item_id == fi.goods_code_id and (row.quantity, order.quantity) == (allocated, total)
    assert not row.wh_reserve_id and not row.order_id and not order.receipt_in_wh
    assert not order.purchase_attempt_lines.exists()
    assert order.buy_factors == (LINK if qid == 8405 else [])
    assert order.buy_factor_quantity_in_sepidar == (200 if qid == 8405 else None)
    if qid == 8401:
        assert not order.order_title and order.order_bazar_fis.count() == 1
        if total == 500:
            assert order.change_logs.filter(action=2, creator_user__username='hf001sales',
                                            diff_json__fields__quantity=[500, 1000]).exists()
    else:
        assert order.order_title == TITLES[qid]
    received = OrderBazar.objects.get(order_title='HF002-B-received', receipt_in_wh=True, quantity=1000)
    assert not received.order_bazar_fis.exists()
    print('IDENTITY', qid, factor.pk, fi.pk, row.pk, order.pk, order.order_number)
    print('PASS line, allocation, order', fi.quantity, row.quantity, order.quantity)

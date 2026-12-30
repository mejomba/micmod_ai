"""Owner-only HOTFIX-003 synthetic samples and read-only saved draft checks."""
import json
import os

from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from extra_data.models import Item
from factor.forms import FactorItemForm
from factor.models import Factor, FactorItem, FactorItemSupplyLocation as Location
from micmod_base.models import Quotation, QuotationItem
from order.models import OrderBazar
from sepidar.models import SepidarItemStock
from tools.hf002_lab import guard, verify_pair


PRODUCT = 778351
REF = 778391
PART = 'HF003-PN'
QUOTES = range(8601, 8609)
SAMPLES = {8605: 'free', 8606: 'paid', 8607: 'shared', 8608: 'shared'}
INVOICE = [{'(990395, 99395)': [9903951, 200]}]


def preflight():
    guard()
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    users = get_user_model().objects
    sales = users.get(username='hf001sales', is_active=True, is_superuser=False)
    assert sales.has_perm('factor.cp_factor_item_sales') and sales.has_perm('factor.cp_factor_sales')
    users.get(username='hf001denied', is_active=True, is_superuser=False)
    users.get(username='hf002badmin', is_active=True, is_superuser=True)
    users.get(username='hf002bbuyer', is_active=True, groups__name='bazar_user')
    verify_pair('both')
    for fid, oid, qty in [(64, 10, 1000), (65, 15, 500), (66, 11, 500), (67, 11, 200),
                          (68, 12, 500), (69, 13, 500)]:
        Location.objects.get(fi__factor_id=fid, order_bazar_id=oid, quantity=qty,
                             order_bazar__quantity=500 if fid == 65 else 1000)
    return sales


def prepare():
    sales = preflight()
    source = Quotation.objects.get(pk=8501, creator_user=sales, customer_party_id_id=77001, sale_type_id=53)
    original = source.quotation.get().goods_code_fk
    assert (original.pk, original.sku) == (778251, '778251')
    assert not SepidarItemStock.objects.using('sepidar').filter(itemref_id=REF).exists()
    with transaction.atomic():
        if (Item.objects.full_queryset(Q(pk=PRODUCT) | Q(sku=str(PRODUCT)) | Q(part_number=PART)
                                      | Q(sepidar_id_0=REF)).exists()
                or Quotation.objects.full_queryset(pk__in=QUOTES).exists()
                or OrderBazar.objects.full_queryset(order_title__startswith='HF003-').exists()):
            raise RuntimeError('Existing fixture or identity collision. Stop without changing any record.')
        Item.objects.bulk_create([Item(pk=PRODUCT, sku=str(PRODUCT), part_number=PART, title=PART,
                                       sepidar_id_0=REF, purchase_group=original.purchase_group,
                                       creator_user=sales, editor_user=sales)])
        item = Item.objects.get(pk=PRODUCT)
        assert item.sepidar_id == REF and FactorItemForm.base_fields['goods_code'].clean(item.sku) == item
        for pk in QUOTES:
            quotation = Quotation(pk=pk, customer_party_id=source.customer_party_id, request_date=timezone.localdate(),
                                  sale_type=source.sale_type, currency_ref=source.currency_ref, creator_user=sales,
                                  description=f'HF003-{pk}', payment_method='0,Cash', is_official=False,
                                  self_discount=0, sale_type_multi_condition=source.sale_type_multi_condition)
            Quotation.objects.bulk_create([quotation])
            QuotationItem.objects.bulk_create([QuotationItem(
                quotation=quotation, goods_code=item.sku, goods_code_fk=item, quantity=1200,
                final_price=1000, discount_per_item=0, creator_user=sales)])
        samples = {}
        for label in ('free', 'paid', 'shared'):
            order = OrderBazar.objects.create(item=item, order_title='HF003-' + label, quantity=1000,
                                               creator_user=sales, buy_factors=INVOICE if label == 'paid' else [],
                                               buy_factor_quantity_in_sepidar=200 if label == 'paid' else None)
            samples[label] = (order.pk, order.order_number)
    print('HF003 PREPARED', list(QUOTES), samples)


def verify(final=False):
    guard()
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SET TRANSACTION READ ONLY')
        sales = preflight()
        before = json.loads(os.environ['HF003_BEFORE']) if final else {}
        identities = {}
        for qid in QUOTES:
            factor = Factor.objects.get(q_id=qid, creator_user=sales, is_safe=True, sepidar_id=None)
            assert factor.cancel == (final and qid == 8604)
            fi = FactorItem.objects.full_queryset().get(factor=factor, goods_code_id=PRODUCT)
            assert fi.is_deleted == (final and qid == 8603) and fi.quantity == 1200
            assert fi.qi.quotation_id == qid and fi.goods_code.sku == str(PRODUCT)
            if final:
                _, _, location_id, order_id, _ = before[str(qid)]
            else:
                sl = Location.objects.get(fi=fi)
                assert sl.quantity == {8605: 800, 8607: 800, 8608: 200}.get(qid, 1000)
                location_id, order_id = sl.pk, sl.order_bazar_id
            order = OrderBazar.objects.full_queryset().get(pk=order_id, item_id=PRODUCT, creator_user=sales)
            identities[str(qid)] = [factor.pk, fi.pk, location_id, order.pk, order.order_number]
            assert order.quantity == (500 if final and qid == 8601 else 1000)
            assert order.is_deleted == (final and qid <= 8604)
            assert OrderBazar.objects.filter(pk=order.pk).exists() != order.is_deleted
            assert not order.purchase_attempt_lines.exists() and not order.receipt_in_wh
            assert order.buy_factors == (INVOICE if qid == 8606 else [])
            assert order.buy_factor_quantity_in_sepidar == (200 if qid == 8606 else None)
            if qid in SAMPLES:
                assert order.order_title == 'HF003-' + SAMPLES[qid]
            if final and qid != 8608:
                assert not Location.objects.filter(Q(fi=fi) | Q(pk=location_id)).exists()
                if qid != 8607:
                    assert not Location.objects.filter(order_bazar=order).exists()
            if final and qid == 8608:
                kept = Location.objects.get(order_bazar=order)
                assert (kept.pk, kept.fi_id, kept.quantity) == (location_id, fi.pk, 200)
            logs = order.change_logs.filter(diff_json__has_key='market_release')
            if order.is_deleted:
                event = logs.get(creator_user=sales, action=2)
                assert logs.count() == 1 and event.diff_json['fields']['is_deleted'] == [True, False]
                assert event.diff_json['market_release'] == dict(
                    factor=factor.pk, factor_item=fi.pk, allocation=location_id,
                    operation={8603: 'delete_factor_item', 8604: 'cancel_factor'}.get(qid, 'release_allocation'))
                if qid == 8601:
                    assert order.change_logs.filter(creator_user=sales, diff_json__fields__quantity=[500, 1000]).exists()
            else:
                assert not logs.exists()
            print('HF003 verified', qid, identities[str(qid)], order.quantity, order.is_deleted)
        assert identities['8607'][3] == identities['8608'][3]
        assert len({row[3] for row in identities.values()}) == 7
        if final:
            assert identities == before
            print('HF003 FINAL PASS')
        else:
            print('HF003 BEFORE', json.dumps(identities))

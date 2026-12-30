"""Owner-only HOTFIX-004 synthetic laboratory and read-only acceptance checks."""
import json
import os
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.db import connections, transaction
from django.db.models import Q
from django.utils import timezone

from extra_data.models import Item
from factor.forms import FactorItemForm
from factor.models import Factor, FactorItem, FactorItemSupplyLocation as Location
from micmod_base.models import Quotation, QuotationItem
from order.models import WhReserve
from sepidar.data import SepidarDataFactory
from sepidar.models import SepidarItemStock
from tools.hf002_lab import guard
from tools.hf003_lab import preflight as previous_preflight


# PK equals numeric SKU. The laboratory stock alias uses separate item references.
A, B, C = 778451, 778452, 778453
REF = {A: 778491, B: 778492, C: 778493}
STOCK = {A: {2: 200, 61: 160, 73: 140, 5: 900},
         B: {2: 180, 61: 150, 73: 130},
         C: {2: 170, 61: 140, 73: 120}}
# Quotation -> product -> (warehouse, starting reservation)
DRAFTS = {8701: {A: (2, 100), B: (61, 100), C: (73, 100)},
          8702: {B: (61, 20)}, 8703: {C: (73, 10)}, 8704: {A: (2, 50)}}


def preflight():
    sales = previous_preflight()
    assert settings.CACHES['default']['LOCATION'] == 'redis://redis:6379/2'
    for alias, expected in [('default', 'portal_test'), ('sepidar', 'hf001_stock')]:
        with connections[alias].cursor() as cur:
            cur.execute('SELECT current_database()')
            assert cur.fetchone() == (expected,)
    return sales


def check_stock():
    actual = SepidarItemStock.objects.using('sepidar').filter(
        itemref_id__in=REF.values(), fiscalyearref=settings.SEPIDAR_CONST_DATA['fiscalyearref']
    ).values_list('itemref_id', 'stockref', 'quantity')
    expected = [(REF[pk], code, qty) for pk, cards in STOCK.items() for code, qty in cards.items()]
    assert sorted(actual) == sorted(expected)


def _insert_stock():
    # The isolated PostgreSQL simulator may expose only the four stock read columns.
    db = connections['sepidar']
    table = db.ops.quote_name(SepidarItemStock._meta.db_table)
    with db.cursor() as cur:
        cur.execute(f'SELECT * FROM {table} LIMIT 0')
        columns = {field[0] for field in cur.description}
        assert {'ItemRef', 'StockRef', 'Quantity', 'FiscalYearRef'} <= columns
        for pk, cards in STOCK.items():
            for code, qty in cards.items():
                values = dict(ItemRef=REF[pk], StockRef=code, Quantity=qty,
                              FiscalYearRef=settings.SEPIDAR_CONST_DATA['fiscalyearref'],
                              ItemStockSummaryID=REF[pk] * 100 + code, UnitRef=1,
                              InputQuantity=qty, OutputQuantity=0, FeedFromClosingOperation=False)
                keys = [key for key in values if key in columns]
                names = ', '.join(db.ops.quote_name(key) for key in keys)
                params = ', '.join(['%s'] * len(keys))
                cur.execute(f'INSERT INTO {table} ({names}) VALUES ({params})',
                            [values[key] for key in keys])
    check_stock()


def prepare():
    sales = preflight()
    source = Quotation.objects.get(pk=8501, creator_user=sales, customer_party_id_id=77001, sale_type_id=53)
    original = source.quotation.get().goods_code_fk
    assert (original.pk, original.sku) == (778251, '778251')
    with transaction.atomic(), transaction.atomic(using='sepidar'):
        if (Item.objects.full_queryset(Q(pk__in=list(REF)) | Q(sku__in=list(map(str, REF)))
                                      | Q(part_number__startswith='HF004-') | Q(sepidar_id_0__in=REF.values())).exists()
                or Quotation.objects.full_queryset(pk__in=list(DRAFTS)).exists()
                or SepidarItemStock.objects.using('sepidar').filter(itemref_id__in=REF.values()).exists()):
            raise RuntimeError('Fixture collision. Preserve existing rows and stop.')
        Item.objects.bulk_create([
            Item(pk=pk, sku=str(pk), part_number=f'HF004-{pk}', title=f'HF004-{pk}',
                 sepidar_id_0=ref, purchase_group=original.purchase_group, creator_user=sales, editor_user=sales)
            for pk, ref in REF.items()
        ])
        for pk, ref in REF.items():
            item = FactorItemForm.base_fields['goods_code'].clean(str(pk))
            assert (item.pk, item.sku, item.sepidar_id_0) == (pk, str(pk), ref)
        for qid, products in DRAFTS.items():
            quote = Quotation(pk=qid, customer_party_id=source.customer_party_id, request_date=timezone.localdate(),
                              sale_type=source.sale_type, currency_ref=source.currency_ref, creator_user=sales,
                              description=f'HF004-{qid}', payment_method='0,Cash', is_official=False,
                              self_discount=0, sale_type_multi_condition=source.sale_type_multi_condition)
            Quotation.objects.bulk_create([quote])
            QuotationItem.objects.bulk_create([
                QuotationItem(quotation=quote, goods_code=str(pk), goods_code_fk_id=pk, quantity=100,
                              final_price=1000, discount_per_item=0, creator_user=sales)
                for pk in products
            ])
        _insert_stock()
    # The existing merged simulator will rebuild the shared snapshot on the next web read.
    cache.delete('all_stock_quantity')
    print('HF004 PREPARED', list(DRAFTS), STOCK)


def verify(final=False):
    guard()
    with transaction.atomic(), transaction.atomic(using='sepidar'), patch(
        'requests.sessions.Session.request', side_effect=AssertionError('No external HTTP')
    ):
        for alias in ('default', 'sepidar'):
            with connections[alias].cursor() as cur:
                cur.execute('SET TRANSACTION READ ONLY')
        sales = preflight()
        check_stock()
        before = json.loads(os.environ['HF004_BEFORE']) if final else {}
        identities, totals = {}, {}
        for qid, products in DRAFTS.items():
            factor = Factor.objects.get(q_id=qid, creator_user=sales, is_safe=True, sepidar_id=None)
            assert factor.cancel == (final and qid == 8704)
            rows = FactorItem.objects.full_queryset(factor=factor)
            assert rows.count() == len(products)
            for pk, (code, qty) in products.items():
                key = f'{qid}-{pk}'
                row = rows.get(goods_code_id=pk, quantity=100, qi__quotation_id=qid)
                assert row.is_deleted == (final and qid == 8703)
                if final and qid != 8701:
                    _, _, loc_id, wh_id = before[key]
                    Location.objects.full_queryset().get(pk=loc_id, is_deleted=True, fi=None, wh_reserve=None)
                    assert not Location.objects.filter(fi=row).exists()
                    assert not WhReserve.objects.filter(pk=wh_id).exists()
                else:
                    loc = Location.objects.get(fi=row)
                    loc_id, wh_id = loc.pk, loc.wh_reserve_id
                    wh = loc.wh_reserve
                    assert (loc.quantity, wh.quantity, wh.item_id, wh.sepidar_wh_code) == (qty, qty, pk, code)
                    assert not wh.cancel and not wh.is_deleted and not loc.taken_from_id
                    totals[pk, code] = totals.get((pk, code), 0) + qty
                identities[key] = [factor.pk, row.pk, loc_id, wh_id]
            if qid == 8701:
                lines = SepidarDataFactory.get_invoice_data(factor)['invoice_items']
                payload = sorted((line['itemref'], line['stockref'], line['quantity']) for line in lines)
                assert payload == [(REF[A], 2, 100), (REF[B], 61, 100), (REF[C], 73, 100)]
                print('HF004 INVOICE LINES', payload)
        assert Item.reserved_quantities_in_portal(REF.keys()) == totals
        if final:
            assert identities == before
            print('HF004 FINAL PASS')
        else:
            print('HF004 BEFORE', json.dumps(identities, sort_keys=True))

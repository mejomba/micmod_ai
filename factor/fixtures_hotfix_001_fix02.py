"""Owner-only Django shell input for the existing isolated HOTFIX-001 portal."""
import os

from django.db import connection, connections, transaction
from django.db.models import Q
from django.utils import timezone

from extra_data.models import Item, PurchaseGroup
from micmod_base.models import Quotation, QuotationItem


def prepare(*, pricing=False):
    guard = 'HF001_FIX03' if pricing else 'HF001_FIX02'
    if (os.getenv(guard) != 'hf001fix' or os.getenv('DJANGO_SETTINGS_MODULE') != 'portal_settings'
            or connection.vendor != 'postgresql' or connection.settings_dict['HOST'] != 'db'
            or connection.settings_dict['NAME'] != 'portal_test'
            or connections['sepidar'].settings_dict['HOST'] != 'db'
            or connections['sepidar'].settings_dict['NAME'] != 'hf001_stock'):
        raise RuntimeError('Wrong lab settings')
    with transaction.atomic():
        base = Quotation.objects.get(pk=8101, creator_user__username='hf001sales',
                                     customer_party_id__sepidar_party_id=77001, sale_type_id=53,
                                     description='HF001-8101', is_official=True)
        group = PurchaseGroup.objects.get(title='HF001')
        for pk, part, text, official, qty, price, unit, discount, percent, cash, day in (
            (8201, 'HF02-A', 'HF02 Alpha', True, 3, 2000, 100, 10, 40, 2244, '01'),
            (8202, 'HF02-B', 'HF02 Beta', False, 4, 1500, 60, 2, 30, 1692, '02'),
            (8203, 'HF02-C', '', False, 5, 800, 20, 5, 20, 740, '03'),
        ):
            sku = f'77{pk}'
            terms = [dict(type='cash', amount=str(percent / 100), percentage=str(percent),
                          input_mode='percent', input_value=str(percent), payment_amount=str(cash),
                          **{'Receipt Date': f'2027-02-{day}T00:00:00Z'})]
            product = dict(sku=sku, part_number=part, title=part, purchase_group=group,
                           sepidar_id_0=int(sku), creator_user=base.creator_user)
            if pricing:
                pk += 100
            header = dict(pk=pk, customer_party_id=base.customer_party_id, sale_type=base.sale_type,
                          currency_ref=base.currency_ref, creator_user=base.creator_user, description=text,
                          is_official=official, self_discount=discount, sale_type_multi_condition=terms)
            if pricing:
                header['payment_method'] = {8301: '0,Cash', 8302: '9,3 Month', 8303: None}[pk]
            line = dict(goods_code=sku, quantity=qty, final_price=price, discount_per_item=unit,
                        creator_user=base.creator_user)
            if Quotation.objects.full_queryset(pk=pk).exists():
                # Exact repeat only. Missing, deleted or changed records must stop the run.
                existing = Quotation.objects.get(**header)
                item = Item.objects.get(**product)
                existing_line = existing.quotation.get()
                if existing_line.goods_code_fk_id != item.pk or any(
                        getattr(existing_line, key) != value for key, value in line.items()):
                    raise RuntimeError(f'Unexpected line for {pk}')
                continue
            if pricing:
                # Reuse the verified FIX-02 products unchanged.
                item = Item.objects.get(**product)
            elif Item.objects.full_queryset().filter(Q(sku=sku) | Q(part_number=part) | Q(sepidar_id_0=int(sku))).exists():
                raise RuntimeError(f'Item collision for {pk}')
            else:
                item = Item(**product)
                Item.objects.bulk_create([item])
            source = Quotation(request_date=timezone.localdate(), **header)
            Quotation.objects.bulk_create([source])
            QuotationItem.objects.bulk_create([QuotationItem(quotation=source, goods_code_fk=item, **line)])
    print('FIX-03 samples ready: 8301 8302 8303' if pricing else 'FIX-02 samples ready: 8201 8202 8203')


if __name__ == '__main__':
    prepare()

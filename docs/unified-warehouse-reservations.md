# Unified warehouse reservations

The product list and the new-factor editor use the same 120-second Sepidar stock snapshot.
Both subtract the same batch aggregation of live legacy Order/OrderOrder reservations and
new FactorItemSupplyLocation warehouse reservations, grouped by portal Item PK and Sepidar
warehouse code. [HOTFIX-004](HOTFIX-004.md) supersedes the Central-only selector.
New Safe Factor rows offer Central (2), Sample (61) and Resalat (73) with positive
stock. Each row keeps its own valid allocations visible even at zero or missing
stock, including existing allocations outside that set. One warehouse per row
still applies. Different rows can use different warehouses. Creating or increasing
a free-stock reservation requires a fresh Sepidar read before writing. The allocation
row holds the authoritative quantity. The warehouse reserve's Item and warehouse
code identify the physical stock being held.

Existing corrupt reservations are **not automatically modified**. They continue to hold
the physical warehouse item's stock but cannot be borrowed. An editor cannot silently
keep or increase a mismatched existing warehouse allocation. Duplicate positive
allocations with the same warehouse and origin need review before editing.

## Read-only audit (Django shell)

```python
from django.db.models import Count, F, Sum
from extra_data.models import Item

active = Item.active_warehouse_reservations()
print("Mismatched item allocations:")
for rec in active.exclude(fi__goods_code_id=F("wh_reserve__item_id")).values(
    "id", "fi__factor_id", "fi_id", "fi__goods_code_id", "wh_reserve_id",
    "wh_reserve__item_id", "wh_reserve__sepidar_wh_code", "quantity"
).iterator():
    print(rec)

print("Warehouse quantity mismatches:")
for rec in active.order_by().values(
    "wh_reserve_id", "wh_reserve__quantity"
).annotate(allocated=Sum("quantity")).exclude(
    allocated=F("wh_reserve__quantity")
).iterator():
    print(rec)

print("Duplicate positive warehouse allocations:")
for rec in active.order_by().values(
    "fi_id", "wh_reserve__item_id", "wh_reserve__sepidar_wh_code", "taken_from_id"
).annotate(n=Count("pk")).filter(n__gt=1):
    print(rec)
```

Review these rows with the warehouse/sales teams before making any correction to live
data. No data migration is included.

## Tests

Run on the portal test database (not the operational database):

```bash
python manage.py test factor.test_unified_warehouse_reservations
```

Manual acceptance: compare the same SKU and warehouse in the product list and a
new/edited factor while the stock snapshot is current. Use two different SKUs in
one invoice, a legacy reservation, a new reservation, a sent invoice, and a cancelled
invoice. Verify each item's free quantity is identical, the other SKU's reservation is
not offered, and retaining/updating a previous reservation does not add its quantity to
the displayed free inventory. Try a transfer of a reserve on another item or warehouse:
the server must reject it. The display snapshot may be up to 120 seconds old; the
write-time fresh Sepidar availability check can therefore reject an outdated selection.

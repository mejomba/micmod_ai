"""Read-only, request-local SKU stock selection using the existing cache.

No Sepidar call, cache write, stock upsert or per-item reservation query.
PostgreSQL array transport avoids one SQL bind parameter per candidate ID.
"""
from dataclasses import dataclass, field
from math import isfinite

from django.core.cache import cache
from django.db.models import BigIntegerField
from django.db.models.expressions import RawSQL

from core.unified_filters import FilterValidationError
from extra_data.stock_reservation import grouped_reservations

CACHE_KEY = "all_stock_quantity"
MAX_CANDIDATES = 250_000
MAX_SNAPSHOT_ROWS = 2_000_000
STOCK_KEYS = ("stock_warehouse", "stock_sepidar", "stock_free",
              "stock_reserved", "stock_presence", "stock_any_negative")
SIGNS = ("positive", "zero", "negative")


def warehouse_catalog():
    from order.models import Order
    return {f"wh_{code}": str(name) for code, name in Order.sepidar_wh_map.items()}


def stock_checks(values):
    if values.get("stock_presence") == "unknown" and any(
            values.get(key) for key in ("stock_sepidar", "stock_free", "stock_reserved", "stock_any_negative")):
        return {"stock_presence": "conflicting_stock_conditions"}
    return {}


class StockUnavailable(FilterValidationError):
    def __init__(self, code="stock_unavailable"):
        super().__init__({"_": code})


def _ids(ids):
    return RawSQL("SELECT unnest(%s::bigint[])", (list(ids),), output_field=BigIntegerField())


def _snapshot():
    # Legacy cache uses a falsy value as a miss. Its payload has no completeness
    # timestamp; validate shape, not an invented guarantee from Sepidar.
    try:
        raw = cache.get(CACHE_KEY)
    except Exception as exc:
        # A failed cache read is not proof of empty stock.
        raise StockUnavailable() from exc
    if not isinstance(raw, dict) or not raw:
        raise StockUnavailable()
    count = 0
    parsed = {}
    for sku, warehouses in raw.items():
        if not isinstance(sku, str) or not sku or not isinstance(warehouses, dict):
            raise StockUnavailable()
        rows, seen = [], set()
        for key, quantity in warehouses.items():
            count += 1
            if count > MAX_SNAPSHOT_ROWS:
                raise StockUnavailable("stock_limit")
            if not isinstance(key, str) or key.count("__") != 1:
                raise StockUnavailable()
            code, name = key.split("__")
            if (not code.isascii() or not code.isdigit() or len(code) > 9 or
                    not name or type(quantity) not in (int, float)):
                raise StockUnavailable()
            code = int(code)
            if code <= 0 or code in seen:
                raise StockUnavailable()
            seen.add(code)
            try:
                valid = isfinite(quantity)
            except OverflowError:
                valid = False
            if not valid:
                raise StockUnavailable()
            if quantity != 0:
                rows.append((code, name, quantity))
        # None (missing/empty) vs empty tuple (only explicit zero) matches
        # legacy renderer; both are unrepresented for predicate purposes.
        parsed[sku] = tuple(rows) if warehouses else None
    return parsed


@dataclass(frozen=True)
class StockRow:
    code: int
    name: str
    sepidar: float
    reserved: float

    @property
    def free(self):
        return self.sepidar - self.reserved


@dataclass
class StockSelection:
    rows_by_pk: dict
    matched_ids: list
    technical_by_pk: dict = field(default_factory=dict)

    def restrict(self, queryset):
        return queryset.filter(pk__in=_ids(self.matched_ids)) if self.matched_ids else queryset.none()


def _sign(number, desired):
    return (not desired or (desired == "positive" and number > 0) or
            (desired == "zero" and number == 0) or (desired == "negative" and number < 0))


@dataclass(frozen=True)
class StockFacts:
    represented: bool
    sepidar: float
    free: float
    reserved: bool
    any_negative: bool


def stock_facts(rows, *, any_negative=None):
    rows = rows or ()
    return StockFacts(bool(rows), sum(row.sepidar for row in rows),
                      sum(row.free for row in rows),
                      any(row.reserved > 0 for row in rows),
                      any(row.free < 0 for row in rows) if any_negative is None else any_negative)


def matches_facts(facts, values):
    if values.get("stock_presence") == "unknown":
        return not facts.represented
    if not facts.represented:
        return False
    try:
        finite = isfinite(facts.sepidar) and isfinite(facts.free)
    except OverflowError:
        finite = False
    if not finite:
        raise StockUnavailable()
    if not _sign(facts.sepidar, values.get("stock_sepidar")):
        return False
    if not _sign(facts.free, values.get("stock_free")):
        return False
    reservation = values.get("stock_reserved")
    if reservation and (reservation == "reserved") != facts.reserved:
        return False
    if values.get("stock_any_negative") and not facts.any_negative:
        return False
    return True


def matches(rows, values):
    all_rows = rows or ()
    warehouse = values.get("stock_warehouse")
    scoped = tuple(row for row in all_rows if not warehouse or row.code == int(warehouse[3:]))
    return matches_facts(stock_facts(scoped, any_negative=any(row.free < 0 for row in all_rows)), values)


def evaluate_stock(queryset, values, *, include_unrepresented=False,
                   include_technical=False, candidate_limit=MAX_CANDIDATES):
    # Facet work may impose a tighter server-owned limit before reserve SQL.
    limit = min(MAX_CANDIDATES, candidate_limit)
    snapshot = _snapshot()
    fields = ("pk", "sku", "technical_confirm") if include_technical else ("pk", "sku")
    candidates = list(queryset.order_by().values_list(*fields).distinct()[:limit + 1])
    if len(candidates) > limit:
        raise StockUnavailable("stock_limit")
    represented = {row[0]: snapshot.get(str(row[1])) for row in candidates}
    technical = {row[0]: row[2] for row in candidates} if include_technical else {}
    ids = [pk for pk, rows in represented.items() if rows]
    warehouses = {code for rows in represented.values() if rows for code, _, _ in rows}
    totals = grouped_reservations(_ids(ids), warehouses) if ids else {}
    evaluated, matched = {}, []
    for pk, rows in represented.items():
        result = None if rows is None else tuple(
            StockRow(code, name, quantity, totals.get((pk, code), 0)) for code, name, quantity in rows)
        if result and any(not isfinite(row.reserved) or not isfinite(row.free) for row in result):
            raise StockUnavailable()
        if include_unrepresented or matches(result, values):
            evaluated[pk] = result
            matched.append(pk)
    return StockSelection(evaluated, matched, technical)

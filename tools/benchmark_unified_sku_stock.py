"""Read-only local benchmark for 6D-4. Run from manage.py shell on test/dev DB.

No cache warmup, Sepidar API, stock upsert, or data mutation. The normal
run() requires a valid cache. run_from_summary() is an explicitly labelled
offline replay, not an authoritative inventory source or live acceptance.
"""
import json
import math
import statistics
import time
import traceback
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.cache import cache
from django.db import connection

from extra_data.models import Item, ItemStockSummary
from inquiry.sku_stock_filters import CACHE_KEY, MAX_SNAPSHOT_ROWS, StockUnavailable
from inquiry.unified_sku_filters import sku_page, filtered_queryset
from inquiry.views import SkuListDataTableView


def describe_payload(raw):
    """Report only aggregate counts/types and a shape error, never stock values.

    Mirrors the current snapshot input checks for diagnosis only. The actual
    stock-filter validator remains authoritative.
    """
    result = {"payload_type": type(raw).__name__, "items": 0, "rows_checked": 0}
    def invalid(reason, value=None):
        result.update(status="INVALID", reason=reason)
        if value is not None:
            result["invalid_type"] = type(value).__name__
        return result
    if raw is None:
        return {**result, "status": "MISSING", "reason": "cache_miss"}
    if not isinstance(raw, dict):
        return invalid("payload_not_dict", raw)
    result["items"] = len(raw)
    if not raw:
        return invalid("empty_payload")
    for sku, warehouses in raw.items():
        if not isinstance(sku, str) or not sku:
            return invalid("invalid_sku_key", sku)
        if not isinstance(warehouses, dict):
            return invalid("warehouse_rows_not_dict", warehouses)
        seen = set()
        for key, quantity in warehouses.items():
            result["rows_checked"] += 1
            if result["rows_checked"] > MAX_SNAPSHOT_ROWS:
                return invalid("snapshot_row_limit")
            if not isinstance(key, str) or key.count("__") != 1:
                return invalid("warehouse_key_format", key)
            code, name = key.split("__")
            if not code.isascii() or not code.isdigit() or len(code) > 9 or not name:
                return invalid("warehouse_code_or_name")
            code = int(code)
            if code <= 0 or code in seen:
                return invalid("nonpositive_or_duplicate_warehouse_code")
            seen.add(code)
            if type(quantity) not in (int, float):
                return invalid("quantity_type", quantity)
            try:
                valid = math.isfinite(quantity)
            except OverflowError:
                valid = False
            if not valid:
                return invalid("nonfinite_quantity")
    return {**result, "status": "SHAPE_VALID"}


def diagnose():
    """Read-only cache diagnostic in the same process/settings as benchmark."""
    try:
        raw = cache.get(CACHE_KEY)
    except Exception as exc:
        print(json.dumps({"status": "CACHE_READ_ERROR",
                          "exception_type": type(exc).__name__}))
        return
    result = describe_payload(raw)
    # TTL is advisory: another process may refresh/expire the key between
    # the GET and TTL commands. Never fetch from Sepidar or populate cache.
    try:
        ttl = getattr(cache, "ttl", None)
        result["ttl_seconds_after_read"] = ttl(CACHE_KEY) if callable(ttl) else None
    except Exception as exc:
        result["ttl_error_type"] = type(exc).__name__
    print(json.dumps(result, ensure_ascii=False, indent=2))


def run(username, samples=5, product_text="", mode="", stock=None, *, _source="redis"):
    if not isinstance(samples, int) or not 1 <= samples <= 20:
        raise ValueError("samples must be 1..20")
    user = get_user_model().objects.get(username=username)
    fields = dict(stock or {"stock_presence": "known"})
    if product_text:
        fields["part_number"] = product_text
    validation = {**fields, **({"legacy_mode": mode} if mode else {})}
    sku_page(user).validate(user, validation)
    metrics = []
    for _ in range(samples):
        query_count = 0
        db_ms = 0
        def measure(execute, sql, params, many, context):
            nonlocal query_count, db_ms
            start = time.perf_counter()
            try:
                return execute(sql, params, many, context)
            finally:
                query_count += 1
                db_ms += (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        try:
            with connection.execute_wrapper(measure):
                scope = Item.objects.get_access_object(user)
                queryset = filtered_queryset(user, scope, mode, fields,
                                             SkuListDataTableView()._legacy_initial_queryset)
                count = queryset.count()
                # Evaluate only a normal page projection, not live row HTML.
                page = list(queryset.values_list("pk", flat=True)[:25])
        except StockUnavailable as exc:
            frame = traceback.extract_tb(exc.__traceback__)[-1]
            print(json.dumps({"status": "BLOCKED", "data_source": _source, "filter_errors": exc.errors,
                              "failure_site": {"file": Path(frame.filename).name,
                                               "function": frame.name, "line": frame.lineno},
                              "completed_samples": metrics}, ensure_ascii=False))
            return
        metrics.append({"total_ms": round((time.perf_counter() - start) * 1000, 3),
                        "db_execute_ms": round(db_ms, 3), "queries": query_count,
                        "matched": count, "page_rows": len(page)})
    times = sorted(row["total_ms"] for row in metrics)
    print(json.dumps({"status": "MEASURED", "data_source": _source,
                      "scope": "authorized queryset/count/25 IDs; no HTTP or HTML rendering",
                      "vendor": connection.vendor, "p50_ms": statistics.median(times),
                      "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
                      "samples": metrics}, ensure_ascii=False, indent=2))

def run_from_summary(username, samples=5, product_text="", stock=None, *, _runner=None):
    """Replay stored current-fiscal-year stock rows in this shell only.

    Use a development/test database. Summary rows can be stale or incomplete,
    and their coverage/quantities need not match current Sepidar. This measures
    the real filter and reservation code with a representative saved workload,
    excluding Redis transport and snapshot construction from measured samples.
    Never use this replay as an online fallback or a source of business results.
    """
    if not isinstance(samples, int) or not 1 <= samples <= 20:
        raise ValueError("samples must be 1..20")
    user = get_user_model().objects.get(username=username)
    fields = dict(stock or {"stock_presence": "known"})
    if product_text:
        fields["part_number"] = product_text
    sku_page(user).validate(user, fields)
    fiscalyear = settings.SEPIDAR_CONST_DATA["fiscalyearref"]
    authorized = Item.objects.get_access_object(user).order_by().values("pk")
    rows = (ItemStockSummary.objects.filter(fiscalyearref=fiscalyear, item_id__in=authorized)
            .exclude(item__sku__isnull=True).exclude(item__sku="")
            .order_by("pk").values_list("item__sku", "stockref", "quantity")[:MAX_SNAPSHOT_ROWS + 1])
    payload = {}
    count = 0
    start = time.perf_counter()
    for sku, code, quantity in rows.iterator(chunk_size=2000):
        count += 1
        if count > MAX_SNAPSHOT_ROWS:
            print(json.dumps({"status": "BLOCKED", "data_source": "summary_replay",
                              "reason": "snapshot_row_limit", "rows_checked": count}))
            return
        payload.setdefault(sku, {})[f"{code}__Warehouse {code}"] = quantity
    shape = describe_payload(payload)
    if shape["status"] != "SHAPE_VALID":
        print(json.dumps({"status": "BLOCKED", "data_source": "summary_replay",
                          "snapshot": shape}, ensure_ascii=False))
        return
    print(json.dumps({"status": "REPLAY_READY", "data_source": "summary_replay",
                      "fiscalyearref": fiscalyear, "items": len(payload),
                      "warehouse_rows": count,
                      "preparation_ms": round((time.perf_counter() - start) * 1000, 3),
                      "warning": "Stored summary; may be stale/incomplete. Not live inventory. Excludes Redis read."},
                     ensure_ascii=False))

    def get_snapshot(key):
        if key != CACHE_KEY:
            raise ValueError("Unexpected replay key")
        return payload

    # Replace the module binding, not Django's shared ConnectionProxy method.
    # No Redis write, no persistent change, restored even on exceptions.
    with patch("inquiry.sku_stock_filters.cache", SimpleNamespace(get=get_snapshot)):
        return (_runner or run)(username, samples=samples, product_text=product_text, stock=stock,
                                _source="summary_replay")

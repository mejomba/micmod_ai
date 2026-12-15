"""Read-only local benchmark for 6D-4. Run from manage.py shell on test/dev DB.

No cache warmup, Sepidar API, stock upsert, or data mutation. Requires the
existing cache to contain a valid stock payload accessible in this process.
"""
import json
import math
import statistics
import time

from django.contrib.auth import get_user_model
from django.db import connection

from extra_data.models import Item
from inquiry.sku_stock_filters import StockUnavailable
from inquiry.unified_sku_filters import sku_page, filtered_queryset
from inquiry.views import SkuListDataTableView


def run(username, samples=5, product_text="", mode="", stock=None):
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
            print(json.dumps({"status": "BLOCKED", "filter_errors": exc.errors,
                              "completed_samples": metrics}, ensure_ascii=False))
            return
        metrics.append({"total_ms": round((time.perf_counter() - start) * 1000, 3),
                        "db_execute_ms": round(db_ms, 3), "queries": query_count,
                        "matched": count, "page_rows": len(page)})
    times = sorted(row["total_ms"] for row in metrics)
    print(json.dumps({"status": "MEASURED", "scope": "authorized queryset/count/25 IDs; no HTTP or HTML rendering",
                      "vendor": connection.vendor, "p50_ms": statistics.median(times),
                      "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
                      "samples": metrics}, ensure_ascii=False, indent=2))

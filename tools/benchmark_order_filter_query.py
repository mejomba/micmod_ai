"""Read-only Phase 5A benchmark for the order-list queryset, not HTTP/rendering.

Run from Django shell on the same development database, with the same user,
payload and data before/after. No sessions, forecast refresh or model saves.
"""
import json
import math
from statistics import median
from time import perf_counter

from django.contrib.auth import get_user_model
from django.db import connection
from django.http import QueryDict
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext

DEFAULT_PAYLOAD = (
    "uf_order_version=1&q=all&draw=1&start=0&length=20"
    "&search%5Bvalue%5D=&search%5Bregex%5D=false"
    "&columns%5B0%5D%5Bname%5D=order_number"
    "&columns%5B0%5D%5Bsearchable%5D=true"
    "&columns%5B0%5D%5Borderable%5D=true"
    "&columns%5B0%5D%5Bsearch%5D%5Bvalue%5D="
    "&columns%5B0%5D%5Bsearch%5D%5Bregex%5D=false"
    "&order%5B0%5D%5Bcolumn%5D=0&order%5B0%5D%5Bdir%5D=asc"
)


def run(username, payload=DEFAULT_PAYLOAD, repeats=8):
    """Report one first sample and warm samples, using existing list methods."""
    if type(repeats) is not int or not 2 <= repeats <= 50:
        raise ValueError("repeats must be between 2 and 50")
    from order.views import OrderDataTableListView

    User = get_user_model()
    user = User.objects.get(username=username, is_active=True)
    data = QueryDict(payload)
    if data.getlist("uf_order_version") != ["1"]:
        raise ValueError("Use a marked unified order-list payload")
    samples = []
    for _ in range(repeats):
        request = RequestFactory().post(
            "/order/list/datatable/", data=data.urlencode(),
            content_type="application/x-www-form-urlencoded",
        )
        request.user = user
        view = OrderDataTableListView()
        view.setup(request)
        with CaptureQueriesContext(connection) as queries:
            started = perf_counter()
            view.initialize(request)
            params = view.read_parameters(request.POST)
            qs = view.get_initial_queryset(request)
            if getattr(view, "unified_filter_errors", None):
                raise ValueError("Invalid filter payload: %s" % view.unified_filter_errors)
            if getattr(view, "payment_filter_error", ""):
                raise ValueError(view.payment_filter_error)
            qs = view.prepare_queryset(params, qs)
            matching = qs.count()
            # Evaluate a bounded page of IDs, never serialize full business rows.
            page_count = len(list(qs.values_list("pk", flat=True)[:20]))
            total_ms = (perf_counter() - started) * 1000
        samples.append({
            "queries": len(queries),
            "db_ms": round(sum(float(q["time"]) for q in queries) * 1000, 3),
            "total_ms": round(total_ms, 3),
            "matching": matching,
            "sample_page_size": page_count,
        })
    warm = sorted(s["total_ms"] for s in samples[1:])
    result = {
        "scope": "queryset count + first 20 IDs; excludes HTTP, row rendering, summary and facets",
        "first": samples[0],
        "warm_p50_ms": round(median(warm), 3),
        "warm_p95_ms": warm[math.ceil(0.95 * len(warm)) - 1],
        "samples": samples,
    }
    print(json.dumps(result, ensure_ascii=False))
    return result

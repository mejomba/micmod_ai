"""Read-only Phase 5B benchmark, no browser/HTTP/rendering or data mutation."""
import json
import math
from statistics import median
from time import perf_counter

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext

from order.order_facets import OrderFacetEngine


def run(username, groups=None, filters=None, native=None, repeats=10):
    if type(repeats) is not int or not 2 <= repeats <= 50:
        raise ValueError("repeats must be between 2 and 50")
    user = get_user_model().objects.get(username=username, is_active=True)
    payload = {"version": 1, "filters": filters if filters is not None else {"q": "all"},
               "native": native if native is not None else {"search": "", "columns": {}},
               "groups": groups if groups is not None else ["forecast_status", "expert"]}
    samples = []
    for _ in range(repeats):
        request = RequestFactory().post("/order/list/facets/", data=json.dumps(payload),
                                        content_type="application/json")
        request.user = user
        with CaptureQueriesContext(connection) as queries:
            started = perf_counter()
            result = OrderFacetEngine(request, payload).run()
            size = len(json.dumps(result, ensure_ascii=False).encode("utf-8"))
            elapsed = (perf_counter() - started) * 1000
        samples.append({"queries": len(queries),
                        "db_ms": round(sum(float(q["time"]) for q in queries) * 1000, 3),
                        "total_ms": round(elapsed, 3),
                        "response_bytes": size,
                        "matched_count": result["matched_count"]})
    warm = sorted(s["total_ms"] for s in samples[1:])
    report = {"scope": "facet engine + JSON encoding only, not HTTP/auth middleware",
              "groups": payload["groups"], "first": samples[0],
              "warm_p50_ms": round(median(warm), 3),
              "warm_p95_ms": warm[math.ceil(0.95 * len(warm)) - 1],
              "samples": samples}
    print(json.dumps(report, ensure_ascii=False))
    return report

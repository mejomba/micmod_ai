"""Optional Phase 5E SQL profile of complete view responses (not HTTP middleware).

Run on a representative development DB, with the same user and scenario before
and after. Does not log in, persist filters or export business rows. Calls the
normal read endpoints, including full table rendering and payment summary.
"""
import json
from time import perf_counter
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import RequestFactory
from tools.benchmark_sql_counter import SQLCounter
from django.urls import resolve, reverse

from tools.benchmark_order_filter_http import (
    scenario_config, table_payload, sample_summary, measure_result,
)


def run(username, scenario=None, repeats=10, table_only=False, profile=False):
    if type(repeats) is not int or not 2 <= repeats <= 50:
        raise ValueError("repeats must be between 2 and 50")
    cfg = scenario_config(scenario)
    user = get_user_model().objects.get(username=username, is_active=True)
    factory = RequestFactory()
    table_url = reverse("order:order.list.datatable")
    facet_url = None if table_only else reverse("order:order.list.facets")

    def request(url, data, is_json=False):
        req = factory.post(url, data=json.dumps(data, ensure_ascii=False) if is_json
                           else urlencode(data, doseq=True),
                           content_type="application/json" if is_json else
                           "application/x-www-form-urlencoded",
                           HTTP_ACCEPT="application/json",
                           HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        req.user = user
        # Direct-view profile only: auth/CSRF middleware are not measured.
        req._dont_enforce_csrf_checks = True
        match = resolve(url)
        return req, match

    def execute(url, data, kind, draw=None):
        req, match = request(url, data, kind == "facet")
        counter = SQLCounter(profile=profile)
        with connection.execute_wrapper(counter):
            started = perf_counter()
            response = match.func(req, *match.args, **match.kwargs)
            if response.status_code != 200:
                raise ValueError("Unexpected response status: %s" % response.status_code)
            content = response.content
            result = json.loads(content)
            elapsed = (perf_counter() - started) * 1000
        sample = {**counter.metrics(),
                  "total_ms": round(elapsed, 3), "response_bytes": len(content),
                  "matched_count": measure_result(result, kind, draw)}
        if kind == "table":
            sample["page_rows"] = len(result["data"])
        if profile:
            sample["top_sql_sites"] = counter.profile_rows()
        return sample

    req, match = request(table_url, {"action": "initialize", "uf_order_version": "1"})
    response = match.func(req, *match.args, **match.kwargs)
    if response.status_code != 200:
        raise ValueError("Table initialization failed")
    definitions = json.loads(response.content)["columns"]
    table = [execute(table_url, table_payload(cfg, definitions, draw), "table", draw)
             for draw in range(1, repeats + 1)]
    report = {"scope": "direct view dispatch + JSON decode + SQL instrumentation, no HTTP/auth middleware",
              "sql_measurement": "execute_wrapper, default DB, execute/executemany wall time (not fetch time)",
              "callsite_profiling": profile, "table": sample_summary(table)}
    if facet_url:
        payload = {"version": 1, **{k: cfg[k] for k in ("filters", "native", "groups")}}
        facets = [execute(facet_url, payload, "facet") for _ in range(repeats)]
        report["facets"] = sample_summary(facets)
        report["table_facet_count_parity"] = (len(report["table"]["matched_counts"]) == 1
            and report["table"]["matched_counts"] == report["facets"]["matched_counts"])
    print(json.dumps(report, ensure_ascii=False))
    return report

"""Read-only local 6D-6 benchmark: actual SKU draw + facet view dispatch.

Use only a development/test database. Does NOT measure real HTTP middleware,
network/browser paint or concurrent load. Real Redis by default; optional
explicit stale-summary replay. No cache population or stock refresh.
"""
import json
import math
import statistics
import time
import tracemalloc
import traceback
from pathlib import Path
from functools import partial
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.test import RequestFactory

from inquiry.sku_facets import STOCK_GROUPS
from inquiry.sku_facet_views import sku_facets_api
from inquiry.sku_stock_filters import STOCK_KEYS
from inquiry.unified_sku_filters import MARKER, PAGE_SIZES, sku_page
from inquiry.views import SkuListDataTableView
from tools.benchmark_unified_sku_stock import run_from_summary
from tools.run_unified_filter_6r_regression import git_state


def request(factory, path, user, data, *, json_body=False):
    if json_body:
        req = factory.post(path, json.dumps(data), content_type="application/json",
                           HTTP_ACCEPT="application/json")
    else:
        req = factory.post(path, data, HTTP_ACCEPT="application/json")
    req.user = user
    # Deliberately local direct dispatch, not an HTTP/CSRF acceptance test.
    req._dont_enforce_csrf_checks = True
    return req


def build_wire(columns, filters, length, draw):
    data = {MARKER: "1", "q": filters.get("legacy_mode", ""), "status_array": "[]",
            "draw": str(draw), "start": "0", "length": str(length),
            "search[value]": "", "search[regex]": "false"}
    for key, value in filters.items():
        if key != "legacy_mode":
            data["uf." + key] = str(value)
    for i, col in enumerate(columns):
        prefix = f"columns[{i}]"
        data.update({prefix + "[name]": col["name"], prefix + "[data]": col["data"] or "",
                     prefix + "[searchable]": str(col["searchable"]).lower(),
                     prefix + "[orderable]": str(col["orderable"]).lower(),
                     prefix + "[search][value]": "", prefix + "[search][regex]": "false"})
    return data


def plan_summary(raw):
    """No SQL, relation names, filter expressions or parameter values in output."""
    if isinstance(raw, str):
        raw = json.loads(raw)
    root = raw[0]["Plan"]
    types = {}
    def visit(node):
        kind = node.get("Node Type", "unknown")
        types[kind] = types.get(kind, 0) + 1
        for child in node.get("Plans", []):
            visit(child)
    visit(root)
    return {"node_types": types, "estimated_root_rows": root.get("Plan Rows"),
            "estimated_total_cost": root.get("Total Cost")}


class BenchmarkBlocked(Exception):
    def __init__(self, reason, **details):
        self.report = {"reason": reason, **details}


def execute_sample(kind, user, filters, columns, groups, length, draw, *, memory=False, plans=False, profile=False):
    factory = RequestFactory()
    query_count = 0
    db_ms = 0.0
    slow = []
    callsites = {}
    def measure(execute, sql, params, many, context):
        nonlocal query_count, db_ms
        source = None
        if profile:
            # Separate diagnostic run; do not time stack collection in normal
            # latency samples or expose SQL/params/user data/absolute paths.
            frames = traceback.extract_stack()
            for frame in reversed(frames[:-1]):
                path = Path(frame.filename)
                if path.parent.name in ("inquiry", "extra_data", "core", "ajax_datatable"):
                    source = f"{path.parent.name}/{path.name}:{frame.lineno}:{frame.name}"
                    break
            source = source or "other"
        start = time.perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            elapsed = (time.perf_counter() - start) * 1000
            query_count += 1
            db_ms += elapsed
            if profile:
                entry = callsites.setdefault(source, {"queries": 0, "db_execute_ms": 0.0})
                entry["queries"] += 1
                entry["db_execute_ms"] += elapsed
            if plans and not many and isinstance(sql, str) and sql.lstrip().upper().startswith("SELECT"):
                slow.append((elapsed, sql, params))
                slow.sort(key=lambda row: row[0], reverse=True)
                del slow[3:]

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
        # A miss must never trigger the legacy renderer's cache-write or
        # external stock-refresh branch. Only stock-filter draws are allowed.
        with patch("inquiry.views.cache", SimpleNamespace(
                    get=lambda *a, **k: (_ for _ in ()).throw(BenchmarkBlocked("unexpected_renderer_cache_read")),
                    set=lambda *a, **k: (_ for _ in ()).throw(BenchmarkBlocked("unexpected_cache_write")))), \
                patch("inquiry.views.SepidarApiCall.get_stock_quantity_list",
                      side_effect=BenchmarkBlocked("unexpected_sepidar_refresh")), \
                patch("extra_data.models.Item.reserved_count_in_portal",
                      side_effect=BenchmarkBlocked("unexpected_per_item_reservation")):
            if memory:
                tracemalloc.start()
            start = time.perf_counter()
            try:
                with connection.execute_wrapper(measure):
                    if kind == "table":
                        req = request(factory, "/sku-table/", user, build_wire(columns, filters, length, draw))
                        response = SkuListDataTableView.as_view()(req)
                    else:
                        req = request(factory, "/sku-facets/", user, {
                            "version": 1, "filters": filters, "groups": groups,
                            "native": {"search": "", "columns": {}}}, json_body=True)
                        response = sku_facets_api(req)
                    body = json.loads(response.content)
                total_ms = (time.perf_counter() - start) * 1000
                peak = tracemalloc.get_traced_memory()[1] if memory else None
            finally:
                if memory:
                    tracemalloc.stop()
        if response.status_code != 200 or body.get("error") or body.get("filter_errors"):
            raise BenchmarkBlocked("view_rejected", kind=kind, http_status=response.status_code,
                                   error=body.get("error"), filter_errors=body.get("filter_errors"),
                                   fields=body.get("fields"))
        matched = body.get("recordsFiltered") if kind == "table" else body.get("matched_count")
        if type(matched) is not int or matched < 0:
            raise BenchmarkBlocked("invalid_response", kind=kind)
        if kind == "table" and ("pk_values" in body or body.get("sku_bulk_available") is not False):
            raise BenchmarkBlocked("unexpected_bulk_payload")
        if kind == "facet" and set(body.get("facets", {})) != set(groups):
            raise BenchmarkBlocked("incomplete_facet_response")
        result = {"total_ms": round(total_ms, 3), "db_execute_ms": round(db_ms, 3),
                  "queries": query_count, "matched": matched, "response_bytes": len(response.content)}
        if kind == "table":
            result["page_rows"] = len(body["data"])
        else:
            result["option_counts"] = sum(len(group["options"]) for group in body["facets"].values())
        if memory:
            result["peak_python_bytes"] = peak
        if profile:
            result["query_callsites"] = [
                {"source": source, "queries": entry["queries"],
                 "db_execute_ms": round(entry["db_execute_ms"], 3)}
                for source, entry in sorted(callsites.items(),
                    key=lambda pair: pair[1]["queries"], reverse=True)]
        if plans:
            result["slow_select_estimated_plans"] = []
            for elapsed, sql, params in slow:
                # A nested savepoint isolates a failed EXPLAIN. Never ANALYZE.
                try:
                    with transaction.atomic(), connection.cursor() as cursor:
                        cursor.execute("EXPLAIN (FORMAT JSON) " + sql, params)
                        raw = cursor.fetchone()[0]
                    result["slow_select_estimated_plans"].append({
                        "original_execute_ms": round(elapsed, 3), **plan_summary(raw)})
                except Exception as exc:
                    result["slow_select_estimated_plans"].append({"error_type": type(exc).__name__})
        return result


def summarize(rows):
    times = sorted(row["total_ms"] for row in rows)
    return {"p50_ms": statistics.median(times),
            "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
            "queries_min": min(row["queries"] for row in rows),
            "queries_max": max(row["queries"] for row in rows),
            "matched_counts": sorted({row["matched"] for row in rows}), "samples": rows}


def run(username, samples=10, product_text="", stock=None, *, length=25,
        mode="", plans=True, memory=True, profile=False, _source="redis"):
    if type(samples) is not int or not 1 <= samples <= 20 or length not in PAGE_SIZES:
        raise ValueError("samples must be 1..20; length must be a SKU page size")
    if mode == "weight_percentage":
        raise ValueError("weight discrepancy mode remains outside facet workload")
    if connection.vendor != "postgresql" or connection.in_atomic_block or not connection.get_autocommit():
        raise ValueError("Run from a PostgreSQL manage.py shell outside a transaction")
    metrics = {"table": [], "facet": []}
    report = {"data_source": _source, "scope": "direct view dispatch + JSON decode + row HTML, no middleware/network/browser",
              "vendor": connection.vendor, "git": git_state(), "page_length": length,
              "requested_samples": samples, "plans": "estimated EXPLAIN only; no ANALYZE",
              "memory": "separate tracemalloc sample; not process RSS",
              "warning": "Use dev/test only. Replay is not live inventory or Redis performance."}
    try:
        user = get_user_model().objects.get(username=username, is_active=True)
        filters = dict(stock or {"stock_presence": "known"})
        if product_text:
            filters["part_number"] = product_text
        if mode:
            filters["legacy_mode"] = mode
        if not any(k in filters for k in STOCK_KEYS):
            raise ValueError("at least one stock condition required")
        spec = sku_page(user)
        spec.validate(user, filters)
        visible = {field.key for field in spec.visible_fields(user)}
        groups = [g for g in ("technical_confirmed", *STOCK_GROUPS) if g in visible]
        report["groups"] = groups
        init = request(RequestFactory(), "/sku-table/", user, {"action": "initialize", "q": mode})
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            response = SkuListDataTableView.as_view()(init)
            if response.status_code != 200:
                raise BenchmarkBlocked("initialize_rejected", http_status=response.status_code)
            columns = json.loads(response.content)["columns"]
        for draw in range(1, samples + 1):
            for kind in metrics:
                metrics[kind].append(execute_sample(kind, user, filters, columns, groups, length, draw,
                                                     plans=plans and draw == samples))
        report.update(status="MEASURED", **{kind: summarize(rows) for kind, rows in metrics.items()})
        report["table_facet_count_agreement"] = all(a["matched"] == b["matched"]
                                                  for a, b in zip(metrics["table"], metrics["facet"]))
        if memory:
            report["memory_samples"] = {kind: execute_sample(kind, user, filters, columns, groups,
                                                               length, samples + 1, memory=True)
                                        for kind in metrics}
        if profile:
            report["profile_samples"] = {kind: execute_sample(kind, user, filters, columns, groups,
                                                               length, samples + 2, profile=True)
                                         for kind in metrics}
    except BenchmarkBlocked as exc:
        report.update(status="BLOCKED", **exc.report, completed_samples=metrics)
    except Exception as exc:
        # No credentials, SQL, stack traces, stock values or row IDs in report.
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        report.update(status="BLOCKED", reason="execution_error", exception_type=type(exc).__name__,
                      failure_site={"file": Path(frame.filename).name, "function": frame.name,
                                    "line": frame.lineno}, completed_samples=metrics)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


def run_replay(username, samples=10, product_text="", stock=None, *, length=25,
               mode="", plans=True, memory=True, profile=False):
    return run_from_summary(username, samples=samples, product_text=product_text, stock=stock,
                            _runner=partial(run, length=length, mode=mode, plans=plans, memory=memory, profile=profile))

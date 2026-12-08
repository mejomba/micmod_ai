"""Phase 5E pass 3: inspect the slowest SQL of the real order-list draw.

Development mirror only. Default PostgreSQL connection; read-only transactions,
bounded statements and replay count. No raw SQL, parameters, predicates or
business row values are printed. EXPLAIN ANALYZE is explicitly opt-in.
"""
from hashlib import sha256
import json
from time import perf_counter
from urllib.parse import urlencode

from tools.benchmark_order_filter_http import scenario_config, table_payload, measure_result
from tools.benchmark_sql_counter import SQLCounter

# Only structural/measurement fields; omit Filter, Index Cond, Output,
# Sort Key, Join Filter, parameters and all other expression-bearing fields.
PLAN_FIELDS = (
    "Node Type", "Parent Relationship", "Relation Name", "Schema", "Index Name",
    "Join Type", "Scan Direction", "Strategy", "Partial Mode", "Sort Method",
    "Sort Space Type", "Sort Space Used", "Plan Rows", "Plan Width",
    "Startup Cost", "Total Cost", "Actual Startup Time", "Actual Total Time",
    "Actual Rows", "Actual Loops", "Rows Removed by Filter",
    "Rows Removed by Join Filter", "Rows Removed by Index Recheck",
    "Shared Hit Blocks", "Shared Read Blocks", "Shared Dirtied Blocks",
    "Shared Written Blocks", "Local Hit Blocks", "Local Read Blocks",
    "Temp Read Blocks", "Temp Written Blocks", "I/O Read Time", "I/O Write Time",
    "Heap Fetches", "Workers Planned", "Workers Launched",
    "Hash Batches", "Peak Memory Usage",
)


def summarize_plan(raw):
    if isinstance(raw, str):
        raw = json.loads(raw)
    root = raw[0] if isinstance(raw, list) else raw
    def node(source):
        result = {key: source[key] for key in PLAN_FIELDS if key in source}
        if source.get("Plans"):
            result["Plans"] = [node(child) for child in source["Plans"]]
        return result
    result = {**{key: root[key] for key in ("Planning Time", "Execution Time") if key in root},
              "Plan": node(root["Plan"])}
    # PostgreSQL may spend substantial execution time compiling expressions.
    # Keep numeric JIT timings, without adding SQL/predicate fields.
    jit = root.get("JIT")
    if isinstance(jit, dict):
        timing = jit.get("Timing", {})
        result["JIT"] = {
            **({"Functions": jit["Functions"]} if "Functions" in jit else {}),
            "Timing": {key: timing[key] for key in (
                "Generation", "Inlining", "Optimization", "Emission", "Total",
            ) if key in timing},
        }
    return result


def statement_kind(sql):
    sql = sql.lstrip().upper()
    if not sql.startswith("SELECT "):
        return None
    if sql.startswith("SELECT COUNT(") or sql.startswith("SELECT COUNT ("):
        return "count"
    return "select"


class SlowStatements:
    """Group exact SQL templates, keep only the slowest occurrence's params.

    Retention is bounded; raw SQL and params stay in memory until run exits.
    A template can have different plans for different parameter values.
    """
    def __init__(self, limit=200, clock=perf_counter, site=SQLCounter.callsite):
        self.limit = limit
        self.clock = clock
        self.site = site
        self.groups = {}
        self.calls = 0
        self.elapsed_ms = 0.0
        self.skipped = 0

    def __call__(self, execute, sql, params, many, context):
        kind = statement_kind(sql) if isinstance(sql, str) and not many else None
        site = self.site()
        start = self.clock()
        result = execute(sql, params, many, context)
        elapsed = (self.clock() - start) * 1000
        self.calls += 1
        self.elapsed_ms += elapsed
        if kind is None:
            self.skipped += 1
            return result
        key = sha256(sql.encode("utf-8")).hexdigest()
        group = self.groups.get(key)
        if group is None:
            if len(self.groups) >= self.limit:
                self.skipped += 1
                return result
            group = self.groups[key] = {"fingerprint": key, "kind": kind, "calls": 0,
                                         "total_ms": 0.0, "max_ms": -1.0}
        group["calls"] += 1
        group["total_ms"] += elapsed
        if elapsed > group["max_ms"]:
            group.update(max_ms=elapsed, site=site, sql=sql, params=params)
        return result

    def ranked(self, top):
        return sorted(self.groups.values(),
                      key=lambda g: (-g["total_ms"], -g["max_ms"], g["fingerprint"]))[:top]


def public_group(group):
    return {key: round(group[key], 3) if key in ("total_ms", "max_ms") else group[key]
            for key in ("fingerprint", "kind", "site", "calls", "total_ms", "max_ms")}


def validate_options(development, analyze, top, timeout_ms, warmups):
    if development is not True:
        raise ValueError("Run on an isolated development mirror and pass development=True")
    if type(analyze) is not bool:
        raise ValueError("analyze must be boolean")
    for value, lower, upper in ((top, 1, 10), (timeout_ms, 1000, 30000), (warmups, 0, 2)):
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError("top 1..10; timeout_ms 1000..30000; warmups 0..2")


def run(username, scenario=None, *, development=False, analyze=False,
        top=5, timeout_ms=10000, warmups=1):
    """Capture one full draw, replay top distinct SELECT templates in isolation.

    EXPLAIN (without ANALYZE) is the default; analyze=True executes each
    selected SELECT once more. Timeout is per statement, not per entire run.
    Only the default connection is measured or constrained.
    """
    validate_options(development, analyze, top, timeout_ms, warmups)
    from django.contrib.auth import get_user_model
    from django.db import connection, transaction, DatabaseError
    from django.test import RequestFactory
    from django.urls import resolve, reverse

    if connection.vendor != "postgresql":
        raise ValueError("PostgreSQL default connection required")
    if connection.in_atomic_block or not connection.get_autocommit():
        raise ValueError("Run outside an existing transaction")
    cfg = scenario_config(scenario)
    factory = RequestFactory()
    url = reverse("order:order.list.datatable")
    match = resolve(url)

    def set_read_only():
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute("SET LOCAL statement_timeout = %s", [timeout_ms])
            cursor.execute("SET LOCAL lock_timeout = %s", [min(timeout_ms, 2000)])

    def dispatch(user, data):
        req = factory.post(url, urlencode(data, doseq=True),
                           content_type="application/x-www-form-urlencoded",
                           HTTP_ACCEPT="application/json",
                           HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        req.user = user
        req._dont_enforce_csrf_checks = True
        response = match.func(req, *match.args, **match.kwargs)
        if response.status_code != 200:
            raise ValueError("Unexpected table HTTP status")
        return json.loads(response.content)

    # Read-only applies before any ORM query on this connection.
    with transaction.atomic(using=connection.alias):
        set_read_only()
        user = get_user_model().objects.get(username=username, is_active=True)
        definitions = dispatch(user, {"action": "initialize", "uf_order_version": "1"})["columns"]
        for draw in range(1, warmups + 1):
            measure_result(dispatch(user, table_payload(cfg, definitions, draw)), "table", draw)
        draw = warmups + 1
        payload = table_payload(cfg, definitions, draw)
        capture = SlowStatements()
        with connection.execute_wrapper(capture):
            start = perf_counter()
            result = dispatch(user, payload)
            elapsed = (perf_counter() - start) * 1000
        count = measure_result(result, "table", draw)
        page_rows = len(result["data"])
    del result

    entries = []
    prefix = "EXPLAIN (FORMAT JSON, ANALYZE TRUE, BUFFERS TRUE) " if analyze else "EXPLAIN (FORMAT JSON) "
    for group in capture.ranked(top):
        item = public_group(group)
        try:
            # Separate transaction per replay; a timeout aborts only that plan.
            with transaction.atomic(using=connection.alias):
                set_read_only()
                with connection.cursor() as cursor:
                    cursor.execute(prefix + group["sql"], group["params"])
                    item["explain"] = summarize_plan(cursor.fetchone()[0])
        except DatabaseError as exc:
            # Do not expose SQL/params in exception messages.
            item["explain_error"] = type(exc).__name__
        entries.append(item)

    report = {
        "scope": "one actual order-list draw; separate PostgreSQL EXPLAIN replays",
        "analyze": analyze, "warmups": warmups, "statement_timeout_ms": timeout_ms,
        "matched_count": count, "page_rows": page_rows,
        "queries": capture.calls, "db_ms": round(capture.elapsed_ms, 3),
        "total_ms": round(elapsed, 3), "distinct_select_templates": len(capture.groups),
        "skipped_calls": capture.skipped, "slow_statements": entries,
        "note": "Ranked by aggregate execute time; replay uses the slowest occurrence. Replay is not original execution time. Plans omit predicates and values. Other DB aliases are not measured.",
    }
    print(json.dumps(report, ensure_ascii=False))
    return report

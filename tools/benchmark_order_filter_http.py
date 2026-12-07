"""Phase 5E: bounded, serial HTTP benchmark against a local development server.

Uses an existing authenticated browser session (prompted, never persisted).
No login, saved-filter mutations, exports, row details or model writes requested.
Run the identical script/scenario on the baseline and candidate dev server.
Only aggregate timings/counts/bytes are printed; no row values or credentials.
"""
import argparse
from getpass import getpass
import hashlib
from http.client import HTTPConnection, HTTPException
import json
import math
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.parse import urlencode, urlsplit

DEFAULT = {
    "filters": {"q": "all"},
    "native": {"search": "", "columns": {}},
    "groups": ["forecast_status", "forecast_date_presence", "expert", "payment", "q"],
    "length": 20,
    "order": [["order_number", "asc"]],
}
FILTER_KEYS = {
    "q", "filter_type", "filter_value", "filter_stage", "forecast_status",
    "forecast_statuses", "forecast_date_presence", "forecast_from", "forecast_to",
    "payment_filter", "payment_start", "payment_end",
}
MAX_RESPONSE = 32 * 1024 * 1024


def scenario_config(raw=None):
    raw = {} if raw is None else raw
    if not isinstance(raw, dict) or set(raw) - set(DEFAULT):
        raise ValueError("Invalid scenario keys")
    cfg = {**DEFAULT, **raw}
    filters, native = cfg["filters"], cfg["native"]
    if not isinstance(filters, dict) or set(filters) - FILTER_KEYS:
        raise ValueError("Invalid scenario filters")
    for key, value in filters.items():
        if key == "forecast_statuses":
            if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
                raise ValueError("Invalid multichoice")
        elif not isinstance(value, str):
            raise ValueError("Invalid filter value")
    if (not isinstance(native, dict) or set(native) != {"search", "columns"}
            or not isinstance(native["search"], str) or not isinstance(native["columns"], dict)
            or not all(isinstance(k, str) and isinstance(v, str) for k, v in native["columns"].items())):
        raise ValueError("Invalid native searches")
    if type(cfg["length"]) is not int or cfg["length"] not in (10, 20, 50):
        raise ValueError("Only bounded pages (10, 20, 50) are permitted")
    order = cfg["order"]
    if (not isinstance(order, list) or len(order) > 8
            or any(not isinstance(item, list) or len(item) != 2 or not isinstance(item[0], str)
                   or item[1] not in ("asc", "desc") for item in order)):
        raise ValueError("Invalid sort")
    groups = cfg["groups"]
    if (not isinstance(groups, list) or not 1 <= len(groups) <= 6
            or any(not isinstance(g, str) or g not in
                   ("forecast_status", "forecast_date_presence", "expert", "stage", "payment", "q")
                   for g in groups) or len(set(groups)) != len(groups)):
        raise ValueError("Invalid groups")
    return cfg


def canonical_name(name):
    return "id" if name == "pk" else name


def table_payload(cfg, definitions, draw=1):
    """Use actual initialize response, not raw role defs or visible indices."""
    names = {}
    for i, col in enumerate(definitions):
        name = canonical_name(col["name"])
        if name:
            if name in names:
                raise ValueError("Ambiguous table column")
            names[name] = i
    search = {}
    for name, value in cfg["native"]["columns"].items():
        name = canonical_name(name)
        if name in search or name not in names or not definitions[names[name]]["searchable"]:
            raise ValueError("Unavailable or ambiguous column search")
        search[name] = value
    payload = {"uf_order_version": "1", "draw": str(draw), "start": "0",
               "length": str(cfg["length"]), "search[value]": cfg["native"]["search"],
               "search[regex]": "false"}
    for key, value in cfg["filters"].items():
        payload[key + "[]" if key == "forecast_statuses" else key] = value
    for i, col in enumerate(definitions):
        prefix = "columns[%d]" % i
        payload.update({
            prefix + "[name]": col["name"], prefix + "[data]": col.get("data") or "",
            prefix + "[searchable]": str(col["searchable"]).lower(),
            prefix + "[orderable]": str(col["orderable"]).lower(),
            prefix + "[search][value]": search.get(canonical_name(col["name"]), ""),
            prefix + "[search][regex]": "false",
        })
    seen = set()
    for i, (name, direction) in enumerate(cfg["order"]):
        name = canonical_name(name)
        if name in seen or name not in names or not definitions[names[name]]["orderable"]:
            raise ValueError("Unavailable or ambiguous sort")
        seen.add(name)
        payload["order[%d][column]" % i] = str(names[name])
        payload["order[%d][dir]" % i] = direction
    return payload


def sample_summary(samples):
    warm = sorted(s["total_ms"] for s in samples[1:])
    counts = sorted(set(s["matched_count"] for s in samples))
    return {"first": samples[0], "warm_p50_ms": round(median(warm), 3),
            "warm_p95_ms": warm[math.ceil(0.95 * len(warm)) - 1],
            "matched_counts": counts, "samples": samples}


def measure_result(result, kind, draw=None):
    if not isinstance(result, dict) or result.get("error") or result.get("filter_errors"):
        raise ValueError("Endpoint returned an invalid filter/result")
    if kind == "table":
        if (result.get("draw") != draw or not isinstance(result.get("data"), list)
                or (result.get("payment_summary") or {}).get("error")):
            raise ValueError("Invalid table response")
        count = result.get("recordsFiltered")
    else:
        if result.get("version") != 1 or result.get("page") != "order_list" or not isinstance(result.get("facets"), dict):
            raise ValueError("Invalid facet response")
        count = result.get("matched_count")
    if type(count) is not int or count < 0:
        raise ValueError("Invalid match count")
    return count


def compare(baseline, candidate):
    old, new = baseline["table"], candidate["table"]
    if baseline.get("scenario_sha256") != candidate.get("scenario_sha256"):
        raise ValueError("Baseline and candidate scenarios differ")
    if baseline.get("scope") != candidate.get("scope"):
        raise ValueError("Benchmark scopes differ")
    if len(old["samples"]) != len(new["samples"]):
        raise ValueError("Use the same repeat count")
    stable = len(old["matched_counts"]) == 1 and old["matched_counts"] == new["matched_counts"]
    p95 = old["warm_p95_ms"]
    if p95 <= 0:
        raise ValueError("Invalid baseline latency")
    change = 100 * (new["warm_p95_ms"] / p95 - 1)
    return {"table_p95_change_pct": round(change, 2), "matching_counts_stable": stable,
            "within_10_pct_target": stable and new["warm_p95_ms"] <= p95 * 1.10,
            "note": "Same counts are necessary but do not prove row-level parity or identical DB data."}


def local_origin(value):
    parsed = urlsplit(value)
    if (parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "::1")
            or parsed.username or parsed.password or parsed.path not in ("", "/")
            or parsed.query or parsed.fragment):
        raise ValueError("Use an HTTP loopback origin for a development server")
    return parsed.hostname, parsed.port or 80


def post(host, port, path, body, content_type, cookie, csrf, timeout):
    if not path.startswith("/") or path.startswith("//") or "?" in path or "#" in path:
        raise ValueError("Use a local endpoint path")
    conn = HTTPConnection(host, port, timeout=timeout)
    try:
        started = perf_counter()
        conn.request("POST", path, body=body, headers={
            "Cookie": cookie, "X-CSRFToken": csrf, "Content-Type": content_type,
            "Accept": "application/json", "X-Requested-With": "XMLHttpRequest",
            "Cache-Control": "no-cache",
        })
        response = conn.getresponse()
        if response.status != 200:
            # No redirects or response-body logging: bodies may contain data.
            raise ValueError("HTTP status %d" % response.status)
        if "application/json" not in response.getheader("Content-Type", "").lower():
            raise ValueError("Expected JSON (check session/authentication)")
        content = response.read(MAX_RESPONSE + 1)
        if len(content) > MAX_RESPONSE:
            raise ValueError("Response exceeds benchmark limit")
        result = json.loads(content)
        elapsed = (perf_counter() - started) * 1000
        return result, {"total_ms": round(elapsed, 3), "response_bytes": len(content)}
    finally:
        conn.close()


def run(args, cookie, csrf):
    host, port = local_origin(args.origin)
    cfg = scenario_config(json.loads(Path(args.scenario).read_text(encoding="utf-8")) if args.scenario else None)
    if not 2 <= args.repeats <= 50:
        raise ValueError("repeats must be between 2 and 50")
    if not 1 <= args.timeout <= 120:
        raise ValueError("timeout must be between 1 and 120 seconds")
    def request(path, payload, is_json=False):
        body = (json.dumps(payload, ensure_ascii=False).encode("utf-8") if is_json
                else urlencode(payload, doseq=True).encode("utf-8"))
        return post(host, port, path, body,
                    "application/json" if is_json else "application/x-www-form-urlencoded",
                    cookie, csrf, args.timeout)
    initialization, _ = request(args.table_path, {"action": "initialize", "uf_order_version": "1"})
    definitions = initialization["columns"]
    samples = []
    for draw in range(1, args.repeats + 1):
        result, sample = request(args.table_path, table_payload(cfg, definitions, draw))
        sample["matched_count"] = measure_result(result, "table", draw)
        sample["page_rows"] = len(result["data"])
        samples.append(sample)
    report = {"scope": "serial local HTTP, complete response + JSON decode; no browser rendering or SQL instrumentation",
              "scenario_sha256": hashlib.sha256(json.dumps(cfg, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest(),
              "table": sample_summary(samples)}
    if not args.table_only:
        payload = {"version": 1, **{k: cfg[k] for k in ("filters", "native", "groups")}}
        samples = []
        for _ in range(args.repeats):
            result, sample = request(args.facet_path, payload, True)
            sample["matched_count"] = measure_result(result, "facet")
            if any(group not in result["facets"] for group in cfg["groups"]):
                raise ValueError("Missing requested facet group")
            samples.append(sample)
        report["facets"] = sample_summary(samples)
        report["table_facet_count_parity"] = (len(report["table"]["matched_counts"]) == 1
            and report["table"]["matched_counts"] == report["facets"]["matched_counts"])
    if args.baseline:
        report["comparison"] = compare(json.loads(Path(args.baseline).read_text(encoding="utf-8")), report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--table-path", default="/order/list/datatable/")
    parser.add_argument("--facet-path", default="/order/list/facets/")
    parser.add_argument("--scenario", help="JSON configuration file, no credentials")
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--table-only", action="store_true", help="Run against pre-Facet baseline")
    parser.add_argument("--baseline", help="Prior table-only JSON report")
    parser.add_argument("--output", help="Write aggregate JSON report")
    args = parser.parse_args()
    local_origin(args.origin)
    cookie = getpass("Development request Cookie header value: ").strip()
    csrf = getpass("Development X-CSRFToken header value: ").strip()
    if not cookie or not csrf or any(c in cookie + csrf for c in "\r\n"):
        parser.error("Provide valid local session headers")
    try:
        report = run(args, cookie, csrf)
    except (ValueError, KeyError, TypeError, OSError, HTTPException) as exc:
        # Never print raw HTTP bodies, filter values or request headers.
        parser.exit(1, "Benchmark failed (%s). Check local paths, session, scenario and server logs.\n" % type(exc).__name__)
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()

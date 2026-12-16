"""6D-7 SKU acceptance gate. Offline evidence consistency, never deployment.

Preserves all legacy policies. An unresolved security finding is a blocker,
not a reason to silently replace roles or approve an exception.
"""
import argparse
import json
from pathlib import Path
import sys

try:
    from .check_unified_filter_acceptance import check as common_check
    from .run_unified_filter_6r_regression import git_state
except ImportError:
    from check_unified_filter_acceptance import check as common_check
    from run_unified_filter_6r_regression import git_state

RETAINED = (
    "legacy_q_modes", "weight_discrepancy", "package_weight", "native_search_sort",
    "legacy_bulk_policy", "legacy_sepidar_sync_policy", "legacy_reserve_policy",
    "legacy_financial_visibility", "saved_views", "stock_facets",
    "separate_receipt_scope", "main_only_p27_p29",
)
HTTP_CHECKS = (
    "real_request_role_scope", "csrf_on_preview_and_facets",
    "cache_miss_no_sepidar_refresh", "real_redis_stock_parity",
    "stock_zero_unknown_negative", "same_session_saved_share_revoke",
    "native_modes_and_table_render", "concurrent_and_load",
    "mobile_bilingual_visual", "legacy_mutations_unchanged",
)
SECURITY = (
    "bulk_update_authorization", "sepidar_sync_authorization",
    "financial_metadata_visibility", "reserve_detail_authorization",
    "mutation_atomicity_concurrency",
)


def _obj(value):
    return value if isinstance(value, dict) else {}


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def check(record, django, browser, replay25, replay100, redis, current):
    """Return all blockers; never infer operational approval from replay PASS."""
    errors = common_check(record, django, browser, current)
    record, current = _obj(record), _obj(current)
    sha = record.get("candidate_sha")

    def require(ok, message):
        if not ok:
            errors.append(message)

    require(record.get("phase") == "6D-7" and record.get("page") == "sku_list",
            "Wrong phase or page")
    require(record.get("prior_policy") == "PRESERVE_UNCHANGED",
            "Legacy authorization and business policy must remain unchanged")
    safety = _obj(record.get("database_safety"))
    require(safety.get("verified_nonproduction") is True
            and safety.get("environment") in ("dev", "test", "isolated_staging")
            and _nonempty(safety.get("evidence")),
            "No verified isolated nonproduction environment evidence")
    retained = _obj(record.get("retained_features"))
    require(set(retained) == set(RETAINED), "Incomplete retained-feature inventory")
    for name in RETAINED:
        item = _obj(retained.get(name))
        require(item.get("result") == "PASS" and _nonempty(item.get("evidence")),
                "Legacy feature not verified: " + name)

    http = _obj(record.get("http_checks"))
    require(set(http) == set(HTTP_CHECKS), "Missing or unexpected HTTP/live checks")
    for name in HTTP_CHECKS:
        item = _obj(http.get(name))
        require(item.get("result") == "PASS" and _nonempty(item.get("evidence")),
                "Missing live HTTP/load evidence: " + name)

    reviews = _obj(record.get("legacy_security_reviews"))
    require(set(reviews) == set(SECURITY), "Incomplete security review")
    for name in SECURITY:
        item = _obj(reviews.get(name))
        require(item.get("business_policy") == "UNCHANGED",
                "Existing business permission altered: " + name)
        require(item.get("finding_status") == "CLOSED_VERIFIED"
                and _nonempty(item.get("evidence")),
                "Unresolved security finding (cannot waive): " + name)
    require(record.get("open_security_findings") == [],
            "Security findings still open or not explicitly listed")

    def benchmark(label, report, length, source):
        data = _obj(report)
        require(data.get("status") == "MEASURED", label + ": not measured")
        require(data.get("data_source") == source, label + ": wrong source")
        require(_obj(data.get("git")).get("revision") == sha and
                _obj(data.get("git")).get("tracked_clean") is True,
                label + ": not from clean candidate")
        require(data.get("vendor") == "postgresql", label + ": PostgreSQL not verified")
        require(type(data.get("page_length")) is int and data["page_length"] == length,
                label + ": wrong requested page length")
        require(data.get("table_facet_count_agreement") is True,
                label + ": table and facet disagree")
        for kind in ("table", "facet"):
            metrics = _obj(data.get(kind))
            samples = metrics.get("samples")
            require(isinstance(samples, list) and len(samples) >= 5
                    and type(data.get("requested_samples")) is int
                    and len(samples) == data["requested_samples"],
                    label + ": insufficient " + kind + " samples")
            if not isinstance(samples, list) or not samples:
                continue
            require(type(metrics.get("p50_ms")) in (int, float)
                    and type(metrics.get("p95_ms")) in (int, float)
                    and 0 <= metrics["p50_ms"] <= metrics["p95_ms"],
                    label + ": invalid timings for " + kind)
            require(all(isinstance(s, dict) and type(s.get("queries")) is int
                        and 0 < s["queries"] and type(s.get("matched")) is int
                        and s["matched"] >= 0 and type(s.get("total_ms")) in (int, float)
                        and 0 <= s["total_ms"] < float("inf") for s in samples),
                    label + ": invalid samples in " + kind)
        table, facet = _obj(data.get("table")), _obj(data.get("facet"))
        a, b = table.get("samples"), facet.get("samples")
        if isinstance(a, list) and isinstance(b, list):
            require(len(a) == len(b) and all(
                isinstance(x, dict) and isinstance(y, dict) and
                x.get("matched") == y.get("matched") for x, y in zip(a, b)),
                label + ": inconsistent sample counts")
        require(data.get("scope") == "direct view dispatch + JSON decode + row HTML, no middleware/network/browser",
                label + ": expected benchmark scope missing")

    benchmark("Replay 25", replay25, 25, "summary_replay")
    benchmark("Replay 100", replay100, 100, "summary_replay")
    benchmark("Real Redis", redis, 25, "redis")
    # p95 is reported but no arbitrary new production SLA is invented.
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--django-report", type=Path, required=True)
    parser.add_argument("--browser-report", type=Path, required=True)
    parser.add_argument("--replay-25", type=Path, required=True)
    parser.add_argument("--replay-100", type=Path, required=True)
    parser.add_argument("--real-redis", type=Path, required=True)
    args = parser.parse_args()
    try:
        paths = (args.record, args.django_report, args.browser_report,
                 args.replay_25, args.replay_100, args.real_redis)
        records = [json.loads(p.read_text(encoding="utf-8-sig")) for p in paths]
        errors = check(*records, git_state())
    except (OSError, ValueError, TypeError) as exc:
        # File path is a local error only, not captured credentials or SQL.
        errors = [type(exc).__name__ + ": unable to read/validate evidence"]
    result = {"status": "BLOCKED" if errors else "PASS", "errors": errors,
              "scope": "Offline evidence gate only; not independent live acceptance"}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

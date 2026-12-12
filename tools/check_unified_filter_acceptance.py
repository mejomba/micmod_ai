"""Validate future unified-filter acceptance evidence, without touching Django.

This is a local process gate, not a proof of live behavior or an authorization
mechanism. The reviewer must verify the inventory, evidence and approvals.
"""
import argparse
import json
from pathlib import Path
import re
import sys

try:
    from .run_unified_filter_6r_regression import MODULES, EXPECTED, SUMMARY, git_state
except ImportError:
    from run_unified_filter_6r_regression import MODULES, EXPECTED, SUMMARY, git_state

SHA = re.compile(r"[0-9a-f]{40}\Z")
LIVE = (
    "legacy_filters", "role_scope", "independent_widgets", "row_actions_reports_print_export",
    "native_search_sort_paging", "state_url_retry", "saved_facets", "visual_accessibility",
    "no_unrelated_changes",
)
ROW_FIELDS = ("id", "capability", "source", "roles", "before", "after", "verification", "evidence")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def check(record, django, browser, current):
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    def obj(value):
        return value if isinstance(value, dict) else {}

    record, django, browser, current = map(obj, (record, django, browser, current))
    candidate = record.get("candidate_sha")
    baseline = record.get("baseline_sha")
    for key in ("phase", "page", "visual_reference", "environment"):
        require(nonempty(record.get(key)), "Missing record." + key)
    require(type(record.get("version")) is int and record["version"] == 1, "Unsupported record version")
    require(isinstance(candidate, str) and SHA.fullmatch(candidate), "Invalid candidate SHA")
    require(isinstance(baseline, str) and SHA.fullmatch(baseline), "Invalid baseline SHA")
    require(current.get("revision") == candidate and current.get("tracked_clean") is True,
            "Candidate must be current HEAD with clean tracked worktree")

    for name, report in (("django", django), ("browser", browser)):
        require(report.get("revision") == candidate, name + ": revision mismatch")
        require(report.get("requested_suite") in (name, "all"), name + ": suite not requested")
        for stage in ("git_before", "git_after"):
            state = obj(report.get(stage))
            require(state.get("revision") == candidate and state.get("tracked_clean") is True,
                    name + ": missing or dirty " + stage)
        require(obj(report.get(name)).get("status") == "PASS", name + ": not PASS")
    d = obj(django.get("django"))
    require(type(d.get("returncode")) is int and d["returncode"] == 0, "Django nonzero or missing returncode")
    command = d.get("command")
    require(isinstance(command, list) and all(m in command for m in MODULES),
            "Django report missing regression modules")
    require(type(record.get("django_test_count")) is int and record["django_test_count"] >= 235,
            "Record Django console test count (at least 235)")

    fixtures = obj(browser.get("browser")).get("fixtures")
    require(isinstance(fixtures, list), "Browser fixtures missing")
    rows = fixtures if isinstance(fixtures, list) else []
    names = [obj(row).get("fixture") for row in rows]
    require(len(names) == len(EXPECTED) and all(names.count(name) == 1 for name in EXPECTED),
            "Browser fixture set incomplete, duplicated or unexpected")
    for raw in rows:
        row = obj(raw)
        name = row.get("fixture")
        if not isinstance(name, str) or name not in EXPECTED:
            errors.append("Unexpected browser fixture")
            continue
        require(row.get("status") == "PASS" and row.get("errors") == [], name + ": failed or missing error list")
        output = row.get("output")
        if not isinstance(output, str):
            errors.append(name + ": output missing")
            continue
        expected = EXPECTED[name]
        match = SUMMARY.search(output)
        passed = (output.startswith("PASS facet controller:") if expected is None else
                  bool(match and int(match.group(1)) == expected and int(match.group(2)) == 0))
        require(passed and "FATAL " not in output and not any(
            line.startswith("FAIL") for line in output.splitlines()), name + ": invalid scenario summary")

    inventory = record.get("inventory")
    require(isinstance(inventory, list) and bool(inventory), "Inventory is required")
    seen = set()
    for raw in inventory if isinstance(inventory, list) else []:
        row = obj(raw)
        for key in ROW_FIELDS:
            require(nonempty(row.get(key)), "Inventory missing " + key)
        ident = row.get("id")
        if nonempty(ident):
            require(ident not in seen, "Duplicate inventory id: " + ident)
            seen.add(ident)
        result = row.get("result")
        require(result in ("PASS", "APPROVED_CHANGE"), "Inventory not accepted: " + str(ident))
        if result == "APPROVED_CHANGE":
            require(nonempty(row.get("approval")), "Explicit change approval missing: " + str(ident))

    live = obj(record.get("live_checks"))
    for name in LIVE:
        row = obj(live.get(name))
        result = row.get("result")
        require(result in ("PASS", "NOT_APPLICABLE"), "Live check not accepted: " + name)
        require(nonempty(row.get("evidence")), "Live evidence missing: " + name)
        if result == "NOT_APPLICABLE":
            require(nonempty(row.get("approval")), "N/A approval missing: " + name)
    # This gate cannot be bypassed by marking authorization and visual checks N/A.
    for name in ("legacy_filters", "role_scope", "visual_accessibility", "no_unrelated_changes"):
        require(obj(live.get(name)).get("result") == "PASS", "Mandatory live check: " + name)

    issues = record.get("open_issues")
    require(isinstance(issues, list), "Open issues must be an explicit list")
    for raw in issues if isinstance(issues, list) else []:
        issue = obj(raw)
        require(all(nonempty(issue.get(key)) for key in ("id", "description", "impact", "owner", "approval")),
                "Incomplete deferred issue")
        require(issue.get("disposition") == "DEFERRED_APPROVED" and issue.get("blocking") is False,
                "Unresolved/blocking issue: " + str(issue.get("id")))
        require(issue.get("security_risk") is False, "Security issue cannot be waived here")
    approval = obj(record.get("user_approval"))
    require(approval.get("accepted") is True and approval.get("candidate_sha") == candidate,
            "Explicit user approval for candidate required")
    require(all(nonempty(approval.get(key)) for key in ("by", "date", "evidence")),
            "Missing approval provenance")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--django-report", required=True, type=Path)
    parser.add_argument("--browser-report", required=True, type=Path)
    args = parser.parse_args()
    try:
        docs = [json.loads(path.read_text(encoding="utf-8-sig"))
                for path in (args.record, args.django_report, args.browser_report)]
        errors = check(*docs, git_state())
    except (OSError, ValueError, TypeError) as exc:
        errors = [str(exc)]
    print(json.dumps({"status": "FAIL" if errors else "PASS", "errors": errors,
                      "scope": "Evidence consistency only; not independent live acceptance"},
                     ensure_ascii=True, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

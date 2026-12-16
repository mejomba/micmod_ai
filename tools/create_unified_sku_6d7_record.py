"""Generate an intentionally PENDING SKU 6D-7 acceptance worksheet.

Never pre-approves business permissions or security exceptions. Local JSON only.
"""
import argparse
import json
from pathlib import Path
import re
try:
    from .check_unified_sku_6d7_gate import RETAINED, HTTP_CHECKS, SECURITY
    from .check_unified_filter_acceptance import LIVE
except ImportError:
    from check_unified_sku_6d7_gate import RETAINED, HTTP_CHECKS, SECURITY
    from check_unified_filter_acceptance import LIVE

SHA = re.compile(r"[0-9a-f]{40}\Z")


def draft(candidate, baseline):
    if not SHA.fullmatch(candidate) or not SHA.fullmatch(baseline):
        raise ValueError("Both revisions must be 40-character lowercase Git SHAs")
    return {
        "version": 1, "phase": "6D-7", "page": "sku_list",
        "candidate_sha": candidate, "baseline_sha": baseline,
        "visual_reference": "6UX compact interface + accepted SKU 6D3R",
        "environment": "FILL_ISOLATED_DEV_TEST_ENVIRONMENT",
        "django_test_count": 0,
        "inventory": [],
        "live_checks": {name: {"result": "PENDING", "evidence": ""}
                        for name in LIVE},
        "open_issues": [
            {"id": name, "description": "Review legacy security path without changing roles",
             "impact": "security", "owner": "PENDING", "approval": "",
             "disposition": "OPEN", "blocking": True, "security_risk": True}
            for name in SECURITY
        ],
        "user_approval": {"accepted": False, "candidate_sha": candidate,
                          "by": "", "date": "", "evidence": ""},
        "prior_policy": "PRESERVE_UNCHANGED",
        "database_safety": {"verified_nonproduction": False,
                            "environment": "unspecified", "evidence": ""},
        "retained_features": {
            name: {"result": "PENDING", "evidence": ""} for name in RETAINED},
        "http_checks": {name: {"result": "PENDING", "evidence": ""}
                        for name in HTTP_CHECKS},
        "legacy_security_reviews": {
            name: {"business_policy": "UNCHANGED", "finding_status": "OPEN",
                   "evidence": ""} for name in SECURITY},
        "open_security_findings": list(SECURITY),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    record = draft(args.candidate, args.baseline)
    args.output.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(json.dumps({"status": "PENDING", "file": str(args.output),
                      "message": "Worksheet only; no approval or test evidence implied"},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()

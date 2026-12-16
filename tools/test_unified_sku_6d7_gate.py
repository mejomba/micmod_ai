"""Pure stdlib tests for 6D-7 evidence gate; no Django/Redis required."""
import copy
import unittest
from unittest.mock import patch

from tools.check_unified_sku_6d7_gate import (check, RETAINED, HTTP_CHECKS, SECURITY)


class SkuGateTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.record = {
            "phase": "6D-7", "page": "sku_list", "candidate_sha": self.sha,
            "prior_policy": "PRESERVE_UNCHANGED",
            "database_safety": {"verified_nonproduction": True,
                                "environment": "test", "evidence": "separate test DB confirmation"},
            "retained_features": {name: {"result": "PASS", "evidence": "manual parity"}
                                  for name in RETAINED},
            "http_checks": {name: {"result": "PASS", "evidence": "local session"}
                            for name in HTTP_CHECKS},
            "legacy_security_reviews": {
                name: {"business_policy": "UNCHANGED", "finding_status": "CLOSED_VERIFIED",
                       "evidence": "independent authorization review"}
                for name in SECURITY},
            "open_security_findings": [],
        }
        def sample(matched):
            return {"total_ms": 100.0, "queries": 10, "matched": matched}
        def report(length=25, source="summary_replay"):
            return {"status": "MEASURED", "data_source": source,
                    "vendor": "postgresql", "page_length": length,
                    "requested_samples": 5, "git": {"revision": self.sha, "tracked_clean": True},
                    "scope": "direct view dispatch + JSON decode + row HTML, no middleware/network/browser",
                    "table_facet_count_agreement": True,
                    "table": {"p50_ms": 100.0, "p95_ms": 100.0, "samples": [sample(5) for _ in range(5)]},
                    "facet": {"p50_ms": 100.0, "p95_ms": 100.0, "samples": [sample(5) for _ in range(5)]}}
        self.r25 = report()
        self.r100 = report(100)
        self.redis = report(25, "redis")
        self.current = {"revision": self.sha, "tracked_clean": True}

    def errors(self):
        # Shared 6UX gate has its own full separate tests; isolate 6D additions.
        with patch("tools.check_unified_sku_6d7_gate.common_check", return_value=[]):
            return check(self.record, {}, {}, self.r25, self.r100,
                         self.redis, self.current)

    def test_complete_specialized_record(self):
        self.assertEqual(self.errors(), [])

    def test_prior_policy_must_not_change(self):
        self.record["prior_policy"] = "NEW_ROLES"
        self.assertTrue(self.errors())

    def test_all_retained_features_required(self):
        del self.record["retained_features"]["legacy_bulk_policy"]
        self.assertTrue(self.errors())

    def test_no_invented_live_http_pass(self):
        self.record["http_checks"]["real_redis_stock_parity"]["result"] = "NOT_RUN"
        self.assertTrue(self.errors())

    def test_anonymous_environment_not_accepted(self):
        self.record["database_safety"]["verified_nonproduction"] = False
        self.assertTrue(self.errors())

    def test_main_database_without_isolation_evidence_not_accepted(self):
        self.record["database_safety"]["environment"] = "main"
        self.assertTrue(self.errors())

    def test_security_findings_cannot_be_waived(self):
        self.record["legacy_security_reviews"]["bulk_update_authorization"]["finding_status"] = "DEFERRED_APPROVED"
        self.assertTrue(self.errors())
        self.record["legacy_security_reviews"]["bulk_update_authorization"]["finding_status"] = "CLOSED_VERIFIED"
        self.record["open_security_findings"] = [{"id": "P-30"}]
        self.assertTrue(self.errors())

    def test_replay_does_not_substitute_real_redis(self):
        self.redis = copy.deepcopy(self.r25)
        self.assertTrue(any("Real Redis" in e for e in self.errors()))

    def test_stale_benchmark_revision_rejected(self):
        self.r25["git"]["revision"] = "b" * 40
        self.assertTrue(self.errors())

    def test_wrong_workload_rejected(self):
        self.r100["page_length"] = 25
        self.assertTrue(self.errors())

    def test_short_or_forged_sample_rejected(self):
        self.r25["facet"]["samples"] = self.r25["facet"]["samples"][:2]
        self.assertTrue(self.errors())

    def test_count_disagreement_rejected(self):
        self.redis["table"]["samples"][0]["matched"] = 4
        self.assertTrue(self.errors())

    def test_incomplete_httplist_rejected(self):
        del self.record["http_checks"]["csrf_on_preview_and_facets"]
        self.assertTrue(self.errors())

    def test_shared_gate_failures_not_swallowed(self):
        with patch("tools.check_unified_sku_6d7_gate.common_check", return_value=["Django failed"]):
            self.assertIn("Django failed", check(self.record, {}, {}, self.r25,
                                                self.r100, self.redis, self.current))


if __name__ == "__main__":
    unittest.main()

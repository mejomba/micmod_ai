"""Stdlib tests for the rollout evidence gate; no Django settings required."""
import copy
import unittest

from tools.check_unified_filter_acceptance import check, EXPECTED, LIVE, MODULES


class AcceptanceGateTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.current = {"revision": self.sha, "tracked_clean": True}
        def report(name, body):
            return {"revision": self.sha, "requested_suite": name,
                    "git_before": dict(self.current), "git_after": dict(self.current), name: body}
        self.django = report("django", {"status": "PASS", "returncode": 0,
                                         "command": ["python", "manage.py", "test", *MODULES]})
        self.browser = report("browser", {"status": "PASS", "fixtures": [
            {"fixture": name, "status": "PASS", "errors": [],
             "output": "PASS facet controller: verified" if count is None else f"{count} passed, 0 failed."}
            for name, count in EXPECTED.items()]})
        self.record = {
            "version": 1, "phase": "6C-2", "page": "quotation_list",
            "baseline_sha": "b" * 40, "candidate_sha": self.sha,
            "visual_reference": "Phase 2", "environment": "test", "django_test_count": 235,
            "inventory": [dict(id="Q-01", capability="legacy q", source="views.py",
                               roles="sales", before="legacy", after="same", verification="test",
                               evidence="passed on test data", result="PASS")],
            "live_checks": {name: {"result": "PASS", "evidence": "reviewed"} for name in LIVE},
            "open_issues": [],
            "user_approval": {"accepted": True, "candidate_sha": self.sha,
                              "by": "reviewer", "date": "2026-12-12", "evidence": "explicit signoff"},
        }

    def errors(self):
        return check(self.record, self.django, self.browser, self.current)

    def test_complete_record(self):
        self.assertEqual(self.errors(), [])

    def test_pending_inventory(self):
        self.record["inventory"][0]["result"] = "PENDING"
        self.assertTrue(self.errors())

    def test_duplicate_inventory(self):
        self.record["inventory"].append(copy.deepcopy(self.record["inventory"][0]))
        self.assertTrue(self.errors())

    def test_approved_change_requires_evidence(self):
        self.record["inventory"][0]["result"] = "APPROVED_CHANGE"
        self.assertTrue(self.errors())
        self.record["inventory"][0]["approval"] = "explicit approved change"
        self.assertEqual(self.errors(), [])

    def test_wrong_revision_and_dirty_report(self):
        self.django["revision"] = "c" * 40
        self.browser["git_after"]["tracked_clean"] = False
        self.assertGreaterEqual(len(self.errors()), 2)

    def test_missing_django_module(self):
        self.django["django"]["command"].remove(MODULES[0])
        self.assertTrue(self.errors())

    def test_browser_missing_or_wrong_count(self):
        removed = self.browser["browser"]["fixtures"].pop()
        self.assertTrue(self.errors())
        self.browser["browser"]["fixtures"].append(removed)
        self.browser["browser"]["fixtures"][0]["output"] = "1 passed, 0 failed."
        self.assertTrue(self.errors())

    def test_live_mandatory_cannot_be_na(self):
        self.record["live_checks"]["role_scope"] = {
            "result": "NOT_APPLICABLE", "evidence": "claimed", "approval": "claimed"}
        self.assertTrue(self.errors())

    def test_no_user_approval(self):
        self.record["user_approval"]["accepted"] = False
        self.assertTrue(self.errors())

    def test_deferred_issue_cannot_hide_security_risk(self):
        self.record["open_issues"] = [dict(id="R1", description="issue", impact="bounded",
            owner="reviewer", approval="approved", disposition="DEFERRED_APPROVED",
            blocking=False, security_risk=False)]
        self.assertEqual(self.errors(), [])
        self.record["open_issues"][0]["security_risk"] = True
        self.assertTrue(self.errors())

    def test_invalid_inputs_fail_closed(self):
        self.assertTrue(check(None, [], "bad", {}))


if __name__ == "__main__":
    unittest.main()

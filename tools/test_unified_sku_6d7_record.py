"""Worksheet structure and no-premature-approval invariant."""
import unittest
from tools.create_unified_sku_6d7_record import draft
from tools.check_unified_sku_6d7_gate import check


class WorksheetTests(unittest.TestCase):
    def test_is_pending_and_policy_preserved(self):
        record = draft("a" * 40, "b" * 40)
        self.assertEqual(record["prior_policy"], "PRESERVE_UNCHANGED")
        self.assertFalse(record["user_approval"]["accepted"])
        self.assertTrue(record["open_security_findings"])
        self.assertTrue(all(v["finding_status"] == "OPEN"
                            for v in record["legacy_security_reviews"].values()))
        self.assertTrue(all(v["result"] == "PENDING"
                            for v in record["http_checks"].values()))

    def test_unverified_sha_rejected(self):
        for candidate in ("", "XYZ", "b" * 39, "C" * 40):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                draft(candidate, "b" * 40)


if __name__ == "__main__":
    unittest.main()

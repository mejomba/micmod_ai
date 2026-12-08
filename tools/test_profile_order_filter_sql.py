"""Offline tests for safe plan reporting and bounded statement capture."""
import unittest
from tools.profile_order_filter_sql import (
    SlowStatements, public_group, statement_kind, summarize_plan, validate_options,
)


class OrderSQLProfileTests(unittest.TestCase):
    def test_plan_redacts_predicates_and_preserves_nested_measurements(self):
        raw = [{"Execution Time": 2.5, "Query Text": "private",
                "JIT": {"Functions": 3, "Timing": {"Total": 1.5, "private": "private"}},
                "Plan": {"Node Type": "Aggregate", "Actual Rows": 1,
                         "Output": ["private"], "Plans": [
                             {"Node Type": "Index Scan", "Index Name": "order_idx",
                              "Actual Rows": 20, "Actual Loops": 1,
                              "Index Cond": "private", "Filter": "private",
                              "Shared Read Blocks": 7, "Sort Key": ["private"]}
                         ]}}]
        result = summarize_plan(raw)
        self.assertNotIn("private", str(result))
        self.assertEqual(result["Execution Time"], 2.5)
        self.assertEqual(result["JIT"], {"Functions": 3, "Timing": {"Total": 1.5}})
        self.assertEqual(result["Plan"]["Plans"][0]["Shared Read Blocks"], 7)
        self.assertEqual(result["Plan"]["Plans"][0]["Index Name"], "order_idx")

    def test_capture_ranks_total_and_replays_slowest_occurrence(self):
        ticks = iter([0, .1, 1, 1.2, 2, 2.25])
        capture = SlowStatements(clock=lambda: next(ticks), site=lambda: "order/views.py:draw:1")
        for sql, params in [("SELECT COUNT(*) FROM t WHERE a=%s", ("secret1",)),
                            ("SELECT COUNT(*) FROM t WHERE a=%s", ("secret2",)),
                            ("SELECT * FROM t", ())]:
            capture(lambda *args: "result", sql, params, False, {})
        best = capture.ranked(1)[0]
        self.assertEqual(best["calls"], 2)
        self.assertEqual(best["params"], ("secret2",))
        self.assertEqual(best["kind"], "count")
        self.assertAlmostEqual(best["total_ms"], 300)
        self.assertNotIn("secret", str(public_group(best)))
        self.assertNotIn("SELECT", str(public_group(best)))
        self.assertEqual(capture.calls, 3)

    def test_capture_bounds_and_nonselect_not_replayed(self):
        ticks = iter(range(8))
        capture = SlowStatements(limit=1, clock=lambda: next(ticks), site=lambda: "test")
        for sql, many in [("SELECT 1", False), ("SELECT 2", False),
                          ("UPDATE t SET a=1", False), ("SELECT 1", True)]:
            capture(lambda *args: None, sql, None, many, {})
        self.assertEqual(capture.calls, 4)
        self.assertEqual(capture.skipped, 3)
        self.assertEqual(len(capture.ranked(10)), 1)
        self.assertIsNone(statement_kind("WITH x AS (DELETE FROM t RETURNING *) SELECT * FROM x"))

    def test_development_opt_in_and_limits(self):
        validate_options(True, False, 5, 10000, 1)
        for args in [(False, False, 5, 10000, 1), (True, "yes", 5, 10000, 1),
                     (True, True, 11, 10000, 1), (True, False, 5, 30001, 1),
                     (True, False, 5, 10000, 3)]:
            with self.assertRaises(ValueError):
                validate_options(*args)


if __name__ == "__main__":
    unittest.main()

"""Offline tests for the benchmark; no Django, credentials or network."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from tools.benchmark_order_filter_http import (
    scenario_config, table_payload, sample_summary, compare, local_origin, measure_result, run,
)


class OrderFilterHTTPBenchmarkTests(unittest.TestCase):
    def definitions(self):
        return [
            {"name": "", "data": None, "searchable": False, "orderable": False},
            {"name": "pk", "data": "pk", "searchable": True, "orderable": True},
            {"name": "order_number", "data": "order_number", "searchable": True, "orderable": True},
            {"name": "work_day", "data": "work_day", "searchable": False, "orderable": False},
        ]

    def test_wire_uses_normalized_full_column_indices(self):
        cfg = scenario_config({"native": {"search": "alpha", "columns": {"id": "7"}},
                               "filters": {"forecast_statuses": ["actual", "missing"]}})
        data = table_payload(cfg, self.definitions(), 3)
        self.assertEqual(data["columns[1][name]"], "pk")
        self.assertEqual(data["columns[1][search][value]"], "7")
        self.assertEqual(data["columns[0][data]"], "")
        self.assertEqual(data["order[0][column]"], "2")
        self.assertEqual(data["forecast_statuses[]"], ["actual", "missing"])
        self.assertEqual(data["draw"], "3")
        self.assertEqual(data["search[value]"], "alpha")

    def test_invalid_scenarios_and_permissions(self):
        for raw in ({"length": -1}, {"filters": {"action": "details"}},
                    {"groups": ["q", "q"]}, {"order": [["id", "invalid"]]}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                scenario_config(raw)
        for cols in ({"work_day": "a"}, {"id": "7", "pk": "8"}):
            with self.assertRaises(ValueError):
                table_payload(scenario_config({"native": {"search": "", "columns": cols}}), self.definitions())
        for origin in ("https://127.0.0.1", "http://example.org", "http://127.0.0.1/path",
                       "http://a:b@127.0.0.1"):
            with self.assertRaises(ValueError):
                local_origin(origin)
        self.assertEqual(local_origin("http://127.0.0.1:8000"), ("127.0.0.1", 8000))

    def test_summary_comparison_and_match_stability(self):
        def report(times, counts):
            return {"scope": "test", "scenario_sha256": "same",
                    "table": sample_summary([{"total_ms": t, "matched_count": n}
                                             for t, n in zip(times, counts)])}
        before = report([500, 100, 200], [7, 7, 7])
        after = report([700, 110, 220], [7, 7, 7])
        self.assertEqual(before["table"]["warm_p50_ms"], 150)
        self.assertEqual(before["table"]["warm_p95_ms"], 200)
        self.assertTrue(compare(before, after)["within_10_pct_target"])
        self.assertFalse(compare(before, report([700, 110, 221], [7, 7, 7]))["within_10_pct_target"])
        self.assertFalse(compare(before, report([500, 100, 190], [7, 8, 7]))["within_10_pct_target"])
        with self.assertRaises(ValueError):
            compare(before, {**after, "scenario_sha256": "different"})

    def test_invalid_responses_are_not_zero_counts(self):
        for result in ({"draw": 1, "recordsFiltered": 0, "data": [], "filter_errors": {"q": "bad"}},
                       {"draw": 2, "recordsFiltered": 0, "data": []},
                       {"draw": 1, "recordsFiltered": True, "data": []}):
            with self.assertRaises(ValueError):
                measure_result(result, "table", 1)
        self.assertEqual(measure_result({"draw": 1, "recordsFiltered": 0, "data": []}, "table", 1), 0)

    def test_serial_run_against_fake_transport(self):
        import json
        from urllib.parse import parse_qs

        args = SimpleNamespace(origin="http://127.0.0.1:8000", table_path="/table/",
                               facet_path="/facets/", scenario=None, repeats=3,
                               timeout=60, table_only=False, baseline=None)
        calls = []
        def transport(host, port, path, body, content_type, cookie, csrf, timeout):
            calls.append(path)
            if path == "/facets/":
                payload = json.loads(body)
                result = {"version": 1, "page": "order_list", "matched_count": 7,
                          "facets": {g: {"options": []} for g in payload["groups"]}}
            else:
                payload = parse_qs(body.decode())
                if "action" in payload:
                    result = {"columns": self.definitions()}
                else:
                    result = {"draw": int(payload["draw"][0]), "recordsFiltered": 7,
                              "data": [{"private_row_value": "not in report"}]}
            return result, {"total_ms": 100, "response_bytes": 100}
        with patch("tools.benchmark_order_filter_http.post", side_effect=transport):
            report = run(args, "secret", "token")
        self.assertEqual(calls, ["/table/"] * 4 + ["/facets/"] * 3)
        self.assertTrue(report["table_facet_count_parity"])
        self.assertNotIn("private_row_value", str(report))
        self.assertNotIn("secret", str(report))
        self.assertNotIn("token", str(report))



class SQLCounterTests(unittest.TestCase):
    def test_counts_beyond_django_log_limit_without_retaining_sql(self):
        from tools.benchmark_sql_counter import SQLCounter
        counter = SQLCounter()
        for i in range(9100):
            self.assertEqual(counter(lambda *args: 7, "private SQL", ("secret",), False, {}), 7)
        self.assertEqual(counter.metrics()["queries"], 9100)
        self.assertGreaterEqual(counter.metrics()["db_ms"], 0)
        self.assertEqual(counter.profile_rows(), [])
        self.assertNotIn("secret", str(vars(counter)))

    def test_profile_and_failed_execute(self):
        from tools.benchmark_sql_counter import SQLCounter
        counter = SQLCounter(profile=True)
        def fail(*args):
            raise RuntimeError("failed")
        with patch.object(SQLCounter, "callsite", return_value="order/views.py:example:1"):
            with self.assertRaises(RuntimeError):
                counter(fail, "private", None, False, {})
            counter(lambda *args: None, "private", None, True, {})
        self.assertEqual(counter.metrics()["queries"], 2)
        self.assertEqual(counter.profile_rows()[0]["queries"], 2)
        self.assertEqual(counter.profile_rows()[0]["site"], "order/views.py:example:1")


if __name__ == "__main__":
    unittest.main()

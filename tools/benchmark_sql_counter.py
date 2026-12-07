"""Bounded SQL execution counters for development benchmarks.

No SQL strings, parameters or row values are retained. Unlike
CaptureQueriesContext, this counter is independent of Django's query log.
Optional call-site attribution adds overhead: profile separately from timings.
"""
from collections import defaultdict
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]


class SQLCounter:
    def __init__(self, profile=False):
        self.queries = 0
        self.db_ms = 0.0
        self.profile = profile
        self.sites = defaultdict(lambda: [0, 0.0])

    @staticmethod
    def callsite():
        frame = sys._getframe(1)
        while frame:
            filename = frame.f_code.co_filename
            # Find nearest application frame, not Django internals or tools.
            try:
                relative = Path(filename).resolve().relative_to(ROOT)
            except (ValueError, OSError):
                frame = frame.f_back
                continue
            if relative.parts[0] not in ("tools", "venv", ".venv", "env", "site-packages") and "site-packages" not in relative.parts:
                return "%s:%s:%s" % (relative.as_posix(), frame.f_code.co_name, frame.f_lineno)
            frame = frame.f_back
        return "framework/other"

    def __call__(self, execute, sql, params, many, context):
        site = self.callsite() if self.profile else None
        start = perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            elapsed = (perf_counter() - start) * 1000
            self.queries += 1
            self.db_ms += elapsed
            if site is not None:
                self.sites[site][0] += 1
                self.sites[site][1] += elapsed

    def metrics(self):
        return {"queries": self.queries, "db_ms": round(self.db_ms, 3)}

    def profile_rows(self, limit=30):
        ordered = sorted(self.sites.items(), key=lambda item: (-item[1][0], -item[1][1], item[0]))
        return [{"site": site, "queries": values[0], "db_ms": round(values[1], 3)}
                for site, values in ordered[:limit]]

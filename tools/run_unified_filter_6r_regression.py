"""Run 6R-6 Django tests and/or isolated browser fixtures.

No production HTTP requests, package installation, or implicit --keepdb.
Browser mode requires optional Playwright and its Chromium installation.
"""
import argparse
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
MODULES = [
    "order.test_order_list_access",
    "order.test_order_list_access_orm",
    "order.test_unified_order_experts_orm",
    "order.test_unified_forecast_filters_orm",
    "order.test_trade_payment_filters",
    "order.test_trade_payment_schedule",
    "order.test_trade_payment_schedule_orm",
    "order.test_trade_order_excel",
    "order.test_trade_order_excel_orm",
    "order.test_order_query_architecture",
    "order.test_order_list_render_performance",
    "order.test_order_legacy_parity",
    "core.test_unified_filters",
    "core.test_saved_filters",
    "core.test_saved_bazar_filters",
    "core.test_saved_factor_filters",
    "order.test_unified_order_filters",
    "order.test_unified_bazar_filters",
    "order.test_order_facets",
    "order.test_bazar_facets",
    "factor.test_unified_factor_filters",
    "factor.test_legal_profile_print",
    "micmod_base.test_unified_quotation_filters",
    "micmod_base.test_legal_profile_print",
    "core.test_unified_filter_6r_regression",
    "core.test_saved_quotation_filters",
    "inquiry.test_unified_sku_legacy_contract",
    "inquiry.test_unified_sku_filters",
    "inquiry.test_unified_sku_table",
    "inquiry.test_unified_sku_stock_filters",
    "inquiry.test_unified_sku_personal_facets",
    "inquiry.test_unified_sku_6d7_contract"
]
FIXTURES = [
    "test_unified_order_filters_browser.html",
    "test_unified_simple_list_filters_browser.html",
    "test_unified_factor_filters_browser.html",
    "test_unified_quotation_filters_browser.html",
    "test_saved_filters_browser.html",
    "test_order_facets_controller.html",
    "test_unified_sku_filters_browser.html"
]
# Counts of actual scenarios on the default fixture URLs, not regex .test()
# calls, helper declarations, or Order's optional expert deep-link branch.
EXPECTED = dict(zip(FIXTURES, (31, 22, 14, 16, 9, None, 15)))
SUMMARY = re.compile(r"(\d+) passed, (\d+) failed\.")
# Current minimums and shared visual-matrix contract for the acceptance gate.
MIN_DJANGO_TESTS = 324
VISUAL_FIXTURES = tuple(FIXTURES[:4]) + ("test_unified_sku_filters_browser.html",)
VISUAL_VIEWPORTS = ((1440, 900), (1024, 768), (768, 900), (390, 640))
VISUAL_LANGUAGES = ("fa", "en")
VISUAL_THEMES = ("light", "dark")
VISUAL_COMBINATIONS = frozenset(
    (width, height, lang, theme)
    for width, height in VISUAL_VIEWPORTS
    for lang in VISUAL_LANGUAGES
    for theme in VISUAL_THEMES
)
VISUAL_MEASUREMENTS_PREFIX = "Visual matrix measurements: "
VISUAL_PASS = f"PASS visual matrix: {len(VISUAL_COMBINATIONS)} viewport/language/theme combinations"


class FixtureHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def django_suite():
    command = [sys.executable, "manage.py", "test", *MODULES]
    # Inherit stdin so the project's DB selection confirmation remains intact.
    result = subprocess.run(command, cwd=ROOT, check=False)
    return {"status": "PASS" if result.returncode == 0 else "FAIL",
            "returncode": result.returncode, "command": command}


def browser_suite(executable=None):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"status": "BLOCKED", "reason": "Install playwright and its Chromium for browser-only tests."}
    results = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(FixtureHandler, directory=str(ROOT)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as pw:
            kwargs = {"executable_path": executable} if executable else {}
            browser = pw.chromium.launch(**kwargs)
            try:
                for name in FIXTURES:
                    # Independent storage/history per fixture.
                    context = browser.new_context()
                    page = context.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    def route_local(route):
                        if route.request.url.startswith(f"http://127.0.0.1:{server.server_port}/"):
                            route.continue_()
                        else:
                            route.abort()
                    page.route("**/*", route_local)
                    output = ""
                    try:
                        response = page.goto(f"http://127.0.0.1:{server.server_port}/tools/{name}")
                        if response is None or not response.ok:
                            raise RuntimeError("Fixture HTTP load failed")
                        page.wait_for_function(
                            r"""() => {const t=document.querySelector('#results')?.textContent||'';
                            return /\d+ passed, \d+ failed\./.test(t)||/FATAL |^FAIL:|^PASS facet controller:/.test(t);}""",
                            timeout=60000,
                        )
                        output = page.locator("#results").inner_text()
                        match = SUMMARY.search(output)
                        expected = EXPECTED[name]
                        if expected is None:
                            ok = output.startswith("PASS facet controller:")
                        elif match:
                            passed, failed = map(int, match.groups())
                            actual = passed + failed
                            if actual != expected:
                                errors.append(f"Scenario count mismatch: expected {expected}, executed {actual}")
                            ok = actual == expected and failed == 0
                        else:
                            errors.append("Missing fixture completion summary")
                            ok = False
                        if ok and name in VISUAL_FIXTURES:
                            measurements = []
                            for width, height in VISUAL_VIEWPORTS:
                                page.set_viewport_size({"width": width, "height": height})
                                for lang in VISUAL_LANGUAGES:
                                    for theme in VISUAL_THEMES:
                                        try:
                                            measurements.append(page.evaluate(
                                                "([lang,theme]) => window.portalVisualMatrix(lang,theme)", [lang, theme]))
                                        except Exception as exc:
                                            errors.append(f"Visual matrix {width}x{height} {lang}/{theme}: {exc}")
                            output += "\n" + VISUAL_MEASUREMENTS_PREFIX + json.dumps(measurements, ensure_ascii=False)
                            if len(measurements) == len(VISUAL_COMBINATIONS):
                                output += "\n" + VISUAL_PASS
                            else:
                                errors.append(f"Visual matrix passed {len(measurements)}/{len(VISUAL_COMBINATIONS)} combinations")
                        ok = ok and not errors and "FATAL " not in output
                    except Exception as exc:
                        ok = False
                        errors.append(str(exc))
                    finally:
                        context.close()
                    results.append({"fixture": name, "status": "PASS" if ok else "FAIL",
                                    "output": output, "errors": errors})
                    print(results[-1]["status"], name, flush=True)
            finally:
                browser.close()
    except Exception as exc:
        return {"status": "BLOCKED", "reason": str(exc), "fixtures": results}
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    return {"status": "PASS" if len(results) == len(FIXTURES) and all(
        result["status"] == "PASS" for result in results) else "FAIL", "fixtures": results}


def git_state():
    """Capture tracked/staged worktree state; untracked local reports are ignored."""
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                            cwd=ROOT, capture_output=True, text=True)
    return {"revision": revision.stdout.strip() if revision.returncode == 0 else None,
            "tracked_clean": status.returncode == 0 and not status.stdout.strip()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("django", "browser", "all"), default="django")
    parser.add_argument("--browser-executable", help="Optional path to an installed Chromium")
    parser.add_argument("--report", type=Path, help="Optional local JSON evidence output")
    args = parser.parse_args()
    before = git_state()
    report = {"revision": before["revision"], "git_before": before,
              "timestamp": datetime.now(timezone.utc).isoformat(),
              "requested_suite": args.suite,
              "scope": "Django test DB / isolated fixtures; no live portal acceptance",
              "django": {"status": "NOT_RUN"}, "browser": {"status": "NOT_RUN"}}
    if args.suite in ("django", "all"):
        report["django"] = django_suite()
    if args.suite in ("browser", "all"):
        report["browser"] = browser_suite(args.browser_executable)
    report["git_after"] = git_state()
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    requested = ("django", "browser") if args.suite == "all" else (args.suite,)
    return 0 if all(report[name]["status"] == "PASS" for name in requested) else 1


if __name__ == "__main__":
    sys.exit(main())

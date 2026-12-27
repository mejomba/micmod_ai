# HOTFIX-001 | New Factor Type 1 inheritance

## Development log | HOTFIX-001-FIX-03 | 2026-12-27

Use the [current audit, verification and acceptance runbook](HOTFIX-001-FIX-03.md). GitHub mejomba and live origin/mejomba_dev a29043257b93d84afe45676f36166bd3a1b64b92 verified. The local backup `backup/pre-hotfix-001-fix-03-fe9174f8` matches fe9174f8a9b2756cc9a6b3c4b0bcee8517a0d904.

**Owner report on fe9174f8.** All FIX-02 tests passed after restarting the isolated web service. The earlier integrated failure occurred with stale served code. The owner confirmed description import, replacement, cancellation and clearing. No fresh count breakdown or separate integration approval was supplied. This supersedes the earlier pending test status for FIX-02. Historical Codex results remain separate.

**FIX-03.** Safe selection omitted the stored Customer Pricing Type from both prefactor_json and the template map. Return the optional choice code and assign it to the enabled select. Extend existing tests, guarded fixture preparation and authenticated runtime checks. Only the view and create template change application behavior. No data migration or build. Technical checks **NOT RUN — OWNER EXECUTION REQUIRED**. Manual acceptance **NOT RUN**. Integration **PENDING**.

## Development log | HOTFIX-001-FIX-02 | 2026-12-27

See the [FIX-02 owner runbook and acceptance matrix](HOTFIX-001-FIX-02.md). The commands and draft IDs below FIX-01 describe earlier work only. The local backup `backup/pre-hotfix-001-fix-02-b74a8b81` preserves b74a8b81552e5cdf870fe212d3f97875083620d3.

**Owner evidence on b74a8b81 only.** Clean Django/PostgreSQL 221/221, JavaScript 5/5, Chrome component 1/1, integrated Chrome 6/6 and four saved draft checks passed. Manual results were 10 PASS, 1 FAIL (MAN-05) and 1 NOT RUN (MAN-06). The owner saw an empty description on selection and stale manual text after replacement. Type 1 changed correctly. The previous browser check inspected JSON but missed the visible description.

**FIX-02 at handoff.** Scope the create setter to the form and protect noneditable descriptions. Confirm row replacement before the quotation ID changes. Extend form and Chrome coverage and add opt-in synthetic samples. No server, schema, authorization, dependency, legacy or deployment changes. Technical verification **NOT RUN — OWNER EXECUTION REQUIRED**. Manual acceptance **NOT RUN**. Integration **PENDING**.

## HOTFIX-001-FIX-01 | Baseline correction, 2026-12-27

The original guide and release recommendation in be89cde1f3a537137557cd653a74116f139406f7 used the incorrect main baseline 3d1db3d52241aa089761ddb5ed74b7f052a11b49. This guide supersedes them. All hotfixes start from the latest verified origin/mejomba_dev. The sole integration target here is mejomba_dev.

Verified GitHub user mejomba, fetched a29043257b93d84afe45676f36166bd3a1b64b92 and matched the live branch. Local backup backup/pre-hotfix-001-fix-01-a2904325 matches it. Created hotfix/001-factor-official-inheritance in /tmp/hf001fix. Applied only the source commit with git cherry-pick -x. Kept the entire target legacy layout follow-up in MULTI_CONDITION_SALE_CURRENCY_RATE.md and appended the hotfix reference. No implementation conflicts.

Preserved /tmp/micmod-hotfix-001 on hotfix/001-factor-official at the source commit, clean. The original workspace remains on feature/workflow-scheduling-engine at e09dc7b34a48940f261967c461011f2b72b77be0 with two tracked Docker modifications and nine untracked files. No changes to the scheduling lab on port 1000.

## Contract and review gate

The quotation JSON lacked is_official. In factor/templates/factor/safe_factor_create.html the mapped setter changed value while the price calculator reads checked. Import a JSON Boolean from factor/views.py into the enabled checkbox, then use the existing row calculator after import and manual edits. Keep the existing payment event, discounts, items, currency, customer, permissions and FactorEditForm POST processing. An unchecked checkbox omits the key. An authorized manual choice wins. No schema, historical record, worker or build changes.

The original 51-test results and simulated Chrome test apply to the old branch only. Local integration results and the required quotation scope correction are recorded below. Owner acceptance remains pending.

## Corrected implementation and access review

The cherry-pick is d1fd62baf9e2719974b90ceb0e02919b852763af. Use the branch tip including the access follow-up for testing and release. The cherry-pick alone is incomplete.

**Pre-existing issue.** On the target, factor/views.py prefactor_json checked login but loaded any nondeleted quotation by ID. The default BaseManager queryset excludes deleted records and does not apply the user scope. The previous payload already contained customer, pricing, items and payment information. This differs from the scoped quotation lookup in the legacy Factor search and micmod_base quotation print view.

**Added disclosure prevented.** The unmodified cherry-pick would have exposed official status to the same out-of-scope callers. The correction uses the existing Quotation.objects.get_access_object(request.user, q='all', lst=False) lookup before serialization. An authenticated user outside that document scope gets 404 for the entire payload. Authorized users keep all previous fields plus a Boolean. Anonymous requests still redirect to login. This is a deliberate change to unauthorized responses. There is no new role or independent ownership rule.

**Separate follow-up risk.** The generic Select2 quotation source in factor/select2.py uses an unscoped queryset, so an ID can be offered even when its detail request is denied. Review the existing selector, direct initial-value path and submitted quotation relationship together under a separate authorization review. Selection visibility is not evidence that the document is accessible. This fix does not claim global authorization coverage.

## Acceptance matrix

| Check | Evidence required |
| --- | --- |
| Boolean true and false, row values and dates | factor/test_hotfix_001.py and real quotation JSON |
| Role, anonymous, cross-user and forged display-only input | Endpoint denial, form filtering and sales widget tests |
| Selection in both directions, manual change and price | Real Select2 and existing calculator on the create page |
| Persisted status, source, totals, rows and terms | Draft POST, database read and browser reload |
| Legacy and unlinked Factor | Existing form, no-quotation creation and owner regression checks |
| No scheduling, print or payment regression | Target suite and review of all changed paths |

## Historical Codex verification log, 2026-12-27

The corrected runtime consists of the cherry-pick above plus the scope guard in the commit containing this record. Resolve the exact guard revision with `git log -1 --format=%H -- factor/views.py`. The no-build web container mounts /tmp/hf001fix at /app. No application changes were made between the clean suite, integrated browser run and the guard commit.

The dedicated host-only Compose project hf001fix uses the existing portal-test-app:local image, Django 4.2, PostgreSQL 19.0 and Redis. The separate nginx mapping is 127.0.0.1:11001. The internal application network has no production connection. The project has its own PostgreSQL volume. The existing scheduling project still owns port 1000. No production records, external API calls, worker or production seed are required. The web settings overlay directs the Sepidar stock alias to a separate local PostgreSQL database hf001_stock with an empty synthetic stock table. The supply fragment runs actual application queries with a synthetic market order. This does not verify a live ERP, warehouse reservations or SQL Server interoperability.

Host commands from /tmp/hf001fix, using the private test-only wrappers in /tmp/hf001lab. The dc wrapper selects the existing local test Compose configuration, project directory /tmp/hf001fix, local.yml and project hf001fix. The portal wrapper adds portal.yml for the stock alias. Keep these wrappers and credentials outside Git. Only repeat database or seed commands in this isolated project.

```bash
l=/tmp/hf001lab
$l/dc up -d --no-build db redis
$l/dc run --rm -T web python manage.py shell -c "from django.db import connection as c; print(c.settings_dict['HOST'],c.settings_dict['NAME'],c.creation._get_test_db_name())"
$l/dc run --rm -T web python manage.py migrate --noinput
$l/dc run --rm -T web python manage.py test factor micmod_base payment inquiry order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm -v 2
$l/portal run --rm -T web python manage.py migrate --check
$l/seed
$l/portal up -d --no-build web nginx
node --test factor/tests_js/*.cjs inquiry/tests_js/*.cjs tools/test_trade_payment_calendar.js
python3 factor/browser_hotfix_001.py
NODE_PATH=$l/node_modules HF001_CREDENTIALS=$l/credentials.json node factor/browser_hotfix_001_portal.cjs
$l/portal ps
git diff --check origin/mejomba_dev HEAD
```

- **Clean PostgreSQL:** Verified db / portal_test and absent test_portal_test before starting. Migrations enabled on both separate databases. The test runner created and destroyed only test_portal_test. 221 passed, 0 failed, 0 errors, 0 skipped in 12.240 seconds. Factor 112 including 12 targeted hotfix tests, micmod_base 39, inquiry 45 and trade payment 25. The payment package itself discovered no tests. Six existing URL and ManyToMany warnings. No reuse on the new baseline. No CI run.
- **JavaScript:** 5 files passed, 0 failed, 0 skipped. The original Chrome DOM fixture passed separately, 1/1. Its simulated network does not count as portal verification.
- **Integrated Chrome:** 6 checks passed, 0 failed, 0 skipped in factor/browser_hotfix_001_portal.cjs. Playwright Core 1.66.1 drove local Chrome with actual allauth login, Select2, JSON, supply, calculator, form POST and page reload. No browser response overrides. The sales user received 404 for 8103. The denied account received 404 for 8101 and 403 on create. Draft IDs 8, 9, 10 and 11 cover A to B to A, B first, A manually cleared and B manually checked. POST returned 302 and reload returned 200. Separate ORM checks confirmed draft state, source, status, item linkage, quantity, price, discount, customer, currency, sale type, payment date and computed tax and totals on all four. All source flags stayed unchanged. Rerunning the portal script creates four more synthetic drafts.
- **Other browser checks:** All seven final screen requests returned 200 for safe creation, safe detail 2, legacy creation, legacy detail 7, list and both authorized quotation views. At 390 by 844 the checkbox and draft button were visible. Owner visual checks are still required. Local evidence includes clean.log, migrate.log, check.log, portal-test.log, base.log and screens3.log in /tmp/hf001lab.
- **Setup observations:** A preliminary fixture insert with an explicit sale type key failed the model audit lookup and rolled back. The synthetic fixture uses bulk insertion for that new reference row. A legacy sample missing a quotation line or an order workflow failed rendering. The complete legacy control is 7. Use only the listed samples. No production model or validation was changed for fixtures.

### Remaining limitations

1. Safe creation renders two hidden total_price inputs on the target and corrected pages. The calculator updates the first. Factor.total_price was NULL on the four saved drafts. Factor.payment, displayed totals after reload and the saved schedule were correct. The duplicate rendering was verified against the target. No historical totals were rewritten. Review any consumers of the nullable column separately.
2. Opening a safe draft without a legacy order link through /factor/view/2/ returned HTTP 500 in both versions. The target legacy template reverses order.view with an empty key. A separate local Django client check mounted both original runtime files from a2904325 and reproduced the error. Legacy control 7 with its order and workflow returned 200 on both. Use the safe URL for safe drafts.
3. Browser console reported a null classList access and dueDate.flatpickr initialization error. Wider screen checks also recorded missing element and module globals. These did not stop the verified interactions. No unrelated frontend bundles were changed. No claim of an error-free console or complete legacy workflow certification.

## Historical FIX-01 portal checklist

Use only http://127.0.0.1:11001 on the owner host. Sign in at http://127.0.0.1:11001/account/login/ with hf001sales or hf001denied using the private, mode-0600 /tmp/hf001lab/credentials.json file. Do not copy passwords into evidence. The first is a non-superuser in sales_user with factor.cp_factor_sales, factor.cp_factor_item_sales, Factor and FactorItem add/change/view and quotation view. The second has no Factor grants. Verify current lab availability before use. Synthetic records are separate from the Django test database. Reuse the fixtures without editing the sources. The setup helper creates missing samples only. Keep drafts inside this project.

1. As sales, open http://127.0.0.1:11001/micmod_base/quotation/view/8101 and http://127.0.0.1:11001/micmod_base/quotation/view/8102. A is official and B is non-official. Check http://127.0.0.1:11001/factor/prefactor/8101/json/ and http://127.0.0.1:11001/factor/prefactor/8102/json/ for true and false Boolean values. Expect HF001 Demo, Rial, multi-condition sale 53, distinct HF001-8101 or HF001-8102 descriptions and one HF001-PN line.
2. Open http://127.0.0.1:11001/factor/view/safe/. In the top Factor header search the Quotation field for 8101 and select the result. Accept replacement if prompted. Type 1 in the header checkbox section must check without manual input. Confirm customer, description, currency, sale type and 5% document discount. Leave official_value, additional charges and extra tax at zero. Below the payment section verify the item code, part number, quantity 2, unit price 1000, per-unit discount 50, row total and usable supply selector. The footer total is 1980 including 180 tax on 1800. Expand payment terms. Manual cash is 25% or 495 with receipt date 2027-01-15, system cash 1485.
3. Select 8102, confirm row and payment replacement, then switch back to 8101. B clears Type 1, gives zero tax, total 1800, payment 450 and balance 1350. A restores the earlier values. Expect one row, unchanged percentage and date. Repeat B first in a fresh form. Separately cancel replacement and verify the prior rows and tick remain. Close that unsaved form.
4. Save A and B separately using Save Draft in the fixed footer. No allocation is required for these test drafts. Do not send to the next stage or Sepidar. Follow each redirect and refresh. Compare with http://127.0.0.1:11001/factor/view/safe/8/ and http://127.0.0.1:11001/factor/view/safe/9/. Verify source, tick, item, payment and totals. Reverse each tick manually before saving two more drafts. Compare with http://127.0.0.1:11001/factor/view/safe/10/ and http://127.0.0.1:11001/factor/view/safe/11/. Manual changes must persist and leave both quotations intact.
5. Check the no-quotation form, Add Row and manual tick. Open http://127.0.0.1:11001/factor/list/ and check search, paging and existing rows. Open http://127.0.0.1:11001/factor/view/ and http://127.0.0.1:11001/factor/view/7/ for the legacy control. Confirm the editor remains above the lines and existing data is unchanged. Do not save the control.
6. Sales must get 404 at http://127.0.0.1:11001/factor/prefactor/8103/json/. In a private window signed out, JSON must redirect to login. Sign in as hf001denied. Expect 403 at safe creation, 404 for 8101 JSON and no unauthorized save.
7. Test desktop and mobile in RTL and LTR. Verify readable labels, Tab and Space, no new overlap or clipping, accessible Save Draft and footer total. Record PASS, FAIL or BLOCKED per step with date, role, screen, draft ID and sanitized evidence. Any discrepancy needs review. See the FIX-02 log for subsequent owner results.

## Release and rollback

No migration, production seed, worker, dependency or frontend build is required. Playwright is a lab-only tool. After owner acceptance, recheck the remote head and review the entire range from a2904325 including the access correction. Retest any changed baseline. Integration into mejomba_dev requires explicit authorization. Do not ship the original branch, cherry-pick alone or the scheduling branch. Main and production remain separate owner decisions. If rollback is authorized, restore the previous application and template together, retaining document scope protection. No data reversal or volume deletion.

## Revision ledger

Verified application, scope guard, browser regression and acceptance evidence commit 2c486bee5ec7e988025cf960955a175d40b269ee follows the corrected cherry-pick d1fd62baf9e2719974b90ceb0e02919b852763af. The final ledger commit changes this document only. Identify the active checkout with `git -C /tmp/hf001fix rev-parse HEAD`. The branch must include both application commits. No push, merge, production deployment or owner acceptance has occurred.

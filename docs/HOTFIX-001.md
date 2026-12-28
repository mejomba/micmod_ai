# HOTFIX-001 | Safe Factor quotation inheritance

## Development log and acceptance | Quotation navigation | 2026-12-28

**Owner accepted all 270 checks on 2026-12-28 and authorized publication only to `mejomba_dev`.** Tested implementation `72c94ac711b8542f6d1dbaf6a5120d315b919778` descends directly from `7fc30d936fcc564b89b7bd24ca8935ca17a5c37d`, preserved as `backup/pre-quotation-to-safe-factor-7fc30d93`. The publication follow-up changes this document only. Earlier HOTFIX-001 acceptance and deferred findings below remain historical records.

### Accepted evidence

The owner ran verification in the isolated lab. Codex inspected the three logs below without repeating any runtime checks. The revision attribution comes from the owner handoff.

| Evidence | Outcome |
| --- | --- |
| `/tmp/hf001lab/quotation-django-cjemFc` | Clean Django suite 234/234 passed. Creation and teardown of test_portal_test logged. Six system check issues reported. |
| `/tmp/hf001lab/navigation-oKp6TT` | Authenticated runtime check and 13/13 integrated Chrome groups passed, including authorization denials, failed import recovery and ten save/reload flows. |
| `/tmp/hf001lab/navigation-final-orm.log` | 10/10 ORM checks passed for synthetic drafts 43–52 in portal_test. |
| Owner report | JavaScript 5/5, Chrome component 1/1 and manual MAN-01–MAN-07 7/7 passed. |

Drafts 43–50 cover manual selection flows. The Quotation detail Create Factor button for 8301 produced draft 51. The list plus action for 8302 produced draft 52. Both opened `/factor/view/safe/?q_id=<id>` in a new tab. Opening the form imports the authorized source without creating a Factor or reserving inventory. Explicit Save Draft persists the selected link and imported or edited values.

The browser log still reports null `classList` access, `dueDate.flatpickr is not a function` and `module is not defined`. These known errors did not block the accepted scenarios. Their wider impact remains unverified. Production behavior, live Sepidar connectivity and cold-cache ERP interoperability remain unverified. No production rollout is authorized.

The detail action, hidden fallback and datatable plus used legacy creation. Changing the links alone would miss the safe form's Select2 quotation control. The older q_id helper expects an input and the payment editor previously fetched just the terms. Both links now open the same safe create URL in a new tab. Existing Factor links, list configuration, queries, legacy routes and deferred AUD findings remain unchanged.

On fresh GET, SafeFactorView requires an editable quotation field and a single canonical positive ID in the existing quotation access scope. Mixed legacy parameters are rejected. After Select2 initialization the form calls the existing HOTFIX-001 handler once. The payment editor uses its normal event instead of making another request. The form stays inert until supply fragments load. Only then is the initial quotation linked. A failed navigation import alerts and returns to blank creation, discarding unsaved edits. A draft POST on this URL checks the original and selected quotation, allowing authorized replacements. Bound forms do not auto-import. No new fields, financial rules, migrations, seeds, dependencies, workers or builds. Serve the changed payment script with the templates. Roll back together to the backup revision in isolation, preserving all drafts and source records.

### Owner verification in the existing isolated lab

Use Bash in one session with exclusive access to hf001fix. Stop on any mismatch, failure, skip, unexpected DB prompt or absent prerequisite. Preserve prior evidence and drafts. No production, port 1000, external ERP, reseeding or concurrent tests. Require existing 8101–8103, 8201–8203 and 8301–8303 fixtures. Record the current web mount and media before changing the isolated web service. The existing portal wrapper supplies isolated Sepidar settings. Both wrappers need a final Compose override because their default source is the previous worktree.

```bash
set -euo pipefail
cd /tmp/hf-quotation-safe
l=/tmp/hf001lab
test "$(git branch --show-current)" = hotfix/quotation-to-safe-factor
test "$(git rev-parse HEAD^)" = 7fc30d936fcc564b89b7bd24ca8935ca17a5c37d
test -z "$(git status --porcelain)"
git rev-parse HEAD
test -x "$l/dc" && test -x "$l/portal" || exit 1
test "$(stat -c %a "$l/credentials.json")" = 600
test -d "$l/node_modules/playwright-core"
test -x /usr/bin/google-chrome
"$l/portal" ps
test "$(docker port hf001fix-nginx-1 8000/tcp)" = 127.0.0.1:11001
test "$(docker network inspect hf001fix_live --format '{{.Internal}}')" = true
for svc in web db redis nginx; do
  cid=$("$l/portal" ps -q "$svc")
  test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$cid")" = hf001fix
  docker inspect -f '{{.Name}} {{.State.Status}} {{range .Mounts}}{{.Source}} -> {{.Destination}} {{end}}{{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{end}}' "$cid"
done
```

Require running services, healthy DB and Redis, private hf001fix_postgres_data, only hf001fix_live for web/db/redis and only the lab frontend additionally for nginx. Confirm the lab can be temporarily repointed and compare HEAD with the handoff. Keep the override path for repeat commands.

```bash
override=$(mktemp "$l/quotation-XXXXXX.yml")
media=$(mktemp -d "$l/media-XXXXXX")
printf 'services:\n  web:\n    volumes:\n      - %s:/app\n      - %s:/app/media\n' "$PWD" "$media" > "$override"
echo "$override"
nav() { "$l/portal" -f "$override" "$@"; }
runweb() { "$l/dc" -f "$override" run --rm --no-deps --pull never -T web python manage.py "$@"; }
guard="from django.db import connection as c; assert (c.vendor,c.settings_dict['HOST'],c.settings_dict['NAME'],c.creation._get_test_db_name())==('postgresql','db','portal_test','test_portal_test') and c.settings_dict['TEST'].get('MIGRATE', True)"
runweb shell -c "$guard"
dbread() { nav exec -T db psql -X -v ON_ERROR_STOP=1 -U portal_test -d portal_test -Atc "$1"; }
test "$(dbread 'SELECT current_database()')" = portal_test
absent() { test "$(dbread "SELECT count(*) FROM pg_database WHERE datname='test_portal_test'")" = 0; }
absent
runweb test factor micmod_base payment inquiry order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm -v 2
absent
node --test factor/tests_js/*.cjs inquiry/tests_js/*.cjs tools/test_trade_payment_calendar.js
python3 factor/browser_hotfix_001.py
```

Expect 234 clean Django tests including 25 in factor.test_hotfix_001 (six new), five JavaScript checks and one Chrome component check. The Django context tests isolate form construction. Verify actual GET behavior below. Optional targeted diagnosis only with `absent && runweb test factor.test_hotfix_001 -v 2 && absent`.

```bash
nav up -d --no-deps --no-build --pull never --force-recreate web
nav restart nginx
for f in factor/views.py factor/templates/factor/safe_factor_create.html factor/static/factor/js/sale_conditions.js micmod_base/views.py micmod_base/templates/micmod-base/quotation/view.html factor/templates/factor/partial/sale_conditions_editor.html; do
  nav exec -T web cat "/app/$f" | cmp - "$f"
done
webmanage() { nav exec -T web python manage.py "$@"; }
webmanage shell -c "$guard; from django.db import connections; s=connections['sepidar'].settings_dict; assert (s['HOST'],s['NAME'])==('db','hf001_stock')"
webmanage migrate --check
curl --retry 10 --retry-connrefused --retry-delay 2 -fsS -o /dev/null http://127.0.0.1:11001/account/login/
portal_check() { NODE_PATH="$l/node_modules" HF001_CREDENTIALS="$l/credentials.json" node factor/browser_hotfix_001_portal.cjs "$@"; }
counts="from factor.models import Factor, FactorItem, FactorItemSupplyLocation; print([m.objects.count() for m in (Factor,FactorItem,FactorItemSupplyLocation)])"
before=$(webmanage shell -c "$counts" | tail -1)
portal_check --verify-runtime
after=$(webmanage shell -c "$counts" | tail -1)
test "$before" = "$after"
log=$(mktemp "$l/navigation-XXXXXX")
portal_check | tee "$log"
test "$(grep -c '^PASS ' "$log")" = 13
ids=$(sed -nE 's|^PASS quotation navigation [0-9]+ /factor/view/safe/([0-9]+)/$|\1|p' "$log" | paste -sd, -)
nav exec -T -e NAV_IDS="$ids" web python manage.py shell -c "
import os
from factor.models import Factor
ids = list(map(int, os.environ['NAV_IDS'].split(',')))
assert len(ids) == len(set(ids)) == 2
for pk, q, tax, total in zip(ids, [8301,8302], [510,0], [5610,5640]):
    f = Factor.objects.get(pk=pk, q_id=q, creator_user__username='hf001sales')
    assert f.payment[-2:] == (tax,total)
    assert (f.is_official,f.description,f.payment_method) == (f.q.is_official,f.q.description,f.q.payment_method)
    assert f.factoritem_set.get().qi_id == f.q.quotation.get().pk
    print('PASS navigation draft', pk)"
```

Require authenticated HTML, actual versioned payment script, default, JSON and 8301 import with unchanged counts before the full run. Expect 13 integrated groups including the previous ten, two real link popups and a rejection group with one deliberate supply abort. Ten new drafts total. The driver opens Select2 only when closed after cancellation. Check both new ORM passes and use the existing [FIX-03 saved row checks](HOTFIX-001-FIX-03.md#5-additive-pricing-samples-integrated-suite-and-saved-rows) for the eight selection IDs from this log, starting at the selection ID extraction only. Do not repeat fixtures or browser commands. Record revision, counts, new IDs, unexpected console errors and manual results separately.

### Manual acceptance matrix

Use http://127.0.0.1:11001/account/login/ as hf001sales (sales_user, quotation view, Factor and item add/change/view with cp_factor_sales and cp_factor_item_sales). Use hf001denied in private browsing. Use the same host for each path. Keep tax adjustments and additions zero.

1. On /micmod_base/quotation/view/8301 click Create Factor beside the return link. Expect a new tab at /factor/view/safe/?q_id=8301, one GET to /factor/prefactor/8301/json/, no draft POST or advance. Check selected ID, customer 77001, Rial, sale type 53, Cash, HF02 Alpha and checked Type 1. Check HF02-A, 3 × 2000, unit discount 100, document 10%, supply choices, tax 510 and footer 5610. Expand terms for 2244 and 3366 due 2027-02-01.
2. On /micmod_base/quotations/list?q=sales_user check search, filters, pagination, other actions and existing Factor links. Click the unchanged plus in row 8302. Expect /factor/view/safe/?q_id=8302 in a new tab with one corresponding JSON GET, same customer/currency/sale type, Three Months, HF02 Beta, unchecked, HF02-B, 4 × 1500, 60 and 2%, tax 0, total 5640, terms 1692 and 3948 due 2027-02-02. Repeat both paths for the opposite ID. Check RTL and narrow layout with no clipped controls.
3. On 8301 edit description, choose 8302 and cancel before replacement. Verify all edits and 8301 remain. Retry, confirm both prompts, then return to 8301. Replace with 8303 to verify blank pricing and description, unchecked, HF02-C, 5 × 800, 20 and 5%, total 3700. Check no stale rows or terms. Save Draft explicitly after a confirmed replacement. Refresh /factor/view/safe/<new-id>/ and verify the replacement and schedule. Never advance, allocate or submit to Sepidar.
4. Open /factor/view/safe/ without parameters. Expect blank quotation and Two Months. Confirm manual selection works. As sales use q_id=invalid, 999999999 and 8103 on the creation URL. Require 404 without details. As hf001denied require 403 for creation with 8301. A blocked supply request must alert and return to blank creation. Any duplicate import, stale link, unexpected write or permission disclosure blocks acceptance.

## Final owner acceptance | 2026-12-28

**Accepted by the owner. Publication, main integration and production deployment remain pending separate approval.** This record supersedes the earlier pending gates and release recommendations below. The original implementation, test-only correction and test history remain available. No successful test was rerun for documentation.

| Tested tree | Preserved local reference | Base |
| --- | --- | --- |
| Development `023fd64693733daffb2e49d46e62a503afe5cbaf` | `backup/hf001-accepted-dev-023fd646` | `a29043257b93d84afe45676f36166bd3a1b64b92` |
| Production RC `86e7e945696ced81a398e854373666dd09a0e7b5` | `backup/hf001-accepted-rc-86e7e945` | `0852bae51958cc3cf474658c61e899e946441dc1` |

Local mejomba_dev fast-forwarded to the development candidate. The separate release/hotfix-001-0852bae5 branch carries six equivalent patches over all 37 production-specific commits. Warehouse reservation and production rendering changes remain intact. Each publication tip adds only HOTFIX documentation to its respective tested parent. Record the full tip separately with `git rev-parse` before publication.

### Approved runtime delta

- `factor/views.py` scopes prefactor_json to the existing quotation access queryset before returning any payload. It includes the Boolean is_official and the stored payment_method code or a blank string.
- `factor/templates/factor/safe_factor_create.html` confirms replacement before the quotation ID changes, scopes simple assignments to the Factor form, updates the writable description and enabled pricing select, sets checkbox checked state and invokes the existing calculator after import and manual Type 1 changes. The independent payment confirmation, editable overrides, no-quotation default, saved documents and legacy routes retain their existing rules.

### Evidence and verification corrections

The following private lab evidence was inspected under /tmp/hf001lab. Only sanitized outcomes are recorded here. These are owner executions under PH1B-UX-04.

| Evidence | Result |
| --- | --- |
| fix03-final-django-xB89tK | Development Django 228/228 OK, test_portal_test teardown logged |
| production-rc-django-mFW5tG | RC Django 33/33 OK including 19 hotfix and 14 warehouse tests, teardown logged |
| final-browser-c1gjFu7O/browser.log | Authenticated HTML, loaded handler, default and JSON verified. Integrated Chrome 10/10 including both access denials and eight save/reload scenarios |
| final-browser-c1gjFu7O/orm.log | All eight saved synthetic drafts 25 through 32 passed ORM assertions |
| final-browser-c1gjFu7O/test-only.diff | External script used the RC template path and opened Select2 only when aria-expanded was false. Existing scenarios and assertions retained |

**Owner-reported separately.** Development JavaScript 5/5, Chrome component passed and manual acceptance approved. RC JavaScript 5/5, Chrome component 1/1 and manual Select2 5/5 passed. The owner explicitly approved the RC on 2026-12-28. These results belong to the tested revisions above. Draft IDs are lab-only.

1. FIX-02 served an older cached template. Restarting the isolated web process resolved it. Verify the running JSON and authenticated inline JavaScript as well as the mounted files.
2. FIX-03's invalid-choice test originally passed a plain dictionary without getlist. Development 023fd646 and RC 86e7e945 use RequestFactory POST data with the same invalid choice and assertion.
3. For RC verification use the private portal wrapper with the verified RC source override for both test and web operations. The dc wrapper alone omitted the isolated Sepidar settings. Check the project, /app mount, portal_settings, db/portal_test, test_portal_test and hf001_stock before use.
4. Production's unified stock reader requires a shared snapshot. The isolated lab had no real ERP access. A temporary synthetic empty Redis snapshot allowed the lab workflow. Never inject this into production. Live Sepidar, cold-cache interoperability and live reservation writes were outside this evidence.
5. The tracked browser driver could close an already-open dropdown after cancellation. Manual acceptance confirmed application behavior. The final run used the external state-aware driver described above. No tracked script or running application was changed. The browser log still records the known classList and dueDate.flatpickr errors.

### Deferred AUD findings and HOTFIX-002

The [original audit](HOTFIX-001-FIX-03.md#separate-findings-unchanged) retains its severity and scope. No deferred issue was fixed in this release.

- **High — authorization.** Unscoped quotation selector and direct initialization, inconsistent customer/currency aliases and submitted quotation relationship validation review. Detail endpoint protection does not certify these other paths.
- **High — replacement consistency.** Out-of-order responses and failed loads may leave selected ID and imported values inconsistent.
- **Medium — incomplete sources.** Missing customer, currency or product relationships may fail serialization.
- **Medium — pricing presentation.** The list may show source pricing despite a saved Factor override.
- **Business decisions pending.** Official adjustment, delivery timing, exchange rate, request links, extra charges and differences between quotation and Factor calculations. Retain the historical nullable total_price and console findings separately.
- **HOTFIX-002 deferred.** Safe drafts without legacy order links can fail on the legacy route. Use the safe detail URL.

## Publication, deployment and recovery

Owner-only procedure, not executed. Recheck authenticated account, repository, both remote bases and absence of an unexpected release ref. Confirm both parent SHAs, clean trees, only HOTFIX documentation changes and no whitespace errors. Publish mejomba_dev and the isolated release branch by normal non-force pushes. Only release/hotfix-001-0852bae5 may be proposed for main. Recheck the PR head, base and required approvals immediately before integration. Stop on drift. Verify the resulting main tree equals the approved release tree before delivery.

Use the [existing production preflight](scheduling/PROD-FORECAST-READY-08.md#read-only-production-preflight) and [source and image checks](scheduling/PROD-FORECAST-READY-06.md#3--verify-production-image-and-source) with the actual production Compose options. Only web delivery applies here. No scheduling activation, worker changes, migration, seed, dependency, build or image pull.

1. Confirm the deployed SHA is the protected production base, a clean source, correct mounts and matching image IDs for every serving replica. Record the current source, image digests, static assets and service definitions privately. Quiesce traffic and verify restorable database and media backups with checksums.
2. Mount the approved main revision through the existing delivery path. Verify the exact tree and both changed runtime files. Recreate only active affected web services using the same images and `up -d --no-deps --no-build --pull never --force-recreate`. Confirm image IDs and served sources again. Run Django check and inspect the migration plan. Stop on unexpected changes.
3. On the real origin sign in at /account/login/ as authorized sales. Open /factor/view/safe/ in a fresh session. Inspect the authenticated HTML and active PF mapping, replacement handler and form-scoped setter. Compare /factor/prefactor/<authorized-id>/json/ with the source. Use approved existing official and non-official quotations with distinct text and pricing codes. Check Type 1, description, pricing, items, terms, tax and total. Cancel then confirm a switch. Verify manual editability and a previously saved safe detail without saving. Confirm a known out-of-scope detail returns 404. No production draft, allocation, workflow advance or ERP submission.
4. Check /extra_data/item/list/ and the Factor supply panel for the same SKU and warehouse, including existing reservations and another SKU. Verify normal free quantities and isolation. Observe a successful real Sepidar refresh through existing telemetry after normal snapshot expiry (120 seconds). A cache hit alone is insufficient. A refresh can update stock summaries. Do not flush, prime or fabricate production cache entries. Keep live ERP verification pending until observed.
5. On mismatched code or image, failed authorization, incorrect inheritance, supply regression or ERP failure, hold traffic and restore the previous source and assets through the same delivery path. Use `backup/pre-hf001-production-0852bae5` as the immutable revision reference. Recreate the same web services with prior images, verify SHA, mounts and health, then repeat baseline checks. The old source lacks the new quotation detail guard. Keep that exposure restricted pending security review. Preserve records and volumes. No database reversal.

## Historical implementation ledger

## Development log | HOTFIX-001-FIX-03 | 2026-12-27

See the [FIX-03 audit and historical execution runbook](HOTFIX-001-FIX-03.md). GitHub mejomba and live origin/mejomba_dev a29043257b93d84afe45676f36166bd3a1b64b92 verified. The local backup `backup/pre-hotfix-001-fix-03-fe9174f8` matches fe9174f8a9b2756cc9a6b3c4b0bcee8517a0d904.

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

## Historical FIX-01 release and rollback

No migration, production seed, worker, dependency or frontend build is required. Playwright is a lab-only tool. After owner acceptance, recheck the remote head and review the entire range from a2904325 including the access correction. Retest any changed baseline. Integration into mejomba_dev requires explicit authorization. Do not ship the original branch, cherry-pick alone or the scheduling branch. Main and production remain separate owner decisions. If rollback is authorized, restore the previous application and template together, retaining document scope protection. No data reversal or volume deletion.

## Historical FIX-01 revision ledger

Verified application, scope guard, browser regression and acceptance evidence commit 2c486bee5ec7e988025cf960955a175d40b269ee follows the corrected cherry-pick d1fd62baf9e2719974b90ceb0e02919b852763af. The final ledger commit changes this document only. Identify the active checkout with `git -C /tmp/hf001fix rev-parse HEAD`. The branch must include both application commits. No push, merge, production deployment or owner acceptance has occurred.

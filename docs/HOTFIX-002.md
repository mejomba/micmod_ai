# HOTFIX-002 | Safe market order quantity reduction

## Development log and gates

2026-12-28. Stage A prepared locally on `hotfix/002-market-order-quantity` from `770df61aa6764a7740464b2fa7d290e21c894583`. Recovery reference `backup/pre-hotfix-002-770df61a`. HOTFIX-002 now refers to market orders. The 270 accepted navigation checks concern that development baseline. The earlier legacy routing issue in [HOTFIX-001](HOTFIX-001.md) remains deferred.

## Stage B | 2026-12-29 | local implementation, owner verification pending

**Stage A acceptance update.** The owner subsequently reported successful personal browser testing of published `240ec3a50cb679540b8a90418f26a5eb6fb08d3e` with no unexpected behavior. This supersedes the earlier pending browser status. The owner did not supply individual manual case results or independent evidence of a live Sepidar transaction. The real interoperability exception remains. Separately, inspected summaries under `/tmp/hf001lab/hf002-wDg6Sc/full-regression-jZkR6N/` show 276 Django tests OK with test DB teardown (including the corrected warehouse routing check), five JS passes and one Chrome component pass. The tested Stage A application is unchanged between `72e63bcc` and publication.

**B technical, concurrency and manual verification NOT RUN — OWNER EXECUTION REQUIRED.** Parent and recovery reference `backup/pre-hf002-b-240ec3a5` both point to the published Stage A SHA above. Local and remote `mejomba_dev` match `770df61aa6764a7740464b2fa7d290e21c894583`. Stage C, publication, integration and deployment remain blocked.

### Scope and safety

- `factor/services/supply.py` is the only application change. Previously `_adjust_quantity` always sent positive reductions to `_shrink_sl`, which returns capacity but never adjusts the market order. The new eligible branch assigns the exact requested positive quantity to the existing order and location. The existing model saves, order number, IDs, timestamps and ChangeLog path are retained. The actor is passed to the audit mechanism. OrderBazar has no persisted version column on this baseline. Its existing save hook is unchanged.
- The Safe Factor view keeps its form, workflow (item synchronization only below state index 2) and edit gates. Require the existing sales item edit permission, an accessible active Safe Factor, no cancellation or Sepidar ID, a matching live item and a direct, unsent allocation. A stale cached Factor cannot authorize a reduction after Sepidar submission. The FactorItem quantity remains the validation ceiling and never sets the market quantity.
- Require exact full coverage by the one reservation. Any other claim, even a zero, deleted or detached transfer trace, blocks the order change. Reject original-source, warehouse or receipt evidence on the row. Protect matching historical market origins including ambiguous source types. Explicit foreign and warehouse source IDs occupy separate namespaces. Transfers sometimes leave a zero source and no parent pointer. Hard-deleted history cannot be reconstructed. The evidence check queries historical source IDs on each candidate reduction. Its cost on a large table has not been measured.
- Protect cancelled, deleted, completed, received, warehouse-coded, supplier-assigned, workflow-linked and payment-linked orders. Treat a null or nonempty invoice list, nonzero purchased quantity or any attempt except an invoice-free `rejected` or `confirmed_absent` as protected. This includes sending, unknown and successful attempts with missing local links. Where permitted the normal reservation-only path remains in force. Growth, release, cancellation, deletion, transfers, warehouse operations, foreign and legacy orders use the original code.
- Within `sync_factor_item` the existing atomic block locks the line and market orders in ascending market PK order before `_index_current` reads their state. The conditional path rechecks the persisted Factor and locks the matching allocation before either save. Stage A locks that same order before committing sending. If sending wins, reduction preserves the order. If reduction wins, a waiting purchase must reject its stale signed snapshot, even for an amount that still fits. Errors roll back both quantities and their logs. These guarantees depend on PostgreSQL READ COMMITTED, Stage A session requirements and cooperating writers. They cannot cover untracked external submissions or direct database edits.
- `factor/test_market_reduction.py` adds 24 PostgreSQL tests. `tools/hf002b_lab.py` adds guarded synthetic data and direct ORM checks. `docs/HOTFIX-002.md` records this increment. No changes to either purchase workflow, schema, Stage A migration 0152, API, UI, dependencies, workers or build. No historical repair.

| B regression group | Checks | Expected evidence |
| --- | ---: | --- |
| Exclusive, repeated, unchanged, line quantity and validation | 2 | Same identities, 1000 → 500 → 250.25, audit actor, stable timestamp on no-op |
| Shared, same seller, contradictory claims, free capacity and growth | 4 | Existing capacity and competing allocations preserved |
| Partial purchase, protected fields, payment/deleted claim, item/Factor mismatch | 4 | No order reduction |
| Historical sources, transfers, return notification, detached child | 3 | Source quantities, history and notifications preserved |
| Unknown/confirmed absence, rejection, success with lost links | 3 | Only definitive non-purchases unblock |
| Rollback, full release, cancellation/deletion, legacy/foreign/warehouse, access and Sepidar | 6 | Existing behavior and transaction boundaries |
| Two independent PostgreSQL purchase races | 2 | Committed sending protects the order. `pg_blocking_pids` shows the stale purchaser waiting on the other connection |

### B owner runbook

Use the following blocks in order in one dedicated Bash shell. Do not run the archived A setup or seed commands. Require exclusive use of the existing synthetic lab, no pending jobs or submissions, and no other test process. Compare HEAD with the handoff SHA before continuing. Stop at any mismatch, operational data, failing command, skip, unexpected count, recreation prompt or missing dependency. Preserve all logs and volumes. No live ERP, purchase submission, warehouse receipt or port 1000 operation is required.

<!-- B-preflight -->
```bash
set -euo pipefail
umask 077
cd /tmp/hf002-market
a=240ec3a50cb679540b8a90418f26a5eb6fb08d3e
test "$(git branch --show-current)" = hotfix/002-market-order-quantity
test "$(git rev-parse HEAD^)" = "$a"
test "$(git rev-parse backup/pre-hf002-b-240ec3a5)" = "$a"
test -z "$(git status --porcelain)"
git diff --exit-code "$a" HEAD -- . ':(exclude)docs/HOTFIX-002.md' ':(exclude)factor/services/supply.py' ':(exclude)factor/test_market_reduction.py' ':(exclude)tools/hf002b_lab.py'
git rev-parse HEAD
l=/tmp/hf001lab
prior="$l/hf002-wDg6Sc"
test -x "$l/portal" && test -r "$prior/source.yml" || exit 1
test -d "$prior/media"
test -d "$l/node_modules/playwright-core"
test -x /usr/bin/google-chrome
test "$(stat -c %a "$l/credentials.json")" = 600
lab=$(mktemp -d "$prior/stage-b-XXXXXXXX")
echo "$lab"
git rev-parse HEAD > "$lab/revision"
hf002_compose() { "$l/portal" -f "$prior/source.yml" "$@"; }
hf002_manage() { hf002_compose exec -T web python manage.py "$@"; }
hf002_compose ps
test "$(docker network inspect hf001fix_live -f '{{.Internal}}')" = true
for svc in web db redis nginx; do
  cid=$(hf002_compose ps -q "$svc")
  test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$cid")" = hf001fix
  test "$(docker inspect -f '{{.State.Running}}' "$cid")" = true
  if [ "$svc" != nginx ]; then
    test "$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{end}}' "$cid")" = hf001fix_live
    test -z "$(docker port "$cid")"
  else
    test "$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{println $k}}{{end}}' "$cid" | sed '/^$/d' | sort)" = "$(printf 'hf001fix_frontend\nhf001fix_live')"
  fi
  if [ "$svc" = db ] || [ "$svc" = redis ]; then
    test "$(docker inspect -f '{{.State.Health.Status}}' "$cid")" = healthy
  fi
done
test "$(docker port "$(hf002_compose ps -q nginx)")" = '8000/tcp -> 127.0.0.1:11001'
test "$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql"}}{{.Name}}{{end}}{{end}}' "$(hf002_compose ps -q db)")" = hf001fix_postgres_data
wid=$(hf002_compose ps -q web)
mounts=$(docker inspect -f '{{range .Mounts}}{{println .Source .Destination .RW}}{{end}}' "$wid")
printf '%s\n' "$mounts" | tee "$lab/mounts"
test "$(wc -l < "$lab/mounts")" -eq 3
grep -Fx "$PWD /app false" "$lab/mounts"
grep -Fx "$prior/media /app/media true" "$lab/mounts"
grep -Fx "$l/portal_settings.py /lab/portal_settings.py false" "$lab/mounts"
docker inspect -f '{{json .Config.Cmd}}' "$wid" | grep -F 'from tools.hf002_lab import serve; serve()'
files='factor/services/supply.py factor/test_market_reduction.py tools/hf002b_lab.py tools/hf002_lab.py order/models.py order/market_purchase.py order/views.py order/test_market_purchase.py'
sha256sum $files > "$lab/source.sha"
hf002_compose exec -T web sha256sum $files | cmp - "$lab/source.sha"
hf002_compose exec -T web sh -ec 'test "$DJANGO_SETTINGS_MODULE" = portal_settings; test "$PG_HOST" = db; test "$PG_NAME" = portal_test; test "$SHOP_DB" = portal_test; test "$SEPIDAR_CUSTOM_API_HOST:$SEPIDAR_CUSTOM_API_PORT" = 127.0.0.1:9'
hf002_manage shell -c 'from tools.hf002_lab import guard; guard()'
hf002_dbread() { hf002_compose exec -T db psql -X -v ON_ERROR_STOP=1 -U portal_test -d portal_test -Atc "$1"; }
test "$(hf002_dbread 'SELECT current_database()')" = portal_test
hf002_test_db_absent() { test "$(hf002_dbread "SELECT count(*) FROM pg_database WHERE datname='test_portal_test'")" = 0; }
hf002_test_db_absent
hf002_manage migrate --check
```

Require only the expected three web mounts, internal app services, synthetic stock database `db/hf001_stock` and migrations enabled. The last check reads the migration plan only. Missing Stage A installation is a stop condition. No Stage B migration exists. Use the complete clean run for acceptance. The optional focused run is for diagnosis only. Do not rerun it after a successful complete run.

<!-- B-tests -->
```bash
hf002_clean_suite() {
  local label=$1 count=$2
  shift 2
  hf002_test_db_absent
  test ! -e "$lab/$label.log"
  hf002_manage test "$@" -v 2 2>&1 | tee "$lab/$label.log"
  grep -E "^Ran $count tests? in " "$lab/$label.log"
  grep -Fx OK "$lab/$label.log"
  hf002_test_db_absent
}
# Optional instead of the full run during diagnosis
# hf002_clean_suite focused 24 factor.test_market_reduction
hf002_clean_suite django 300 order.test_market_purchase order.test_inherited_migration_drift factor micmod_base payment inquiry order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm api.supply_tracking.tests.test_services
node --test factor/tests_js/*.cjs inquiry/tests_js/*.cjs tools/test_trade_payment_calendar.js 2>&1 | tee "$lab/javascript.log"
python3 factor/browser_hotfix_001.py 2>&1 | tee "$lab/chrome.log"
```

Require 300 Django passes (276 A including legacy, migration round trip, supply, HOTFIX-001 and navigation, plus 24 B), 5 JS and 1 Chrome component. All must have zero failures, errors and skips. The isolated test DB must be destroyed. Record actual counts. No `--keepdb` for acceptance.

Refresh only the existing isolated web process after the technical gate. Verify source, process start, simulator log and authenticated template delivery separately. The browser runtime check covers navigation. The persisted reduction below proves which backend behavior actually ran.

<!-- B-portal -->
```bash
test "$(git rev-parse HEAD)" = "$(cat "$lab/revision")"
test -z "$(git status --porcelain)"
hf002_compose restart web
test "$(hf002_compose ps -q web)" = "$wid"
started=$(docker inspect -f '{{.State.StartedAt}}' "$wid")
curl --retry 15 --retry-connrefused --retry-delay 2 -fsS -o /dev/null http://127.0.0.1:11001/account/login/
docker logs --since "$started" "$wid" 2>&1 | grep -F 'HF002 SIMULATION ONLY - legacy and coordinated'
hf002_compose exec -T web sha256sum $files | cmp - "$lab/source.sha"
hf002_manage shell -c 'from tools.hf002_lab import guard; guard()'
hf002_browser() { NODE_PATH="$l/node_modules" HF001_CREDENTIALS="$l/credentials.json" node factor/browser_hotfix_001_portal.cjs "$@"; }
hf002_browser --verify-runtime 2>&1 | tee "$lab/runtime.log"
hf002_browser 2>&1 | tee "$lab/navigation.log"
test "$(grep -c '^PASS ' "$lab/navigation.log")" = 13
hf002_compose exec web python manage.py shell -c 'from tools.hf002b_lab import prepare; prepare()'
hf002_check() {
  [[ $1 =~ ^840[1-5]$ && $2 =~ ^[0-9]+$ && $3 =~ ^[0-9]+$ && ${4:-1200} =~ ^[0-9]+$ ]] || return 1
  hf002_manage shell -c "from tools.hf002b_lab import check; check($1, $2, $3, ${4:-1200})" | tee -a "$lab/manual.log"
}
```

The integrated run expects 13 groups and ten new synthetic drafts. Record their IDs separately. The one-time helper requires the original synthetic sales and denied accounts and quotation 8301. It inserts only new B records and prompts privately for two distinct passwords. A collision stops preparation. Never reset, replace or replay prior fixtures. On resumption use the recorded IDs and credentials and omit completed operations.

### Stage B manual acceptance and direct ORM checks

No new UI. Login at http://127.0.0.1:11001/account/login/ in separate sessions. Use `hf001sales` for Safe Factor edits, `hf002bbuyer` (bazar_user) to inspect the new market table, `hf002badmin` (active superuser) for independent read-only confirmation and `hf001denied` for the negative check. Never click a purchase, receipt, cancellation, Next or Sepidar action. Stop if simulation is missing. For every draft check the item row, supply summary, market checkbox and adjacent quantity, tag, status, calculated totals and Save Draft. Confirm unchanged RTL layout, keyboard access, narrow-screen usability, search and pagination. Keep order IDs from the helper. Record the `IDENTITY` lines (quotation, Factor, item, location, order and number) and compare before and after each edit. Any unexpected ID or quantity change fails acceptance. Use the printed order PK in the table (the ID column).

1. **MAN-01** Open http://127.0.0.1:11001/factor/view/safe/?q_id=8401 as sales. Require customer 77001, Cash, unofficial, HF002-B-8401, HF02-A (778201), 1200 units at 1000 with zero discounts. Click the row supply summary and choose New Market Order, quantity 1000. Save Draft once. Record the resulting `/factor/view/safe/<id>/` URL. Run `hf002_check 8401 1000 1000`. As buyer locate the printed order ID in http://127.0.0.1:11001/order/new_bazar/buy_factor/view/ and check quantity 1000 and the linked Factor ID.
2. **MAN-02** On that saved draft keep line quantity 1200. Change the already selected market source to 500. Leave the checkbox checked. Save Draft. Expect 500 supplied, 700 short, unchanged financial totals. Run `hf002_check 8401 500 500`.
3. **MAN-03** Refresh the buyer table. Expect the same order ID and Factor link, quantity 500, no purchased units. As admin inspect the same row. The ORM check also requires the sales actor's 1000 → 500 audit entry.
4. **MAN-04** Reload both pages, save the unchanged draft once, repeat `hf002_check 8401 500 500`. Expect identical IDs, order number and quantities. Compare the identity log below.
5. **MAN-05** Open http://127.0.0.1:11001/factor/view/safe/?q_id=8402 and then http://127.0.0.1:11001/factor/view/safe/?q_id=8403. Save separate drafts selecting the **existing** HF002-B-shared source at 800 and 200 respectively. Run `hf002_check 8402 800 1000` and `hf002_check 8403 200 1000`. Reduce the first to 500 and save. Require `hf002_check 8402 500 1000` and `hf002_check 8403 200 1000`. Both must show the same order PK.
6. **MAN-06** At http://127.0.0.1:11001/factor/view/safe/?q_id=8404 choose HF002-B-free at 800. Save, run `hf002_check 8404 800 1000`, reduce to 500, save and run `hf002_check 8404 500 1000`. Capacity remains 1000.
7. **MAN-07** At http://127.0.0.1:11001/factor/view/safe/?q_id=8405 choose HF002-B-paid at 1000. Save and run `hf002_check 8405 1000 1000`. Reduce to 500 and require `hf002_check 8405 500 1000`. Synthetic purchased units stay 200 and invoice links stay intact. HF002-B-received must be absent from the Factor market choices. Each check verifies its unchanged quantity and lack of claims. The protected-row tests exercise existing allocations directly.
8. **MAN-08** Change only 8401's saved FactorItem quantity to 1100, verify the existing 500 selection before saving and run `hf002_check 8401 500 500 1100`. No change to either supply quantity.
9. **MAN-09** Check existing warehouse options against available synthetic stock. Foreign supply is hidden in the current template. Do not unhide it or force a warehouse operation. Require `test_same_key_legacy_foreign_and_warehouse` to pass with warehouse location/reserve 100/100, foreign location/order 100/200 and legacy order 400.
10. **MAN-10** As sales open http://127.0.0.1:11001/factor/view/safe/ with no source. Check normal defaults. Use the detail button at http://127.0.0.1:11001/micmod_base/quotation/view/8301 and the 8302 plus at http://127.0.0.1:11001/micmod_base/quotations/list?q=sales_user. Require one new tab per action, matching quotation and supply controls, official/Cash/Alpha/5610 and unofficial/Three Months/Beta/5640 respectively, with no automatic save. As denied user require 403 on blank creation and 8401 navigation. Verify no new market purchase attempts for these samples.

```bash
awk '/^IDENTITY / {key=$2; if (key in seen && seen[key]!=$0) exit 1; seen[key]=$0} END {if (length(seen)!=5) exit 1}' "$lab/manual.log"
git status --short --branch
```

Record PASS/FAIL/BLOCKED for each case, revision, environments, IDs, counts, errors and sanitized evidence. Any failure blocks C. For lab recovery stop edits, preserve all attempts, drafts, evidence and media, and use the verified Stage A recovery reference in an isolated checkout with the same database guards. Recheck mounts and restart only the isolated web process after owner approval. Reverting code cannot restore business quantities. Never reverse 0152 or rewrite saved records. No release before complete A/B/C acceptance.

### Conditional Stage A acceptance for owner testing | 2026-12-29

The owner reported **276 Django, 5 JavaScript and 1 Chrome component checks passed** on `72e63bccf12e2756fda8f3fe336c548cd6559206` (282 total). This supersedes the pending automated status and the earlier test error below. No tests were rerun for publication. The local recovery reference is `backup/pre-hf002-a-publication-72e63bcc`. Only this document changes for publication.

The owner conditionally accepted Stage A with an exception for manual Sepidar interoperability because the development environment cannot adequately verify the real connection. **Manual portal checks COMP-01–03 and A-MAN-01–07 remain outstanding. Real Sepidar interoperability remains unverified.** Simulated responses do not establish live authentication, invoice recording or refusal semantics. Record sanitized observations and attempt and document IDs for outstanding checks.

The owner authorized publication of `hotfix/002-market-order-quantity` only for personal testing. No integration, deployment, production migration or live purchase is authorized. At A publication, B and C had not started and the 1000 → 500 order reduction was still unimplemented.

### Mandatory compatibility gate | 2026-12-28

Compared Stage A `65a095c132e0e3b9d0d24a7ac8e8fca38db52b66` against the development baseline above. Static inspection identified no change to legacy submission behavior. This increment changes only `order/test_market_purchase.py`, `tools/hf002_lab.py` and this document.

**Owner PostgreSQL run on `9d5d7465ab3e8a36ace6bf3ee7d1a0af8696d5c9`** (backup `backup/pre-hf002-a-render-9d5d7465`). Of 28 tests, 27 passed and one errored. Test database teardown completed.

**Test-only correction.** In `MarketTests.test_same_pk_warehouse_routing_and_receipts`, the mock read a third positional argument. The view passes `context=context`, so the test now reads `render.call_args.kwargs['context']`. The subsequent 276-test Django suite includes all 28 focused checks, including both routing markers, both receipt paths and same-PK isolation.

| Step | Legacy purchase | Coordinated purchase |
| --- | --- | --- |
| Page and source | /order/bazar/buy_factor/view/ uses /order/bazar/list/datatable/buy_factor/ and Order with is_bazar true, is_wh false and remaining capacity | /order/new_bazar/buy_factor/view/ uses /order/new_bazar/list/datatable/ and active OrderBazar rows with remaining capacity. The page class model attribute and opposite-page counters do not determine the selected table |
| Selection | The plus copies the displayed order quantity into the read-only line. No UUID or signature | The plus copies remaining quantity and row signature. The page supplies the submission UUID |
| Supplier and payload | BazarBuyFactorForm, supplier autocomplete via Sepidar get_bazar_supplier, supplier DL reference, currency, totals, indexed invoice rows, unchanged inventory purchase invoice builder | Same supplier and builder. The service validates the order, signed state and wire lines locally. Coordination metadata stays local |
| POST under /order/ajax/order_and_sepidar/ | No view_name. OrderAndSepidar.post calls buy_factor_to_sepidar and writes Order only | view_name=bazar_buy_factor or new_bazar_buy_factor. Both use market_purchase.submit and write only OrderBazar and its tracking records |
| Authentication and HTTP | Existing setup, cached bearer token or standard login, then inventory_purchase_invoice POST with unchanged request options | Same token cache key and endpoint. _MarketLogin alone opts into bounded login and disabled redirects. Separate bounded invoice POST |
| Matching and save | Existing (itemref, quantity) lookup, append invoice link, increment purchased units and save with acting editor and request for ChangeLog. No attempt | Validated unique pairs and line IDs, atomic save with actor and ChangeLog. One attempt with lines pointing only at OrderBazar |
| Permissions | Existing login-required page and Sepidar creator-code requirement. Plain POST has no new group or object check | Active bazar_user, bazar_admin or superuser with Sepidar code. Confirm role assignments before release |
| Warehouse | /order/wh_packing_view/ parses the invoice key, appends route marker 0 and posts to /order/wh_packing_view/<invoice-id>/. Updates Order and SepidarOrderDocument | Marker 1 posts to /order/wh_packing_view/<invoice-id>/new/. Locks OrderBazar, records receipt and invokes existing warehouse allocation conversion |

Both paths retain the stored tuple-string invoice key and [invoice-line ID, quantity] value. The shared warehouse accordion fetches detail from the unsuffixed invoice URL for both. Its legacy Factor enrichment uses Order relations. POST routing uses the list marker. The compatibility checks exercise the two receipt POSTs with a synthetic response and no live warehouse transaction. Equal order IDs are tested with distinct invoices. Shared invoice keys across models and the existing marker collision with order ID 1 remain outside this gate.

The legacy template, datatable, default POST, dispatch, invoice builder, legacy adapter, both receipt handlers and existing model definitions were unchanged in the comparison. The shared login change expands an empty options dictionary on the base client. No other login_options override was found. The legacy lookup can still collapse identical item/quantity pairs. Its pre-existing quantity selection, replay, permission and uncertainty limitations are deferred. Never assume Stage A protects legacy orders.

### Root cause and boundaries

SupplyLocationService creates matching market orders and allocations. Its positive shrink changes the allocation and any applicable warehouse reservation only. Both named OrderBazar purchase handlers previously sent to Sepidar before recording a purchase. Even a locked order with no recorded invoice could already have an external commitment. Matching by a dictionary keyed by item and quantity could lose duplicates.

Stage A introduced coordination only. The original 1000 → 500 defect was still present at A publication. B must lock and inspect persisted pre-change rows including all active allocations, transfers and original warehouse sources. Require a fully allocated, exclusive, editable, unpurchased, unreceived, unprotected order with no unresolved attempts. Any uncertainty preserves order quantity. When eligible change the same order to the new positive reservation amount atomically, retaining both IDs, order number, model saves, history and notifications. Never use salesperson identity or FactorItem quantity as proof. Leave growth, full release, deletion, cancellation, warehouse and foreign behavior unchanged.

### Stage A files and behavior

- `order/models.py` and additive `order/migrations/0152_market_purchase_coordination.py` add MarketPurchaseAttempt and MarketPurchaseAttemptLine. UUID primary key, actor, supplier, request digest, timestamps, state, outcome and review evidence are on the header. Each protected order has one line per attempt with item identity, whole requested units and a locked snapshot. Invoice and invoice-line identifiers are individually unique. No historical data changes or backfill.
- `order/views.py` and `order/templates/order/new_bazar_view.html` issue one UUID per form and signed snapshots on the new market table. The read-only amount defaults to remaining capacity. Both named OrderBazar handlers use one service. Active bazar_user, bazar_admin or superuser with a Sepidar code is required. The former handlers did not enforce this group check. Confirm the role mapping before release. Legacy creation, trade, GIO, Packing and warehouse routes are unchanged. Existing open OrderBazar forms lacking these fields must be reloaded.
- `order/market_purchase.py` checks the actor and payload, then coordinates sender and reviewer via a PostgreSQL session advisory lock on the UUID prefix. A collision refuses concurrent processing. Require direct or session-pinned PostgreSQL, default READ COMMITTED and autocommit. Nested atomic contexts including ATOMIC_REQUESTS fail closed before sending. Never run through transaction pooling. Acquire all OrderBazar locks in ascending PK order. Check lifecycle, item, snapshot, capacity, prior invoice-link totals and unresolved attempts. The original form uses whole units. Absent or malformed historical invoice arrays, duplicate line IDs or disagreement with cumulative purchased units require review. Fractional or ambiguous purchase lines are refused. Identical item/quantity pairs must be submitted separately. Prepare the existing Sepidar wire format and check it matches requested lines.
- Commit all sending rows before external I/O. Only the reserving request sends. A replay returns the stored outcome or is refused while busy. Reusing an identity with different data or actor is refused. New partial purchases need a fresh form and remaining capacity. The UUID is local. No claim of external exactly-once delivery.
- `sepidar/api_call.py` bounds market login and invoice POST connect/read timeouts to 10/30 and 10/90 seconds respectively. Redirects and automatic retries are disabled for those POSTs. No open database transaction during HTTP. No external API change. Timeouts measure connection and read inactivity, not total elapsed time.
- Reacquire order locks, match all lines one-to-one, verify snapshot and identifiers, then commit invoice IDs, original buy_factors tuple-key format, cumulative purchased units, acting user and ChangeLog via model saves together. Missing or ambiguous evidence, changed orders or failed local writes require review. A failed uncertainty write leaves sending protected.
- `order/management/commands/reconcile_market_purchase.py` provides authenticated list, review and explicit resolution. `order/test_market_purchase.py` covers the protocol. `order/test_inherited_migration_drift.py` verifies removal and restoration of 0152 around the existing metadata assertions. `tools/hf002_lab.py` is an explicit isolated owner helper. No dependencies, builds, workers, scheduling changes or production seeds.

```text
new identity → sending (committed before HTTP)
  sending → success                 complete matched response and local commit
  sending → rejected                explicit HTTP 401/403 refusal
  sending → unknown                 timeout, other failure or inconsistent result
  sending remains sending           crash or unavailable database
  sending / unknown → reconciled_success   verified invoice, local recording only
  sending / unknown → confirmed_absent     independently verified no purchase
```

Sending and unknown block every linked order indefinitely. Terminal records never return to sending. Rejected and confirmed_absent permit a fresh authorized operation. Reconciliation never calls Sepidar. Confirm the 401/403 refusal semantics against the installation before release. No other error status authorizes retry.

## Archived owner runbook for A only

These commands describe the published Stage A checkout. Use the Stage B runbook above on the current branch.

Use Bash in one session with exclusive access to the existing synthetic hf001fix lab. Stop on any drift, missing prerequisite, unexpected migration, failing assertion, skipped test or DB recreation prompt. Preserve previous worktrees, private logs, drafts and volumes. No port 1000 or production access. The override replaces only the dedicated laboratory web process and refreshes its nginx proxy. Record previous mounts for recovery. Never use real supplier, customer or invoice data.

### 1. Isolation before any database operation

```bash
set -euo pipefail
umask 077
cd /tmp/hf002-market
test "$(git branch --show-current)" = hotfix/002-market-order-quantity
base=770df61aa6764a7740464b2fa7d290e21c894583
tested=72e63bccf12e2756fda8f3fe336c548cd6559206
test "$(git rev-parse HEAD^)" = "$tested"
git diff --exit-code "$tested" HEAD -- . ':(exclude)docs/HOTFIX-002.md'
test "$(git rev-parse "$tested^")" = 9d5d7465ab3e8a36ace6bf3ee7d1a0af8696d5c9
test "$(git rev-parse "$tested^^")" = 65a095c132e0e3b9d0d24a7ac8e8fca38db52b66
test "$(git rev-parse "$tested^^^")" = "$base"
git diff --exit-code "$tested^" "$tested" -- . ':(exclude)docs/HOTFIX-002.md' ':(exclude)order/test_market_purchase.py'
git diff --exit-code "$tested^^" "$tested^" -- . ':(exclude)docs/HOTFIX-002.md' ':(exclude)tools/hf002_lab.py' ':(exclude)order/test_market_purchase.py'
test -z "$(git status --porcelain)"
git rev-parse HEAD
l=/tmp/hf001lab
test -x "$l/portal"
test -d "$l/node_modules/playwright-core"
test "$(stat -c %a "$l/credentials.json")" = 600
test -x /usr/bin/google-chrome
"$l/portal" ps
test "$(docker port hf001fix-nginx-1 8000/tcp)" = 127.0.0.1:11001
test "$(docker network inspect hf001fix_live --format '{{.Internal}}')" = true
for svc in web db redis nginx; do
  cid=$("$l/portal" ps -q "$svc")
  test "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$cid")" = hf001fix
  test "$(docker inspect -f '{{.State.Running}}' "$cid")" = true
  if [ "$svc" != nginx ]; then
    test "$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{end}}' "$cid")" = hf001fix_live
  fi
  docker inspect -f '{{.Name}} {{range .Mounts}}{{.Source}} -> {{.Destination}} {{end}}' "$cid"
done
```

Match HEAD to the owner handoff. Require healthy DB and Redis and the private hf001fix_postgres_data volume. Verify the only additional network is the lab nginx frontend. The existing portal wrapper loads portal_settings and the old working directory, so always include the new override.

```bash
lab=$(mktemp -d "$l/hf002-XXXXXX")
mkdir "$lab/media"
echo "$lab"
cat > "$lab/source.yml" <<YAML
services:
  web:
    volumes:
      - $PWD:/app:ro
      - $lab/media:/app/media
    environment:
      HF002_LAB: hf001fix
    command: ["python","manage.py","shell","-c","from tools.hf002_lab import serve; serve()"]
YAML
dc() { "$l/portal" -f "$lab/source.yml" "$@"; }
one() { dc run --rm --no-deps --pull never -T web "$@"; }
manage() { one python manage.py "$@"; }
one sh -ec 'test "$DJANGO_SETTINGS_MODULE" = portal_settings; test "$PG_HOST" = db; test "$PG_NAME" = portal_test; test "$SHOP_DB" = portal_test; test "$SEPIDAR_CUSTOM_API_HOST:$SEPIDAR_CUSTOM_API_PORT" = 127.0.0.1:9'
files="$(git diff --name-only "$base" HEAD -- order sepidar tools) order/templates/order/bazar_view.html order/templates/order/wh_packing_list.html order/urls.py order/forms.py sepidar/data.py"
sha256sum $files > "$lab/source.sha"
one sha256sum $files | cmp - "$lab/source.sha"
manage shell -c 'from tools.hf002_lab import guard; guard()'
dbread() { dc exec -T db psql -X -v ON_ERROR_STOP=1 -U portal_test -d portal_test -Atc "$1"; }
test "$(dbread 'SELECT current_database()')" = portal_test
absent() { test "$(dbread "SELECT count(*) FROM pg_database WHERE datname='test_portal_test'")" = 0; }
absent
```

Require PostgreSQL db/portal_test, test_portal_test, migrations enabled, scheduling disabled, Sepidar redirected to db/hf001_stock and API loopback port 9. Stop if the lab is not exclusively synthetic. The simulation also blocks requests-based outbound HTTP.

### 2. Clean migration installation, reversal and regression

```bash
manage makemigrations order --check --dry-run
absent
manage test order.test_market_purchase order.test_inherited_migration_drift factor micmod_base payment inquiry order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm api.supply_tracking.tests.test_services -v 2 2>&1 | tee "$lab/django.log"
absent
node --test factor/tests_js/*.cjs inquiry/tests_js/*.cjs tools/test_trade_payment_calendar.js
python3 factor/browser_hotfix_001.py
```

Expected 276 Django checks (234 existing Factor/quotation/payment regressions, 14 supply tracking, 19 coordination, eight compatibility and one migration round trip), five JS and one Chrome component. Confirm actual discovery and zero failures, errors or skips. The clean test database applies all migrations, reverses only 0152 before the older three-migration round trip, checks both tables absent and verifies restoration. Never reverse 0152 on a populated lab or production database. Targeted command if diagnosis is needed after checking absence is `manage test order.test_market_purchase order.test_inherited_migration_drift -v 2`. No warehouse-reservation suite specific to the earlier production RC exists on this development base. Run it on any future compatible release candidate.

The compatibility-only group adds eight tests to MarketTests (27 total, 28 with the migration check). They cover page/table routing, tokenless legacy cold login, cached authentication and cumulative invoice history, reverse same-ID isolation, bazar_admin, bazar_user and active superuser submissions, both warehouse receipt routes, and a legacy save on an independent PostgreSQL connection while the matching numeric market ID is in sending. Check that the plain POST creates zero attempts and only the named path creates an OrderBazar line. Network fallback is blocked.

The original 19 checks cover both handler names, replay/conflict, single and reordered multi-order recording, partial and stale purchases, invalid identities, excessive quantities, lifecycle blocks, duplicate orders/pairs, role and nested transaction denials, definite refusal, timeout, interruption, malformed and ambiguous results, atomic rollback after external success, independent PostgreSQL connections and live reviewer exclusion, reconciliation audit, command authorization, transport and evidence conflicts. All external purchases are simulated.

### 3. Apply the additive migration only in the isolated lab

The migration guard is for first installation. For a previously verified 0152 lab, require an empty migration plan and successful migrate --check instead of the first-install migration block. Still refresh the isolated web mount and verify the new simulation marker. If the original user and A/B/C fixtures already exist, skip prepare(), check the saved evidence, and run only prepare_pair() once. A key collision is a stop condition. Do not replay previously successful purchases. If already installed, verify history, source and previous attempts before reusing anything. Never rerun fixture preparation to replace prior users. Enter two different private lab passwords of at least 16 characters. Keep the printed A/B/C order IDs and numbers. No production credentials. The helper requires prior synthetic drafts 51 and 52 and products HF02-A/B/C.

```bash
manage migrate order 0152 --plan
manage shell -c "from django.db import connection; from django.db.migrations.executor import MigrationExecutor; e=MigrationExecutor(connection); p=e.migration_plan(e.loader.graph.leaf_nodes()); assert [(m.app_label,m.name,back) for m,back in p] == [('order','0152_market_purchase_coordination',False)]"
manage migrate order 0152 --noinput
manage migrate --check
dc up -d --no-deps --no-build --pull never --force-recreate web
dc restart nginx
web() { dc exec -T web python manage.py "$@"; }
dc exec -T web sha256sum $files | cmp - "$lab/source.sha"
web shell -c 'from tools.hf002_lab import guard; guard()'
test "$(docker port hf001fix-nginx-1 8000/tcp)" = 127.0.0.1:11001
curl --retry 12 --retry-connrefused --retry-delay 2 -fsS -o /dev/null http://127.0.0.1:11001/account/login/
dc logs web | grep 'HF002 SIMULATION ONLY - legacy and coordinated'
dc exec web python manage.py shell -c 'from tools.hf002_lab import prepare; prepare()'
web shell -c 'from tools.hf002_lab import prepare_pair; prepare_pair()'
```

### 4. Owner manual acceptance and saved records

Use http://127.0.0.1:11001/account/login/ in separate sessions. Require the dual simulation log marker before any submission. The lab substitutes supplier lookup and the authentication token. A strict in-process HTTP stub handles only the expected legacy invoice and blocks other Requests traffic. The coordinated transport uses its separate simulator. Never post a warehouse receipt in the portal or use real ERP. Record PASS/FAIL per case. Check RTL, narrow and desktop layout, keyboard access, table search, filters, pagination, unchanged plus icon, form totals and no new clipping.

#### Same-ID isolation checks before A-MAN-01

Use hf002buyer in two tabs on the lab host. Both fixture rows have PK 902002. Verify the printed IDs and SKU before each click. Keep tax, additions and discount zero. Check the right invoice panel in RTL, the table plus, supplier search, read-only quantity, unit price, total and Submit. Record network status and visible results. Stop on any mismatch.

1. **COMP-01 legacy.** Open http://127.0.0.1:11001/order/bazar/buy_factor/view/ and locate 902002, HF02-B, SKU 778202. Click plus, choose HF002 Synthetic, quantity 400, price 2, total 800. Submit exactly once. Require HTTP 201 from the plain endpoint without view_name, submission_id or market_snapshot fields and invoice 99204. Refresh. The legacy row leaves its list, the new row remains available. Run the first command immediately.
2. **COMP-02 coordinated.** After the first check passes, open http://127.0.0.1:11001/order/new_bazar/buy_factor/view/ and locate 902002, HF02-C, SKU 778203. Click plus, choose HF002 Synthetic, quantity 600, price 2, total 1200. Submit once. Require HTTP 201 from view_name=bazar_buy_factor, UUID and signed row in the request, invoice 99205 and disappearance on reload. Run the second command. Do not confuse this row with the 1000-unit C sample.
3. **COMP-03 warehouse compatibility.** Confirm the two independent associations by ORM and check the lab log for one legacy and one paired call. The automated receipt test uses the real list context and both POST handlers with simulated receipts. Do not click a receipt action. Require no change to historical rows, no duplicate invoice or attempt, no stale counterpart, and no loss of existing sales or purchasing access.

```bash
# Immediately after COMP-01, before purchasing the new row
web shell -c "from tools.hf002_lab import verify_pair; verify_pair('legacy')"
```

```bash
# After COMP-02
web shell -c "from tools.hf002_lab import verify_pair; verify_pair('both')"
test "$(dc logs web | grep -c 'HF002 legacy synthetic call 990204')" = 1
test "$(dc logs web | grep -c 'HF002 paired synthetic call 990205')" = 1
```

The pair checks query both models directly. Before either submission both invoice lists must be empty. After COMP-01 only Order holds 400 units and line 9902041, with no attempt for this invoice or linked to the paired OrderBazar. After COMP-02 only OrderBazar adds 600 purchased units and line 9902051 with one successful attempt. The original Order link must remain intact. Final verify() expects four buyer attempts including A/B/C, never five.

#### Original Stage A manual checks

1. **A-MAN-01 sales.** As hf001sales open http://127.0.0.1:11001/factor/view/safe/51/ and /factor/view/safe/52/ on the same host. Verify 8301 official Cash HF02 Alpha and 8302 unofficial Three Months HF02 Beta. Open /micmod_base/quotation/view/8301 and /micmod_base/quotations/list?q=sales_user. Use the detail button and row 8302 plus. Confirm new tabs, one matching JSON request each, correct supply controls, totals 5610 and 5640 and no automatic save. Do not test quantity reduction yet.
2. **A-MAN-02 purchase.** As hf002buyer (bazar_user with synthetic Sepidar code) open http://127.0.0.1:11001/order/new_bazar/buy_factor/view/. Locate printed order A, SKU 778201. Open a second copy, select A with the table plus on both before sending either. In the adjacent invoice form select HF002 Synthetic, price 2, read-only quantity 1000, zero tax, discount and addition. Expect total 2000. Submit only the first. Expect HTTP 201 from /order/ajax/order_and_sepidar/?view_name=bazar_buy_factor and synthetic invoice 99201. Reload the successful tab. A leaves the remaining purchase list.
3. **A-MAN-03 stale and duplicate.** Submit the previously prepared second tab. Require HTTP 409, no additional invoice. Replay the first identical request through the browser network inspector if available. Require the same result and no second simulated call. Check only one log line for 778201.
4. **A-MAN-04 uncertainty.** Use a fresh page for B, SKU 778202, same values. Expect simulated timeout, HTTP 409, unknown and no purchased units. A new form for B must be refused without another synthetic call. No automatic expiry.
5. **A-MAN-05 refusal.** Fresh page for C, SKU 778203. Require simulated 403 from the adapter, portal 409 and rejected. Do not submit a second purchase. Check counts below. The automated test verifies unauthorized sales submission denial before HTTP.
6. **A-MAN-06 review.** Confirm B has no external operation in this simulation. Stop only the simulated web process after browser checks. Run the restricted review sequence below, using the synthetic active superuser hf002review. A repeated resolution must preserve the first audit and record no invoice. Invalid password, missing approval or conflicting evidence must never clear protection.
7. **A-MAN-07 regression.** Execute the browser commands below before stopping web. Expect 13 portal groups and ten additional synthetic drafts. Record new IDs separately. Preserve prior evidence and record any console errors.

```bash
dc logs web | grep 'HF002 synthetic call'
web shell -c 'from tools.hf002_lab import verify; verify()'
browser() { NODE_PATH="$l/node_modules" HF001_CREDENTIALS="$l/credentials.json" node factor/browser_hotfix_001_portal.cjs "$@"; }
browser --verify-runtime
browser | tee "$lab/navigation.log"
test "$(grep -c '^PASS ' "$lab/navigation.log")" = 13
key=$(web shell -c "from order.models import MarketPurchaseAttempt as A; print(A.objects.get(lines__order__order_title='HF002-A-B',state='unknown').pk)" | tail -1)
test "${#key}" = 36
dc stop web
printf '{"submission_id":"%s","decision":"absent","reference":"HF002 synthetic timeout, no external HTTP"}\n' "$key" > "$lab/absence.json"
review() { dc run --rm --no-deps --pull never -v "$lab/absence.json:/lab/absence.json:ro" web python manage.py reconcile_market_purchase "$@" --reviewer hf002review; }
review list
review review --attempt "$key" --evidence /lab/absence.json
```

Stop and inspect the evidence, actor, supplier, snapshots, identifiers and lab logs. Require one original 1000-unit simulation call per SKU plus the two distinct compatibility calls. Only after independently confirming absence in this simulation run the following.

```bash
for pass in 1 2; do
  review resolve --attempt "$key" --evidence /lab/absence.json --confirm-quiescent --approve "$key" --reason 'Verified isolated timeout simulation with outbound HTTP blocked'
done
manage shell -c 'from tools.hf002_lab import verify; verify(reviewed=True)'
dc start web
dc restart nginx
git status --short --branch
```

### Recovery, release and future gates

Only an authenticated active superuser may list, inspect or resolve. Evidence is supplied by the reviewer and must be independently verified against authoritative records. The command performs no remote lookup. Quiesce every sender and exclude delayed requests before resolving even an old sending attempt. An advisory lock alone cannot prove absence after session loss. Never resolve based on age, missing local records or a timeout. Store only sanitized evidence. For confirmed success use the same commands with decision `success`, a traceable reference and an `invoice` object containing positive inventorypurchaseinvoiceid, number, vendordlref and inventorypurchaseinvoice_item entries with itemref, quantity and inventorypurchaseinvoiceitemid. Verify every line and order. The service uses the same atomic recorder, retains the original actor, records the reviewer as editor and never resends. Conflicts stay blocked for escalation.

**Original A planning record, superseded by Stage B above.** MAN-01–04 create an exclusive 1000 allocation, reduce to 500, inspect the same order and reload both IDs. MAN-05–07 preserve shared, free-capacity, purchased, received, historical, protected and unresolved order quantities. MAN-08 decouple FactorItem quantity. MAN-09 preserve warehouse, foreign, growth, cancellation and release. MAN-10 preserve Safe Factor and quotation conversion. Include two-way purchase/reduction races, repeated reductions, unchanged saves, edit denials and rollback in PostgreSQL. Stage A acceptance cannot certify any of these changes.

Before any future complete A/B/C release reconcile outstanding and historical unrecorded submissions, drain old sessions, disable old senders, preserve backups, verify additive migration readiness, session pinning, roles, external refusal semantics, request/response identifiers, mounts and all active processes. Confirm there is no mixed old/new purchasing window before enabling traffic. Never infer historical safety from empty new tables. No production inspection or release is authorized. For pre-activation source recovery use the verified backup in isolation. After activation retain both tables and all history, freeze purchasing and reductions, and restore only a compatible guard-aware revision. Never enable old unguarded senders or reverse the migration to roll back. No live Sepidar interoperability or external exactly-once guarantee. Unrelated legacy routing, historical discrepancies, console and other HOTFIX-001 findings remain deferred.

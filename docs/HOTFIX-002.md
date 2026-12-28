# HOTFIX-002 | Safe market order quantity reduction

## Development log and gates

2026-12-28. Stage A prepared locally on `hotfix/002-market-order-quantity` from `770df61aa6764a7740464b2fa7d290e21c894583`. Recovery reference `backup/pre-hotfix-002-770df61a`. This identifier now refers to market orders. The earlier legacy routing issue in [HOTFIX-001](HOTFIX-001.md) remains deferred.

**A technical and manual checks NOT RUN — OWNER EXECUTION REQUIRED. B and C blocked pending explicit acceptance.** No independent publication, deployment or production activity for any stage. Record full revision, environment, counts, failures, skips, attempt and document IDs and sanitized manual observations for each gate. The 270 accepted navigation checks concern the parent revision.

### Root cause and boundaries

SupplyLocationService creates matching market orders and allocations. Its positive shrink changes the allocation and any applicable warehouse reservation only. Both market purchase handlers previously sent to Sepidar before recording a purchase. Even a locked order with no recorded invoice could already have an external commitment. Matching by a dictionary keyed by item and quantity could lose duplicates.

A introduces coordination only. The reported 1000 → 500 reduction **remains unfixed until B**. B must lock and inspect persisted pre-change rows including all active allocations, transfers and original warehouse sources. Require a fully allocated, exclusive, editable, unpurchased, unreceived, unprotected order with no unresolved attempts. Any uncertainty preserves order quantity. When eligible change the same order to the new positive reservation amount atomically, retaining both IDs, order number, model saves, history and notifications. Never use salesperson identity or FactorItem quantity as proof. Leave growth, full release, deletion, cancellation, warehouse and foreign behavior unchanged.

### Stage A files and behavior

- `order/models.py` and additive `order/migrations/0152_market_purchase_coordination.py` add MarketPurchaseAttempt and MarketPurchaseAttemptLine. UUID primary key, actor, supplier, request digest, timestamps, state, outcome and review evidence are on the header. Each protected order has one line per attempt with item identity, whole requested units and a locked snapshot. Invoice and invoice-line identifiers are individually unique. No historical data changes or backfill.
- `order/views.py` and `order/templates/order/new_bazar_view.html` issue one UUID per form and signed snapshots on the new market table. The read-only amount defaults to remaining capacity. Both market handlers use one service. Active bazar_user, bazar_admin or superuser with a Sepidar code is required. The former handlers did not enforce this group check. Confirm the role mapping before release. Legacy creation, trade, GIO, Packing and warehouse routes are unchanged. Existing open forms lacking these fields must be reloaded.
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

## Owner runbook for A

Use Bash in one session with exclusive access to the existing synthetic hf001fix lab. Stop on any drift, missing prerequisite, unexpected migration, failing assertion, skipped test or DB recreation prompt. Preserve previous worktrees, private logs, drafts and volumes. No port 1000 or production access. The override replaces only the dedicated laboratory web process and refreshes its nginx proxy. Record previous mounts for recovery. Never use real supplier, customer or invoice data.

### 1. Isolation before any database operation

```bash
set -euo pipefail
umask 077
cd /tmp/hf002-market
test "$(git branch --show-current)" = hotfix/002-market-order-quantity
test "$(git rev-parse HEAD^)" = 770df61aa6764a7740464b2fa7d290e21c894583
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
files=$(git diff --name-only HEAD^ HEAD -- order sepidar tools)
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

Expected 268 Django checks (234 existing Factor/quotation/payment regressions, 14 supply tracking, 19 coordination and one migration round trip), five JS and one Chrome component. Confirm actual discovery and zero failures, errors or skips. The clean test database applies all migrations, reverses only 0152 before the older three-migration round trip, checks both tables absent and verifies restoration. Never reverse 0152 on a populated lab or production database. Targeted command if diagnosis is needed after checking absence is `manage test order.test_market_purchase order.test_inherited_migration_drift -v 2`. No warehouse-reservation suite specific to the earlier production RC exists on this development base. Run it on any future compatible release candidate.

The 19 checks cover both handler names, replay/conflict, single and reordered multi-order recording, partial and stale purchases, invalid identities, excessive quantities, lifecycle blocks, duplicate orders/pairs, role and nested transaction denials, definite refusal, timeout, interruption, malformed and ambiguous results, atomic rollback after external success, independent PostgreSQL connections and live reviewer exclusion, reconciliation audit, command authorization, transport and evidence conflicts. All external purchases are simulated.

### 3. Apply the additive migration only in the isolated lab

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
dc logs web | grep 'HF002 SIMULATION ONLY'
dc exec web python manage.py shell -c 'from tools.hf002_lab import prepare; prepare()'
```

The migration guard is for first installation. If already installed, verify history, source and previous attempts before reusing anything. Never rerun fixture preparation to replace prior users. Enter two different private lab passwords of at least 16 characters. Keep the printed A/B/C order IDs and numbers. No production credentials. The helper requires prior synthetic drafts 51 and 52 and products HF02-A/B/C.

### 4. Owner manual acceptance and saved records

Use http://127.0.0.1:11001/account/login/ in separate sessions. Require the simulation log marker before any submission. Do not exercise the legacy purchase link, warehouse receipt or real ERP. Record PASS/FAIL per case. Check RTL, narrow and desktop layout, keyboard access, table search, filters, pagination, unchanged plus icon, form totals and no new clipping.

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

Stop and inspect the evidence, actor, supplier, snapshots, identifiers and lab logs. Require one synthetic call per SKU. Only after independently confirming absence in this simulation run the following.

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

**B and C planned only.** MAN-01–04 create an exclusive 1000 allocation, reduce to 500, inspect the same order and reload both IDs. MAN-05–07 preserve shared, free-capacity, purchased, received, historical, protected and unresolved order quantities. MAN-08 decouple FactorItem quantity. MAN-09 preserve warehouse, foreign, growth, cancellation and release. MAN-10 preserve Safe Factor and quotation conversion. Include two-way purchase/reduction races, repeated reductions, unchanged saves, edit denials and rollback in PostgreSQL. Stage A acceptance cannot certify any of these changes.

Before any future complete A/B/C release reconcile outstanding and historical unrecorded submissions, drain old sessions, disable old senders, preserve backups, verify additive migration readiness, session pinning, roles, external refusal semantics, request/response identifiers, mounts and all active processes. Confirm there is no mixed old/new purchasing window before enabling traffic. Never infer historical safety from empty new tables. No production inspection or release is authorized. For pre-activation source recovery use the verified backup in isolation. After activation retain both tables and all history, freeze purchasing and reductions, and restore only a compatible guard-aware revision. Never enable old unguarded senders or reverse the migration to roll back. No live Sepidar interoperability or external exactly-once guarantee. Unrelated legacy routing, historical discrepancies, console and other HOTFIX-001 findings remain deferred.

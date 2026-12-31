# Phase 12A — invoice-line supply scheduling

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

Saved invoice rows display required quantity, allocations by source, confirmed readiness, outstanding/unknown quantities, next conditional portion, and complete conditional availability. Expand details to inspect source and evidence. This is warehouse supply readiness, **not** a delivery promise to the customer.

- GET only; scoped invoice view/change permission and object access. Source links require their own object and model access. Cross-invoice evidence is used for reconciliation only and is not included in the response.
- Uses persisted current forecasts, never runs the engine in GET, never refreshes Sepidar stock, never modifies allocations, forecasts or queue. AJAX requests are sequential and batched up to 100 saved row IDs. Both normal and safe invoice templates use the same fragment.
- Warehouse readiness requires an active matching reservation and the last local stock snapshot sufficient for all competing active unposted claims. A partial explicitly attributed receipt caps readiness, including converted market/foreign allocations. Stock age is displayed; it is not live Sepidar stock.
- Foreign partial receipts are credited only when explicitly attributed to the row and reconciled with successful central transfers with matching final item code and no packing over-receipt. Complete-order forecast dates are conditional bounds only when pending claims fit unreceived quantity and current forecast quantities reconcile; unattributed shared receipts do not imply readiness. A queued refresh, overdue date or incomplete coverage withholds a forecast.
- Market orders have no invented lead time. No FIFO is guessed by this read model. Source conversions are not separate allocations. Malformed or overallocated quantities fail closed.
- Legacy-only supply_locations/OrderOrder rows, cancelled and posted invoices are explicitly unsupported for current readiness until their evidence can be reconciled. Existing operational allocation and conversion logic is unchanged. Unsaved row edits are not evaluated. No migration or policy seed is required.
- Local read batches are not transaction-wide immutable snapshots; concurrent operational changes and stock age should be checked when validating on production-like data.

## Validation

    python -m unittest factor.test_supply_schedule_math -v
    python manage.py check
    python manage.py makemigrations --check --dry-run
    python manage.py test factor.test_supply_schedule -v 2

Run with configured Django/PostgreSQL test database; also exercise both invoice screens manually in FA/EN and rerun phase 11 scheduling tests. Review real legacy rows and converted/posted invoice cases before accepting phase 12A.

**Shop integration** — Start with [branch scope and gates](#supply-api-06) and the [integration guide](#supply-api-05). The following sections form one contract.

## SUPPLY-API-02

**2026-12-28 — Portal only. Owner technical gate PASS.** 68/68 tests in 15.545 seconds, dedicated PostgreSQL test database teardown verified by owner. Manual acceptance and Shop compatibility remain pending. No production publication. This evidence covers the SUPPLY-API-02 patch before the additions below.

The owner approved the existing detached checkout at published `770df61a` as the recovery point. READY-14 remains a separate documentation checkpoint. No change to scheduling configuration, migrations, data, jobs, dependencies, Docker, Shop, delivery estimates or production. This increment changes the tracking API and adds an optional evidence-only path to the Phase 12A batch reader. Existing Portal callers retain its defaults.

### Access and contract

GET `/api/v1/shop/supply-tracking/` and GET `/api/v1/shop/supply-tracking/<tracking_id>/` retain JWT, mobile normalization, eligible CustomerExpert mappings, cri/qi/fi/order IDs, default 50 and maximum 200. Both endpoints require an authenticated active user who is a superuser or an explicit member of the existing **shop** group. Staff status alone grants no access. See the [authorization amendment](#tracking-authorization-amendment). Before activation the owner must verify the backend belongs to that group and membership is limited to trusted backend accounts. Portal uses the mobile asserted by that backend. Shop must authenticate the customer and authorize that mobile. No customer Portal login, credential change or group modification is part of this patch.

`api/supply_tracking/views.py` enforces access. `scope.py` constrains customer, document, item and ancestor references. Direct IDs are rechecked during hydration. Inconsistent links are withheld. `reconciliation.py` resolves source rows once per batch. `summary.py` keeps paginated bulk hydration and supplies scoped evidence to `services.py` for detail. Commercial display, singular detail documents, plural list documents, endpoint-specific origin IDs and status diversity in is_partial remain distinct. Attached direct Orders remain informational. They do not prove demand allocation. Detail summary adopts the list's lifecycle precedence, including cancellation. Workflow events and the commercial delivery placeholder keep their existing purposes.

The owner approved adding **supply.reconciliation** to summaries. Quantities use the demand unit.

| Key | Meaning |
|---|---|
| allocated | Accepted linked quantity. Invalid or overallocated partitions are withheld. |
| unallocated | Demand without an accepted allocation. Check discrepancy before interpreting as available for reassignment. |
| ready | Verified active customer reservation at warehouse 2 backed by sufficient local stock across competing claims, capped by attributed receipts. |
| received | Attributed central procurement receipt progress. This alone gives no ready credit. |
| unknown | Required minus ready. SUPPLY-API-03 adds timing separately. Never add this to unallocated or received. |
| discrepancy | Conflicting evidence, including over-allocation. Inspect the underlying records privately. No competing identities are emitted. |

A safe invoice uses active FactorItemSupplyLocation rows. The invoice reader in `factor/services/supply_schedule_read.py` checks claims, conversions, warehouse pools, fiscal-year snapshots and qualifying central receipts in evidence-only mode without staff links or forecast reads. Cancelled or invalid source rows cannot create readiness. Posted invoices and legacy sources provide operational evidence only. Converted reservations count once, with explicit receipt limits. Gross stock, noncentral stock, a workflow flag or a direct association never proves customer readiness. A local stock snapshot is not a live ERP check.

Legacy links use the real OrderOrder.order_rel through the invoice's base, with row ownership or an unambiguous owner for an unassigned link. Never redistribute another row's link. A normal active Order uses WAREHOUSE, DOMESTIC or FOREIGN. OrderBazar uses DOMESTIC. Missing sources stay unassigned. The existing WAREHOUSE_STOCK label describes the source. AVAILABLE on attributable receipts describes operational progress. Shop must consult ready for confirmed customer readiness. A 100-unit line allocated 60 retains 40 unallocated. Unresolved status quantities use UNDER_REVIEW without creating a fourth supply type.

For shared or partial Orders, show only the scoped quantity. A 40/60 split with 30 shipped gives neither customer 30 automatically. The owner approved null creation time and prepayment flag on restricted nodes. Commitment, transportation method and whole-Order history are withheld there. GIO/Packing arrays remain empty in restricted cases. No FIFO attribution. When Packing evidence exists, GIO is not added as another quantity bucket. Known shipment rows remain in unrestricted detail. Missing historical evidence remains unknown. Batch reads do not guarantee a transaction-wide snapshot.

### Owner acceptance and regression

No new screen. Project tests, HTTP, browser and PostgreSQL checks **NOT RUN by Codex**. Use only the isolated hf001fix lab, the reviewed source mounted at /app, synthetic records, disabled automation and external access, and a dedicated absent test_portal_test before a clean run. Run the owner commands supplied with the review. Record SHA, source fingerprint, role, environment, counts, timing, teardown, PASS/FAIL/BLOCKED/NOT RUN and sanitized observations separately.

1. With the reviewed source served at the isolated base http://127.0.0.1:11001, use a private HTTP client. Check the actual mount first. Skip live manual checks if the lab still serves another revision. Use a synthetic JWT per role and mobile per mapped customer. Expect 401 without a JWT or with an inactive superuser token, 403 for ungrouped ordinary and staff-only users, 400 for an allowed caller missing mobile and 200 for an active shop member or active ungrouped superuser with valid scoped data.
2. On the list verify count, pagination, item identity, price, statuses, branch totals and reconciliation. Follow each available cri, qi, fi and order ID through detail. Compare supply and statuses with the same list root. Check origin, document shapes, null delivery fields, timeline and authorized children. Test a valid nested ID separately.
3. Switch between two synthetic mappings, conflicting parents and a revoked mapping. Unrelated IDs return 404. Verify no unrelated price, order history, quantities or secondary customer references. Test a mixed source line, cancelled market source, cancelled reservation, competing claims, missing stock, other warehouse, conversion, missing source and legacy wrapper. Check 60/40 remainder and the 40/60 shared example above.
4. Verify attributable partial receipts separately from ready. Compare ten 100-unit Packings on a 1,000-unit exclusive Order with overlapping GIO. Expect ten IDs, no duplicated stage quantities. Over-allocation must raise discrepancy. Confirm no writes, forecast runs or external calls, and compare query counts on one and nine equivalent list roots.
5. On the same lab, use a scoped staff viewer with factor.view_factor and micmod_base.view_quotation. Open /factor/view/<pk>/ and /micmod_base/quotation/view/<pk> for saved synthetic linked documents. Check the existing row supply summary and expand its evidence. Compare confirmed, conditional and unknown quantities before and after reload. Check the quotation details initially collapse, language/date presentation, desktop English LTR and narrow Persian RTL, no clipping or extra controls. Check the corresponding /factor/<pk>/supply-schedule/?ids=<row> and /micmod_base/quotation/<pk>/supply-schedule/?ids=<row> results. Unrelated rows stay absent and unauthorized staff remain denied. Do not send documents or call external systems.

## SUPPLY-API-03

**Owner technical PASS** for the pre-04 checkout. The owner reported 122/122 tests passed in 76.243 seconds with dedicated PostgreSQL teardown verified. Manual and Shop consumer acceptance and production publication remain pending. The accepted SUPPLY-API-02 tests are unchanged. Existing Shop service-account and mobile checks apply before hydration. No new UI, dependencies, migrations, seeds, workers, settings, publication or production action.

### Contract and quantity rules

Both GETs above include `supply.availability` in each list result and detail summary, and on existing list invoice branches. Each object covers its enclosing demand. Read one level at a time. Never sum parent, branch and direct Order views. The detail operational `timeline`, `delivery`, commitments, pricing, reconciliation, sources, IDs and pagination retain their meanings. No customer delivery estimate is inferred.

* A valid partition satisfies **ready + forecasted + unknown_timing = required**. Decimal arithmetic precedes JSON number conversion. `reconciliation.unknown` still means required minus ready. Received units, GIO progress and Packing are evidence about the same units. Do not add them to the partition.
* A backed, active customer reservation at warehouse 2 is the only confirmation. Other stock, domestic Orders, OrderBazar, unverified legacy links and missing allocations have no verified timing. Cancelled claims give no credit. Independently attached Orders are informational. Restricted Orders expose only the authorized allocation and any explicitly attributed receipt subtotal, without shipment dates or Packing links.
* The invoice row anchors allocation identities. Requests and quotations retain their own required quantities. Deduplicate invoice paths and allocation keys. With multiple active invoiced quotation documents on a request, keep invoices available separately and project only direct invoice demand. The ambiguous balance stays informational. Cancelled invoice and quotation branches give no parent credit. The older aggregate reconciliation may still flag conflicting branch totals. A posted or unverified invoice withholds quotation timing under the existing composition rule.
* Exclusive modern foreign allocations use live Packing item quantities and destinations. Successful, normal, item-matched central receipts split from outstanding Packing only when the invoice attribution reconciles. If a smaller attributed subtotal cannot be mapped to receipt lines, retain that subtotal without invented identity or date. Receipt time is transfer evidence. It never starts customer readiness. Other destinations or an absent item destination cannot receive a central date from a Packing header.
* Prefer the current Packing revision for its exact item. In its absence use a matching shipment in the Order arrival revision. With no Packing overlap, distinct GIOs and the unassigned balance can use individually matched Order shipments. With overlap, retain one outstanding procurement balance outside Packing and use only a verified Order completion bound. No FIFO ownership or extra quantity from first receipt, shipping entry or registration milestones. These are event/capacity measures. A3/A4 remain paused. Historical item links, shared shipment splits and precise ambiguous conversions need explicit future evidence.
* Use the original published policy pin, materialized calendar snapshot, document inputs, workflow state, quantities and live route checks. A later policy does not replace a saved date. A due date today is eligible. A passed date, pending refresh, invalid pin, changed input, missing revision or incomplete calculation provides no effective date. Missing actual GIO weight blocks calculation. A separate valid declaration can stand. Honor saved provisional defaults and calendar warnings. No implicit China confirmation, invented lead time, today fallback or customer commitment substitution. A pending Order blocks its estimates. A pending Packing blocks that item and dependent completion bounds. Independent eligible dates survive undated siblings.

### Availability field dictionary

Dates are nullable local ISO calendar strings (Asia/Tehran). Numbers are in the enclosing demand unit. Arrays are uncapped by business rule. No raw internal assumptions, supplier data or other demand references.

| Path under availability | Type and meaning |
|---|---|
| portions | Array of non-overlapping rows. Order is independent of the chronological event view. |
| portions[].id | Opaque string derived from the allocation and evidence key. Stable across reads with the same signing key and evidence. A split or conversion may change identities. |
| quantity, source | Positive number and WAREHOUSE, DOMESTIC, FOREIGN or null for unresolved demand. |
| order_id, order_bazar_id, packing_id | Nullable integer references in separate namespaces, only for authorized evidence. |
| warehouse_code | Nullable integer. Reservation stock, receipt destination, item destination or central forecast target for outstanding procurement. |
| received, receipt_date | Boolean for a procurement receipt portion and nullable qualifying transfer day. No claim about customer readiness. |
| ready, readiness_evidence | Boolean and backed_central_reservation or null. No inferred reservation commencement. |
| declared_date, estimated_date | Recorded Packing declaration or applicable declared bound, and eligible saved calculation where present. A recorded declaration can remain visible during refresh. |
| arrival_date, effective_date | Qualified central estimate with declaration precedence, then the conditional customer-line date if attributable. Only effective_date contributes an event. |
| date_source, scope | declared or calculated, and packing, order_shipment or order_completion_bound. Null without qualified timing. |
| forecast_status | estimated, declared, provisional, pending, missing, incomplete, overdue, stale_or_invalid or null without applicable forecast evidence. |
| pending_refresh, qualifications | Boolean and safe reason-code array. Examples include provisional_china_default, policy_assumption, calendar_coverage, virtual_packing, pending_refresh, receipt_only, readiness_start_unknown, unallocated, alternative_quotations, unattributed and discrepancy. No internal free text. |
| dated_events[] | Ascending local day groups. date, numeric quantity increment, numeric cumulative_quantity starting from ready, portion_ids string array, distinct forecast_statuses and qualifications string arrays. Same-day IDs stay separate. |
| unknown_portions | String IDs of units without eligible timing or confirmed readiness. Already-ready rows with no historical start remain in portions only. |
| summary.required, ready, forecasted, unknown_timing | Numeric demand, confirmed now, conditionally dated outstanding and undated outstanding. |
| summary.first_date | Earliest known eligible date if no current readiness. Null if unavailable or the historical start is unknown. |
| summary.next_date, next_quantity | Next actionable day from today and its combined increment. Null and zero without a dated event. |
| summary.complete_date | Last eligible date only when all outstanding units have timing. Null for gaps and for an already-ready demand with unknown historical completion. |
| summary.status | confirmed, conditional, partial (some ready and no dated balance), unknown, informational or discrepancy. Conflicting partitions withhold effective credit. |
| summary.discrepancy, provisional, pending_refresh | Booleans for inconsistent attribution, any effective provisional portion and any pending portion respectively. |

### Synthetic JSON examples

Expected response fragments, illustrative IDs and dates only. The owner command below prints the actual synthetic ten-portion supply object from the authenticated list request. No runtime capture is claimed.

For 1,000 units, two 100-unit reservations, six 100-unit dated Packings and two undated Packings yield ten distinct portions. Two dated portions share the next day. The event increments are 200, 100, 100, 100 and 100. Cumulative quantities are 400, 500, 600, 700 and 800. The prior unknown readiness remains 800.

```json
{"required":1000,"ready":200,"forecasted":600,"unknown_timing":200,"first_date":null,"next_date":"2027-01-03","next_quantity":200,"complete_date":null,"status":"conditional","discrepancy":false,"pending_refresh":false,"provisional":false}
```

A single conditional portion and its event, shown as a complete availability object for a separate 100-unit invoice.

```json
{
  "portions":[{"id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","quantity":100,"source":"FOREIGN","order_id":17,"packing_id":21,"order_bazar_id":null,"warehouse_code":2,"received":false,"receipt_date":null,"ready":false,"readiness_evidence":null,"declared_date":null,"estimated_date":"2027-01-06","arrival_date":"2027-01-06","effective_date":"2027-01-06","forecast_status":"provisional","date_source":"calculated","scope":"packing","pending_refresh":false,"qualifications":["provisional_china_default"]}],
  "dated_events":[{"date":"2027-01-06","quantity":100,"cumulative_quantity":100,"portion_ids":["aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"],"forecast_statuses":["provisional"],"qualifications":["provisional_china_default"]}],
  "unknown_portions":[],
  "summary":{"required":100,"ready":0,"forecasted":100,"unknown_timing":0,"first_date":"2027-01-06","next_date":"2027-01-06","next_quantity":100,"complete_date":"2027-01-06","status":"conditional","discrepancy":false,"pending_refresh":false,"provisional":true}
}
```

For 200 units split into 30 ready warehouse, 20 domestic undated, 100 provisionally dated foreign and 50 unallocated, the expected summary is

```json
{"required":200,"ready":30,"forecasted":100,"unknown_timing":70,"first_date":null,"next_date":"2027-01-08","next_quantity":100,"complete_date":null,"status":"conditional","discrepancy":false,"pending_refresh":false,"provisional":true}
```

### Implementation and filtering boundary

`api/supply_tracking/summary.py` batches authorized IDs, `reconciliation.py` shares invoice evidence, `forecast_evidence.py` reads current revisions and `availability.py` projects quantity rows through invoice project_line and quotation compose_quote. Shared validation is extracted in `order/forecast_coverage.py` and `workflow/scheduling/history.py`. No recalculation, queue writes or external calls. Page hydration cost and payload grow with related evidence. Reads span multiple queries and do not guarantee a transaction-wide snapshot.

The original proposal reserved `filter.<layer>.<field>.<operator>` for allowlisted, customer-scoped selection before pagination. Indexed current forecast status and effective estimate, document IDs, allocation references and refresh existence can narrow candidates via scoped EXISTS. Match the same authorized child. Raw dates and statuses cannot certify effective portion dates. Exact ready, next, complete, unknown and cumulative filters need equivalent reconciliation before counting or paging. Never filter the returned page or calculate forecasts on GET. The implemented scope below supersedes the proposal.

### Isolated owner verification

Historical SUPPLY-API-05 reproduction only at `d5b031d5`. The owner already completed these runs. For the later amendment see the [focused command](#tracking-authorization-amendment). Use the existing hf001fix lab with local images, internal-only running db and redis, the checked portal wrapper, no other test process or shared lab activity, and the reviewed clean detached checkpoint. Verify the SHA against the supervisor report first. Run this Bash block with argument `regression` for the integrated gate, then `benchmark` separately. It mounts this checkout read-only in a temporary web invocation, leaves existing web services untouched and checks test_portal_test is absent before and after each clean run. Keep migrations enabled. Stop on any guard failure or existing database. Do not delete it. No operational fixture load or live service calls.

```bash
set -euo pipefail
cd /tmp/hf-quotation-publication-72c94ac7
test "$(git rev-parse HEAD^)" = 4dcf22e4b57637903b3b30317440a2972e66454a
test -z "$(git --no-optional-locks status --porcelain --untracked-files=all)"
git rev-parse HEAD
case "$1" in regression|benchmark) ;; *) exit 2 ;; esac
dc=/tmp/hf001lab/portal
test -x "$dc"
(cd /tmp/hf001lab && sha256sum --check <<'HASHES'
0f77d671edf03d0337672df0f663feca8698c386f9c28845935b85f1f0dc6d14  portal
6c807f915f983bd982f81864d09cff43061f7db43f4696e547f52a1b97206a5d  portal_settings.py
a5594c7d7987d8f181463e61c5e8ac42bf5909199a2f9f37f23f7d92cb652016  local.yml
5a103e70076392ab340d6a54518ca8e4ebb4765c1c0a53b93b20909a0888511e  portal.yml
HASHES
)
"$dc" config --format json | python3 -c '
import json, sys
web = json.load(sys.stdin)["services"]["web"]
assert web["image"] == "portal-test-app:local" and set(web["networks"]) == {"live"}
'
docker image inspect portal-test-app:local --format '{{.Id}}'
test "$(docker network inspect hf001fix_live -f '{{.Internal}}')" = true
for svc in db redis; do
  cid=$("$dc" ps -q "$svc")
  test "$(docker inspect -f '{{.State.Running}}' "$cid")" = true
  test "$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{end}}' "$cid")" = hf001fix_live
  test -z "$(docker port "$cid")"
done
supply_qa() {
  "$dc" run --rm -T --no-deps --pull never -v "$PWD:/app:ro" \
    -e HF002_LAB=hf001fix -e SEPIDAR_CUSTOM_API_HOST=127.0.0.1 -e SEPIDAR_CUSTOM_API_PORT=9 \
    -e SUPPLY_API_SHOW_SYNTHETIC=1 -e PYTHONDONTWRITEBYTECODE=1 -e WORKFLOW_SCHEDULING_AUTO_ENABLED=0 \
    -e PG_HOST=db -e PG_NAME=portal_test -e SHOP_DB=portal_test web "$@" </dev/null
}
guard='
from pathlib import Path
from tools.hf002_lab import guard
guard()
assert Path("/app/api/supply_tracking/tests/test_integration.py").is_file()
from django.conf import settings
from django.db import connection as c
assert Path("/app/api/supply_tracking/tests/test_query.py").is_file()
assert c.vendor == "postgresql" and c.settings_dict["HOST"] == "db"
assert c.settings_dict["NAME"] == "portal_test"
assert c.creation._get_test_db_name() == "test_portal_test"
assert not settings.WORKFLOW_SCHEDULING_AUTO_ENABLED
with c.cursor() as cur:
    cur.execute("SELECT datname FROM pg_database WHERE datname = %s", ["test_portal_test"])
    assert cur.fetchone() is None, "Stop. Dedicated test database already exists."
print("Verified isolated portal_test and absent test_portal_test")
'
supply_qa python manage.py shell -c "$guard"
supply_qa python manage.py check
if [ "$1" = benchmark ]; then
  supply_qa python manage.py test api.supply_tracking.tests.benchmark -v 2
else
  supply_qa python manage.py test api.supply_tracking.tests.test_services \
  api.supply_tracking.tests.test_reconciliation \
  factor.test_supply_schedule factor.test_supply_schedule_math \
  micmod_base.test_quotation_supply micmod_base.test_quotation_supply_math \
  api.supply_tracking.tests.test_availability api.supply_tracking.tests.test_query \
  order.test_forecast_coverage order.test_forecast_history \
  order.test_scheduling_calendar_history workflow.test_scheduling_history_values \
  api.supply_tracking.tests.test_integration factor.test_unified_warehouse_reservations \
  factor.test_market_reduction order.test_inherited_migration_drift \
  order.test_market_purchase.MarketTests.test_same_pk_warehouse_routing_and_receipts -v 2
fi
supply_qa python manage.py shell -c "$guard"
```

### Manual acceptance for SUPPLY-API-03

1. Inspect the printed synthetic JSON. Verify all ten IDs, six dated references, two undated IDs, the two ready reservations and totals above. No supplier, raw scenarios or unrelated customer data. Compare the test run and teardown with the [matrix](../docs/scheduling/TEST_MATRIX.md#supply-api-03).
2. For separate HTTP acceptance verify the isolated server at http://127.0.0.1:11001 actually mounts this patch and has equivalent synthetic fixtures. A disposable test mount does not update that server. Mark blocked if unavailable. Use only a lab Shop JWT in a private local terminal. Repeat for each listed root and eligible nested ID.

```bash
(
  set -euo pipefail
  base=http://127.0.0.1:11001/api/v1/shop/supply-tracking/
  read -rsp 'Synthetic lab JWT only: ' jwt; printf '\n'
  read -rp 'Synthetic lab mobile: ' phone
  read -rp 'Listed tracking ID (for example fi:123): ' row
  [[ "$row" =~ ^(cri|qi|fi|order):[0-9]+$ ]]
  for suffix in '' "$row/"; do
    printf 'Authorization: Bearer %s\n' "$jwt" |
      curl --noproxy '*' -fsS -H @- -G --data-urlencode "mobile=$phone" "$base$suffix" |
      python3 -m json.tool
  done
)
```

3. Repeat steps 1–5 of the SUPPLY-API-02 manual checklist above, including the negative role, customer and scoped staff checks. Compare list supply with detail summary, existing operational timeline and unchanged delivery semantics. For two invoiced quote alternatives verify separate branches and no combined request credit.
4. Check 12 dated Packings, one pending refresh, a shared 40/60 Order with 30 shipped, noncentral stock, incomplete weight, stale and overdue dates, provisional calendar warnings and a 30-unit central receipt with 70 outstanding. Only attributed, backed reservations qualify as ready. Verify no persistent changes or external calls. Record sanitized results and explicit Shop consumer sign-off separately. No production requests.

## SUPPLY-API-04

**Owner technical PASS** on the pre-integration patch at base `770df61a`. The owner reported 138/138 tests passed in 99.203 seconds with dedicated PostgreSQL teardown verified. Manual and consumer gates remain open. No migrations, seeds, permissions, workers, images or new packages. No Shop or production changes.

### Calling the API

Use the trusted backend JWT in the Authorization Bearer header and the authenticated customer's authorized mobile. The same active superuser or shop member rule and CustomerExpert mapping checks apply to every query and projection. Never send tokens in URLs. Use standard URL encoding. Examples below show decoded query strings for synthetic fixtures.

* GET `/api/v1/shop/supply-tracking/` accepts mobile, page, page_size, optional filters, one ordering key and optional field masks.
* GET `/api/v1/shop/supply-tracking/<tracking_id>/` accepts mobile and field masks. Direct authorized child IDs still work. Filtering and ordering are list-only.
* Without new parameters the response retains its existing shape. Unrelated legacy query keys are ignored as before. Only creation-time ties now have a specified unique order. There is no child pruning. A match selects the distinct canonical parent and its complete authorized data. Only an explicit field mask reduces output. Full quantities, event increments, totals and the operational timeline do not change when descendants match.

### Complete filter registry

Use `filter.<layer>.<field>.<operator>=<value>`. Names and codes are case-sensitive. Combine different keys with AND. Use one comma-separated **in** for OR on one field. Repeating a parameter is invalid. No expressions, ORM lookups, wildcards or implicit joins.

| Type | Syntax and operators |
|---|---|
| ID | Positive base-ten integer up to 9223372036854775807, no leading zeros. eq, in. |
| Tracking | cri, qi, fi or order followed by a colon and an ID. eq, in. |
| Opaque | Exactly 64 lowercase hexadecimal characters as returned. eq, in. |
| Text | Exact string, including the displayed number fallback converted to text. eq, in. Fields marked * also accept contains, a literal case-insensitive substring. |
| Code | A listed code. eq, in. |
| Boolean | true or false. eq, in. |
| Quantity | Nonnegative decimal, up to 20 integral and 12 fractional digits, no exponent. eq, in, gt, gte, lt, lte. |
| Date | Gregorian YYYY-MM-DD. Creation timestamps compare by local calendar day in the Portal timezone (Asia/Tehran). eq, in, gt, gte, lt, lte. |

A question mark below adds `isnull=true|false`. Null means absent or withheld on an **existing authorized row**. A missing child cannot match a null test. Empty strings differ from null. Other operators never match null. A range uses two independent keys, for example gte and lte. Use eq for a literal text value containing commas. All limits and error bodies appear below.

| Layer | Registered aliases with types | Meaning and evidence |
|---|---|---|
| root | tracking_id Tracking, type Code, row_id ID, created_at Date?, id ID, number Text*, quantity Quantity?, status Code, is_partial Boolean, product_id ID?, sku Text*?, part_number Text*?, commitment_date Date? | Canonical list row. id and number follow list origin, row_id is the tracking row. status matches any one grouped status. is_partial retains status diversity. commitment_date uses the root delivery object. |
| request | tracking_id Tracking, row_id ID, id ID, number Text*, quantity Quantity?, created_at Date?, status Code, sku Text*?, part_number Text*? | Customer request item and parent request ID. Number uses request ID. SKU and part number are customer-entered. |
| quotation | tracking_id Tracking, row_id ID, id ID, number Text*, quantity Quantity?, created_at Date?, status Code, product_id ID?, sku Text*?, part_number Text*?, commitment_date Date? | Authorized quotation item, parent quotation ID and displayed number. Commitment uses the recorded supply date. |
| invoice | tracking_id Tracking, row_id ID, id ID, number Text*, quantity Quantity?, created_at Date?, status Code, product_id ID?, sku Text*?, part_number Text*?, commitment_date Date?, document_type Code | Factor item, parent Factor ID and displayed number. Document type is FACTOR or SUPPLY_ORDER. Commitment follows its linked quotation item. |
| order | id ID, tracking_id Tracking?, number Text*, kind Code, quantity Quantity, status Code, supply_type Code, product_id ID?, sku Text*?, part_number Text*?, created_at Date?, commitment_date Date?, transportation_method Text? | Same authorized Order node, including market nodes. kind is ORDER or ORDER_BAZAR. The latter has no tracking ID. Quantity is the exposed share. Method, creation and commitment use scoped node values only. |
| domestic | id ID, number Text*, quantity Quantity, status Code, product_id ID?, sku Text*?, part_number Text*? | Same OrderBazar node. Use `filter.order.supply_type.eq=DOMESTIC` for both regular domestic and market Orders. |
| warehouse | id ID, quantity Quantity, status Code, product_id ID?, sku Text*?, part_number Text*?, warehouse_code ID? | Authorized warehouse allocation node. id identifies its supply location. A warehouse source alone confers no readiness. |
| allocation | source Code, quantity Quantity, ready Quantity, received Quantity | One reconciled invoice claim, including legacy claims. Ready and received are the claim's verified reservation and attributed procurement quantities. |
| gio | id ID, quantity Quantity, date Date | One authorized GIO item on the selected Order and its GIO document ID and recorded day. |
| packing | id ID, number Text*?, quantity Quantity, shipment_type Text?, status Code?, departure_date Date?, arrival_date Date? | One authorized Packing document on the Order. Quantity sums matching items in that document. Recorded arrival is independent of the customer-line estimate. |
| reconciliation | allocated, unallocated, ready, received, unknown (Quantity), discrepancy Boolean | Complete root reconciliation, including unknown readiness. |
| availability | required, ready, forecasted, unknown_timing, next_quantity (Quantity), first_date, next_date, complete_date (Date?), status Code, pending_refresh, provisional, discrepancy (Boolean) | Exact root availability summary, including unknown timing. |
| availability.portion | id Opaque, order_id, order_bazar_id, packing_id, warehouse_code (ID?), source Code?, quantity Quantity, received, ready, pending_refresh, unknown_timing (Boolean), receipt_date, declared_date, estimated_date, arrival_date, effective_date (Date?), forecast_status, date_source, scope (Code?) | One root portion. unknown_timing means membership in unknown_portions. A ready row lacking a historical start is excluded from that group. Only effective_date contributes customer availability. |
| availability.event | date Date, quantity Quantity, cumulative_quantity Quantity | One dated group. quantity is incremental. cumulative_quantity includes confirmed readiness. |

Root types are REQUEST, QUOTATION, FACTOR and ORDER. Supply codes are WAREHOUSE, DOMESTIC and FOREIGN. Creation days use the relevant document item or Order. Product fields use the authorized displayed item. Document status means the node's primary public status. Packing accepts AVAILABLE, CUSTOMS and SHIPPED. Document and grouped status filters accept the following public codes, with no matches for a code absent at that layer.

```text
UNDER_REVIEW PRICE_INQUIRY WAITING_CUSTOMER_APPROVAL CANCELED SUPPLY_ORDER FACTOR
WAREHOUSE_STOCK DOMESTIC_SUPPLY FOREIGN_SUPPLY FOREIGN_PURCHASE_CONFIRMED
CHINA_WAREHOUSE SHIPPED CUSTOMS AVAILABLE WAITING_FINANCIAL_APPROVAL PACKING
SENT DELIVERED DELIVERY_CONFIRMED
```

Availability status, forecast_status, date_source and scope use the exact lowercase codes in the SUPPLY-API-03 dictionary above. The timing reader reuses qualified current evidence. Missing, stale, overdue, pending or invalid estimates cannot pass an effective-date filter. A declaration can still match declared_date. Raw stored Order dates, internal workflow names, supplier and customer identity, payments, prices, unrestricted search and descendant pruning are outside the registry.

### Relationship semantics and ordering

Conditions within a layer must hold on one record. Descendant predicates must share the same root-to-child path. A foreign Order of 10 plus a domestic Order of 100 cannot satisfy FOREIGN and quantity gte 50 together. A market node can satisfy both domestic and order conditions. A warehouse sibling cannot witness an Order condition. GIO and Packing predicates each bind one document under the same Order. This establishes no physical GIO-to-Packing allocation. Restricted Orders have no searchable shipment evidence.

When combined with a descendant predicate, a portion must belong to that invoice or particular claim. A Packing predicate also requires its exact Packing ID. Combined event and portion predicates share a referenced portion. Alternative quotation evidence absent from the root timeline cannot qualify as a root portion. Aggregate root, reconciliation and availability summary predicates always address the full root.

Use `ordering=<alias>` ascending, or prefix a single alias with a minus for descending. Default is `-root.created_at` using full timestamp precision. Nulls always sort last. Ties use fixed kind order cri, qi, fi, order then ascending integer row ID. Text and tracking identifiers sort lexically, quantities and IDs numerically. Dates use the qualified root summary. No sorting by a possibly ambiguous descendant.

```text
root.created_at root.tracking_id root.type root.row_id root.id root.number
root.quantity root.commitment_date reconciliation.allocated reconciliation.unallocated
availability.required availability.ready availability.forecasted availability.unknown_timing
availability.first_date availability.next_date availability.next_quantity availability.complete_date
```

Filtering and distinct counting precede ordering and slicing. Page numbers start at 1. page_size defaults to 50 and is clamped to 1–200. count, next, previous and results remain present. Links preserve query options. Out-of-range pages have empty results. Concurrent writes can still change membership across reads.

### Projection dictionary

Pass `fields.<layer>=key1,key2`. Select existing keys only. Unspecified masks retain existing fields. A child mask applies when its parent is included. Keys absent from a particular node or endpoint are never fabricated. List branch masks use branch and direct_order. Detail uses request, quotation, invoice, order (including OrderBazar) and warehouse for tree nodes. Supply masks also apply to invoice branches. The operational timeline mask applies to both the detail timeline and node events.

| Mask suffix | Selectable keys |
|---|---|
| detail | tracking_id summary tree timeline |
| summary | tracking_id customer origin item quantity pricing delivery supply transportation documents branches remaining_at_origin statuses is_partial |
| request | id type source_id children quantity item status delivery customer created_at pricing |
| quotation, invoice | All request keys plus document events |
| order | id type source_id children quantity item status delivery number supply_type legacy_supply_link status_breakdown created_at transportation prepayment gios packings events |
| warehouse | id type source_id children quantity item status delivery warehouse_code |
| branch | factor row_id quantity status factor_status statuses supply_statuses supply |
| direct_order | id number quantity supply_type |
| supply | types reconciliation availability |
| reconciliation | allocated unallocated ready received unknown discrepancy |
| availability | portions dated_events unknown_portions summary |
| availability.summary | required ready forecasted unknown_timing first_date next_date next_quantity complete_date status discrepancy pending_refresh provisional |
| availability.portion | id quantity source order_id packing_id order_bazar_id warehouse_code received receipt_date ready readiness_evidence declared_date estimated_date arrival_date effective_date forecast_status date_source scope pending_refresh qualifications |
| availability.event | date quantity cumulative_quantity portion_ids forecast_statuses qualifications |
| timeline | type title at node_id raw |
| gio | id quantity date |
| packing | id number quantity shipment_type status raw_state departure_date arrival_date delivery |

Mandatory keys remain when the object is included. These are tracking_id on detail and summary, id/type/source_id/children on tree nodes, factor/row_id on invoice branches, id on direct Orders, GIOs, Packings and portions, date/portion_ids on dated events and type/at/node_id on operational events. Selecting dated_events or unknown_portions without portions retains an ID-only portion index. Selecting existing status, pricing, raw or delivery objects never expands authorization or grants a filter on them.

### Limits, errors and cost

Up to 16 distinct filters, 25 values per in, 128 printable characters per scalar, 3–64 characters per contains with at least three after trimming, 96 field selections and 4,096 decoded key-plus-value characters across reserved parameters. No repeated reserved keys, duplicate mask entries or empty values. Unknown reserved fields, invalid types, unsupported operators, unsupported ordering and list-only options on detail return HTTP 400.

```json
{"code":"invalid_query","detail":"Invalid supply-tracking query parameter."}
```

Root type, tracking ID, integer row ID and creation day can be evaluated at discovery. Root document ID also narrows the database query. Other selections and sorts require at most 500 authorized candidate roots after discovery narrowing. A broader request fails before expensive hydration. Use a smaller root range. Lowering page_size alone cannot change this budget.

```json
{"code":"filter_limit","detail":"Narrow the authorized roots by identity, type or creation date."}
```

Missing mobile returns 400. Missing authentication returns 401. Authenticated active users outside both allowed roles receive 403. Unknown or inaccessible direct IDs receive 404. A valid list with no authorized matches returns 200 with count zero. Never use a real customer mobile in test logs.

Ordinary requests hydrate the page only. Derived predicates run on batches of 100 authorized roots. Document-only scans can defer the forecast reader until page selection. Timing selection and ordering evaluate exact reconciled values across every candidate before pagination. A tracking_id-only discovery projection skips summary hydration. Omitted timing, events and shipment evidence can skip reads unless required for selection or requested output. Cost still grows with fan-out and full timeline length. There is no portion limit, timeline truncation, approximate count, synchronous calculation or new cache.

### Synthetic integration examples

Use the same private backend authorization on each GET. These examples assume a synthetic request with linked quotation, invoice and Order, plus a separate invoice root. They illustrate shapes and are not runtime evidence.

```http
GET /api/v1/shop/supply-tracking/?mobile=09000000001&filter.request.id.eq=10&filter.quotation.row_id.eq=21&filter.invoice.id.eq=34&filter.order.supply_type.eq=FOREIGN&filter.order.quantity.gte=50&fields.summary=quantity
```

```json
{"count":1,"next":null,"previous":null,"results":[{"tracking_id":"cri:11","quantity":100}]}
```

```http
GET /api/v1/shop/supply-tracking/?mobile=09000000001&filter.root.type.in=FACTOR,ORDER&filter.availability.portion.packing_id.eq=71&filter.availability.event.date.gte=2027-01-01&ordering=availability.next_date&page=1&page_size=20&fields.summary=supply&fields.supply=availability&fields.availability=summary&fields.availability.summary=required,forecasted,next_date
```

```json
{"count":1,"next":null,"previous":null,"results":[{"tracking_id":"fi:50","supply":{"availability":{"summary":{"required":1200,"forecasted":1200,"next_date":"2027-01-03"}}}}]}
```

```http
GET /api/v1/shop/supply-tracking/fi:50/?mobile=09000000001&fields.detail=summary&fields.summary=quantity,supply&fields.supply=reconciliation&fields.reconciliation=allocated,ready
```

```json
{"tracking_id":"fi:50","summary":{"tracking_id":"fi:50","quantity":1200,"supply":{"reconciliation":{"allocated":1200,"ready":0}}}}
```

### Implementation and owner acceptance

`api/supply_tracking/query.py` validates the registry. `selection.py` matches authorized paths. `projection.py` restricts existing output. `views.py` and `services.py` integrate query parsing, candidate discovery, page hydration and detail reads. `summary.py` and `availability.py` retain private allocation-to-portion links during selection only. No link metadata is added to the response.

1. The owner completed the combined clean PostgreSQL run at d5b031d5. It includes the accepted 138 tests, both query-growth checks and the integrated regression labels. Inspect the printed synthetic twelve-portion projection. See [recorded results](../docs/scheduling/TEST_MATRIX.md#supply-api-05).
2. Separately confirm the isolated lab HTTP server actually serves these edits. Use a private synthetic Shop JWT and an authorized invoice root with twelve dated 100-unit Packing portions. The clean test database is disposable. Skip live checks and record BLOCKED if the separate lab lacks those fixtures.

```bash
(
  set -euo pipefail
  base=http://127.0.0.1:11001/api/v1/shop/supply-tracking/
  read -rsp 'Synthetic lab JWT only: ' jwt; printf '\n'
  read -rp 'Synthetic lab mobile: ' phone
  read -rp 'Canonical lab ID with 12 dated portions (fi:123 format): ' row
  [[ "$row" =~ ^fi:[1-9][0-9]*$ ]]
  read -rp 'One authorized Packing ID in that invoice: ' packing
  [[ "$packing" =~ ^[1-9][0-9]*$ ]]
  shop_lab_get() {
    local suffix=$1; shift
    printf 'Authorization: Bearer %s\n' "$jwt" |
      curl --noproxy '*' -sS -G -H @- --data-urlencode "mobile=$phone" "$@" "$base$suffix" -w '\nHTTP %{http_code}\n'
  }
  shop_lab_get '' --data-urlencode "filter.root.tracking_id.eq=$row"
  shop_lab_get '' --data-urlencode "filter.root.tracking_id.eq=$row" \
    --data-urlencode "filter.availability.portion.packing_id.eq=$packing" \
    --data-urlencode ordering=availability.next_date --data-urlencode page_size=1
  shop_lab_get "$row/" --data-urlencode fields.summary=quantity,supply \
    --data-urlencode fields.order=quantity,packings --data-urlencode fields.packing=shipment_type
  shop_lab_get '' --data-urlencode filter.order.price.gt=1
)
```

3. Expect HTTP 200 on the first three requests. Compare the first two full supply objects, all twelve identities and complete quantities. The third retains node relationships and Packing IDs. The last must return 400 invalid_query. Repeat with a different customer's IDs and a restricted Order. Confirm no inference, count inflation or unauthorized children.
4. Repeat the SUPPLY-API-02 and SUPPLY-API-03 checklists above. Use two equal creation timestamps and page_size=1 to check stable links and nulls last in both directions. Check the same-child negative example, a pending estimate and an unknown-time filter. Confirm a broad derived request above 500 candidates fails explicitly. No new UI. Recheck existing invoice and quotation pages and unchanged staff permissions in English LTR and Persian RTL. Record sanitized observations, query cost and Shop sign-off separately.

## Tracking authorization amendment

The owner superseded the former requirement for superusers to join shop. Both GETs use the same permission in `api/supply_tracking/views.py`. The registry description in `query.py` follows that rule. JWT authentication, other API permissions, group membership, business data, schemas, workers and images are unchanged. The service still selects customers from the supplied mobile and eligible CustomerExpert mappings. A superuser may supply a mobile under this same trusted-caller contract. No caller receives a global list or a direct-ID bypass.

**Owner technical PASS.** Six focused PostgreSQL tests passed in 11.627 seconds. The owner verified the isolation guards and teardown of `test_portal_test`. The earlier 206-test regression and benchmark predate this change. Manual and Shop acceptance remain open.

For reproduction only on the clean independent publication commit, first compare HEAD to the published SHA. Use the [isolated lab prerequisites](#isolated-owner-verification) without parallel runs. The pinned setup loads the original image, network and PostgreSQL guards and mounts this working tree. Copy the entire block into Bash. The script is passed as a command argument with standard input closed to child commands via /dev/null. Do not pipe a command stream into Bash. Require six passes and the final absent-database confirmation. Stop on any guard failure.

```bash
bash -euo pipefail -c '
cd /tmp/hf-quotation-publication-72c94ac7
base=d5b031d565de707ebd379e79453fe2605f65f1ac
test "$(git rev-parse HEAD^)" = "$base"
test -z "$(git --no-optional-locks status --porcelain --untracked-files=all)"
git rev-parse HEAD
setup=$(git show "$base:factor/SUPPLY_SCHEDULING.md" | sed -n "151,197p")
source <(printf "%s\n" "$setup")
cases=api.supply_tracking.tests.test_reconciliation.TrackingTests
supply_qa python manage.py test -v 2 \
  "$cases.test_jwt_roles_on_list_and_detail" \
  "$cases.test_inactive_superuser_denied_with_previously_issued_jwt" \
  "$cases.test_superuser_keeps_mobile_and_shared_order_scope" \
  "$cases.test_nested_customer_mismatch_and_direct_ids" \
  "$cases.test_shared_shipments_and_explicit_partial_receipt" \
  api.supply_tracking.tests.test_query.TrackingQueryTests.test_restricted_order_and_cross_customer_filters
supply_qa python manage.py shell -c "$guard"
' </dev/null
```

**Manual acceptance pending.** No new UI. Only use the reviewed lab server at http://127.0.0.1:11001 with synthetic JWTs, a mapped mobile A, an unmapped mobile and separate A/B invoices. Confirm the running lab actually serves the edits first.

1. For each role send GET `/api/v1/shop/supply-tracking/?mobile=<A>` and GET `/api/v1/shop/supply-tracking/fi:<A-row>/?mobile=<A>`. Require 200 on both for an active shop member and an active ungrouped superuser. Require 403 for ungrouped ordinary and staff-only users. Require 401 for a missing token and an existing token after superuser deactivation.
2. Compare the successful list and detail JSON for both allowed roles. Omit mobile for 400. An unmapped mobile gives zero list matches and 404 on detail. With mobile A, B-only filters return zero and direct B IDs return 404. On a shared 40/60 Order verify only 40 units, null prepayment flag and no shipment history. Check the original [staff screen checks](#owner-acceptance-and-regression) still apply. Keep private role results separate from the automated gate. No production calls.

## SUPPLY-API-05

**Shop backend integration guide.** The reviewed application checkpoint combines the accepted 02–04 work with published Portal changes through `4dcf22e4`. Its [combined gate](../docs/scheduling/TEST_MATRIX.md#supply-api-05) supersedes earlier pending instructions. No release, live account check, Shop verification or production action is implied.

* Start with the [access and reconciliation rules](#supply-api-02), [availability dictionary](#supply-api-03) and [126 filters, 18 sort keys and 18 projection masks](#supply-api-04). The mask table also inventories the complete unprojected keys for each object. This section defines the nested values, endpoint differences and end-to-end examples.
* Use the configured HTTPS Portal origin, including trailing slashes. The existing JWT pair endpoint is POST `/api/token/` with JSON string fields `username` and `password` held by the backend. Use the returned `access` token in `Authorization: Bearer <access>` on every GET. POST `/api/token/refresh/` with the `refresh` string for a new access token. POST `/api/token/verify/` with `token` checks validity only. Keep both tokens server-side. Never forward a client-selected mobile without verifying ownership. Redact mobile, page links and authorization from logs.
* Supply one local mobile such as the synthetic `09000000001`. Portal normalizes Persian/Arabic digits, spaces, hyphens, parentheses, international 0098, +98 (encode + as %2B), 98 and a ten-digit number starting with 9. CustomerExpert candidates match the phone suffix then normalized equality. Every distinct active, undeleted mapped customer with access_to_shop_info enabled is in scope. This is a trusted service assertion. Portal does not authenticate the phone owner.
* GET `/api/v1/shop/supply-tracking/?mobile=09000000001` returns canonical roots. Follow a returned ID via GET `/api/v1/shop/supply-tracking/fi:41/?mobile=09000000001`. Authorized child items can also be opened directly. Use `cri:<request item PK>` → `qi:<quotation item PK>` → `fi:<invoice item PK>` → `order:<regular Order PK>`. List roots are request items, quotation items without a request item, invoice items without either earlier item and independent Orders without a request or quotation item. An invalid link does not grant fallback access. Direct invoice or Order links can skip intermediate layers. Alternatives remain separate children. A warehouse allocation and OrderBazar are tree nodes only. Never convert a market ID into a regular Order ID.
* HTTP 200 list has integer count, nullable absolute next/previous URLs and results array. Follow links only on the trusted origin. Page and page_size fall back to 1 and 50 for nonintegers. HTTP 200 detail has tracking_id, summary, one tree and timeline array. Missing mobile gives 400 with detail "mobile query parameter is required." Inaccessible or unknown tracking items give 404 with detail "tracking item not found." Treat 401 as missing/invalid authentication and 403 as denied. Do not retry validation and limit errors unchanged. See [query limits](#limits-errors-and-cost).

### Reading a full response

Read keys by endpoint and node type. A projection can omit whole objects. An absent key differs from an explicitly withheld or unknown null. Empty arrays mean no visible entries. Never turn null into zero, false or a date. Treat identifiers precisely, number labels as display values and codes as stable integration values. Titles and workflow strings are localized. Keep raw workflow fields and Portal links private.

| Object | Values and interpretation |
|---|---|
| Summary | tracking_id string, customer object or null, origin, item, numeric quantity (nullable on incomplete source records), pricing, delivery, supply, transportation.methods (string array), documents, statuses and is_partial (boolean for more than one grouped status). Only non-Order list results add branches and remaining_at_origin. |
| origin | type REQUEST, QUOTATION, FACTOR or ORDER. List id is the document PK and row_id the item PK, equal on Orders. Detail id is the row PK and row_id is absent. number is a text or numeric document label with PK fallback. Detail uses the node source_id when there is no document object. Always navigate by tracking_id. |
| customer and item | Customer has integer id, title text and nullable integer shop_id. Item has nullable integer id, nullable sku and part_number text. Request items can supply customer labels without a product ID. |
| pricing | Nullable numeric agreed_amount, unit_price, discount_per_item, unit_price_after_discount and prepayment with boolean has_pre_payment and nullable numeric amount. Empty pricing has null amounts and false. For detail, the first visible invoice supplies pricing, then the first quotation, then the root. List pricing uses the selected invoice or quotation when available. Do not infer settlement or currency from these values. |
| delivery | Nullable recorded delivery_time string and commitment_date ISO day. A quotation can supply its recorded supply_date, an Order its customer commitment. List uses root delivery, detail prefers the first invoice then quotation then root. estimated_delivery_date, confirmed_delivery_date and delay_days remain null, health is "unknown" and source "not_implemented". Arrival estimates belong under availability only. |
| documents | request is null or an object with item id. quotation is null or a document. List factors is a document array. Detail factor is one document or null. Singular values cannot enumerate alternative branches. Quotation and Factor document objects have integer id, number and relative portal_url text. Factor adds document_type with code FACTOR or SUPPLY_ORDER and title. Links confer no staff permission. |
| branches | factors is an array of invoice items with factor document, integer row_id, numeric quantity, status and factor_status (same lifecycle), grouped statuses and supply_statuses (operational evidence), and line supply. direct_orders contains id, number, quantity and supply_type. remaining_at_origin is demand minus unique invoice row quantities, floored at zero. It differs from unallocated within a line. |
| status | Object with code, title and optional raw object with source and state (nullable text). Grouped statuses, supply_statuses and Order status_breakdown are arrays of code, title and numeric quantity. The regular Order headline follows its first breakdown or UNDER_REVIEW. Lifecycle status may take precedence over progress. See the [code list](#complete-filter-registry). |
| supply | types is an array of type and numeric quantity by recorded source. It may omit unresolved demand. reconciliation holds five numeric quantities and a boolean discrepancy. availability contains portions, dated_events, unknown_portions and summary. Use the scoped quantity rules above even when displayed commercial or operational totals differ. |
| tree | Each node has string id, type, integer source_id, numeric quantity, item, status, delivery and children array. Document item IDs start request_item:, quotation_item: and factor_item:. They include customer, pricing and nullable ISO created_at. Quotation and invoice add document and events. Use source_id with the tracking prefixes above for direct reads. |
| ORDER nodes | order: or market_order: plus PK. Both have number, supply_type, status_breakdown, transportation.method (nullable text), gios and packings. Regular Orders also have legacy_supply_link boolean, created_at, prepayment.has_pre_payment and events. Restricted regular Orders expose only the share, with null created_at, prepayment flag, method and commitment, and empty shipment/history arrays. Market nodes omit the regular-only keys. WAREHOUSE leaves use supply: plus location PK and nullable integer warehouse_code. |
| gios and packings | GIO entries have integer document id, numeric row quantity and recorded date. Packing entries have integer id, nullable number, numeric quantity summed for the Order, nullable shipment_type, status, raw_state, departure_date and arrival_date, plus delivery. Shipment dates are ISO values when known. Neither array grants independent ready credit. |
| timeline and events | Operational events use type WORKFLOW, GIO or a Packing status code, title, ISO at and string node_id. Workflow events may have raw.state and raw.current_state_name. Node events are workflow history. The separate detail timeline combines dated history with GIO and Packing progress. Never sum this timeline with dated_events. |

The unified reservation calculation now contributes received legacy warehouse Orders and other eligible OrderOrder claims once per item/warehouse. The invoice reader retains its existing receipt caps on modern claims. Legacy stock pressure may reduce readiness on Shop, invoice and linked quotation reads without exposing other customers. OrderBazar quantity follows the active allocation. An eligible fully released market Order disappears from active evidence, while protected procurement and historical numbers keep their published behavior. No change to write paths, lifecycle rules or forecast production.

### Complete synthetic examples

The following projected responses use independent synthetic fixtures as of 2026-12-30. IDs stand in for opaque response values. They are contract examples, not captured traffic. For **G** combined path filters, **H** date ordering with pagination and **I** detail field selection, see the three [complete query examples](#synthetic-integration-examples) above.

**A.** Warehouse 2 has one fully backed reservation. The historical start remains unknown.

```http
GET /api/v1/shop/supply-tracking/fi:41/?mobile=09000000001&fields.detail=summary&fields.summary=supply&fields.availability=summary
```

```json
{"tracking_id":"fi:41","summary":{"tracking_id":"fi:41","supply":{"types":[{"type":"WAREHOUSE","quantity":100}],"reconciliation":{"allocated":100,"unallocated":0,"ready":100,"received":0,"unknown":0,"discrepancy":false},"availability":{"summary":{"required":100,"ready":100,"forecasted":0,"unknown_timing":0,"first_date":null,"next_date":null,"next_quantity":0,"complete_date":null,"status":"confirmed","discrepancy":false,"pending_refresh":false,"provisional":false}}}}}
```

**B.** The 200-unit mixed line has 30 ready, 20 domestic with no date, 100 conditionally dated foreign units and 50 unallocated. Unknown readiness is 170. Unknown timing is 70.

```http
GET /api/v1/shop/supply-tracking/fi:42/?mobile=09000000001&fields.detail=summary&fields.summary=supply&fields.availability=summary
```

```json
{"tracking_id":"fi:42","summary":{"tracking_id":"fi:42","supply":{"types":[{"type":"DOMESTIC","quantity":20},
  {"type":"FOREIGN","quantity":100},
  {"type":"WAREHOUSE","quantity":30}],"reconciliation":{"allocated":150,"unallocated":50,"ready":30,"received":0,"unknown":170,"discrepancy":false},"availability":{"summary":{"required":200,"ready":30,"forecasted":100,"unknown_timing":70,"first_date":null,"next_date":"2027-01-08","next_quantity":100,"complete_date":null,"status":"conditional","discrepancy":false,"pending_refresh":false,"provisional":true}}}}}
```

**C.** Ten separately attributed Packings on one exclusive Order. Keep every opaque ID. An equal date would group IDs in one event without merging the portions.

```http
GET /api/v1/shop/supply-tracking/fi:43/?mobile=09000000001&fields.detail=summary&fields.summary=supply&fields.supply=availability&fields.availability.portion=quantity,source,order_id,packing_id,effective_date,scope&fields.availability.event=quantity,cumulative_quantity
```

```json
{"tracking_id":"fi:43","summary":{"tracking_id":"fi:43","supply":{"availability":{"portions":[{"id":"0000000000000000000000000000000000000000000000000000000000000065","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":201,"effective_date":"2027-01-01","scope":"packing"},
  {"id":"0000000000000000000000000000000000000000000000000000000000000066","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":202,"effective_date":"2027-01-02","scope":"packing"},
  {"id":"0000000000000000000000000000000000000000000000000000000000000067","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":203,"effective_date":"2027-01-03","scope":"packing"},
  {"id":"0000000000000000000000000000000000000000000000000000000000000068","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":204,"effective_date":"2027-01-04","scope":"packing"},
  {"id":"0000000000000000000000000000000000000000000000000000000000000069","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":205,"effective_date":"2027-01-05","scope":"packing"},
  {"id":"000000000000000000000000000000000000000000000000000000000000006a","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":206,"effective_date":"2027-01-06","scope":"packing"},
  {"id":"000000000000000000000000000000000000000000000000000000000000006b","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":207,"effective_date":"2027-01-07","scope":"packing"},
  {"id":"000000000000000000000000000000000000000000000000000000000000006c","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":208,"effective_date":"2027-01-08","scope":"packing"},
  {"id":"000000000000000000000000000000000000000000000000000000000000006d","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":209,"effective_date":"2027-01-09","scope":"packing"},
  {"id":"000000000000000000000000000000000000000000000000000000000000006e","quantity":100,"source":"FOREIGN","order_id":61,"packing_id":210,"effective_date":"2027-01-10","scope":"packing"}],"dated_events":[{"date":"2027-01-01","quantity":100,"cumulative_quantity":100,"portion_ids":["0000000000000000000000000000000000000000000000000000000000000065"]},
  {"date":"2027-01-02","quantity":100,"cumulative_quantity":200,"portion_ids":["0000000000000000000000000000000000000000000000000000000000000066"]},
  {"date":"2027-01-03","quantity":100,"cumulative_quantity":300,"portion_ids":["0000000000000000000000000000000000000000000000000000000000000067"]},
  {"date":"2027-01-04","quantity":100,"cumulative_quantity":400,"portion_ids":["0000000000000000000000000000000000000000000000000000000000000068"]},
  {"date":"2027-01-05","quantity":100,"cumulative_quantity":500,"portion_ids":["0000000000000000000000000000000000000000000000000000000000000069"]},
  {"date":"2027-01-06","quantity":100,"cumulative_quantity":600,"portion_ids":["000000000000000000000000000000000000000000000000000000000000006a"]},
  {"date":"2027-01-07","quantity":100,"cumulative_quantity":700,"portion_ids":["000000000000000000000000000000000000000000000000000000000000006b"]},
  {"date":"2027-01-08","quantity":100,"cumulative_quantity":800,"portion_ids":["000000000000000000000000000000000000000000000000000000000000006c"]},
  {"date":"2027-01-09","quantity":100,"cumulative_quantity":900,"portion_ids":["000000000000000000000000000000000000000000000000000000000000006d"]},
  {"date":"2027-01-10","quantity":100,"cumulative_quantity":1000,"portion_ids":["000000000000000000000000000000000000000000000000000000000000006e"]}],"unknown_portions":[],"summary":{"required":1000,"ready":0,"forecasted":1000,"unknown_timing":0,"first_date":"2027-01-01","next_date":"2027-01-01","next_quantity":100,"complete_date":"2027-01-10","status":"conditional","discrepancy":false,"pending_refresh":false,"provisional":false}}}}}
```

**D and F.** A provisional Packing estimate survives alongside one pending Packing and an unallocated balance. The latter two have no eligible date.

```http
GET /api/v1/shop/supply-tracking/fi:44/?mobile=09000000001&fields.detail=summary&fields.summary=supply&fields.supply=availability&fields.availability.portion=quantity,source,packing_id,forecast_status,pending_refresh,effective_date,qualifications&fields.availability.event=quantity,cumulative_quantity,forecast_statuses
```

```json
{"tracking_id":"fi:44","summary":{"tracking_id":"fi:44","supply":{"availability":{"portions":[{"id":"000000000000000000000000000000000000000000000000000000000000012d","quantity":100,"source":"FOREIGN","packing_id":401,"forecast_status":"provisional","pending_refresh":false,"effective_date":"2027-01-06","qualifications":["provisional_china_default"]},
  {"id":"000000000000000000000000000000000000000000000000000000000000012e","quantity":100,"source":"FOREIGN","packing_id":402,"forecast_status":"pending","pending_refresh":true,"effective_date":null,"qualifications":["pending_refresh"]},
  {"id":"000000000000000000000000000000000000000000000000000000000000012f","quantity":50,"source":null,"packing_id":null,"forecast_status":null,"pending_refresh":false,"effective_date":null,"qualifications":["unallocated"]}],"dated_events":[{"date":"2027-01-06","quantity":100,"cumulative_quantity":100,"portion_ids":["000000000000000000000000000000000000000000000000000000000000012d"],"forecast_statuses":["provisional"]}],"unknown_portions":["000000000000000000000000000000000000000000000000000000000000012e","000000000000000000000000000000000000000000000000000000000000012f"],"summary":{"required":250,"ready":0,"forecasted":100,"unknown_timing":150,"first_date":"2027-01-06","next_date":"2027-01-06","next_quantity":100,"complete_date":null,"status":"conditional","discrepancy":false,"pending_refresh":true,"provisional":true}}}}}
```

**E.** Only the scoped 40 units appear. Do not infer the size, payment or movement of the shared Order from this node.

```http
GET /api/v1/shop/supply-tracking/fi:45/?mobile=09000000001&fields.detail=tree&fields.invoice=quantity&fields.order=quantity,supply_type,created_at,prepayment,transportation,gios,packings,events
```

```json
{"tracking_id":"fi:45","tree":{"id":"factor_item:45","type":"FACTOR","source_id":45,"quantity":40,"children":[{"id":"order:81","type":"ORDER","source_id":81,"quantity":40,"supply_type":"FOREIGN","created_at":null,"prepayment":{"has_pre_payment":null},"transportation":{"method":null},"gios":[],"packings":[],"events":[],"children":[]}]}}
```

**H and I.** Two matching roots, highest quantity first. Use the next link unchanged to fetch page two.

```http
GET /api/v1/shop/supply-tracking/?mobile=09000000001&ordering=-root.quantity&page=1&page_size=1&fields.summary=quantity
```

```json
{"count":2,"next":"https://portal.example.invalid/api/v1/shop/supply-tracking/?mobile=09000000001&ordering=-root.quantity&page=2&page_size=1&fields.summary=quantity","previous":null,"results":[{"tracking_id":"fi:43","quantity":1000}]}
```

### Owner-only access and release checks

In a private interactive terminal in the approved Portal environment, use the existing configured Django Python and PostgreSQL connection. First independently identify the actual account used by the Shop backend and verify each trusted backend ID against the owner inventory. Do not copy credentials, customer records or the membership list into evidence. This read-only check compares all group members including inactive accounts, without printing identities. A missing group, inactive backend, mismatch or unverifiable roster blocks release. This audit checks the backend roster only. Active superusers can independently use the API without group membership. Membership alone cannot establish trust. No account change is authorized.

```bash
python manage.py shell -c '
from getpass import getpass
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection, transaction
backend = int(getpass("Expected Shop backend numeric user ID: "))
approved = {int(v) for v in getpass("All trusted backend user IDs, comma separated: ").split(",")}
with transaction.atomic():
    with connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")
    group = Group.objects.get(name="shop")
    members = dict(get_user_model()._base_manager.filter(groups=group).values_list("pk", "is_active"))
    valid = members.get(backend) is True and set(members) == approved
    print("member_count", len(members), "backend_active_member", members.get(backend) is True,
          "exact_roster", set(members) == approved)
    if not valid:
        raise SystemExit("STOP. Service authorization review required.")
'
```

### Integrated performance and manual gate

The owner completed the [guarded regression and benchmark](#isolated-owner-verification) before the authorization amendment. No production data. The opt-in `api.supply_tracking.tests.benchmark` creates synthetic canonical invoice rows in the disposable database. Each ten comprise five warehouse, three market, one unassigned and one foreign Order with twelve 100-unit Packing rows and saved Order shipment evidence. Forecast recalculation is **fixture setup only**. Actual requests use an in-process authenticated client. The harness rejects requests-library HTTP calls and watches default-connection SQL during each GET.

| Candidates | Default and invoice product filter | availability.forecasted gt 0 ordered by next_date | Projection comparisons |
|---|---|---|---|
| 50 / 100 / 200 / 500 | 50 / 100 / 200 / 500 matches, 50 returned | 5 / 10 / 20 / 50 matches, all returned | Compare item and quantity only against default, then quantity only against calculated. |
| 501 | No blanket limit on ordinary page hydration | Expect HTTP 400 filter_limit, then one match narrowed by root.row_id | Lower page_size alone cannot fix excess work. |

Log one warm-up followed by three measurements per case. CSV shows root count, case, status, matched total, median and maximum milliseconds, maximum SQL count and maximum uncompressed response bytes. Timings include dispatch, JWT verification and rendering, excluding fixture creation, token issuance, network and client decoding. Record revision, hardware, concurrent load, settings and teardown. Compare equivalent projections, step changes at 100-root batches and maximum fan-out against the owner's latency, memory and payload budgets. These are warm single-client checks, insufficient to establish concurrent production capacity. At 500 a timing scan may hydrate five full batches before slicing. Broad document scans can add a separate page read. The cap bounds candidate roots only. The [recorded measurements](../docs/scheduling/TEST_MATRIX.md#supply-api-06) show the cost of broad calculated scans. Retain the approved 500-candidate guard. Production concurrency and capacity remain unverified. If unacceptable, record the failing case and narrow by root before retrying. Do not approximate counts or shorten timelines.

1. Complete the [access, isolation and staff checks](#owner-acceptance-and-regression) on the exact revision in the isolated lab. Use the [synthetic GETs](#manual-acceptance-for-supply-api-03) and [query checks](#implementation-and-owner-acceptance). No new UI. A stale lab mount or absent fixtures means BLOCKED for manual HTTP acceptance.
2. On existing synthetic invoices verify 60 modern plus 35 received legacy plus 5 independent legacy claims consume 100. A duplicate linked 35 does not consume another 35. With backing of 99 the modern claim cannot be confirmed. Compare prearranged market snapshots for 1,200 demand before and after reduction to 500 (700 unallocated) and full release (1,200 unallocated, no market child or filter match). Preserve protected market rows and official/price/description behavior through the authorized quotation-to-safe-invoice navigation.
3. Check all four layers, the mixed and ten-portion examples, provisional and pending dates, independent events, restricted nulls and default unprojected keys. Compare before/after allocation, reservation, workflow, revision and refresh rows and inspect isolated SQL and outbound logs. Any tracking mutation, new forecast, outbound integration, unrelated child, missing portion or incorrect total fails the gate.
4. Separately require the Shop owner to verify existing requests and models with additive keys, absent optional keys, nulls and empty arrays, pagination links, roles, authorized mobile selection and customer presentation. Synthetic Portal results cannot establish consumer compatibility. Record technical, manual, access, capacity and Shop results separately before any publication decision. A3/A4 attribution work remains paused.

## SUPPLY-API-06

**Independent Shop integration only, 2026-12-31.** The owner authorized publication to [feature/shop-supply-tracking-api](https://github.com/mejomba/micmod_ai/tree/feature/shop-supply-tracking-api) in micmod_ai. Use the full Portal checkout. The reviewed application at `d5b031d565de707ebd379e79453fe2605f65f1ac` includes shared reservation, invoice, quotation, shipment and policy evidence. The branch adds the [authorization amendment](#tracking-authorization-amendment) and documentation. No Shop code, new dependency, migration, worker, configuration or Docker change.

[Owner evidence](../docs/scheduling/TEST_MATRIX.md#supply-api-06) separates the 206-test and benchmark passes from the later six authorization cases. Retain the 500-candidate expensive-filter guard and complete timelines. Performance work and A3/A4 remain deferred.

| Remaining gate | Status and next action |
|---|---|
| Manual HTTP and Portal | Pending. Use the [role and isolation checks](#tracking-authorization-amendment) and [existing staff and shipment checklist](#integrated-performance-and-manual-gate) on a verified isolated lab. No detailed observations recorded. |
| Shop consumer | Pending separate approval and acceptance. Verify unfiltered requests, nullable restricted fields, additive objects, complete shipment dates, pagination and optional query masks with the actual consumer. |
| Development integration | Not authorized. Common base `4dcf22e4`. Published mejomba_dev `330586db` includes HOTFIX-004, absent here. Recheck live tips and reconcile warehouse selection and reservation behavior under a separate decision. |
| Production | Not authorized. Require private [backend roster review](#owner-only-access-and-release-checks), separate release approval, recovery point, image and source-mount checks, migration-plan review and rollout authorization. No deployment, policy change or automation action in this phase. |

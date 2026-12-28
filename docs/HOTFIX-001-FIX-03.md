# HOTFIX-001-FIX-03 | Customer Pricing Type

[History and previous evidence](HOTFIX-001.md) · [Shared lab checks](HOTFIX-001-FIX-02.md#shared-isolation-checks)

**Owner accepted the production RC on 2026-12-28.** See the [final HOTFIX-001 record](HOTFIX-001.md#final-owner-acceptance--2026-12-28) for the tested revisions, owner evidence, lab exceptions and outstanding production checks. The original FIX-03 commands use the earlier development parent and lab setup. Do not use them as release preflight or as evidence that the tracked browser driver ran unchanged.

## Trace and decision

The label key in assets/lang/fa.json is payment_method. Quotation and Factor both declare a nullable, blankable CharField of length 10 with micmod_base/base.py PaymentMethod choices. Cash is `0,Cash`, one month `3,1 Month`, two months `6,2 Month` (default), three months `9,3 Month` and four months `12,4 Month`. The comma is part of the stored string. QuotationForm includes it for create/edit subject to workflow controls. Its refresh_prices callback concerns quotation pricing. Factor imports the existing final unit price.

Before FIX-03 the scoped factor/views.py prefactor_json omitted the code and safe_factor_create.html PF.factorFields had no assignment. The initial default therefore survived selection. FactorEditForm lists the field before sale_type and outside select2_fields. Both safe templates use iter_editable and render_field_by_order to render a native select named payment_method with ID id_payment_method. No competing assignment was found. The legacy search response is a different contract.

FIX-03 returns the stored code as a JSON string, normalizing null or empty to the select's blank option. The existing scoped setter assigns the value only to an enabled select. Cancelling before selection preserves the old value. No selection leaves the default intact. SafeFactorView.post validates the allowed FactorEditForm fields and saves the submitted choice. Invalid codes fail choice validation. Display-only fields are removed. A saved Factor reopens from its own instance. No server re-import, pricing callback, new role or change to payment terms.

## Field audit

Scope is interactive safe creation with sequential successful requests. CORRECT denotes static agreement with that contract. It does not imply FIX-03 execution. DEFECT CONFIRMED describes the pre-change finding. Q means the authenticated quotation detail scope. H means workflow-editable Factor header, I means permitted formset fields including hidden linkage, P means the existing sales payment editor gate. A dash means no transfer. Header and item saves use the existing validated forms.

| Business label | Quotation source | JSON key | Factor destination | Widget type | Assignment handler | Replacement behavior | Persistence | Authorization | Status |
|---|---|---|---|---|---|---|---|---|---|
| Quotation | pk | id | q | Select2 | user selection | cancellable before change | q FK | H, see scope risk | RUNTIME VERIFICATION REQUIRED |
| Customer | customer_party_id.sepidar_party_id | customer_party_id, customer_name | customer_party_id | Select2 | setSelect2ByName | select ID | FK | Q/H | CORRECT |
| Currency | currency_ref.pk | currency_ref, currency_name | currency_ref | Select2 | setSelect2ByName | select ID | FK | Q/H | CORRECT |
| Sale type | sale_type.pk | sale_type, sale_type_name | sale_type | Select2 | setSelect2ByName | select ID | FK | Q/H | CORRECT |
| Customer Pricing Type | payment_method | payment_method | payment_method | select | setSimple | code or blank | optional choice | Q/H | DEFECT CONFIRMED |
| Description | description | description | description | textarea | setSimple | text or blank | text | Q/H | CORRECT |
| Type 1 | is_official | is_official | is_official | checkbox | setSimple | Boolean checked | Boolean | Q/H | CORRECT |
| Document discount | self_discount | self_discount | self_discount | numeric | setSimple | value or zero | number | Q/H | CORRECT |
| Payment terms | sale_type_multi_condition | sale_type_multi_condition | same | editor and hidden JSON | sac:prefactor-loaded | independent confirmation | normalized JSON, creation fallback | Q/P | CORRECT |
| Source line | line.pk | rows[].qi | qi | hidden | addFactorRowFromData | rebuild | FK | Q/I | CORRECT |
| Product | goods_code_fk.pk | rows[].goods_id | goods_code | text | row goods assignment | replace by portal key | FK | Q/I | CORRECT |
| Part number | goods_code_fk.part_number | rows[].part_number_show | part_number_show | text | rowFields | rebuild | text | Q/I | CORRECT |
| Quantity | quantity | rows[].quantity | quantity | numeric | rowFields | rebuild | number | Q/I | CORRECT |
| Unit price | final_price | rows[].price | price | numeric | rowFields | rebuild | number | Q/I | CORRECT |
| Unit discount | discount_per_item | rows[].discount_per_item | discount_per_item | numeric | rowFields | rebuild | number | Q/I | CORRECT |
| Supply | product and quantity | goods_id, quantity | supply_locations | supply panel | loadSupplyFragment | reload options only | Factor allocations | Q/I | INTENTIONALLY NOT INHERITED |
| Official adjustment | official_value | — | official_value | numeric | none on selection | retained | header | H | BUSINESS DECISION REQUIRED |
| Delivery timing | header and line delivery_time | — | delivery_time | workflow choice | none | retained or new line default | workflow form | H/I | BUSINESS DECISION REQUIRED |
| Exchange rate | rate | — | rate, currency_amount | numeric where exposed | none | retained | local rate | H | BUSINESS DECISION REQUIRED |
| Additional charges | addition, duty, tax | — | addition, duty, tax | hidden at creation | none | retained | local fields | workflow | BUSINESS DECISION REQUIRED |
| Request links | customer_request, customer_request_item | — | corresponding links | workflow fields | none | no copy | independent links | workflow | BUSINESS DECISION REQUIRED |
| Dates | request_date, expiration_date | — | no matching date field | — | inactive date mapping | none | Factor timestamps | system | INTENTIONALLY NOT INHERITED |
| Totals and tax calculation | totals | — | calculated totals | footer and hidden inputs | refreshOfficialPrices | recompute | nullable total_price issue | system | DEFECT CONFIRMED |
| Pricing inputs | customer_grade, market_grade, q_price_setting, line price_method | — | no matching header controls | — | final price only | no copy | source only | quotation | INTENTIONALLY NOT INHERITED |
| Sales notes and approvals | description_sales, status, sales_admin_confirm | — | separate workflow | workflow controls | none | independent | local history | workflow | INTENTIONALLY NOT INHERITED |
| Logistics and identity | source identifiers, tracking, shop and ERP state | — | address, delivery, packing, tracking and ERP IDs | mixed | none | independent | local records | workflow | INTENTIONALLY NOT INHERITED |

## Separate findings, unchanged

- **High, authorization review required.** factor/select2.py uses Quotation.objects.all(). SafeFactorView.get_initial uses an unscoped pk lookup and customer/currency aliases that differ from the actual form names. The q form field also needs an independent relationship validation review. Apply a consistent access queryset and test direct initialization and submitted links separately before expanding import to those paths. No new pricing field was added to the direct initialization path. The guarded JSON endpoint still denies out-of-scope detail.
- **High, replacement consistency.** The handler applies every completed response and only alerts on failure. Rapid selections or a failed fetch can leave the selected ID and fields inconsistent. Review request ordering and rollback on failure separately. Wait for each import during acceptance.
- **Medium, incomplete source records.** Nullable customer, currency and line product relations are dereferenced before fallback labels in prefactor_json. Missing links can fail import. Agree on rejection versus partial import and validate before serialization.
- **Medium, pricing presentation.** Factor list data in factor/views.py uses q.get_payment_method_display() for q__payment_method. A manual Factor override can differ. Confirm whether that column should show source or Factor pricing. Use safe detail and ORM for acceptance.
- **Financial decisions.** Direct initialization includes official_value while interactive selection omits it. Factor.payment uses q.addition while the browser uses the Factor adjustment. Confirm discount, delivery, exchange, request links and charge ownership before aligning paths. Keep the existing nullable total_price, console and legacy route findings in the module history separate.

## Historical FIX-03 development execution

Use a dedicated Bash session on the existing lab host. Stop on any drift, missing prerequisite, wrong project, new warning requiring investigation, error, skip or count mismatch. Preserve previous drafts and logs. No port 1000 operations, rebuild, base seed, volume deletion or production services.

### 1. Committed revision and isolation

```bash
set -euo pipefail
cd /tmp/hf001fix
l=/tmp/hf001lab
old=fe9174f8a9b2756cc9a6b3c4b0bcee8517a0d904
target=a29043257b93d84afe45676f36166bd3a1b64b92
test "$(gh api user --jq .login)" = mejomba
test "$(git remote get-url origin)" = https://github.com/mejomba/micmod_ai.git
test "$(git branch --show-current)" = hotfix/001-factor-official-inheritance
test "$(git rev-parse HEAD^)" = "$old"
test "$(git rev-parse backup/pre-hotfix-001-fix-03-fe9174f8)" = "$old"
test "$(git rev-parse origin/mejomba_dev)" = "$target"
test "$(git ls-remote origin refs/heads/mejomba_dev | cut -f1)" = "$target"
test -z "$(git status --porcelain)"
git diff --check "$old" HEAD
git log -1 --format='%H %s'
```

Compare HEAD to the full FIX-03 SHA in the handoff. Run both blocks under [Shared isolation checks](HOTFIX-001-FIX-02.md#shared-isolation-checks) now, then return here. They define runweb and absent and verify the host-only port, internal network, mounts, private credentials, temporary media, PostgreSQL db/portal_test, absent test_portal_test, migration settings and isolated hf001_stock. Do not execute historical FIX-02 tests or draft commands.

### 2. Mounted files and running process

```bash
for file in factor/views.py "$tpl" factor/fixtures_hotfix_001_fix02.py; do
  git show "HEAD:$file" | cmp - "$file"
  "$l/portal" exec -T web cat "/app/$file" | cmp - "$file"
done
web_started() { docker inspect -f '{{.State.StartedAt}}' "$("$l/portal" ps -q web)"; }
web_started
```

This lab runs Django with --noreload. If web has not restarted since the Python and template changes, restart only the isolated web service. Wait for login to return 200. Repeat isolation and mount checks after restart.

```bash
"$l/portal" restart web
web_started
"$l/portal" ps
test "$(curl --retry 10 --retry-connrefused --retry-delay 2 -fsS -o /dev/null -w '%{http_code}' http://127.0.0.1:11001/account/login/)" = 200
```

The safe Factor routes expose no Git revision endpoint. Record the start time and verify the actual changed behavior below. A matching mount or start time alone cannot establish what Django serves.

### 3. Clean database and component regressions

```bash
absent
runweb test factor micmod_base payment inquiry order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm -v 2
absent
node --test factor/tests_js/*.cjs inquiry/tests_js/*.cjs tools/test_trade_payment_calendar.js
python3 factor/browser_hotfix_001.py
```

Expect 228 Django tests including 19 in factor.test_hotfix_001, five JS files and one Chrome component check. Require zero failures, errors and skips. Use migrations and a clean database without --keepdb. Never approve recreation of an unexpected database. No concurrent runner. For a separate diagnostic use `absent && runweb test factor.test_hotfix_001 -v 2`. Stop on any disagreement.

### 4. Authenticated response and loaded JavaScript before draft creation

```bash
portal_check() {
  NODE_PATH="$l/node_modules" HF001_CREDENTIALS="$l/credentials.json" node factor/browser_hotfix_001_portal.cjs "$@"
}
portal_check --verify-runtime
```

Expect one verification message and exit zero. The existing browser script signs in as hf001sales, fetches /factor/view/safe/, compares the inline PF handler in the actual HTTP body and DOM against the local template, inspects the active mapping and functions, checks the visible default and FormData, and requests 8101 JSON from the running view. This mode creates no drafts. A stale response blocks testing. Restart only web as above if needed and repeat checks. Persistent mismatch requires investigation. The full run repeats this guard.

### 5. Additive pricing samples, integrated suite and saved rows

```bash
"$l/portal" exec -T -e HF001_FIX03=hf001fix web python manage.py shell -c 'from factor.fixtures_hotfix_001_fix02 import prepare; prepare(pricing=True)'
log=$(mktemp "$l/fix03-XXXXXX")
portal_check | tee "$log"
test "$(grep -c '^PASS ' "$log")" = 10
ids=$(sed -nE 's|^PASS selection.* /factor/view/safe/([0-9]+)/$|\1|p' "$log" | paste -sd, -)
"$l/portal" exec -T -e FIX03_IDS="$ids" web python manage.py shell <<'PY'
import os
from factor.models import Factor
ids = list(map(int, os.environ['FIX03_IDS'].split(',')))
assert len(ids) == len(set(ids)) == 8
default = '6,2 Month'
expected = [
    (8101, True, 'HF001-8101', 180, 1980, default),
    (8102, False, 'HF001-8102', 0, 1800, default),
    (8101, False, 'Manual HF001-8101', 0, 1800, default),
    (8102, True, 'Manual HF001-8102', 180, 1980, default),
    (8203, False, '', 0, 3700, default),
    (8301, True, 'HF02 Alpha', 510, 5610, '0,Cash'),
    (8302, False, 'HF02 Beta', 0, 5640, '3,1 Month'),
    (8303, False, '', 0, 3700, ''),
]
for pk, (q, flag, text, tax, total, code) in zip(ids, expected):
    f = Factor.objects.get(pk=pk, creator_user__username='hf001sales')
    assert (f.q_id, f.is_official, f.description or '', f.payment_method or '') == (q, flag, text, code)
    assert f.payment[-2:] == (tax, total)
    line = f.factoritem_set.get()
    src = f.q.quotation.get()
    assert (line.qi_id, line.goods_code_id, line.quantity, line.price, line.discount_per_item) == (src.pk, src.goods_code_fk_id, src.quantity, src.final_price, src.discount_per_item)
    assert f.q.payment_method == {8301:'0,Cash', 8302:'9,3 Month', 8303:None}.get(q, default)
    assert f.q.is_official == (q in (8101, 8301))
    assert (f.q.description or '') == text.removeprefix('Manual ')
    print('PASS saved draft', pk)
PY
git status --short --branch
```

The helper reuses FIX-02 products unchanged and inserts only missing pricing quotations and lines in one transaction. Conflicts stop the run. Never edit or remove an old record to resolve one. Expect ten integrated checks (two access checks and eight new drafts), then eight ORM passes. Keep partial runs. Report commit, settings, counts, new draft IDs and sanitized errors separately.

## Manual acceptance

Use http://127.0.0.1:11001/account/login/ as hf001sales (sales_user with Factor and item add/change/view, cp_factor_sales, cp_factor_item_sales and quotation view). Use hf001denied in a separate private session. All paths use this base. Keep extra tax, additions and official adjustment at zero. No new UI. Each new quotation mirrors the [FIX-02 matrix](HOTFIX-001-FIX-02.md#manual-acceptance-matrix) row listed below except for pricing and its own line ID.

| ID | Mirrors | Customer Pricing Type | Description / Type 1 | Part, quantity × price, unit and document discounts | Tax / total | Cash / balance / date |
|---|---|---|---|---|---|---|
| 8301 | 8201 | Cash | HF02 Alpha / on | HF02-A, 3 × 2000, 100 and 10% | 510 / 5610 | 2244 / 3366 / 2027-02-01 |
| 8302 | 8202 | Three Months | HF02 Beta / off | HF02-B, 4 × 1500, 60 and 2% | 0 / 5640 | 1692 / 3948 / 2027-02-02 |
| 8303 | 8203 | blank | empty / off | HF02-C, 5 × 800, 20 and 5% | 0 / 3700 | 740 / 2960 / 2027-02-03 |

1. Read /micmod_base/quotation/view/8301 and /factor/prefactor/8301/json/ and repeat for 8302 and 8303. Expect the stored codes above and an empty JSON string for 8303. Do not edit sources.
2. Open /factor/view/safe/. In the top header check Customer Pricing Type beside the sale fields. Without a quotation expect Two Months. Verify manual choice, then reopen a fresh form. Select 8301 by ID. Expect Cash, customer 77001, Rial, sale type 53 and the first row above. Expand payment terms and compare the line, tax and footer.
3. Select 8302 and cancel the first prompt. Close the dropdown. Expect 8301, Cash and all previous values intact. Retry and confirm both prompts. Expect Three Months and the full 8302 row. Return to 8301 and verify Cash. Wait for each load.
4. Save 8301 as a draft. Separately select 8302, manually choose One Month and save. In a third form replace 8302 with 8303. Confirm blank pricing and description and save. Use the fixed Save Draft button only. Refresh /factor/view/safe/<new-id>/ after each redirect. Verify the saved choice, line and schedule, and unchanged quotation values. Read the older /factor/view/safe/8/ without saving.
5. Repeat the prior matrix for 8101–8102 and 8201–8203 including description edits, Type 1 overrides, no-quotation controls, list and legacy screens. Verify native select keyboard use, RTL/LTR labels and footer access at desktop and 390 × 844.
6. Sales must get 404 on /factor/prefactor/8103/json/. Signed out expect login redirect on /factor/prefactor/8101/json/. As hf001denied expect 404 there and 403 on safe creation. No unauthorized payload or save. The form tests cover forged display-only input and invalid codes.

Record each PASS, FAIL or BLOCKED with date, role, URL, revision and sanitized evidence. Any discrepancy blocks acceptance. No schema, build, worker, dependency, production seed or backfill. An authorized rollback would restore the previous view and create template together from the FIX-03 backup, retaining FIX-01 and FIX-02. Leave records intact. Require technical results, manual approval and separate integration authorization before merging into the reverified mejomba_dev target.

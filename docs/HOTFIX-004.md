# HOTFIX-004 — Safe Factor warehouse selection

**Owner accepted HOTFIX-004 on 2026-12-30.** All 369 automated checks passed. The owner approved all seven manual scenarios, including a replacement for MAN-05. The supplemental read-only ORM check passed. Authorization covers fast-forward integration and publication to `mejomba_dev` only. Production remains outside this approval.

## Development log and references

On 2026-12-30 the authenticated GitHub account was `mejomba`. The fetched [development baseline](https://github.com/mejomba/micmod_ai/commit/4dcf22e4b57637903b3b30317440a2972e66454a) on `origin/mejomba_dev` was `4dcf22e4b57637903b3b30317440a2972e66454a`, including accepted HOTFIX-003. The local recovery branch `backup/pre-hotfix-004-4dcf22e4` points there. The tested implementation on `hotfix/004-sample-warehouse` in `/tmp/hf004-sample-warehouse` is `223643d568ff4a5ef65e30b7cf825fecc5c6160c`. Its sole parent is the development baseline. The verified pre-integration reference `backup/pre-hf004-integration-4dcf22e4` also points to that baseline. This acceptance update changes only this guide.

Read-only comparison verified [production main](https://github.com/mejomba/micmod_metronic/commit/d1cc6a1331dbb8c8857650444386c4b0eb3178ec) at `d1cc6a1331dbb8c8857650444386c4b0eb3178ec` and both ancestors below. These are repository references. They do not establish which code is deployed.

- [1a380d75a8df6f633e21a88a28e14a49cd627e60](https://github.com/mejomba/micmod_metronic/commit/1a380d75a8df6f633e21a88a28e14a49cd627e60) added Resalat to the Central-only stock query.
- [e1d9f67eb776b1d29033d018c0dbcf3ae50a990a](https://github.com/mejomba/micmod_metronic/commit/e1d9f67eb776b1d29033d018c0dbcf3ae50a990a) carried the two-code choice into unified warehouse selection. Production main uses one set for 2 and 73. Development still used two separate literals for 2, excluding Resalat and Sample from both new-row totals and cards.

Only the relevant selector pattern was applied. No production commits were imported. [BACKLOG-SYNC-001](BACKLOG.md#backlog-sync-001) defers the wider provenance audit. BACKLOG-TRADE-001 remains open before commercial supply can be enabled.

## Scope and invariants

- `factor/services/supply.py` is the only application change. In `attach_supply()`, define `selectable_warehouse_codes = {2, 61, 73}`. Copy the set for batch totals and potential transfer sources, adding existing warehouse codes. Render the sorted union of selectable codes and each row's own valid codes. Never expose a different row's unlisted code as a new choice.
- [Unified reservations](unified-warehouse-reservations.md) use the SKU-keyed 120-second snapshot and active legacy and Safe Factor totals per portal item PK and warehouse. Positive physical stock makes a card visible. Free stock subtracts active reservations. An existing row keeps its current quantity available even if physical stock is zero or missing. A stock name comes from the snapshot with the existing Order map as fallback.
- The existing create and edit panels consume the same cards. A row can use one warehouse, and separate rows can use different warehouses. Fresh stock is read for free-stock creation and growth. Transfer source checks, actor policy, posted-Factor restrictions, reductions, releases, locks and audit paths are unchanged. The selector controls offered choices. This change adds no server-side warehouse allowlist or new permission. The existing transfer permission hook allows transfers subject to the other source and workflow checks.
- Safe invoice lines resolve the warehouse through the selected WhReserve. `SepidarDataFactory.get_invoice_data` uses that code for each item's `stockref`. No changes to legacy supply fields, quotation payloads, receipts, commercial or market orders, scheduling, Packing, UI, models or validation.
- `factor/test_unified_warehouse_reservations.py` adds ten methods. `tools/hf004_verify.sh` and `tools/hf004_lab.py` are owner-only verification helpers. Documentation changes are this guide, `docs/unified-warehouse-reservations.md` and `docs/BACKLOG.md`.

Static Python compilation without imports, Bash syntax and Git whitespace checks passed. Static comparison confirmed all 14 original warehouse test methods are unchanged. The six lab wrapper, settings, Compose and simulator file hashes matched the previous runbook. Live mount, database and process checks belong to the owner.

## Final acceptance evidence

The owner ran the checks in the isolated `hf001fix` laboratory. The acceptance review inspected the existing files under `/tmp/hf001lab/hf004-i58ZVfss` without executing any tests or querying the databases. The `revision` file identifies the tested implementation above. All 14 entries in `source.sha` matched the archived source, the worktree and the accepted Git blobs. The `verified` marker covers the automated stage only.

| Owner-executed suite | Passed | Inspected evidence |
| --- | ---: | --- |
| Clean Django/PostgreSQL | 350 | `django.log` records 350 discovered and run in 192.139 seconds, OK and teardown of `test_portal_test`. Includes 24 warehouse methods |
| JavaScript | 5 | `javascript.log` records zero failures, cancellations or skips |
| Chrome component | 1 | `chrome.log` confirms official status switching, POST, totals, rows and schedule |
| Integrated Chrome | 13 | `navigation.log` includes drafts 100–109, both quotation entry points, failed import recovery and access denials |
| **Automated total** | **369** | **No suite failures, errors or skips reported** |

`runtime.log` confirms authenticated HTML, the loaded import handler, default, payment script and navigation. The browser logs retain the known null `classList` access, `dueDate.flatpickr is not a function` and `module is not defined` diagnostics. The Django log also contains handled missing-request user diagnostics during synthetic saves. These messages did not fail the recorded checks. Their wider impact remains unverified.

### Owner manual decision and MAN-05 replacement

The owner approved **7/7** portal scenarios. MAN-01–03 covered access, warehouse choices, limits and draft persistence. MAN-04 covered growth, reduction and removal on Factor 111. MAN-06 covered the intended cancellation of Factor 113. MAN-07 covered the denied account and blank form. The accepted MAN-05 used the replacement below. Manual results are owner-confirmed and separate from the automated count.

1. `before.log` recorded six allocations across Factors 110–113. For quotation 8703, Factor 112 originally had line 113, allocation 22 and reserve 5 for 10 units of SKU 778453 at Resalat. `release-diagnostic-V5L9pU57` shows that initial allocation. The earlier `failed-final-DsKtepIy/final.log` could not find an expected detached allocation.
2. Factor 112 was accidentally cancelled. The cancellation released its allocation before row deletion could be tested. `cancellation-diagnostic-deucAfal` shows cancellation and no active allocations for 112, as well as the expected cancellation of 113. The cancellation assertion failed in `failed-final-17AvB0fj/final.log` and `final.log`. **The original unmodified final verifier did not pass.** Factor 112 and the failed evidence were preserved.
3. `replacement-prepare-ehQNBaqv` records quotation 8705. `replacement-before.log` independently captures `8705-778453` as Factor 114, FactorItem 115, allocation 24 and warehouse reserve 7. The owner confirmed the starting allocation of 10 at warehouse 73 and removal through the row trash action and Save Draft on [Factor 114](http://127.0.0.1:11001/factor/view/safe/114/), leaving the Factor uncancelled.
4. The owner reports that the supplemental read-only verifier replaced only the MAN-05 quotation and its captured identity, retaining every other condition. The inspected output `replacement-final-t8HjSJFA` confirms preservation of the accidental cancellation, the independent legacy and new market purchase pair, the invoice lines and **HF004 REPLACEMENT FINAL PASS**. The supplemental verifier source was not included in the evidence directory. The tracked verifier remains unchanged.

### Saved warehouse and invoice results

The final totals below reflect the owner's read-only verification and the stock in `prepare.log`. Factor 110 from quotation 8701 retained all three 100-unit reservations. Free quantity is synthetic stock less the final reserved quantity.

| SKU | Warehouse | Stock | Reserved | Free | Invoice line (itemref, stockref, quantity) |
| --- | --- | ---: | ---: | ---: | --- |
| 778451 | Central (2) | 200 | 100 | 100 | `(778491, 2, 100)` |
| 778452 | Sample (61) | 150 | 100 | 50 | `(778492, 61, 100)` |
| 778453 | Resalat (73) | 120 | 100 | 20 | `(778493, 73, 100)` |

Both `before.log` and the successful replacement output show these synthetic invoice lines. The invoice payload was built locally. No real Sepidar submission occurred.

## Regression matrix

The [HOTFIX-003 evidence](HOTFIX-003.md) records 340 clean Django tests, 5 JavaScript, 1 Chrome component and 13 integrated checks on the previous application. The same selection with ten additions gives **350 Django and 369 automated checks total**. The warehouse module grows from 14 to 24 within that total. The authenticated runtime probe, manual scenarios and ORM snapshots are separate gates.

| New Django methods | Required result |
| --- | --- |
| 1–3 | Names and IDs for 2/61/73, independent legacy and Safe totals on two products, code 5 restricted to its saved row, zero and absent stock retained only for an owner row |
| 4–6 | Fresh item/code/year reads for create and increase, unchanged IDs on reduction, correct removal, atomic shortage rejection and one warehouse per row |
| 7–8 | Three rows on one reloaded Factor with correct invoice line stockrefs, release on row deletion and cancellation |
| 9–10 | Transfer policy denial, cross-item, same-Factor and submitted-Factor restrictions, successful same-item transfers with stable warehouse totals |

Existing HOTFIX-001 navigation, HOTFIX-002 purchasing and reduction, HOTFIX-003 full release, and other accepted regression assertions remain in the clean suite. The recorded results above supersede the implementation-stage estimates and pending acceptance status.

## Historical owner procedure for the tested implementation

These are the original commands and acceptance criteria for `223643d568ff4a5ef65e30b7cf825fecc5c6160c`. The runner checks that commit’s parent and the original lab mount. Preserve this completed run and its fixtures. Do not repeat these commands on the documentation commit or the populated lab. The replacement record above supersedes the original MAN-05 input and final success criterion for this run.

Use exclusive access to the existing synthetic lab. Run each block once, in order. Compare the printed HEAD with the delivered local SHA before proceeding. Stop on any drift, unexpected mount or target, collision, active test database, unexpected prompt, skip, failed assertion, missing control or evidence mismatch. Preserve the printed private evidence directory and any partial state. Do not retry a partially completed phase blindly.

### 1. Technical checks

```bash
cd /tmp/hf004-sample-warehouse &&
git status --short --branch &&
git rev-parse HEAD HEAD^ backup/pre-hotfix-004-4dcf22e4
```

```bash
cd /tmp/hf004-sample-warehouse &&
bash tools/hf004_verify.sh verify "$(git rev-parse HEAD)"
```

The runner requires the existing HOTFIX-003 source at `/tmp/hf001lab/hf003-ZyPqJcsS/source`, merged simulator and media under `/tmp/hf001lab/hf002-merged-MKdhJ6DW`, checked wrapper and settings, previously installed Chrome, Playwright and private lab credentials. It validates the hf001fix project, internal application network, loopback-only proxy, volume, health, read-only source, simulator and PostgreSQL targets. No changes to the scheduling environment on port 1000.

The owner command archives only the pinned commit, replaces only the isolated web container without pulling or building, refreshes the lab nginx proxy, checks image and mounted files, and verifies simulator startup. It requires `portal_settings`, `db/portal_test`, stock alias `db/hf001_stock`, migrations enabled, scheduling disabled and external API pointed at loopback port 9. The simulator supplies a shared stock snapshot from synthetic rows and blocks real external requests.

The runner checks migration status and requires absence of `test_portal_test` before and after the clean suite. It runs the existing combined Django selection without keepdb, including migration checks confined to the dedicated test database. It runs the JS and Chrome component suites, authenticated HTML probe and all 13 integrated groups. The private navigation copy searches for 8302 before the existing plus-icon check as in HOTFIX-003. Expect ten additional synthetic navigation drafts. Keep the existing drafts intact. Require the verified marker and logs in the newly printed `/tmp/hf001lab/hf004-*` directory.

### 2. Add samples once

```bash
cd /tmp/hf004-sample-warehouse &&
bash tools/hf004_verify.sh prepare "$(git rev-parse HEAD)"
```

Require `HF004 PREPARED`. Only new synthetic products, stock and quotations are inserted. The two database transactions cannot guarantee a distributed commit. Stop and inspect both targets if preparation is interrupted. The helper expires only the lab stock snapshot after insertion. The existing simulator repopulates it. Never apply this procedure outside hf001fix.

| Product and matching PK/SKU | Synthetic itemref | Central 2 | Sample 61 | Resalat 73 |
| --- | ---: | ---: | ---: | ---: |
| A · HF004-778451 | 778491 | 200 | 160 | 140 |
| B · HF004-778452 | 778492 | 180 | 150 | 130 |
| C · HF004-778453 | 778493 | 170 | 140 | 120 |

Product A also has 900 at warehouse 5 to check exclusion. PK and SKU match the existing edit widget assumption. The helper checks the sales, denied, buyer and active superuser accounts, prior purchase pair and protected market samples. It refuses collisions and never changes passwords.

### 3. Manual creation and first read-only check

1. **MAN-01** Sign in at http://127.0.0.1:11001/account/login/ as `hf001sales` with existing Factor sales and line sales permissions. Use this same actor for all three warehouses. Keep `hf002badmin` as active superuser for inspection. Use `hf001denied` in a separate session for MAN-07. Never click ERP refresh, submit, purchase or advance workflow.
2. **MAN-02** Open 8701 below. Confirm the selected quotation, its HF004 description, customer 77001, Cash pricing, unchecked official status, three distinct lines each 100 × 1000, no discounts and existing sales conditions. Open each row's supply summary. In the Warehouse group compare the name, Sepidar quantity and free quantity with the table. Check the existing RTL labels, quantity boxes and summary chips at desktop and narrow width. Code 5 must be absent. Choosing one warehouse disables the other two only on that row. Unchecking restores the choices. Select the free-stock checkbox and quantity per table below.
3. **MAN-03** Save Draft once per URL in order. Record the redirected `http://127.0.0.1:11001/factor/view/safe/<Factor ID>/`, reload and confirm each saved chip, selected checkbox and quantity. Use the actual product IDs regardless of line order. On 8702 enter 51 for Sample with 50 free and blur. Require a cap at 50. Set 20 before saving. Do not take another draft's reservation. On 8704 select Request Cancellation for the later authorized action.

| URL | Free-stock selection |
| --- | --- |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8701 | A Central 100, B Sample 100, C Resalat 100 |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8702 | B Sample 20 |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8703 | C Resalat 10 of the remaining 20 |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8704 | A Central 50 of the remaining 100 |

```bash
cd /tmp/hf004-sample-warehouse &&
bash tools/hf004_verify.sh before "$(git rev-parse HEAD)"
```

Require `HF004 BEFORE` and six identity tuples containing Factor, line, allocation and reserve IDs. The full synthetic invoice payload for 8701 must contain itemrefs 778491/778492/778493 with stockrefs 2/61/73 respectively and 100 each. No submission takes place.

### 4. Manual edits and final read-only verification

4. **MAN-04** Search the three SKUs at http://127.0.0.1:11001/extra_data/item/list/ and compare free quantities with the reopened supply panels. Expect A Central 50, B Sample 30 and C Resalat 10. Other warehouses stay independent. The product list can show additional warehouses. On the saved 8702 draft increase 20 to 40, save and reload, then reduce to 10 and repeat. B Sample free must become 10 then 40. Uncheck and save. Expect no chip and 50 free.
5. **MAN-05** The original plan used 8703. The accepted run used 8705. With an active 10-unit Resalat allocation and no cancellation request, use the red trash action at the row end. Check strike-through and undo, then Save Draft. Reload and verify no active line and C Resalat 20 free.
6. **MAN-06** On the saved 8704 draft verify assignment and the cancellation request, then use the authorized red Cancel Factor action. It posts to `/factor/view/cancel/<Factor ID>/`. Never bypass a missing button. Confirm cancellation, A Central 100 free and all three untouched 8701 allocations after reload.
7. **MAN-07** As `hf001denied`, opening http://127.0.0.1:11001/factor/view/safe/?q_id=8701 must return 403. As sales, check http://127.0.0.1:11001/factor/view/safe/ still opens without an imported quotation. Do not save an extra draft. Record each result with IDs and sanitized screenshots.

```bash
cd /tmp/hf004-sample-warehouse &&
bash tools/hf004_verify.sh final "$(git rev-parse HEAD)"
```

The original success marker was `HF004 FINAL PASS`. The actual accepted marker was `HF004 REPLACEMENT FINAL PASS`. Both original reads use read-only transactions, block outbound HTTP, build the local invoice payload and compare stock and reservation totals. The accepted check retained the identities for 8701 and required detached, inactive allocations with no active backing reserves for 8702, 8705 and 8704. It covered row deletion on Factor 114 and intended cancellation on Factor 113. The accidental cancellation of 112 was checked separately.

## Release and rollback limits

Static review found no additional application change required for these flows. No migration, dependency, worker, build or production seed is required. No runtime, Docker or database operations were executed by Codex. Synthetic stock does not verify live Sepidar stock availability, names, API acceptance or SQL Server behavior. Existing browser diagnostics and deferred findings from HOTFIX-001 through HOTFIX-003 remain open.

The owner accepted the technical and manual evidence and authorized publication exclusively to `mejomba_dev`. Recheck production divergence and real warehouse references before any future release. Do not replace production with the development baseline. If selection, quantity or invoice mapping fails, suspend affected writes and retain evidence. The development recovery reference restores Central-only new selections. For a future production rollback preserve the prior production selector including Resalat. Code rollback does not unwind saved reservations or posted invoices. Review affected records with authorized operators. No automatic data repair or deletion.

# HOTFIX-003 | Safe market order deletion on full release

## Development log and decision

**2026-12-30 — Final owner acceptance APPROVED.** The owner approved the manual portal results and authorized fast-forward integration and publication exclusively to `mejomba_dev`. No production release or deployment is authorized. This entry supersedes the initial pending-verification status.

The tested implementation is `495cb6047cde7ada0df5aa3a0cf2df196fa06618` on `hotfix/003-market-order-full-release` in `/tmp/hf003-market-release`. Its parent and the verified upstream development baseline are `714b76466147d94819abc98f201bfa826145fcac`. The implementation recovery reference is `backup/pre-hotfix-003-714b7646`. The pre-integration reference `backup/pre-hf003-integration-714b7646` pins the same baseline. The acceptance commit changes only this guide. Static Python compilation, Bash syntax and whitespace checks passed during implementation. Preserve the existing [HOTFIX-002 evidence](HOTFIX-002.md) and [unified warehouse rules](unified-warehouse-reservations.md).

The original allocation release removed the order allocation via `sl.delete()` while leaving its uncommitted OrderBazar available for purchasing. The release comment described a soft deletion, but the order allocation actually goes through Django deletion. Eligibility cannot be reconstructed from a later empty order. HOTFIX-002 deliberately preserved orders on complete release. This increment supersedes only that expectation for eligible orders.

### Change inventory

| File | Scope |
| --- | --- |
| `factor/services/supply.py` | Share the HOTFIX-002 guards, lock a complete operation, capture eligibility before any release, track actual removals and finalize logical deletion. Reject a stale unavailable market selection through validation |
| `factor/views.py` | Pass the deleted items and the surviving rows' selections to one service operation inside the existing Safe Factor formset transaction |
| `order/models.py` | Include deleted OrderBazar numbers in the existing maximum lookup |
| `factor/test_market_reduction.py` | Extend the existing synthetic PostgreSQL suite, retaining all original methods and updating two complete-release expectations |
| `tools/hf003_lab.py` | Owner-only additive synthetic setup and read-only identity and audit verification |
| `tools/hf003_verify.sh` | Owner-only guarded laboratory procedure and private evidence capture |
| `docs/HOTFIX-003.md`, `docs/BACKLOG.md` | Current guide, acceptance matrix, log and [BACKLOG-TRADE-001](BACKLOG.md#backlog-trade-001) |

## Contract

- A positive finite reservation must equal the whole order quantity, on one live, unsent item of the same product. The Safe Factor must be active, accessible through the existing object scope, editable and unsent. Require `factor.cp_factor_item_sales`. For deletion check the sales edit window (indices 0 and 1, including a draft with no workflow). Conflicting workflow pointers or unknown states prevent automatic deletion.
- Block on any other claim including zero, detached and soft-deleted rows, transfer links, ambiguous market origins, original source on the allocation, warehouse references or receipt evidence. Distinct foreign and warehouse source namespaces retain HOTFIX-002 semantics. Free capacity, nonpositive quantities and mismatched items cannot qualify.
- Preserve cancelled, deleted, completed, received, warehouse-coded, supplier-assigned, workflow-linked or payment-linked orders. Require an empty invoice list, no purchased units and no attempt except an invoice-free definitive `rejected` or `confirmed_absent` with no line identifier. Sending, unknown, success and reconciled success remain protected even with missing local invoice links. Age never clears uncertainty.
- A failed eligibility check preserves the order while the original permitted release proceeds. Existing validation failures still abort. A positive shrink follows HOTFIX-002. Increases, transfers, warehouse reservation calculations, foreign orders, legacy Order purchasing and both market submission handlers retain their business logic. No new UI, endpoint, dependency, worker, migration, production seed or build.
- The active manager hides logically deleted orders from purchasing, supply and fresh allocation lookups. The purchase service uses the same active manager when locking orders. Existing order PK, original number, quantity at release, creation data, invoice history and attempt lines remain. `OrderBazar.save()` uses the full queryset for the next number, preserving the existing year format and all prior numbers.
- The existing model save generates a single update ChangeLog with `is_deleted` changing from false to true. The same transaction attributes that new event to the sales actor and stores `market_release` with Factor, FactorItem, allocation IDs and operation (`cancel_factor`, `delete_factor_item` or `release_allocation`). Zero and omission both become release in the existing selection diff. A missing or ambiguous audit entry aborts the transaction. Existing audit rows remain untouched.

## Transaction and concurrency review

1. Cancellation, standalone item removal, individual synchronization and the Safe Factor formset enter the same transaction protocol. Lock the persisted Factor, then its affected live lines in ascending PK order. Cancellation now evaluates its line locks. Group the existing warehouse, foreign, market and transfer source locks across the operation. Lock the union of current and incoming market order IDs in ascending order before inspecting allocations. The same order lock is required by HOTFIX-002 purchasing.
2. Before deleting any row, inspect persisted allocations under those locks, including all historical claims. Lock an eligible direct allocation. Remember its identity, order, product, quantity, line and trigger. This prevents a second release in the same cancellation from gaining eligibility when an earlier zero or shared claim disappears.
3. The formset still handles deleted rows before saving survivors, comments and many-to-many fields. Sync surviving rows in the existing form order. Only actual releases reach the final check. Re-read the active order and check identity, quantity, all claims and commitments again before saving. Any replacement allocation keeps it live. A destination that requests unavailable capacity before the source releases it still encounters the existing validation. No deferred cleanup or after-commit deletion.
4. The outer transaction covers allocation edits, order updates and audit writes. Cancellation also includes the Factor cancellation flag. The existing header form save precedes the formset transaction and retains its previous scope. Failure inside the supply operation rolls back the supply changes. Ordinary reservation-only fallback remains available when the order is protected.
5. Under PostgreSQL READ COMMITTED, if the purchase reserves first, its committed sending record protects the order. If deletion wins, the active-order lookup after waiting cannot reserve it. A competing allocation has to re-read the order. No purchase HTTP call was added or moved into a lock. The owner’s PostgreSQL run passed the independent-connection tests for both purchase race orders and the competing allocation, plus transactional rollback. They rely on compliant writers, durable attempts and the existing session requirements. Direct writes, missing historical evidence and previously unrecorded external activity remain outside the guarantee.

## Acceptance matrix

The historical merged baseline in `/tmp/hf001lab/hf002-merged-MKdhJ6DW` records 314 Django tests OK with teardown, five JavaScript checks, one Chrome component check and independent legacy/new synthetic purchases. The owner's 13 integrated groups span the original log and a resumed run after quotation 8302 moved off the first page. These are previous-revision results only.

### Inspected owner-executed evidence

The private directory `/tmp/hf001lab/hf003-ZyPqJcsS` contains the owner’s evidence. The `revision` file matches the tested commit. All ten entries in `source.sha` match both the archived source and that commit’s Git blobs. The `verified` completion marker is present. No tests were repeated or databases queried for the documentation update.

| Automated suite | Passed | Evidence inspected |
| --- | ---: | --- |
| Clean Django/PostgreSQL | 340 | `django.log` reports 340 discovered and run, OK in 174.064 seconds, and teardown of `test_portal_test`. Includes the 50 market reduction and release tests, unified warehouse checks, migration round trip, both purchasing models, HOTFIX-001 and quotation navigation |
| JavaScript | 5 | `javascript.log` records five passes and zero failures, cancellations or skips |
| Chrome component | 1 | `chrome.log` confirms official status switching, POST, totals, rows and schedule |
| Integrated Chrome | 13 | `navigation.log` contains 13 PASS groups including ten synthetic drafts (82–91), both quotation entry points, failed import recovery and denied access |
| **Automated total** | **359** | **340 + 5 + 1 + 13** |

The 50 market methods include 24 retained methods (two revised release expectations) and 26 additions. They count once within Django. The authenticated HTML, loaded import handler, default, payment script and navigation check in `runtime.log` is supporting evidence. The browser logs retain diagnostics for null `classList`, `dueDate.flatpickr is not a function` and `module is not defined`. The Django log also includes model diagnostic output during passing cases. These findings remain separate from the successful assertions.

### Saved records and manual decision

The inspected read-only ORM snapshots in `before.log` and `final.log` match eight draft identities across seven distinct market orders. The final output ends with **HF003 FINAL PASS**. All seven started active at 1,000 units. The allocation IDs below identify the original reservations.

| Quotation | Factor | Line ID | Allocation ID | Order | Final quantity | Final state |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| 8601 | 92 | 91 | 10 | B05-21 | 500 | Logically deleted after positive reduction and release |
| 8602 | 93 | 92 | 11 | B05-22 | 1000 | Logically deleted after zero allocation |
| 8603 | 94 | 93 | 12 | B05-23 | 1000 | Logically deleted with the FactorItem |
| 8604 | 95 | 94 | 13 | B05-24 | 1000 | Logically deleted on Factor cancellation |
| 8605 | 96 | 95 | 14 | B05-18 | 1000 | Preserved with pre-existing free capacity |
| 8606 | 97 | 96 | 15 | B05-19 | 1000 | Preserved with 200 purchased units and unchanged synthetic invoice and line links |
| 8607 | 98 | 97 | 16 | B05-20 | 1000 | Shared order preserved after releasing 800 |
| 8608 | 99 | 98 | 17 | B05-20 | 1000 | Same shared order, original 200-unit allocation retained |

The verified helper checks one sales-actor ChangeLog per deletion with the original Factor, line, allocation and operation, the 1000 → 500 change on B05-21, and no deletion event on protected orders. The snapshots preserve order IDs and numbers. The separate next-number regression passed after deletion of the highest numbered order. Both snapshots also confirm independent legacy `Order` and coordinated `OrderBazar` purchases sharing PK 902002, with 400 and 600 purchased units respectively. The legacy path remains independent of purchase attempts. All financial evidence here is synthetic.

**Manual acceptance** was confirmed by the owner for the portal workflow below. The decision is recorded separately from the automated total and the ORM evidence. The evidence review did not independently repeat the manual interactions.

### Regression coverage

- Positive cases cover all four triggers, positive reduction followed by release, repeat saves, actor and operation evidence, creator/number preservation and next numbering.
- Negative cases cover sharing, zero/free/nonfinite allocations, original sources, transfer and detached claims, purchase links, partial purchase, receipt, cancellation, deletion, completion, workflow, supplier, payment, missing sales permission, out-of-scope user, stale Sepidar state and later Factor stages.
- Synthetic purchase cases cover sending, unknown, success with lost links, rejection, confirmed absence and retained evidence. Independent PostgreSQL connections cover both reservation race orders and a competing allocation. The waiting cases check PostgreSQL blocking PIDs. No external financial call is required.
- The POST transaction test supplies already-valid forms for the existing-row reassignment. The service test inserts a replacement line during the same batch. The suite also verified rollback of the order, allocation, line and audit, same-PK legacy isolation, foreign and warehouse compatibility, active selector exclusion and stale purchase refusal.

## Archived owner runbook

The following procedure and MAN-01–09 checklist document the accepted run on `495cb604`. The helper checks the implementation parent and original lab mount. Do not execute this sequence from the documentation commit, recreate the fixtures or replay the accepted checks.

Use the existing synthetic `hf001fix` laboratory exclusively. Stop on any unexpected reference, missing old sample, collision, active work, incorrect mount, test database recreation prompt, simulator mismatch, failure or skip. Do not retry a partially completed write. Preserve the printed evidence directory, record the failure and review the exact state first. No operational customer data or real Sepidar access. Leave scheduling on port 1000 alone.

The versioned [Bash procedure](../tools/hf003_verify.sh) is the executable command list. It uses the existing private wrapper, settings, media, test accounts, credentials file, Chrome and playwright-core. No password entry or dependency installation is needed for automation. Confirm the printed SHA against the owner handoff before running the first command. All commands below are owner-only.

### 1. Technical gate

```bash
cd /tmp/hf003-market-release
git status --short --branch
git rev-parse HEAD HEAD^ backup/pre-hotfix-003-714b7646
```

```bash
cd /tmp/hf003-market-release
bash tools/hf003_verify.sh verify "$(git rev-parse HEAD)"
```

The script expects the previous merged simulation on `/tmp/hf001lab/hf002-merged-MKdhJ6DW/source`. It validates the internal network, loopback-only nginx port, service health, private volume, mounted settings and synthetic database targets, then checks absence of `test_portal_test`. It archives only the pinned commit to a new private directory, replaces just the isolated web container without pulling or building and refreshes the isolated nginx proxy. It retains the previous media mount. It verifies source hashes, image identity, startup logs, process identity and authenticated HTML. The verified simulator blocks external HTTP and supplies the unified stock snapshot from `hf001_stock` through the lab cache.

Require `portal_settings`, PostgreSQL `db/portal_test`, stock `db/hf001_stock`, API loopback port 9, scheduling disabled and migrations enabled. Migration status must be current. The clean Django command uses no keepdb, fake migration or automatic recreation flag. The existing migration round trip is confined to the clean dedicated test database. The private browser copy adds the existing table search before the unchanged plus-icon assertion. It leaves tracked browser code and all scenarios intact.

### 2. Add samples exactly once

Record the printed evidence directory. Subsequent commands resolve it from the active read-only lab mount and require the same revision, web container and start time.

```bash
cd /tmp/hf003-market-release
bash tools/hf003_verify.sh prepare "$(git rev-parse HEAD)"
```

The [fixture helper](../tools/hf003_lab.py) verifies earlier synthetic records including Factors 64–69 and the two purchased records with PK 902002. It inserts only product HF003-PN (PK and SKU 778351, stock reference 778391), quotations 8601–8608 and three sample orders. Record their generated PKs and numbers. No repair, resequencing, old draft edits or account recreation.

### 3. Establish and capture the manual baseline

No new UI. Use separate sessions at http://127.0.0.1:11001/account/login/ for `hf001sales` (sales item editor), `hf002bbuyer` (bazar_user), `hf002badmin` (active superuser for independent inspection) and `hf001denied` (negative case). Do not click purchase, receipt, Next or Sepidar controls.

As sales open each URL once. Check customer 77001, Cash, unofficial status, HF003 description matching the ID, HF003-PN, 1200 units at 1000, zero discounts and no warehouse stock. Click the row supply summary. In the Market group use the checkbox and adjacent quantity, then Save Draft. Record the redirected `http://127.0.0.1:11001/factor/view/safe/<Factor ID>/` and reload. Use the existing protected sources by title. Save 8607 before 8608.

| URL | Supply at initial save |
| --- | --- |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8601 | New Market Order 1000 |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8602 | New Market Order 1000 |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8603 | New Market Order 1000 |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8604 | New Market Order 1000. Select Request Cancellation on the draft so the authorized cancellation control can appear after reload |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8605 | HF003-free 800 of 1000 |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8606 | HF003-paid 1000 of 1000, previously purchased 200 synthetic units |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8607 | HF003-shared 800 of 1000 |
| http://127.0.0.1:11001/factor/view/safe/?q_id=8608 | Same HF003-shared order, remaining 200 |

As buyer and administrator inspect http://127.0.0.1:11001/order/new_bazar/buy_factor/view/ by order ID. Check SKU, quantity, purchased units, linked Factor IDs, plus action, search and pagination. All seven orders should be active. Preserve the previous synthetic records on the separate http://127.0.0.1:11001/order/bazar/buy_factor/view/ legacy screen. Require unchanged RTL layout, readable numbers, keyboard navigation and usable narrow and desktop viewports.

**Before any release**, run the read-only snapshot. Each identity contains Factor, FactorItem, allocation, order and number. Do not continue without the eight expected rows.

```bash
cd /tmp/hf003-market-release
bash tools/hf003_verify.sh before "$(git rev-parse HEAD)"
```

### 4. Manual acceptance and final ORM gate

Use the saved Factor URLs from step 3. Reload after every save. Record PASS, FAIL or BLOCKED per case with role, revision, IDs and sanitized evidence.

1. **MAN-01** On 8601 reduce the existing allocation to 500. Check the same order ID and number at 500, with the line still 1200. Uncheck the market selection and save. Expect no selection and the order hidden.
2. **MAN-02** On 8602 change the selected quantity to zero. Confirm the supply summary is empty before saving. Zero is omitted by the existing UI. Save and reload. Expect no active order.
3. **MAN-03** On 8603 use the red trash action at the row end. Check the strike-through and undo affordance, then Save Draft. The line and its order disappear from active views.
4. **MAN-04** On 8604 confirm the request flag and current assignment. Use the red Cancel Factor action on the saved detail, which sends POST to `/factor/view/cancel/<Factor ID>/`. Require cancellation and order removal. If the authorized button is unavailable, stop and report it. Never bypass it with a direct URL.
5. **MAN-05** Uncheck 8605's 800 allocation and save. The free-capacity order remains at 1000.
6. **MAN-06** Uncheck 8606 and save. The paid order remains at 1000 with 200 purchased and unchanged synthetic invoice links.
7. **MAN-07** Uncheck 8607 only. Reload 8608 and require its original 200 reservation on the same active 1000 order.
8. **MAN-08** Refresh the buyer table and the sales selector on 8601. The four exclusive IDs must be absent. The free, paid and shared orders remain active. Check the independent legacy list and unchanged protected quantities. No unexpected purchase or stock change.
9. **MAN-09** The denied account must receive 403 at http://127.0.0.1:11001/factor/view/safe/?q_id=8601. Do not exercise the separate cancellation endpoint as a denied user. Review the automated permission, stale submission, order-number, rollback and concurrency results. No real purchase is an acceptance prerequisite.

```bash
cd /tmp/hf003-market-release
bash tools/hf003_verify.sh final "$(git rev-parse HEAD)"
```

Require eight matching identity rows and `HF003 FINAL PASS`. The helper uses a read-only PostgreSQL transaction, the captured identities and the unfiltered order manager. It verifies original numbers, expected quantities, four actor-attributed events, cancelled Factor, deleted line, protected invoices and surviving shared allocation. Retain the evidence securely outside Git. The owner supplied final confirmation on 2026-12-30.

## Release limits and recovery

- Authorization covers only local integration and publication to `mejomba_dev`. Any production action requires separate approval. Keep HOTFIX-002 migration 0152, purchase coordination and reconciliation safeguards. Never mix old and new purchasing processes. Live Sepidar interoperability and historical external outcomes remain unverified. No synthetic simulator or cache setup belongs in production.
- Before any future rollout reconcile outstanding purchases, verify purchasing roles, back up data and code, and review prior deleted numbers. Stop affected writes on unexpected deletion, duplicate number, lost evidence or inconsistent quantities. Preserve attempt and audit history. Source recovery before activation uses `backup/pre-hotfix-003-714b7646` in isolation. After activation use only a separately approved compatible revision with purchasing protections and deleted-number awareness. The original maximum-number lookup can reuse deleted numbers. Freeze new order creation until that risk is addressed.
- **Rolling back code does not restore logically deleted orders or released allocations.** No automatic undelete, historical cleanup, migration reversal or blind invoice resubmission. Preserve lab evidence on failure. Only the owner may restore the previous isolated web mount using the prior source and runtime overrides, with writes paused.
- Prior [HOTFIX-001 audit findings](HOTFIX-001.md), including authorization concerns, retain their recorded severity and disposition. Deferred findings include the existing non-serialized maximum-number allocation, unrecoverable hard-deleted allocation history, PK/SKU edit assumption and previous browser console diagnostics. The existing cancellation handler loads an unscoped Factor and does not itself enforce the UI's cancellation conditions or a POST-only method. This independent authorization concern warrants separate review. Its behavior was left unchanged. Automatic order deletion separately enforces the sales permission, scope and edit window.
- [BACKLOG-TRADE-001](BACKLOG.md#backlog-trade-001) remains open and deferred. Review and acceptance are mandatory before enabling commercial supply. No changes to scheduling, GIO, Packing, commercial order handling or warehouse business rules.

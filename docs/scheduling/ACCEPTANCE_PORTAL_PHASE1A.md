# Portal completion Phase 1A acceptance

Date: 2026-12-22. Baseline: `99f984cbbccae203461f59c479312c59222aa973`.
Verified rollback ref: `backup/pre-portal-completion-phase1-20261222-99f984cb`.
Phase 0 accepted by owner; A1.3c tests reported successful; T09 browser waiver explicitly approved. Audit on portal_test still FAIL (missing effective order and packing policies; 0 current forecasts; 0 pending/retrying/delayed jobs; nine guard tables checked; PostgreSQL 19.0). No live activation approved.

## Scope

Six trade stages are eligible for actual GIO registration, starting at trade approval. Actual Packing remains at the existing physical state with sufficient active GIO. Existing rows survive returns; new allocations or increases requalify against live state. Quantity, document-lock, order-scope and duplicate checks remain. Quick GIO and legacy GIO rows enforce write permissions. Legacy Packing and Quick Packing increases enforce live capacity. No model/migration, external system, calendar/policy, queue or forecast mutation was added. Future forecast labels/semantics and proposed Packing are deliberately deferred.

## Automated test instructions

Run only in the isolated Docker test environment, not production.

```sh
dc exec web python manage.py test order.test_gio_planning order.test_gio_registration_concurrency order.test_packing_planning order.test_consolidation order.test_scheduling_milestones order.test_allocation_milestones order.test_quick_packing_workflow_row_edit order.test_gio_sepidar order.test_gio_redesign order.test_scheduling_center_trade --keepdb -v 2
```

Then run the existing A1.3c and relevant Packing/GIO regression on the same isolated test DB. Compare the exact test counts and outcomes, including errors and skips, with the baseline. New concurrency test specifically requires PostgreSQL (two independent transactions and one permitted allocation). Static verification: all 12 changed Python sources compiled; nine extracted pure assertions passed (stage constants, independent capacity gates, exclusions, legacy deleted quantity, discrepancy). Development environment does not contain a runnable Django/PostgreSQL checkout; automated DB/browser results are pending owner validation, not claimed as PASS.

## Manual acceptance (isolated test data, no Sepidar/Shop sends)

Use the authorized GIO creator/editor and Packing workflow assignee (also test a view-only user). GIO creator requires add_gio and add_gioitem; existing GIO changes require change_gio and row edits require change_gioitem. Verify order scope too.

| ID | Check | Expected |
| --- | --- | --- |
| P1A-T01 | On /order/quick_gio/ create from sales-stage, trade-approval and payment-stage orders. | Sales-stage absent/rejected; both eligible trade-stage orders selectable. |
| P1A-T02 | On two GIO documents enter 40 units from a 100-unit trade-approved order, then 60 units on a separate document. Attempt 61 instead; attempt duplicate in same GIO. | 40 + 60 accepted; excess and duplicate rejected. |
| P1A-T03 | Return an allocated trade order to sales approval. Reload GIO; try new allocations and increasing the prior quantity through legacy row edit and Quick GIO. | Existing allocation retained; no new/increased quantity allowed until current eligibility returns. |
| P1A-T04 | On /order/quick_packing/ select the early trade order with registered GIO; try a forged POST as well. Advance it to payment/PACKING/GIO and repeat; verify no more than registered GIO and remaining order units. | Early order unavailable for actual Packing; stage and quantity enforced server-side. No proposal workflow yet. |
| P1A-T05 | In a GIO legacy document use the existing row add/edit modal; repeat before/after trade approval and on locked document. | Same gate, quantity and lock rules as Quick GIO. |
| P1A-T06 | In legacy Packing row modal repeat the early/eligible cases and an increase exceeding capacity. | Same actual Packing gate; existing transferred-row locks respected. |
| P1A-T07 | Login as a view-only user and attempt GIO writes, and as a user outside Packing workflow. | Writes rejected; no document/row created. |
| P1A-T08 | Check Quick GIO planning (future dates) and current Packing planning. | No forecast generation or policy activation, old physical-stage projections remain until Phase 1B/C. |

No automatic or manual regression run has been claimed complete. Report outputs and confirm P1A-T01–T08; resolve any regression before authorizing Phase 1B. T09 exception applies only to earlier A1.3c browser acceptance. Do not merge or deploy on this acceptance alone.

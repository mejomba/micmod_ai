# Phase 9A — independent stage-entry milestones

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

This is the first increment of phase 9, not the whole phase. No migration,
seed, policy overwrite or operational writes are needed.

- Trade start: first verified trade-approval workflow entry.
- GIO stage entry: estimated entry before payment/GIO, verified actual entry
  on reaching the stage; never infer registration from its two-day duration.
- Each is stored as its own target_stage + entry target_event, retaining the
  existing central warehouse exit history and policy pins.
- An actual stage entry is immutable in its historical revision. A genuine
  return to an earlier stage makes the current GIO entry estimate pending
  again; reassignment does not reset it.
- Only rule and route inputs up to the endpoint participate in stage-entry
  history, so changes in transport method or GIO weight cannot generate a
  spurious early milestone revision under the initial policy.
- Event histories use a single synthetic event in the existing Shipment
  serialization, with unit=event; this is not a product quantity.
- The existing recalculate entry point and refresh queue update the stage
  milestones, and dry-run includes independent milestones and quantity facts.
- Current allocation facts sum non-deleted rows with non-deleted parents.
  Remaining GIO and unpacked GIO quantities are separate. Ready quantities
  require the actual payment/GIO stage and use conservative bounds consistent
  with the existing validators. Deleted-row inconsistencies are surfaced, not
  silently repaired. These are capacities, not permission to add a row to any
  specific locked document or guarantees of Sepidar posting.
- Existing old orders acquire stage-entry forecasts on refresh; estimates
  generated after initial trade entry are marked backfill. No backdated
  prediction is manufactured.

## Phase 9B — shipment milestones

- First receipt has its own history for orders and packings. Actual central
  transfer evidence wins over overdue declared or calculated dates; unknown
  portions make the earliest predicted candidate provisional. The selected
  receipt key and its quantity are retained. Actual first receipt is frozen.
- Shipping entry is predicted up to entry into packing.shipping (not exit).
  For a saved packing, an explicit declared shipping-start date is supported,
  but only a forward workflow transition provides actual shipping entry.
  Returning to handover invalidates current entry; old revisions stay intact.
- Order-level shipping uses current packing allocations and residual GIO
  quantities once. Virtual packing routes are explicitly conditional on
  operational registrations. Actual shipping is a packing workflow fact,
  not proof of the historical quantity; a row created or edited later cannot
  inherit it. This deliberately errs on the side of unknown without an
  allocation event ledger.
- Explicit backfill includes completed orders/packings missing new milestone
  rows; daily sweep still excludes completed actual receipts.
- No schema changes or seed changes. Existing arrival APIs keep their contract.

## Phase 9C-1 — durable allocation evidence

Migration 0147 adds OrderAllocationEvent and PostgreSQL row triggers on Order,
GIO, GIOItem, Packing and PackingItem. They capture selected quantity, order
link, parent link and eligibility/deletion changes in the same transaction
as the source write, including bulk_create, QuerySet.update and SQL DELETE.
Unchanged or unrelated fields do not generate records. Parent changes are
separate events, and a read-only order history includes both current and
previous parents and reassigned rows. The event table rejects UPDATE/DELETE.
Capture is independent of the forecasting feature flag; no external service,
queue or user-visible behavior is changed. PostgreSQL is required for capture.

No mass backfill or synthetic creation date: pre-migration history is
incomplete. The first change to an old row captures its before image but not
its historical creation time. The transaction ID groups writes, and the
recorded timestamp is a DB write time, not global commit time. A consumer must
reconcile against live facts and avoid asserting historical threshold times
from ambiguous ordering. The migration installs triggers on existing tables;
deploy during a suitable maintenance window after database backup.

## Phase 9C-2 — registration and packing readiness

- Six independent order targets: first/full GIO registration, first/full
  Packing registration, and first/full readiness for remaining Packing.
- Reconcile event before/after images with current rows. Replay consecutive
  visible transaction groups as units; reject broken or interleaved evidence.
  A new order with a captured creation can have verified first registration.
  For pre-migration orders first-ever registration is unknown; a later
  transition to full coverage can be recorded with the DB write timestamp.
  This is not a proof of global commit ordering; overlapping transactions
  with no visible interleaving cannot be ordered by commit time.
- Full registration requires exact required quantity. Quantity changes may
  reopen a completed milestone or establish a new completion threshold.
  Historical revisions and initial predictions remain unchanged. First-ever
  actual revisions remain frozen. No registration is inferred from timing.
- Existing GIO quantity becomes selectable at entry to the authorized stage.
  Current capacity is explicitly observed (not a historical registration);
  retain the first observed readiness date while capacity stays ready.
  Still-unregistered GIO quantity uses stage exit as a provisional planning
  proxy, not a guarantee. Already packed quantity is excluded. Discrepancies
  block readiness predictions. No future Packing registration date is
  fabricated without a separately confirmed planning rule.
- Existing refresh queue and explicit closed-document backfill are reused.
  No new migration or seed needed after 0147. Existing arrival return contract
  remains unchanged; dry-run includes the six new targets.
- Bulk changes are recorded by the ledger, but refresh enqueue still depends
  on existing hooks and sweep reconciliation; no extra queue is introduced. The stage-entry service currently
uses the same atomic refresh as arrival, so database/integrity errors roll
back the whole refresh; isolated retry for unexpected per-target failures
is not implemented yet.

Test on the PostgreSQL test database:
    python manage.py test order.test_allocation_history order.test_allocation_milestones order.test_scheduling_milestones order.test_shipment_milestones order.test_forecast_history workflow.test_scheduling_concurrency -v 2
    python manage.py test order workflow


## Phase 10A — compact order scheduling overview

The existing order view inclusion tag renders a read-only overview above the
arrival detail panel. Four summary dates, live stage/assignee/age, allocation
counts, latest stored timestamps and all 12 milestone rows are presented in
Persian or English. Stage timeline preserves visits after returns and uses
stored order-stage durations (ranges when scenarios differ). No recalculation
or queue writes occur on GET. Starred receipt/transit quantities are explicitly
from the last arrival revision; live allocations are never summed with them.
Existing packing and historical detail panels remain unchanged. Full per-target
history navigation and detailed per-target diagnostics are the next UI increment.
Phase 9 residual limitation: unexpected per-target DB errors still roll back
the refresh as a whole. Registration forecasts remain evidence-only; no new
business rule for future registration dates has been assumed.


## Phase 10B — per-milestone history and diagnostics

- Existing history URL defaults to central arrival, with a whitelisted
  milestone parameter for each of the 12 order targets and 3 packing targets.
  Revision lookup and pagination stay within the document/target/event family.
  Existing document access and forecast-history permission checks remain.
- Each order milestone has a history link; a selector permits switching
  milestones without changing the document. Detail uses only stored snapshots,
  stages, rules, anchors and calendars, comparing the immediate predecessor
  in the same family. Main and per-portion declaration changes are shown.
- Delay indicators are evidence-based, not inferred root causes. Historical
  overdue checks use the selected revision's as_of date; current queue status
  is explicitly live and separate. Raw last_error is not exposed in UI.
- Synthetic event rows are not presented as product counts. No operational
  dates, forecasts, queue entries or policy versions are changed by GET.
- Appearance/translation refinements deferred per user request. No new
  migration or seed. Unexpected per-target failure isolation remains a
  known phase 9 limitation, not addressed by this UI increment.

### A1.3c — linked coverage
Stage-entry, conditional packing readiness and shipping-entry route results propagate calculated coverage with actual-vs-declared-vs-calculated priority; a linked incomplete readiness route can retain candidate evidence without date. First receipt/shipping use selected saved shipment and all relevant calculated candidate warnings, restore linked forecast timestamps and steps without calculation; actual first event has no obsolete route/warning. Actual registration/receipt and earlier revisions unchanged; no operational upgrade. Legacy shape remains unchanged. [Details](../docs/scheduling/REVIEW_A1_3_ENGINE_INTEGRATION.md).

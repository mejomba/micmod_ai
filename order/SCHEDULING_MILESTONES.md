# Phase 9A — independent stage-entry milestones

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

Pending for 9C-2: derive first/full registration milestones from reconciled
transaction groups and current quantities; no existing forecast now uses
these new timestamps. Preserve prior actual revisions and distinguish a
new completion after a quantity change. Future packing readiness still needs
a planning rule: GIO stage exit duration is only a provisional planning proxy,
not a guarantee of registration. The stage-entry service currently
uses the same atomic refresh as arrival, so database/integrity errors roll
back the whole refresh; isolated retry for unexpected per-target failures
is not implemented yet.

Test on the PostgreSQL test database:
    python manage.py test order.test_scheduling_milestones order.test_forecast_history order.test_scheduling_portal -v 2
    python manage.py test order workflow

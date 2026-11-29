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

Pending: precise first/full GIO and Packing registration event history and
future packing readiness as distinct operational milestones. Generic ChangeLog
is insufficient to reconstruct all changes (bulk updates and mutable rows).
Do not equate a policy duration with a guaranteed registration date. A durable
allocation event ledger and a confirmed planning rule are required. The stage-entry service currently
uses the same atomic refresh as arrival, so database/integrity errors roll
back the whole refresh; isolated retry for unexpected per-target failures
is not implemented yet.

Test on the PostgreSQL test database:
    python manage.py test order.test_scheduling_milestones order.test_forecast_history order.test_scheduling_portal -v 2
    python manage.py test order workflow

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

Pending for phase 9B: distinct first/full GIO and Packing registration
milestones, prediction for future packing readiness, shipping readiness,
separate first receipt history, and closed-document sweep coverage. Existing
arrival results already expose first/full receipt facts. Registration
timestamps cannot be reconstructed reliably from current quantities alone:
an existing row may be edited later. The business rule for allocation history
and planned wait after stage entry must be confirmed rather than equating
stage duration with actual registration. The stage-entry service currently
uses the same atomic refresh as arrival, so database/integrity errors roll
back the whole refresh; isolated retry for unexpected per-target failures
is not implemented yet.

Test on the PostgreSQL test database:
    python manage.py test order.test_scheduling_milestones order.test_forecast_history order.test_scheduling_portal -v 2
    python manage.py test order workflow

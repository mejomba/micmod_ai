# Phase 6 — forecast history and refresh

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

Apply workflow/0012_workflow_forecast_refresh after 0011; no data migration
or automatic backfill. The existing seeded policies are not modified.

Preview one order, then calculate it:
    python manage.py recalculate_workflow_forecasts --order-id 123 --dry-run
    python manage.py recalculate_workflow_forecasts --order-id 123

Backfill / reconcile open orders and packing, then process a bounded batch:
    python manage.py recalculate_workflow_forecasts --backfill --limit 200
    python manage.py recalculate_workflow_forecasts --drain --limit 200

Use repeated --order-id and --packing-id for selected documents. --sweep queues
open documents and drains a batch; --dry-run --sweep previews at most --limit
documents without creating history or jobs. Existing forecasts keep their
policy version unless --latest-policy is explicitly chosen, for example
--sweep --latest-policy. Completed actual forecasts are excluded from sweeps.

Initial forecast is the first nonempty expected date; late/backfill creation is
marked initial_is_backfill. Revisions store policy, inputs, assumptions, stage
components, anchors and per-shipment evidence. Meaningful change creates a
revision; unchanged day-level estimates do not. Actual receipt timestamps are
not rounded in fingerprints. Mixed-source arrival is a composite estimate;
the original sources remain in the shipment snapshot. First arrival and
quantities are currently stored in context_snapshot.result (not indexed).
No operational dates, workflow deadlines or Sepidar data are rewritten.

Enable automatic event registration and Celery beat schedules with environment
variable WORKFLOW_SCHEDULING_AUTO_ENABLED=1 in web, worker and beat processes,
only after migration and seed. Uses the existing _keenthemes.celery_main app;
worker and beat must actually be running (or invoke the CLI periodically).
The daily task queues open documents at 02:00 in Celery's configured timezone;
the drain runs every 60 seconds with an explicit Beat limit of 10 records per invocation. The task and CLI retain their 200 defaults when called without a limit. The earlier 200-per-tick instruction is superseded. Daily and committed events exclude Orders with neither a recognized stage nor a current forecast. Existing forecasts still reconcile on return. See [READY-06](../docs/scheduling/PROD-FORECAST-READY-06.md).
If the installation uses the django-celery-beat database scheduler, confirm
these two periodic tasks are registered and enabled, with no duplicate schedules.
The repository's Docker Compose uses _keenthemes/.env for web, worker and
beat, and the Django database scheduler. Recreate/restart those services after
setting the flag; do not start a second beat scheduler. Inspect delayed queue
jobs and errors before repeatedly invoking --drain.

Normal model saves/deletes are observed and related documents queued after
successful commit. The manual GIO weight endpoint explicitly notifies after
its bulk update. Other arbitrary QuerySet.update, bulk_create, raw SQL, external
item changes and the small crash window between business commit and enqueue
are reconciled by the daily sweep, not guaranteed instant updates. Hard-deleted
documents retain their historical revisions. Failed refreshes remain in
WorkflowForecastRefresh with retry time and error; no operational rollback.
The queue uses PostgreSQL row locking and the default DB only. The view layer
must read the stored latest revision, not run the calculation per list row.
The first prediction can lag the entry event by queue processing time; the
stored calculated_at/as_of always reflect actual computation time.

Tests:
    python -m unittest workflow.test_scheduling_history_values workflow.test_scheduling_engine workflow.test_scheduling_configuration order.test_scheduling_business_rules -v
    python manage.py test order.test_forecast_history

Phase 8: current actual receipts are frozen by ordinary recalculation (including
manual and policy upgrades). If actual receipt evidence is later corrected or
a completed order is reopened, use a dry-run to investigate; a deliberate
audited correction workflow is not implemented. Do not edit history via SQL.
Explicit backfill also considers closed legacy orders with linked packing;
the normal daily sweep remains focused on open/incomplete documents.

### A1.3c — linked calendar historical provenance
Linked policies record calculation_version 3; policy_snapshot.central_calendars schema 1 has exact frozen snapshots. Result.calendar_coverage schema 1 contains active exact versions and calculated-only warnings scoped to shipment/route/scenario/component; duration_components[0].central_calendar_versions maps components including overdue; calculation_details.calendar_coverage on warned steps. Actual/declared source priority and first estimate unchanged. Rehydrate saved linked first-event forecast details without recomputation, retaining original timezone-aware predicted instants for day-level fingerprint. Legacy version 2 JSON/fingerprint remains unchanged; do not infer missing provenance on old revisions. No writer change to previous revisions except existing is_current update. Existing policy pin remains ordinary refresh behavior; explicit map validation in preview is not persistent per-order pin. [Acceptance](../docs/scheduling/ACCEPTANCE_A1_3C_PORTAL.md).

## READY-07 · Provisional origin evidence

The [final policy](../docs/scheduling/PROD-FORECAST-READY-07.md) retains the original missing inputs in the document snapshot. A calculated route that uses CHN by default stores its field, USE_DEFAULT mode and value in scenario and revision assumptions. The preview and history show the assumption. A confirmed Hong Kong origin selects the Hong Kong calendar on refresh. Earlier revisions, actual facts and initial dates are retained. The final linked policy adds evidence guards for unsupported labels. Earlier policies keep their historical inputs.

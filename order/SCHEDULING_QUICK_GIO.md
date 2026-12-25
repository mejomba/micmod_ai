# Phase 11A – Quick GIO planning

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

Quick GIO create/update share a read-only AJAX planning section. Users need
order.view_order and workflow.view_workflowforecast, plus the same document
scope as milestone history (including the MAC restriction). No operational
action is offered in the planning table. The existing picker uses live scoped
capacity; the Quick POST independently locks orders and validates live
eligibility, quantity and duplicate rows. A rejected row rolls back the entire
Quick POST. The standalone GIOItem endpoint also validates new/moved orders. The legacy
GIOItem form rejects newly linked out-of-stage, cancelled, or non-foreign
orders and applies document scope when a request is available.

The report includes active foreign orders with remaining active GIO quantity,
excluding terminal stage. Unknown forecasts are visible in the default view.
An actual milestone from a previous workflow pass cannot be a future estimate.
Counts are over the filtered set before pagination. Ready counts are live;
3/7-day counts exclude ready orders and overlap, including today. Overdue or
later-than-initial estimates, unknown dates and allocation discrepancies need
follow-up. Date filters use inclusive calendar days, unknown dates are excluded
when a date range is set. The native date inputs are explicitly Gregorian;
display dates are Jalali in Persian. User filters use usernames.
Stored Packing/receipt dates can be stale; history links expose the rationale.
No calculation, queue drain, migration or seed is triggered by the report.

SQL allocation annotations mirror the existing allocation_quantities helper.
Correlated sums avoid cross multiplication; page workflow events are fetched
in a single batch and use stage_state. No per-row engine execution.

Run:
    python manage.py test order.test_gio_planning order.test_scheduling_milestones order.test_allocation_milestones order.test_order_schedule_overview order.test_milestone_history order.test_scheduling_portal -v 2
    python manage.py check
    python manage.py makemigrations --check --dry-run

Review actual PostgreSQL query plans, access grants, the existing legacy GIO
formset routes, concurrent writers and both language layouts before final merge.


## Phase 1A operational picker

Actual registration opens at تایید بازرگانی through پرداخت / PACKING / GIO, with live scope, nonterminal status, capacity and duplicate checks. It does not imply physical Packing readiness. A returned order retains existing allocations; increasing or creating requires eligible state. Quick GIO uses add_gio/change_gio and add_gioitem as appropriate; legacy row edits also require change_gioitem and change_gio. Existing physical planning projections remain unchanged until subsequent phases. All write validation is server-side inside document/Order locks.

## INT-MEJOMBA-01-FIX-01

Quick GIO preview follows the saved-document tab's `hidden` state. First Save opens preview, later saves refresh the editor. Existing-document access uses the GIO manager's object scope for the URL, posted ID, legacy editor and item parents, list, preview and submission. A model change permission alone cannot authorize an unrelated document. The original creator is preserved. The legacy order selector uses eligible order scope and shows payment values only to Trade or superusers. No automatic submission. **NOT RUN — OWNER EXECUTION REQUIRED**. [Integration checks](../docs/scheduling/INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-01)

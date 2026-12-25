# Phase 13 — scheduling centre

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

Entry: Order > Scheduling centre (sidebar) or /order/scheduling-center/.
Requires workflow.view_workflowforecast and the appropriate Order/Packing
view permission, plus existing document scope. MAC restrictions remain.
Packing uses the same instance authorization as the existing transport
schedule; restricted packing users may incur per-document permission checks.

## Scope and usage
- Select order or packing, and any supported milestone (12 order, 3 packing).
- Filter by document ID/number, final SKU/part, supplier/brand/trade username
  (order only), transport, stage, assignee, stored forecast status/source,
  and valid effective date range. Date inputs are Gregorian; displayed dates
  follow Persian/English preference.
- Cards respect the other filters, and clicking a card filters the table.
  Within 3/7 days includes today and the endpoint; groups can overlap.
  Overdue = valid nonactual forecast before today; slipped = later than initial.
  Actual and queued can overlap; queued forecasts are withheld for planning.
  Unknown includes missing/incomplete or queued nonactual dates.
- The selected milestone's current revision is read, never recalculated.
  Initial, calculated, declared, actual, effective and revision columns are
  separately selectable. This is a stored forecast report, not a live
  GIO/Packing readiness gate. Historical actual milestones may remain after
  workflow re-entry; use the live document overview for current readiness.
- Stable sorting, 50-row pagination, links to document and milestone history.
  Excel exports all filtered rows (not only the current page), same selected
  columns, maximum 10,000 rows, strings are forced to text to avoid formulas.
- No new model, migration, policy, scheduled task or write endpoint.
- Query execution and packing authorization need performance testing with
  representative production-like data; the existing forecast index is reused.
  The page is intentionally not an operational allocation UI.

## Local validation

    python manage.py check
    python manage.py makemigrations --check --dry-run
    python manage.py test order.test_scheduling_center -v 2
    python manage.py test order.test_milestone_history order.test_order_schedule_overview order.test_gio_planning order.test_packing_planning -v 2

Check both languages, card filters, date filters, column choices, 50-row paging,
Excel, a restricted MAC user, a restricted packing workflow user and a global
packing viewer. Confirm no writes or Sepidar calls on GET. Phase 14 is separate.

## Phase 13B-1 — sales relationships and invoice supply
Order filters add exact SKU, final item purchase group, customer name/Sepidar
party ID, invoice/quotation portal PK and sales document creator username.
Sales document scope is intersected with existing Order scope. Explicit
modern claims and matching direct quotation links identify relationships,
not attributed quantities. Legacy allocations are not guessed. Combined
invoice/quotation filters must match the same claim. No customer list or
other customers' allocation amounts are exposed on order rows.
The invoice supply tab requires forecast and invoice view/change permission.
It uses Phase 12A's existing batched line evidence, with active unposted
invoices only, scoped before projection. Counts and Excel share the selected
coverage filter; review includes unknown/unreconciled results, and incomplete
includes every result not verified ready. Report returns 400 for more than
500 candidate lines instead of silently truncating. Narrow the base filters.
Invoice portal IDs are displayed, not assumed Sepidar numbers. The creator
filter is explicitly not a salesperson attribution metric. No new policy,
migration or writes. Live selectors, unrestricted high-volume reporting and
saved views remain separate work.

## Phase 13B-2 — trade views
The trade-view filter is independent of the selected milestone, except the
review views which use selected-milestone diagnostics. Shortcuts choose a
sensible default milestone and reset only the summary facet. Other filters
are retained. The existing summary, pagination and Excel use the same scoped
queryset. Order quantity columns are optional; shortcuts include them.
Phase 11B balances include Phase 11A capacity and legacy validator caps.
The centre withholds disputed capacity (packing_problem) and does not advertise
capacity on closed orders. Live capacity ignores forecast queues; upcoming
views exclude queues, actual/observed readiness, overdue dates and allocation
conflicts. The interval is today through today + 7 inclusive. Upcoming
Packing uses full remaining readiness when partly ready, otherwise first
future readiness with full as fallback; a first milestone is not completion.
Packing stage views recognize current/legacy stage labels, not guessed
historical actual events. Carrier handover is a stage, not approval to ship;
warehouse stage is not proof of central receipt. Expected complete receipt
uses the stored complete-receipt family only. No change to operational gates.
No new migration, queue, forecast, write or cross-kind permissions.
Upcoming views expose their own planning date as a separate optional column,
so the selected milestone date is never substituted for the filter date.

## Phase 13B-3 — management views
Selected milestone diagnostics include overdue, slipped, signed declared minus
calculated local-date variance (fresh estimates only), and incomplete forecasts.
Multi-milestone columns are kind-allowlisted and each shows its own valid
date and status; queued predictions are withheld. The primary milestone
still controls existing date/status filters, cards and history link.
Stage diagnostics explicitly require a filtered candidate set of at most 500
documents (HTML and XLSX reject broader requests, no partial counts).
Read workflow history in one batch using the existing stage-state interpreter;
ignore reassignment and require observed state to match the current document.
No synthetic entry date. Terminal/closed stages do not accrue active stage age.
A comparable standard requires a fresh complete-receipt forecast from the
same workflow pass and pinned policy, elapsed strategy, and known applicable
rule inputs. Compile each policy once, apply only the current stage's rules
and calendar components from the actual entry, no forecast recalculation.
Unknown remains unknown, including ambiguous scenarios or absent inputs.
Stage age and signed due-date excess are calendar days, standard duration
is the sum of policy components (which may use different calendars).
Stalled means the local date is strictly beyond the computed standard due date.
No causal attribution to assignee, supplier or transport. No schema changes.

The stage summary groups the final filtered selection by current observed stage;
counts known/unknown stage age, mean/max calendar days, and standard breaches.
It excludes terminal documents and appears in HTML and an Excel Stage summary sheet.

## Phase 13C-1 — live centre
The existing GET URL serves a full document or a template fragment (_fragment=1).
The same validated form, queryset, cards, pagination, management diagnostics
and invoice loader are used; fragment parameters are removed from all links.
Excel remains a normal download. Without JS, normal forms and links work.
Debounced text fields (400 ms), separate autocomplete (250 ms), AbortController
and monotonically increasing request generations prevent stale responses.
History, scroll, focused input and open column settings are preserved.
Lookup returns at most 20 results (minimum 2 text characters or one ID digit); SKU choices are
from visible orders or eligible invoice lines, customers/invoice/quote IDs from
independently authorized sales documents, not global master data. A sales
choice may yield no matching orders; suggestions do not promise a relationship
or allocation. Remote fields accept manual entry and apply on choice, blur or submit.
No forecast recalculation, migrations, or writes.

Browser acceptance: type in search quickly, switch facets before a response,
choose a customer/SKU with mouse and keyboard, switch tabs/language, open
column settings, scroll horizontally, use back/forward, test a 400 limit and
a failed request, download Excel after settling, and disable JS to test fallback.
Search results are textContent, not injected markup. Edited filters are combined
with an immediately clicked shortcut; page resets when filters change.

## Phase 13C-2 — private saved views
New SchedulingSavedView model and schema-only order/0148 migration. Existing
User.bi_filter is BI-specific and Profile has no general preferences store.
No seed, worker or forecast changes. Owner-only across all three tabs, 30
views per user, exact unique name per owner (80 chars), schema_version=1,
max 4096-character query; only validated filter criteria, never report rows.
Temporary parameters and language are not persisted. Document column mandatory.
Create, replace with applied current view (may change kind), rename, delete
use POST with CSRF and per-owner transaction lock; no sharing/default.
Every apply rechecks owner, current permitted kind, schema and form allowlist,
then executes normal scoped report. Invalid saved schema is visible as needs
updating for permitted kinds, can be replaced/deleted, not applied. Revoked
kind is hidden and cannot be applied or changed; even superuser cannot manage
another user's presets. Object scope re-evaluated by report every time.
Full GET redirects to canonical query; fragment sets X-Scheduling-Query and
uses canonical parameters for UI/history/export. POST fallback redirects to
current applied filters, AJAX mutation refreshes list without overwriting an
in-flight newer report request. Name/selection preserved across live refresh.
Tests: python manage.py test order.test_scheduling_center_saved -v 2
Apply migration 0148 in development and run all centre tests. JS syntax
checked, Django/PostgreSQL and browser acceptance remain to be verified.

13C-2 fix: local suite reported one failure (POST owner mismatch returned 405 instead of 404). The global handler404 uses a GET-only SystemView; an Http404 raised from POST reached its method dispatch. Owner-scoped lookup now returns an explicit generic 404 (JSON or plain text) for both absent and other-owner IDs. Global handler unchanged; true unsupported GET remains 405. Extended existing test verifies all mutations, identical error responses, no-store and unchanged owner record. Rerun the centre suite and order.test_system_error_status; no additional migration.

13C-2 browser fix: named submit buttons (action) shadow form.action and yielded RadioNodeList as the request URL. postSavedView reads the literal action attribute, resolves a same-origin URL, keeps POST FormData/CSRF and validates redirects, Content-Type and JSON before reading success/error. Run python -m unittest order.browser_test_scheduling_saved -v with optional Playwright/Chromium. Three isolated DOM tests (mock fetch/refresh) passed locally; full portal browser and Django suite still require confirmation. No migration or backend change.

## 13C-3A — initial performance pass
Reuse card facet count for pagination, narrow concrete report projection, omit unused management expressions, format only visible invoice page, avoid unused invoice scope during lookup, and enforce export limit in the ordered row query. No change to scope, allocation rules, candidate caps, or migrations. Restricted Packing retains the instance authorization check (PK-only candidate read); full per-instance optimization deferred. Seven new tests: order.test_scheduling_center_performance. Read-only PostgreSQL benchmark_scheduling_center command and instructions in central OPERATIONS.md. Real DB measurements, tests and remaining 13C-3B tasks not yet verified.

## 13C-3B — expanded criteria and historical review
Direct order customer and authorized related customer names; customer_owner is current CustomerGroup.current_user, not creator or historical sales expert. GIO/Packing exact portal IDs require independent model and object access, positive active lines. Lifecycle default all non-cancelled remains unchanged; open/closed use is_over or terminal stage, cancelled opt-in historical only, no operational capacity or effective predicted dates. Actual history retained. GIO remaining and stored complete-receipt quantity/time columns; queued, discrepancy, cancelled or mismatched required quantity yields null. No operational GET writes or schema change. New filters work with saved schema 1. Five tests in order.test_scheduling_center_completion; run full matrix and PostgreSQL benchmark before phase 14. Restricted Packing per-instance checks and shortcut counts remain open pending measurement and permission equivalence.

## 14A dashboard integration
Operational dashboard is linked from the order and packing centre. Optional workload_scope=active/forecast shares dashboard scope: exclude closed/cancelled from active; forecast additionally requires valid, unqueued nonactual date and no ready_now observation. Default centre filters and saved schema unchanged. Actual history uses existing actual facet and date range. All drill-downs reuse ordinary centre and Excel permissions. See [SCHEDULING_DASHBOARD.md](SCHEDULING_DASHBOARD.md) and central test matrix. No new migration.

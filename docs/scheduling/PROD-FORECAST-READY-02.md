# PROD-FORECAST-READY-02 | Order forecast coverage

**Status on 2026-12-25** — implemented in an isolated checkout for supervisor review. Owner PostgreSQL and portal acceptance remain open. This is a backend-only diagnostic. UI جدید ندارد.

The [existing command](../../order/management/commands/audit_workflow_scheduling.py) reports deployment checks and global row counts. The [coverage module](../../order/forecast_coverage.py) adds Order denominators and evidence checks only when the operator supplies `--order-coverage`. The [targeted tests](../../order/test_forecast_coverage.py) use disposable PostgreSQL fixtures. The existing command without the option retains its output, guard checks and exit behavior.

## Scope and permissions

Use the authorized management-command operator on an isolated private restore. The report covers the database inventory, including deleted rows. The portal continues to enforce its own user and object scope. Share counts only. Keep the existing deployment prefix, local evidence and private records on the authorized system.

The opt-in path requires standalone PostgreSQL with autocommit on entry. It opens a repeatable-read, read-only transaction and uses the database transaction timestamp for all cutoffs. The standard deployment audit runs in that snapshot. Guard or policy failures retain a failing exit and permit the coverage section when the schema is readable. Missing content types, incompatible transactions and database errors fail closed. Lookups use existing content types. The opt-in path suppresses raw validation and database error details. A successful command means that the checks ran. Review the coverage exceptions separately.

No model, migration, seed, dependency, UI, task, schedule, service, worker or deployment change accompanies this increment. The diagnostic reads existing evidence without document locks, recalculation, queue operations, publication, repair or external calls.

## Counting rules

Use the same snapshot time for each section. The following partitions count each Order once within its denominator.

| Section | Denominator and precedence |
|---|---|
| Inventory | All Order rows. Deleted first, then either cancellation flag, then `is_over` or the terminal stage from ordered workflow history, then active. |
| Active | Active rows. Warehouse or bazaar first, then missing or unrecognized workflow, then fully received, then eligible. Trade = active minus warehouse/bazaar. Eligible orders retain missing calculation inputs. |
| Received review | Recognized active trade orders with all positive required quantity accounted for by central receipts and no remaining portion. Compare the current arrival status, source, actual and effective date to the latest receipt. Missing or inconsistent rows count as receipt disagreements. |
| Coverage | Eligible active orders only. Only a current Order `packing.warehouse/exit` revision qualifies. Apply the eight categories below in order. |
| Diagnostics | Overlapping counts of eligible orders, once per flag. The received review has its own receipt-disagreement denominator. |
| Allocation milestones | Six required rows per eligible order. Count missing rows separately for first/full GIO registration exits, first/full Packing registration exits and first/full Packing readiness entries. A present incomplete row counts as present. |
| Queue | All jobs by Order, Packing and unsupported workflow. Ready means `available_at <= as_of`. Attempts above zero indicate retry. Orphans and pending latest-policy requests overlap timing buckets. Orphan means absent document or unsupported workflow. Soft-deleted documents still exist. |

1. **Missing** — no matching current arrival. Other milestones, previous revisions and Packing forecasts do not qualify.
2. **Contradictory** — malformed or conflicting status, source, date, shipment or actual evidence. Examples include an unsupported actual, a complete date inconsistent with its portions or a cancelled forecast on an eligible order.
3. **Incomplete** — a consistent incomplete arrival without a usable complete date.
4. **Stale** — confirmed mismatch between recorded and current inputs. Compare workflow stage and entry, Order context, quantities and portion keys, receipt facts, declaration, Packing stage, transport and available GIO weight.
5. **Pending** — a refresh request exists for this Order. The pending diagnostic also counts requests in higher-priority categories.
6. **Provisional** — a provisional stored estimate without a higher-priority condition.
7. **Unverifiable** — a dated row with insufficient freshness, input or policy evidence. Examples include later allocation or document timestamps without a proven input mismatch, or an invalid policy pin.
8. **Verified current** — a consistent estimated or declared complete date with matched evidence, usable pin and no preceding condition. Split by the source of pending portions into calculated, declared or mixed.

The report tests recorded evidence. It does not recompute the ETA or certify business accuracy. Old `as_of` alone does not establish stale inputs. A past planned date contributes to overdue independently. A later write can have the same scheduling fingerprint. Confirmed mismatch and unverifiable evidence can overlap. A missing forecast still contributes to input diagnostics. The input flags include missing effective quantity, transport, production lead for unallocated quantity, missing or ambiguous GIO weight, allocation/selection discrepancies, noncentral receipt and terminal Packing with a remaining quantity.

Receipt evidence uses successful normal transfers to the configured central stock, positive receipt IDs, matching Packing and line, and `sent_at` at or before the snapshot. Count each positive line against the remaining Packing quantity. The audit compares saved shipment evidence and date priority with live portions. It uses the existing stage, quantity, allocation, weight, residual allocation and history helpers. A partial actual does not establish complete receipt.

Check each pinned published Order policy and its exact snapshot independently of the latest version. Validate central links and the active calendar version map. Legacy calculation version 2 is separately flagged because it lacks central coverage diagnostics. Linked version 3 reports affected orders with partial or unknown coverage. An alternate calculated route may warn while a declaration remains effective. Confirm the operating calendars and transport standards independently before rollout.

## Output format

Placeholders below represent counts. The normal deployment audit precedes these lines.

```text
Order coverage as_of=<timestamp> target=packing.warehouse/exit
Inventory total=<T> deleted=<D> cancelled=<C> closed=<L> active=<A>
Active total=<A> trade=<trade> warehouse_or_bazaar=<X> unknown_workflow=<W> received=<R> eligible=<E>
Received review total=<R> receipt_disagreement=<n>
Coverage eligible=<E> missing=<n> contradictory=<n> incomplete=<n> stale=<n> pending=<n> provisional=<n> unverifiable=<n> verified_current=<V>
Diagnostics overlapping eligible=<E> stored_arrival=<n> complete_dated=<n> pending=<n> confirmed_stale=<n> unverifiable_freshness=<n> incomplete_inputs=<n> missing_quantity=<n> missing_transport=<n> missing_lead_time=<n> allocation_discrepancy=<n> noncentral_receipt=<n> missing_weight=<n> overdue=<n> provisional=<n> assumptions=<n> calendar_warnings=<n> calendar_unknown=<n> calendar_partial=<n> legacy_calendar=<n> terminal_packing=<n> invalid_policy_pin=<n> contradictory=<n> later_allocation=<n> receipt_disagreement=<n> verified_calculated=<n> verified_declared=<n> verified_mixed=<n>
Allocation milestones eligible=<E> required=<6E> present=<n> missing=<n> orders_missing_any=<n> first_gio_registration=<n> full_gio_registration=<n> first_packing_registration=<n> full_packing_registration=<n> first_packing_readiness=<n> full_packing_readiness=<n>
Queue workflow=<order|packing|other> total=<n> ready_first=<n> ready_retry=<n> delayed_first=<n> delayed_retry=<n> orphan=<n> latest_policy=<n>
```

Reconcile T = D + C + L + A, A = X + W + R + E, trade = W + R + E and E = sum of the eight coverage buckets. Stored arrivals = E minus missing. Verified source counts sum to V. Present plus missing = 6E and the six target gaps sum to missing. The four timing counts sum to each workflow total. All queue totals sum to the deployment prefix's pending count. Retry and delay totals each reconcile with their corresponding prefix counts.

## Scaling and limits

The command streams Order inventory and ordered Order workflow history once, then processes 250 recognized active trade orders at a time. Batch queries group arrivals, milestones, queue membership, allocation changes, GIO/Packing lines, transfer evidence, Packing workflow and weight inputs. Weight lookup uses a correlated SQL subquery with the existing item weight precedence. Shared GIOs include their other allocations. Queue counts use conditional aggregates. Policy validation is cached per distinct pinned version. No per-order engine calculation or implicit content-type creation is required.

The batch size bounds Order IDs, not the number of related rows per Order or the size of historical JSON. A large shared Packing or GIO can cross batches. The generic workflow table may require a scan for Packing events. Verify query counts, duration and memory on the isolated copy. The audit does not prove freshness for changes with no comparable surviving evidence. The owner must independently review those cases and the operational calendar coverage.

## Owner result checkpoint

Owner-supplied results on PostgreSQL 19 are **11/11 KeepDB and 11/11 CleanDB passed** at the accepted hashes. The preparation-time NOT RUN entries below describe the agent's earlier status. The [READY-03 restore](PROD-FORECAST-READY-03.md) has its own pending evidence. No earlier manual or Production check is closed by the test result.

## Owner technical gate

**NOT RUN — OWNER EXECUTION REQUIRED.** The owner observed that the existing portal-test web container binds the original checkout at `/app`. The previous instructions for running this suite there are superseded. The [isolated owner runner](../../tools/run_forecast_coverage_qa.py) generates a fresh Compose project for the approved sibling checkout. No production backup, existing test database or QA container is needed.

Run interactively on the Docker host. The default local PostgreSQL tag is `postgres:19`, as in the earlier rehearsal. Use `--pg-major 18` only if that is the existing compatible local image. The runner requires `portal-test-app:local` and `redis:7-alpine`. No build or pull is permitted.

```bash
cd /home/mojtaba/w/micmod_ai-prod-forecast-ready
git status --short --branch
git rev-parse HEAD HEAD^{tree} backup/pre-prod-forecast-ready-02-57bf4c00
git diff --check
sha256sum order/forecast_coverage.py order/management/commands/audit_workflow_scheduling.py order/test_forecast_coverage.py
python3 -B tools/run_forecast_coverage_qa.py
```

1. Verify the approved commit `57bf4c0033125acf43e09eb1e17848b89cf37415`, tree `1126c4f60376e978488b274024156dbaba8a88d6`, matching backup and the three source hashes embedded in the runner. It checks the hashes again inside the web container. Review `identity.json` and `mounted.sha256` in the printed private evidence directory under `~/.local/state/micmod-forecast-qa/`.
2. Verify the unique project, image IDs, internal network, three containers and absence of port bindings. The runner creates a missing empty `media` mount point in the sibling checkout and overlays it with a new project-specific volume. PostgreSQL and Redis have their own fresh volumes. The read-only `/app` bind is the approved checkout. Web stays idle for management commands. No server, worker or Beat runs. Only the internal database and cache are reachable. Automatic scheduling is disabled and external aliases and API endpoints are isolated. A random password is generated in memory for this project. Keep logs private.
3. Review `database-initial.log`, `packages.log`, `check.log`, `model-drift.log`, `migrations.log` and `plan.log`. Confirm the fresh base `pfr02_qa` on host `db`, the distinct target `test_pfr02_qa` absent, no other test processes, normal migrations enabled, no model drift and a full fresh graph including Workflow 0016 and Order 0151. Stop on any mismatch. The runner performs `check`, `makemigrations --check --dry-run`, `showmigrations workflow order` and `migrate --plan`. Django installs migrations during test setup.
4. Type `RUN` only after review. The first test run creates and preserves the dedicated test database. Check `keepdb.json`, `keepdb.log` and `database-preserved.log` for exactly 11 discovered and executed, zero failures, errors and skips, exit zero, and an idle, owned `test_pfr02_qa` in this project. Confirm recreation by typing exactly `test_pfr02_qa`. Django recreates only that target for the clean run. The runner checks the source and database identity again immediately before this step.
5. Review `clean.json`, `clean.log` and `database-teardown.log`. Expect the same results, absence of the test database and preservation of `pfr02_qa`. The two commands executed inside the isolated container are

```bash
python manage.py test order.test_forecast_coverage -v 2 --noinput --keepdb
python manage.py test order.test_forecast_coverage -v 2 --noinput
```

6. Keep the evidence directory. The runner prints a scoped `docker stop` command for the three verified IDs after success. No volume removal is part of this procedure. On failure, stop for review and retain the failing logs, database identity and project. Never reuse an interrupted project or delete a database or volume manually. Record mode, commit, source hashes, image, backend, counts and timings. Any divergence blocks acceptance.

The 11 original targeted methods and the previously approved code are unchanged. Static checks covered source syntax, generated Compose structure, the two embedded database probe variants and seven synthetic log cases. No runtime tests, Docker operations or database commands were executed by the implementation agent. The 723 prior executions remain historical evidence.

On the authorized private read-only restore, separately verify the schema and source, then run the following. Preserve the before/after fingerprints of operational, forecast, queue, allocation and content-type tables. Compare only under a quiet snapshot with no concurrent writers.

```bash
python manage.py audit_workflow_scheduling
python manage.py audit_workflow_scheduling --order-coverage
```

## Manual acceptance

The isolated test runner has no web listener or published ports. Verify its evidence directly using steps 1–6 above. The following existing-screen regression checks belong to the separate private system only. No new UI. Use the private loopback base `http://127.0.0.1:19081` only after confirming the binding in the separate private system. Replace `<id>` with a permitted local sample. Record the actual base and case labels privately. Use an active account with `workflow.view_workflowforecast`, `order.view_order` and object access. Include a second account without access. Use existing examples of missing, provisional, pending, valid, cancelled and actual evidence. Mark absent examples blocked. Do not fabricate operational rows.

1. Run the two commands above. Check the original prefix, all reconciliations, case classifications and unchanged fingerprints. A discrepancy, unexpected error payload or write fails the gate.
2. Open `http://127.0.0.1:19081/order/scheduling-center/?kind=order&milestone=complete_receipt&lifecycle=open&lang=en`. Under the Order tab, use Document/item, Open, Complete receipt and Apply filters. Expand Choose table and Excel columns. Add Calculated, Declared, Source, Last calculated and Forecast/policy revision. Check the table's Document, SKU/part, stage, assignee, transport, initial, valid effective date, actual, status, variance, days until due, refresh and History columns against saved evidence. The scoped table can show fewer rows than the command.
3. Select Refresh pending and Unknown / review. Queued planned dates are withheld, incomplete dates show no valid ETA and verified actuals remain visible. Use Reset and check Closed and Cancelled separately. Cancelled review displays its historical warning and suppresses operational predictions.
4. Select View in History or open `http://127.0.0.1:19081/workflow/scheduling/history/order/<id>/?milestone=complete_receipt&lang=en`. Expand Calculation queue for request time, availability, attempts and reason. Use the Milestone selector and Show history for complete receipt and the six allocation targets. Check revision, policy, calculated time, effective/declared/actual dates, source, status, variance and reason. Open a prior revision and reload. The same saved facts must remain visible.
5. Open `http://127.0.0.1:19081/order/view/safe/<id>/`. In Order scheduling compare stage, assignee, stage age, arrival variance, milestone cards, quantities and queue indicator. Repeat the centre and history with `lang=fa` at 375 px and English at 1440 px. Expect RTL/LTR alignment, readable dates and usable horizontal scrolling. Verify the restricted account receives denial or no visible document.
6. Compare forecast, allocation, document and queue fingerprints again. Record each result, role, viewport, exception and owner decision separately. Pass requires reconciled counts, consistent stored evidence, correct access and zero report-triggered operational changes.

## Evidence and remaining gates

The supervisor independently verified the earlier rehearsal, application tree `6ca3f489ccdd9a05bb73e4406145c80c9e0aefc3`, documentation delta and performance gate. Preserve the [integration evidence](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-13) and [deferred private acceptance](INT-MEJOMBA-01-PORTAL.md). The accepted 723 executions and prior browser, performance and fingerprint checks belong to that rehearsal.

For this increment, static source compilation and direct-call review were performed. The owner subsequently passed 11/11 KeepDB and 11/11 clean PostgreSQL 19 tests. The [current guide](PROD-FORECAST-READY-06.md) records the later private restore and validation. The earlier pending instructions are historical. The owner reported successful coverage tests, and the supervisor accepted READY-05. See the [separate operational checklist](OPERATIONS.md#prod-forecast-ready-02). No integration, release or global activation is approved by this work.

# Scheduling persistence (phase 2)

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

This change adds nine generic workflow models and schema-only migration 0011.
It does not write legacy workflow deadlines or operational dates, seed policies,
or trigger any recalculation. Calendar rows and exceptions belong to a policy
version; subsequent policy versions must clone their calendar configuration.
Weekday integers follow Python (Monday=0). Duration units are currently days.
Forecast revisions use a conditional unique constraint to ensure one current
record per document, target and entry/exit event. The database stores source
dates independently; step components and policy snapshots preserve details.
Policy cloning and publication are provided in policies.py. The publication
entry point requires a registry-aware validator from the integration layer.
Previously published versions remain intact, and effective dates control
selection. The service is not wired to any public view or event hook.
Direct ORM writes are not yet guarded; append-only forecast writes and protected
draft editing must be implemented before enabling management or event hooks.
No production migration or backfill is performed by this change.

Local verification, using the actual portal test settings:
    python manage.py check
    python manage.py makemigrations workflow --check --dry-run
    python manage.py migrate --plan
    python manage.py test workflow.test_scheduling_models workflow.test_scheduling_policies
    python -m unittest workflow.test_scheduling_engine -v

The model tests require Django and a test database. Do not apply the migration
to production until the entire scheduling feature has passed integration tests.

## Phase 3: configured forecasts

Register a Binding with explicit typed fields, allowed stages, adapter and context provider.
Use scheduler.preview for draft calculations and scheduler.forecast for a published policy.
Use publish_configured_policy for registry-aware publication. Explicit configured outgoing
transitions replace the registered defaults for that source. Alternative routes and unknown
scenarios never silently choose a date; parallel mode requires all applicable paths. The
validator conservatively rejects same-priority replacement conditions unless it can prove
disjoint equality/membership. Complex AND/OR branch joins are not inferred. No business
adapters, policy seed, forecast writes or UI hooks are enabled yet.

Pure tests: python -m unittest workflow.test_scheduling_engine workflow.test_scheduling_configuration -v
Django tests: python manage.py test workflow.test_configured_scheduler

## Phase 8: publication and revision protection

PostgreSQL migration 0013 installs row-level guards for policy family identity,
published policy and calendar/stage/rule/transition rows, and append-only forecast
history. Only the validated publication service may move a draft to published,
and the history service may append details to a current revision in its
transaction-local write scope. Prior revisions can only lose their current marker.
Nullable audit-user references may be cleared (e.g. user deletion). No existing
policy or history data is rewritten. These guards protect against unintended
ORM/SQL mutations, not privileged administrators who can disable triggers,
truncate tables or deliberately enter internal write scopes. Other DB engines
do not get the PostgreSQL triggers and are not supported for production scheduling.

## A1.1: independent calendar registry
CalendarDefinition and CalendarVersion in calendar_models.py are registered by workflow/models.py. Use calendars.py permission-checked services for draft creation, cloning, edits and publication. A stable definition row serializes version allocation and publication; last_version never decreases. Migration 0014 adds two tables and PostgreSQL guards; published versions are immutable, including their audit actor references (PROTECT; users with history cannot be hard-deleted). Direct SQL draft edits are not a validated application API. Internal transaction-local scopes prevent accidental publication/allocation, not a privileged database user bypass. No Policy/Forecast/queue integration or holiday datasets/seeds yet. See [A1 design and current implementation](../../docs/scheduling/REVIEW_A1_CALENDAR_DESIGN.md) and [test matrix](../../docs/scheduling/TEST_MATRIX.md); tests written, execution/acceptance pending.

## A1.2: version-local holiday data
calendar_days.py provides strict offline CSV/JSON preview/apply, source and coverage, manual overrides, read-only day resolution, clone and publication validation. 0015 adds three models and four PostgreSQL guards; no automatic seeds or imports. Provision four initial drafts explicitly with provision_schedule_calendars; import_schedule_holidays needs preview token for apply. Iran weekly pattern: Friday only off; customs independently Thursday/Friday off. Bundled national China schedules 2026/2027 in [calendar_data](calendar_data/README.md), no verified Iran/customs complete dataset. Official publication requires at least one complete range; no-dataset calendar may publish without official batches. Existing published structural A1.1 records remain unchanged. No engine/Policy/Forecast/queue/UI changes. See [A1.2](../../docs/scheduling/REVIEW_A1_2_HOLIDAYS_DESIGN.md); execution and acceptance pending.

### A1.2 guard test correction (2026-12-15)
The user reported one AttributeError among 28 calendar tests. The published-child deletion test now uses `batch.holidays.all().delete()` rather than the unsupported RelatedManager.delete call. The original IntegrityError assertion and transaction remain unchanged. No runtime, schema or guard change. PostgreSQL rerun and user acceptance remain pending; see the central test matrix and A1.2 review.

### Test reuse policy and A1.2 status (2026-12-15)
User reported successful tests after e590c24a494a4603333c5ef398112ea965f8bd37; raw logs/counts/individual commands not supplied. Prefer `--keepdb` only for iterative isolated test runs, never as a change to expected results or isolation. Keep migrations enabled and require clean acceptance; discrepancies are blockers. See central DEVELOPMENT and OPERATIONS. Operational provisioning/import/coverage acceptance remains open; no A1.3 implementation.

### A1.3 design gate (2026-12-15)
A1.2 accepted by user report after operational acceptance instructions; raw logs and independent DB evidence unavailable. [A1.3 proposal](../../docs/scheduling/REVIEW_A1_3_ENGINE_INTEGRATION.md) covers exact published central versions, materialized policy calendars, per-component coverage and immutable history. No runtime change until detailed rules are approved.

### A1.3a: exact published calendar linkage (2026-12-16)
The user approved the ten rules and the three increments. Migration 0016 adds nullable PROTECT central_calendar_version and nullable versioned central_calendar_snapshot, a pair check and two PostgreSQL guards without backfill. attach_central_calendar(calendar_id, version_id, *, user) in policy_calendars.py requires change_workflowschedulepolicy, change_workflowcalendar and view_calendarversion; draft policy family lock; explicit published version; atomic materialization of timezone, weekdays and exceptions (manual > official > weekly). Local code/name/active and references remain. Snapshot preserves both official/manual provenance, ranges, digest and audit, no mutable definition name. Linked clone preserves exact pin and independent rows, requires view_calendarversion; compile checks local snapshot, publication/clone also check source in bulk. No daily DB calls or network. Independent linked exception edits are blocked; rollback 0016 locks the policy calendar table and refuses to discard existing links. Original batch digests/counts/ranges are revalidated in memory; partial and no-dataset coverage remain explicit. Legacy null/null, pure engine and Forecast history unchanged. Do not use linked policies operationally before A1.3b/c acceptance. No runtime operations performed. [Details](../../docs/scheduling/REVIEW_A1_3_ENGINE_INTEGRATION.md), [tests](../../docs/scheduling/TEST_MATRIX.md); Django/PostgreSQL execution pending.

### A1.3b: pure calendar coverage (2026-12-19)
Compile an exact linked snapshot into a LinkedCalendar with immutable CoverageProfile; legacy Calendar is unchanged. Coverage checks the local dates actually traversed by add and elapsed, including skipped holidays, with start excluded/end included. None, unused, skipped, zero-day and legacy calendars do not warn. Effective calendar rules and dates are unchanged. CoverageStep contains nonempty warnings only (stage, zero-based component, local code, exact version ID/number, operation, status, range envelope and affected-day count); at most two envelopes per operation, one per missing status, with no individual day list. An envelope may contain intervening complete dates. ForecastResult.coverage_warnings and Scenario.coverage_warnings properties add scenario/route context without changing legacy dataclass serialization/fingerprints. Unique calculated date with any warning becomes provisional, incomplete/ambiguous/cancelled stays as before. Full history/milestone propagation and linked policy operational use remain gated until A1.3c. No schema, queue, seed, publish, UI, permissions or history writers changed. 39 pure unittest tests passed locally (15 new); 2 ORM integration tests added but not executed here. See [contract](../../docs/scheduling/REVIEW_A1_3_ENGINE_INTEGRATION.md) and [acceptance](../../docs/scheduling/ACCEPTANCE_A1_3B_PORTAL.md).

### A1.3c: versioned propagation/history (2026-12-19)
CoverageScenario supplements the pure status only if coverage alone downgrades estimated. A declared effective date retains noncoverage uncertainty only; actual evidence never gets a coverage warning. coverage_values provides schema-1 calculated-only per-shipment warnings/exact active map, typed saved forecast restoration, and explicit exact-map assertion through Scheduler.preview(expected_calendar_versions=...). It does not write or override any calendar pin. Linked history uses calculation_version 3 and policy_snapshot.central_calendars (full immutable local materializations), component versions and step warnings; Legacy remains version 2 with unchanged fields/hash, no historical rewrite. First receipt/first shipping preserve calculated candidates from saved linked results, with no live registry reads. No new schema or operational actions. Eight new pure tests and 45 previous pure passed; four new Django integration tests not run here. [Contract](../../docs/scheduling/REVIEW_A1_3_ENGINE_INTEGRATION.md), [acceptance](../../docs/scheduling/ACCEPTANCE_A1_3C_PORTAL.md).

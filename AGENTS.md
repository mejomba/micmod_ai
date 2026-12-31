# Repository development and documentation contract

These instructions apply to all development in this repository, including
features, bug fixes, refactoring, tests, UI, data changes, integrations and
maintenance. Read any more specific instructions in the affected module too.

## Mandatory Git governance

Read and comply with [Git workflow v1.0](docs/GIT_WORKFLOW.md) before
repository work. It governs all modules and supersedes older Git routing
instructions. Verify the account, repository, live refs, task baseline,
working tree and matching recovery checkpoint before editing.

- Develop only in `mejomba/micmod_ai`. AI may create branches, commit, push
  and merge within the approved scope and existing gates. AI integrates
  accepted work into `micmod_ai/mejomba_dev` with explicit owner approval.
- Treat `mejomba/micmod_metronic` as read-only. The only write exception is
  [owner-directed conflict resolution](docs/GIT_WORKFLOW.md#sole-production-repository-exception)
  under all seven conditions. Never merge a production PR or independently
  transfer revisions between repositories.
- The owner performs both transfers, creates and merges the production PR
  and controls deployment separately. Verify the returned `micmod_ai/main`
  as the production baseline for subsequent development.
- Apply acceptance gates per workstream. Keep Supply Tracking separate until
  accepted for integration. Pending Shop work cannot block unrelated Portal work.

## Documentation is part of every change

- Before editing, read the relevant current documentation, inspect the real
  code and tests, establish the target branch and baseline, and identify
  affected contracts and regressions. Do not rely on a chat summary alone.
- Every development increment MUST update its durable repository
  documentation in the same commit/PR as the implementation. This applies
  even to small fixes, test-only changes, changes to limits, permissions,
  UI or deployment instructions. Do not postpone documentation until release.
- Record what changed, why, affected behavior, rules, permissions, limits,
  assumptions, files, tests and expected results, migration/seed/worker
  implications, actual verification status, known gaps and next actions.
  Update the relevant module docs, acceptance/test matrix and development
  log. For unrelated features, create or update their own module documents
  and make them discoverable; do not dump unrelated details into scheduling.
- A planned feature or written test is not a verified feature. Distinguish
  tests executed locally/CI, user-reported results, skipped/not run checks,
  and browser or database checks still required. Never claim tests passed
  without evidence. If documentation is stale or contradictory, correct the
  current guide and explicitly identify the superseded historical text.
- A change is not complete until implementation, relevant tests, acceptance
  criteria and durable documentation agree. Review the documentation diff
  before finalizing a commit/PR; if a check cannot be done, record the blocker.
- Do not silently weaken security, validation, invariants or regression tests.
  Do not expose credentials, customer records, production data or secrets in
  documentation or test fixtures. No production writes or deployments without
  explicit approval.

## Mandatory portal acceptance handoff (repository-wide)

After **every** development increment, in addition to passing code/database/regression tests, the assistant MUST provide the user with an explicit, step-by-step manual portal acceptance checklist and persist it with the phase documentation. Follow [Portal Acceptance Standard](docs/PORTAL_ACCEPTANCE_STANDARD.md). For each relevant screen: verify the exact URL from routes (and concrete base URL for the environment), access role/permissions, sample data/preconditions, how to navigate, each visible field/column/button and its location, visual/layout expectations (including RTL/responsive), exact interactions and expected saved/results, negative/edge cases, existing features that must remain, and observable pass/fail criteria. Record user-observed results as distinct from automated test evidence. A link to documentation alone is not a substitute for giving the user the actual instructions. Backend-only stages must explicitly state that no new UI exists, describe existing portal regression checks and direct non-UI verification without inventing features/URLs. Never mark a phase accepted or proceed to the next without the required technical gate plus explicit user manual acceptance (or an explicitly documented agreed exception).

## Workflow scheduling feature

The authoritative navigation point is [Scheduling documentation](docs/scheduling/README.md).
Read its [development rules](docs/scheduling/DEVELOPMENT.md),
[architecture and invariants](docs/scheduling/ARCHITECTURE.md),
[acceptance and regression matrix](docs/scheduling/TEST_MATRIX.md),
[release runbook](docs/scheduling/OPERATIONS.md) and
[roadmap and development log](docs/scheduling/ROADMAP.md).

- The former fixed scheduling branch and abbreviated route to main are
  historical. Follow the [official flow](docs/GIT_WORKFLOW.md#official-development-and-release-flow).
  Verify the intended GitHub account `mejomba`. Keep the technical and owner
  acceptance gates and preserve no-build deployment.
- Update the scheduling index/status, relevant detailed module docs, matrix
  and roadmap/log for each scheduling change. Keep the operational runbook
  and architecture consistent with changed contracts.
- If repository access fails or HEAD differs from the accepted baseline,
  stop before writing; report exactly what could not be verified.
- No GET may calculate/persist new operational forecasts, enqueue jobs,
  create allocations/documents or contact Sepidar for a report. The explicit
  quotation scenario preview is a pure, read-only exception for calculation,
  not persistence. Maintain current object-level authorization and validators.
- Existing migrations, published policies and append-only history are
  protected. Never rewrite historical facts to make a report/test pass.

## Test database reuse (repository-wide)
- Prefer Django `manage.py test --keepdb` for iterative development only on a dedicated, isolated test database. Reuse is a performance optimization, never a change to expected outcomes, assertions, fixtures, transaction/flush isolation, permissions, triggers or test coverage. Do not rely on residual rows, schema or sequence values from a previous run.
- Keep migrations enabled; apply all pending migrations normally. Never fake migrations, disable migration execution, weaken guards, skip required PostgreSQL tests or use an operational database to speed up tests.
- Run a clean database test (without `--keepdb`) for final phase/release acceptance, migration installation/rollback verification, incompatible branch/migration history changes, unexpected schema/data drift or interrupted DDL/cleanup. Verify the exact dedicated test DB target before confirming recreation. Never delete operational data or Docker volumes. Do not run independent test processes against the same preserved database concurrently.
- Any difference in outcomes between reused and clean DB is a defect/blocker, not an acceptable tradeoff. Reproduce the same suite on a clean DB, diagnose and repair isolation/schema drift; never select the favorable result. Record mode, commit, settings/backend, counts/pass/fail/skip and evidence. See [development policy](docs/scheduling/DEVELOPMENT.md).

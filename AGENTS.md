# Repository development and documentation contract

These instructions apply to all development in this repository, including
features, bug fixes, refactoring, tests, UI, data changes, integrations and
maintenance. Read any more specific instructions in the affected module too.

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

## Workflow scheduling feature

The authoritative navigation point is [Scheduling documentation](docs/scheduling/README.md).
Read its [development rules](docs/scheduling/DEVELOPMENT.md),
[architecture and invariants](docs/scheduling/ARCHITECTURE.md),
[acceptance and regression matrix](docs/scheduling/TEST_MATRIX.md),
[release runbook](docs/scheduling/OPERATIONS.md) and
[roadmap and development log](docs/scheduling/ROADMAP.md).

- Current working branch: `feature/workflow-scheduling-engine`. Verify
  the intended GitHub account (`mejomba` for this repository workflow),
  current HEAD and a matching pre-phase backup before writing.
- Keep existing phase gates: implement and test incrementally. Merge into
  `mejomba_dev` only after explicit final user approval and release checks;
  do not write to `main` as part of this feature.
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

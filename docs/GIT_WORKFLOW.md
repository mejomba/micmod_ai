# Git governance for Portal

**Version 1.0 · GIT-GOV-01 · Effective 2026-12-31 · Approved by the Product Owner**

This is the authoritative repository-wide Git policy under AISDS v1.0.0.
It applies to all features, fixes, documentation and maintenance. Follow
[AGENTS.md](../AGENTS.md) and the applicable module rules for technical,
documentation and acceptance gates. GitHub permissions do not expand the
authority granted here.

## Repository responsibilities and permission matrix

All application development belongs in [mejomba/micmod_ai](https://github.com/mejomba/micmod_ai).
The AI implements approved work and integrates accepted branches there.
[mejomba/micmod_metronic](https://github.com/mejomba/micmod_metronic) is the
production repository. **AI access to it is read-only** with the
[single conflict exception](#sole-production-repository-exception) below.

| Operation | AI | Product Owner |
|---|---|---|
| Inspect repository identity, refs, history and diffs | Read-only in either repository | May inspect and supply sanitized evidence |
| Create development branches, edit, commit, push and merge in `micmod_ai` | Authorized within the approved scope and applicable gates | Sets scope, decides business rules and approves acceptance |
| Integrate accepted work into `micmod_ai/mejomba_dev` | Verify the candidate and perform the approved integration | Gives explicit final integration approval |
| Transfer revisions between repositories in either direction | May analyze and advise only | Reviews and performs each transfer |
| Create, update or merge a production pull request | No PR management or merge authority | Creates and merges the production PR |
| Resolve conflicts in `micmod_metronic` | Only the narrowly authorized resolution below | Defines the rules and separately authorizes execution |
| Change production repository settings, permissions or other state | Prohibited | Owner-controlled |
| Return the production revision to `micmod_ai/main` | Verify the returned revision read-only | Performs the return transfer |
| Deploy to production or roll back | No authority under this policy | Separate owner decision and operation |

## Official development and release flow

1. **AI develops in `micmod_ai`.** Verify the production baseline, the live
   development target and the task's actual starting revision. Use an
   appropriate development branch for the feature or hotfix.
2. **AI integrates into `micmod_ai/mejomba_dev`.** Review the complete diff
   against the latest target, including shared dependencies, conflicts,
   migrations and regression risk. Satisfy the applicable gates and obtain
   explicit owner integration approval. Verify the published result.
3. **Owner transfers development.** Review the accepted revision and transfer
   `micmod_ai/mejomba_dev` to `micmod_metronic/mejomba_dev`.
4. **Owner releases through a production PR.** The owner creates, reviews and
   merges the PR from `micmod_metronic/mejomba_dev` into
   `micmod_metronic/main`. Record the resulting production repository SHA.
5. **Owner returns main.** Transfer `micmod_metronic/main` back to
   `micmod_ai/main`. The AI must never perform either transfer independently.
6. **AI verifies the returned baseline.** Compare the live main refs, commit
   IDs and trees with the owner-released revision. Record the verified
   `micmod_ai/main` revision as the production baseline for subsequent AI
   development. Resolve unexplained discrepancies with the owner before
   relying on that baseline.

The returned production baseline and the development integration target can
have different histories. Inspect their merge base and unique changes. Do
not silently merge one into the other. Record the deployed server revision
separately when verified. A repository merge or return transfer does not
authorize deployment or prove which revision is running.

## Verification and recovery

- Before editing, verify the authenticated GitHub account `mejomba`, repository
  identity and remote URLs, intended checkout and branch, local HEAD and tree,
  working files, and live source and target refs. Local tracking refs alone
  can be stale. Preserve unrelated changes and untracked files. Use a clean
  checkout or an explicitly reviewed in-progress snapshot.
- Verify a matching recovery checkpoint before writing. Follow any applicable
  pre-phase backup rule. Record the full SHA, backup reference and recovery
  scope. A commit alone cannot recover uncommitted files.
- Stop on failed authentication, inaccessible repositories, wrong identity,
  unverifiable baseline or recovery point, or unexpected changes. Reassess
  a moving target before publishing. Do not overwrite work to make a check pass.
- Before publication compare the actual staged file list and diff with the
  approved scope. After publication, independently verify the intended remote
  ref, commit and tree. Record the result and any outstanding gates.

## Sole production repository exception

The AI may resolve conflicts in `micmod_metronic` only when **all seven**
conditions hold, in order.

1. The Product Owner created the production PR.
2. The owner explicitly requests conflict resolution for that PR.
3. The AI first performs a read-only analysis of the competing revisions.
4. The AI explains both implementations, their intended behavior and the
   regression risks of each choice.
5. The owner explicitly defines the resolution rules.
6. The owner explicitly authorizes execution under those rules.
7. The AI changes only the files and logic required by the approved
   resolution. Stop if the conflict or required scope changes.

Report the exact resolution diff and remaining verification to the owner.
This exception grants no authority to merge the PR, transfer branches,
publish unrelated changes, change settings or deploy.

## Cross-repository conflicts

For a conflict during either transfer, the AI may request sanitized read-only
Git output such as `git diff`, `git log`, `git merge-base` and relevant file
versions. Compare both sides and explain what each choice preserves or risks.
The AI must not choose the strategy unilaterally. The owner explicitly
approves both the rules and execution. The AI may then give exact resolution
instructions or perform only the specifically authorized resolution. Any
write in `micmod_metronic` still requires **all seven** conditions above.
If no qualifying owner-created PR exists, production changes stay with the
owner. The owner completes the transfer in every case.

## Parallel development and acceptance

Independent feature branches are permitted. Each workstream retains its own
technical, documentation and manual acceptance gates. Pending Shop integration
or consumer acceptance must not block unrelated Portal work. Keep
`feature/shop-supply-tracking-api` separate until its own acceptance and
integration gates are satisfied. Earlier permission to publish that branch
does not authorize another cross-repository transfer.

- Update durable module documentation, the relevant index, acceptance record
  and development log with the change. Preserve historical evidence. Review
  documentation and links before publication.
- Keep owner-only testing where required. Provide exact owner-run commands
  and the [Portal acceptance handoff](PORTAL_ACCEPTANCE_STANDARD.md) for
  applicable changes. Distinguish static checks, owner-reported tests, manual
  observations, deferred checks and checks not run. Record any explicit
  owner-approved exception with its scope. Pending work cannot be reported
  as passed.
- Branch publication, integration, production PR approval and deployment
  are separate decisions. Preserve the existing no-build release safeguards
  and the [scheduling runbook](scheduling/OPERATIONS.md).

## Prohibited operations and superseded instructions

Do not bypass acceptance, force-push, discard unrelated work, expose secrets
or customer data, develop in the production repository, or use a different
remote, automation or credentials to evade the repository boundary. Outside
the sole exception, the AI must not change production code, commits, refs,
PRs, reviews, comments, settings, permissions or any other repository state.

This policy supersedes the former fixed working branch and the abbreviated
`feature/workflow-scheduling-engine → mejomba_dev → main` route in earlier
scheduling instructions, including PH1C-RELEASE-01 and dated task records.
It also supersedes any implication that generic approval allows the AI to
write directly to main or transfer between repositories. Historical branch
names, decisions, one-time authorizations, SHAs and results remain evidence
of their respective phases.

## Revision history

| Version | Date | Decision |
|---|---|---|
| 1.0 | 2026-12-31 | GIT-GOV-01. Product Owner approved the two-repository workflow, owner-only transfers, restricted conflict resolution and independent workstreams. |

**Baseline at adoption.** The clean development checkout and local recovery
branch `backup/pre-git-gov-01-20261231-8cb8dac3` matched published
`micmod_ai/mejomba_dev` at `8cb8dac3275c34958a56267d68682138300398d0`.
Both live main refs pointed to `0178d2fb6b41f575bc34c76b1b755b94092b74cd`.
These are historical observations. Verify live refs again for each task.

**GIT-GOV-01 documentation check.** Review the mandatory link in
[AGENTS.md](../AGENTS.md), the [index](scheduling/README.md),
[development rules](scheduling/DEVELOPMENT.md) and the release runbook
against the six steps and seven conditions above. Verify a documentation-only
diff and the published development ref. Application tests, database changes,
runtime checks and Portal UI acceptance are not applicable to this policy-only
increment. No acceptance gate for application changes is waived.

# PROD-FORECAST-READY-07 | Final policy and release

**2026-12-25 · Owner decision recorded.** The owner accepted READY-06 technical validation. The final targeted tests, private sample, manual checks and production host evidence are pending. The isolated prod-forecast-ready-02 checkout uses the published mejomba_dev base 57bf4c0033125acf43e09eb1e17848b89cf37415, tree 1126c4f60376e978488b274024156dbaba8a88d6 and backup/pre-prod-forecast-ready-02-57bf4c00. The owner executes Docker, Django, database and deployment operations. Integration and production require their respective approvals.

## Accepted evidence

The [READY-06 record](PROD-FORECAST-READY-06.md) preserves the 1/1 focused and 152/152 clean PostgreSQL 19 results, teardown, scope, imports, rollback and final evidence. The owner completed 857 paired previews, six explicit strict v2 upgrades and both audits. Independent comparison of the saved inventories confirmed protected records and 63 additional revisions with nine retained actual pins. The post-sample mixed inventory contains 851 v1 and six strict v2 Orders. It is distinct from the full-cohort comparison below.

| Milestone | v1 dates | Strict v2 dates | Lost | Shifted local day |
|---|---:|---:|---:|---:|
| Complete receipt | 327 | 60 | 267 | 60 |
| First receipt | 338 | 61 | 277 | 61 |
| First shipping | 338 | 61 | 277 | 56 |
| Shipping entry | 327 | 60 | 267 | 55 |
| First Packing readiness | 855 | 690 | 165 | 9 |
| Full Packing readiness | 855 | 690 | 165 | 9 |
| GIO stage entry | 857 | 692 | 165 | 9 |
| Trade start | 857 | 857 | 0 | 0 |

All 267 lost complete arrivals and both sets of 165 lost readiness dates were in the 768 unknown-country Orders. There were 40 CHN and 49 HKG Orders. The owner prioritizes usable provisional dates. The final policy should restore dates when missing origin was the sole blocker. The exact final population is unmeasured. The strict comparison took 2,871.888 seconds. The [READY-05 query growth](PROD-FORECAST-READY-05.md) remains deferred.

## Approved policy

Use the [approved calendar map](PROD-FORECAST-READY-06.md#b--calendar-decision) and external central Sepidar StockID 2. A verified normal central receipt remains an actual fact. Per-item destinations remain independent. Iran and customs use separate baselines. Hong Kong has its own calendar. The reviewed dates cover the observed horizon through 2027-09-20. Verify every consumed day, including earlier starts and extensions. The Iranian and customs files cover 2026-03-21 through 2028-03-19. China and Hong Kong cover 2026 and 2027. Company, port and supplier exceptions require evidence.

The final [configuration service](../../order/scheduling_seed.py) uses USE_DEFAULT CHN for missing supplier country at supplier approval and missing Packing origin at draft and handover. The Order policy includes virtual and recorded routes. The Packing policy uses its own recorded origin. An active selected supplier supplies the virtual country. MAC has precedence. An explicit HKG selects Hong Kong. A blank, unknown or unconfirmed origin permits the calculation assumption. Unsupported or conflicting explicit labels and deleted suppliers leave the relevant support field unknown. The stage guard uses MARK_INCOMPLETE for that evidence. No country or origin is written to a document. The Order type has no role.

The [adapter](../../order/scheduling_adapters.py) exposes the assumption in preview notes. History retains the missing document field and structured field, mode and value. The [coverage audit](../../order/forecast_coverage.py) checks the pinned default against the scenario and live origin, so a later confirmation can trigger a stale result and refresh. Routes requiring the default stay provisional. A missing weight on an actual GIO continues to block the affected calculation. Ready capacity, independent milestones, initial dates and actual facts remain protected. The legacy and strict policies retain their existing context and publications.

## Targeted owner validation

Run on the existing isolated lab before changing the checkout baseline. This owner-only tool uses accepted hashes, the private project lock, verified mounts and images, the disabled integration guard, 6 GiB free-space floor and a separate clean test database. It verifies the 84-table inventory and skips the earlier restore, lab migrations, registry imports, scope checks, broad tests and 857 paired previews.

```bash
cd /home/mojtaba/w/micmod_ai-prod-forecast-ready
python3 -B tools/run_forecast_ready07.py
```

Attempt 01 ran 26 tests in 26.465 seconds. The owner reported 24 passes and two errors. The saved log confirms clean teardown. The provisional-origin history test raised KeyError on order.supplier_approval. The recorded Packing test failed to find packing.draft. The test selectors and private sample now use the stored workflow_key and stage_key separately. The in-memory route still uses qualified names.

The same command runs the two affected tests first. Both must pass before the complete 26-test suite runs, including those cases. The single clean Django database lifecycle covers both suites. Require 2/2 and 26/26, zero failures, errors or skips and successful teardown. The runner then continues directly to the v3 sample and both audits. The synthetic tests cover real Packing with unknown origin, later HKG confirmation, unsupported evidence, actual receipts and missing GIO weight. The private copy contains zero Packing documents. Use synthetic fixtures for those cases.

The sample uses the existing five published calendar versions. Clone each unlinked v1 policy, configure the approved defaults and publish the resulting v3 pair in one transaction. Preserve v1 and strict v2. Compare representative confirmed CHN, HKG, missing country, missing weight and an existing strict pin. Verify restored provisional dates, supported routes, exact initial and actual evidence, independent readiness, assumption history and all 12 current targets. The sample reads fresh rows and checks calculated time differences against the measured clock shift and identical calendar days. Only selected Orders receive upgrades. A failed sample rolls back. Check the protected inventory and both audits. Save only aggregate evidence for review.

## Checkpoint and integration

The [38-path manifest](PROD-FORECAST-READY-06.md#1--local-checkpoint) covers fifteen runtime files, five tests, four calendar CSVs and fourteen documents. The nine local tools and private evidence stay outside the release. Review the candidate against the base. Keep the existing checkout at the accepted baseline for the owner runner. The review branch is a single direct descendant of the base. No merge commit is required for a fast-forward.

```bash
git diff --check 57bf4c00 prod-forecast-ready-07-review
git diff --stat 57bf4c00 prod-forecast-ready-07-review
git diff --name-only 57bf4c00 prod-forecast-ready-07-review
git show -s --format='%H %P' prod-forecast-ready-07-review
gh api user --jq .login
git ls-remote origin refs/heads/mejomba_dev
```

After the targeted gate, manual acceptance or documented exception, supervisor review and explicit integration approval, require account mejomba, the reviewed commit and unchanged published base. A changed target requires fresh review. Use a normal fast-forward only.

```bash
git merge-base --is-ancestor 57bf4c00 prod-forecast-ready-07-review
git push origin refs/heads/prod-forecast-ready-07-review:refs/heads/mejomba_dev
git ls-remote origin refs/heads/mejomba_dev
```

## Return to the original workspace

After integration, verify the approved commit in the original checkout. Its current feature branch has local Docker edits and untracked development files. Keep those files there. Fetch only the approved development branch and create a new local branch from the verified result. Stop if the target changes either locally edited Docker file, a tracked change overlaps, an untracked or ignored file conflicts, or the branch already exists. Preserve the isolated checkout and its evidence.

```bash
cd /home/mojtaba/w/micmod_ai
git status --short --branch
git diff --cached --name-only
git fetch --no-tags --no-recurse-submodules origin refs/heads/mejomba_dev
git rev-parse FETCH_HEAD
git diff --name-only HEAD FETCH_HEAD -- docker-compose.yml dockerfile
sha256sum docker-compose.yml dockerfile
git switch --no-overwrite-ignore -c forecast-ready-integrated FETCH_HEAD
git status --short --branch
sha256sum docker-compose.yml dockerfile
```

Check that both Docker digests and the local artifact list agree before and after the switch. Keep all private files local. If Git reports a conflict, leave the original branch in place and use the isolated review checkout until the overlap is resolved.

## No-build production rollout

The following sequence uses the [read-only host preflight](PROD-FORECAST-READY-06.md#d--existing-deployment-and-read-only-preflight) and the [detailed commands](PROD-FORECAST-READY-06.md#no-build-owner-sequence). Run each step under its applicable owner approval. Main and the production release SHA are controlled separately. Use the actual Compose project, services and replicas.

1. Run the preflight on the current deployment. Compare effective bind mounts, image identity, package versions, template/static delivery, tasks, queues, worker pools, time limits, timezone, Beat scheduler and database rows. Verify one Beat, both task subscriptions and the effective flag. The production host evidence is pending.
2. Take and verify the production database and media recovery point. Quiesce writes, stop Beat and allow running work to finish. Record the previous mounted release and assets. Keep WORKFLOW_SCHEDULING_AUTO_ENABLED=0 in every process. Mount only the separately approved production release. Use the [disabled rollout](PROD-FORECAST-READY-06.md#4--recovery-point-and-disabled-rollout) with the existing images and no build or pull. Check every process again.
3. Compare the [exact pending plan](PROD-FORECAST-READY-06.md#5--exact-migration-plan) and existing history. Apply only authorized pending migrations. Recheck the plan, Django checks and installed guards. READY-07 adds no migrations.
4. Inspect existing policies, calendars, pins and queue. Follow the [registry and import commands](PROD-FORECAST-READY-06.md#6--recreate-approved-configuration) for the approved versions. Use the initial seeded drafts on a fresh install. If an unlinked v1 already exists, clone its approved versions. Reuse an existing approved published registry version. Validate the map with the final defaults and publish only the final pair. Stop for unexpected policies or customized rules.
5. Run both audits and the [live read-only cohort inspection](PROD-FORECAST-READY-06.md#7--baseline-and-live-scope). Review terminal and reconciliation cases separately. Select only authorized live IDs. Preview the [limited sample](PROD-FORECAST-READY-06.md#8--limited-production-calculation) and inspect provisional assumptions, confirmed country routes and missing weights. Calculate only after authorization. Check initial dates and actual receipt evidence.
6. Process [eligible Orders](PROD-FORECAST-READY-06.md#9--controlled-completion) in explicit batches of at most ten with the flag off. Review each batch, re-audit and reconcile prior pins. Use explicit latest-policy upgrades only for approved existing forecasts. Recheck all coverage, calendar warnings and the queue.
7. With separate activation approval, use the [existing automatic tasks](PROD-FORECAST-READY-06.md#10--enable-existing-automation). Verify a single 60-second drain with limit 10 and a single 02:00 daily task in the effective timezone. Check the bound after Beat restarts. The daily task enqueues the full approved scope. The 1,352 private candidates imply about 136 minutes at ten jobs per minute under ideal conditions. Measure the live population and worker capacity.
8. [Monitor the queue](PROD-FORECAST-READY-06.md#11--monitor-and-reconcile) and both audits after the first ticks and daily cycle. Check queue age, retries, overlapping work, worker contention and estimate quality. On failure [pause the tasks](PROD-FORECAST-READY-06.md#12--safe-pause-and-recovery) with the flag off and both persistent rows disabled. Preserve queued work and immutable history. Restore a previous approved compatible mount only after checking the schema and assets. Database recovery requires separate approval.

### Direct configuration on an empty production policy inventory

After the eight reviewed imports and initial draft creation, use the existing schedule_shell function with the authorized operator from step 6 of the detailed guide. Execute this block only on the fresh path with five reviewed draft versions. Inspect the two drafts and preview the final policies before the separate publication block.

```bash
schedule_shell <<'PY'
import os
from django.contrib.auth import get_user_model
from django.conf import settings
from django.db import transaction
from order.scheduling_seed import configure_arrival_calendars, ARRIVAL_CALENDARS
from workflow.scheduling.calendar_models import CalendarVersion
from workflow.scheduling.calendars import publish_calendar_version
from workflow.scheduling.models import WorkflowSchedulePolicy
user = get_user_model().objects.get(username=os.environ['SCHEDULE_OPERATOR'],is_active=True)
with transaction.atomic():
    if settings.WORKFLOW_SCHEDULING_AUTO_ENABLED:
        raise RuntimeError('Disable scheduling first')
    versions = list(CalendarVersion.objects.select_related('definition').filter(status='draft'))
    if len(versions)!=5 or {v.definition.code for v in versions}!=set(ARRIVAL_CALENDARS.values()):
        raise RuntimeError('Review registry versions')
    rows = list(WorkflowSchedulePolicy.objects.filter(code='central-arrival',version=1,status='draft'))
    if len(rows)!=2 or WorkflowSchedulePolicy.objects.count()!=2 or {r.workflow_key for r in rows}!={'order','packing'}:
        raise RuntimeError('Review policy inventory')
    selected = {v.definition.code:publish_calendar_version(v.pk,user=user).pk for v in versions}
    for row in rows:
        draft = configure_arrival_calendars(row.pk,selected,user=user,provisional_origins=True)
        print(draft.workflow_key,draft.version,draft.unknown_policies)
PY
```

After reviewing both draft policies and approving publication, publish them together. The existing policy service validates the materialized links and compiler rules.

```bash
schedule_shell <<'PY'
import os
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from workflow.scheduling.models import WorkflowSchedulePolicy
from workflow.scheduling.scheduler import publish_configured_policy
user = get_user_model().objects.get(username=os.environ['SCHEDULE_OPERATOR'],is_active=True)
with transaction.atomic():
    rows = list(WorkflowSchedulePolicy.objects.select_for_update().filter(code='central-arrival',version=1,status='draft'))
    if settings.WORKFLOW_SCHEDULING_AUTO_ENABLED or len(rows)!=2 or {r.workflow_key for r in rows}!={'order','packing'}:
        raise RuntimeError('Check target and automation')
    for row in rows:
        fields = ['packing_origin'] + (['supplier_country'] if row.workflow_key=='order' else [])
        for field in fields:
            if row.unknown_policies.get(field)!={'mode':'USE_DEFAULT','value':'CHN'} or row.unknown_policies.get(field+'_supported')!={'mode':'MARK_INCOMPLETE'}:
                raise RuntimeError('Check origin policy')
        if row.calendars.filter(central_calendar_version__isnull=False).count()!=5:
            raise RuntimeError('Check calendar links')
        publish_configured_policy(row.pk,user=user)
PY
manage audit_workflow_scheduling
manage audit_workflow_scheduling --order-coverage
```

## Manual acceptance

No new UI. Use the [existing portal checklist](PROD-FORECAST-READY-06.md#manual-acceptance--ready-06) on the separate private portal after confirming the loopback binding http://127.0.0.1:19081. Record each result, date, role and environment. Missing fixtures are BLOCKED. Keep the lab and production records out of the browser fixtures.

1. Check the focused 2/2, full 26/26, teardown, actual and initial timestamps, unchanged registry and protected records. Verify the two audits and empty queue. Compare the final sample with the accepted strict results.
2. As a policy viewer with document and forecast permission, open http://127.0.0.1:19081/workflow/scheduling/ and select the final Order and Packing versions. Check the header, status, five calendar links, stage timing, rules and Unknown values on /workflow/scheduling/<policy-id>/. Confirm CHN defaults and the support guards. Check that the viewer cannot edit or publish.
3. Use the document preview for a missing supplier, confirmed CHN, confirmed HKG, missing Packing origin, ambiguous explicit origin and missing weight. Inspect status, date, shipment source and assumption notes. Expect provisional dates for missing origin alone, explicit Hong Kong routing, incomplete affected routes for unsupported evidence and missing actual GIO weight, and preserved independent milestones. Confirm no writes or queue changes.
4. With order.view_order and workflow.view_workflowforecast open http://127.0.0.1:19081/order/scheduling-center/?kind=order&milestone=complete_receipt&lifecycle=open&lang=en. Compare the status, initial date, effective date and History columns. Select first and full readiness. Open /workflow/scheduling/history/order/<id>/?milestone=complete_receipt&lang=en and check revision, policy, source, Assumptions and steps. On the separate authorized disposable fixture compare a previously unknown origin after Hong Kong confirmation. Expect the new Hong Kong calendar, retained original and actual dates, and the historical default still visible on the earlier revision.
5. Repeat at English LTR 1440 px and Persian RTL 375 px. Verify aligned controls, contained scrolling, readable notes, access refusal for an unauthorized user and unchanged queue counts after reload. Follow the existing warehouse checklist for independent destinations and local transfer preview only.

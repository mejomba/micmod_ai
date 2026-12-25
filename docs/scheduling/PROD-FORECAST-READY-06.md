# PROD-FORECAST-READY-06 | Order arrival activation

**2026-12-25 · READY-06 technically accepted.** Use the [final policy and release procedure](PROD-FORECAST-READY-07.md) for current decisions and owner execution. The READY-06 private commands below are historical. Owner execution only. This guide supersedes the pending READY-03–05 execution instructions and the first rollout outline. No production authorization is implied. Use the existing services, images and deployment mechanism. No new UI, migration, package, build or infrastructure. The [private evidence](PROD-FORECAST-READY-05.md) stays on the owner host. Keep automation off pending the remaining operational evidence. The owner confirmed StockID 2, the weekly patterns and stage map, and approved automatic pre-trade exclusion and ten jobs per minute.

## Evidence and limits

The owner ran READY-05 on the restored PostgreSQL 19 copy from a PostgreSQL 16.1 backup. The supervisor accepted the technical result. Independent offline reconciliation compared the summary with the cohort, pilot, nine batch reports, complete and repeat results, both audits and the before/calculated/final inventories. The 884 migration records, catalog, extensions, triggers and 81 protected fingerprints agree. Only forecast, step and anchor fingerprints grew. The final fingerprints match the post-calculation set. The earlier 723 integration executions and READY-02 PostgreSQL 19 passes (11/11 KeepDB and 11/11 clean) remain separate evidence.

| Check | Result |
|---|---|
| Inventory | 37,542 = 324 deleted + 15,129 cancelled + 495 closed + 21,594 active. Active = 19,179 warehouse/bazaar + 2,415 trade. Trade = 1,558 pre-trade + 857 eligible. No fully received cases. |
| Coverage | 20 pilot + 837 new = 857 unique Orders. 10,284 current rows, 9,475 steps and 7,347 anchors. All 5,142 allocation targets present. Zero errors, missing bundles, contradictions, stale, pending or invalid pins. Same-day replay 20/20 unchanged. |
| Dates | Trade start and GIO stage entry 857 each. First and full Packing readiness 855 each. First shipping and receipt 338 each. Complete receipt 327 provisional, 530 incomplete, zero verified current. Dated range 2027-01-06 through 2027-09-20 inclusive. All four GIO/Packing registration targets have zero dates. |
| Inputs | 571 with incomplete inputs. Overlapping flags include 530 missing weights, 41 missing lead times and two allocation discrepancies. Zero missing transport or quantity. All 857 use assumptions and legacy calendar evidence. Zero Packing documents, items or transfer lines. |
| Cost | Nine batches, 1,039,021 queries, 1,617.977 s total. Eight 100-Order batches took 39.962–243.946 s. The last 37 took 10.742 s. The coverage and default audits took 77 and 26 queries. Defer per-Order query growth optimization. |

The saved run proves coverage on its pinned v1 policies. A changed calendar or calculation requires fresh representative previews, boundary checks and reconciliation of affected results. Preserve the accepted run. No repeat restore, migration or blanket replay is needed for this review.

## A · Warehouse evidence

[_keenthemes/settings.py](../../_keenthemes/settings.py) sets `SEPIDAR_CONST_DATA['central_wh_id']` to 2 and the in-transit source to 91. [Order and Packing maps](../../order/models.py) label 2 central. [WhereHouse](../../sepidar/models.py) maps Sepidar `INV.Stock.StockID` to a character primary key and explicitly reads active stocks through the `sepidar` alias. The private pilot queried the default local model for `stock_id="2"`. A local miss is compatible with an external stock master. The disabled postgres_fdw stub and absent local mirror evidence cannot establish the cause or the live identity.

**Owner confirmed.** Sepidar StockID 2 is the central receiving warehouse. The warehouse operator chooses each `PackingItem.wh_destination` in Quick Packing. The bulk header provides a starting selection and each row can override it. The [transfer planner](../../order/packing_sepidar.py) checks the selected destination, received and damaged quantities and item code. It groups healthy quantities by the chosen stock and damaged quantities to 42. A successful, sending or unknown transfer locks affected rows. The [warehouse view](../../order/views.py) and transfer records already support split destinations. The approved central mapping requires no change to these fields.

[Receipt adapter](../../order/scheduling_adapters.py) and [coverage audit](../../order/forecast_coverage.py) use stored transfer lines. Require matching Packing and item, successful normal transfer, destination 2, positive receipt ID and `sent_at` by the snapshot. Cap each quantity to the remaining line. The final contributing timestamp establishes complete receipt only after full coverage. Other destinations, damaged stock, a warehouse stage and a planned date cannot establish that fact. Review any disagreements separately. Existing actual arrivals are protected.

## B · Calendar decision

The READY-05 inventory has four local policy calendars, zero central definitions, versions, imports, overrides or links. Both published `central-arrival` v1 policies use calculation v2. `working` covers Saturday–Wednesday in Tehran. `calendar` covers every day and is used for shipping and the production lead-time component. No holiday exceptions exist. Zero calendar warnings under legacy calculation gives no assurance of official coverage.

| Registry | Approved weekly pattern | Required business evidence |
|---|---|---|
| iran_working | Tehran, Saturday–Thursday | `order.trade_approval`, `order.engineering_approval`, `order.supplier_dispatch`, base `order.final_trade_approval`, `order.payment_gio`, `packing.warehouse`. The no-inquiry addition follows the trade stage. |
| china_working | Shanghai, Monday–Friday | `order.supplier_approval` for Chinese suppliers. `packing.draft` and `packing.handover` for Chinese origins only. |
| hong_kong_working | Hong Kong, Monday–Saturday | The same three conditional stages for confirmed Hong Kong suppliers and origins. Sundays are weekly holidays under the published general-holiday calendar.
| customs_working | Tehran, Saturday–Wednesday | `packing.warehouse_bill`, `packing.documents`, `packing.declaration`, `packing.guarantee`, `packing.clearance`. All shipments use a common Iranian customs calendar. Import the national dates separately as the owner-approved baseline. Keep customs overrides independent. |
| continuous | Tehran, all seven days | Production lead-time addition and `packing.shipping`. Holiday mode `none` gives `not_required`. |

The owner approved this map for both families. The Order policy embeds the Packing route. Keep shared stage calendars, durations and rule effects aligned, including the heavy-GIO draft duration and transport-specific duration replacements. Preserve terminal behavior.

**Conditional assignments.** The [Order and Packing bindings](../../order/scheduling_adapters.py) use the selected active supplier country and explicit Packing origin. MAC takes precedence over Trade. CHN and HKG select different calendars. The country input is independent of the default `Order.order_type`. Real Packing uses recognized country labels only. Unknown, ambiguous, deleted or unsupported evidence is left unset. Virtual Packing with a confirmed supplier uses that country as a provisional planning assumption. It never asserts a registered shipping origin. The strict READY-06 policy used MARK_INCOMPLETE for missing country evidence. The [approved READY-07 policy](PROD-FORECAST-READY-07.md) supersedes this setting with provisional CHN defaults for missing inputs and guards for unsupported evidence. Earlier milestones can still use their own routes and actual evidence. Later stages do not depend on completed origin-sensitive stages. Supplier changes, Packing origin edits and Order supplier changes trigger the existing automatic collector. The audit checks the pinned inputs and Packing origin. Legacy policies retain their existing context shape.

The official Hong Kong general holidays include Sundays and 17 additional dates in each year. These dates are separate from Mainland China and include observed holidays. The working pattern uses Monday–Saturday based on that publication. No supplier, company or port exceptions have been supplied. Their absence has not been independently verified. [2026 notice](https://www.info.gov.hk/gia/general/202505/16/P2025051300353p.htm) · [2027 notice](https://www.info.gov.hk/gia/general/202605/15/P2026051400300.htm)

The [Iran files](../../workflow/scheduling/calendar_data/README.md) cover the national calendars 1405 and 1406, 26 and 27 holidays, from 2026-03-21 through 2028-03-19. Apply separately confirmed company and operational exceptions via overrides. Earlier consumed days require earlier reviewed annual files. The private run reports the earliest current stage entry for review.

Compared every Gregorian date and working flag in both [Chinese files](../../workflow/scheduling/calendar_data/README.md) with the government republications. 2026 has 33 closed dates and six working weekends. 2027 has 29 and five. Both match. [2026 circular](https://www.beijing.gov.cn/cs/gncs/zcwj/202603/t20260327_4568275.html) · [2027 circular](https://www.shache.gov.cn/scx/c118335/202611/6dbd74b2ceba40f886c7decc9a81e527.shtml)

Require continuous complete ranges from the earliest consumed local day through at least 2027-09-20. Check actual stage entry, elapsed, nominal, remaining and overdue operations on every route, including alternatives. Historical entries can precede 2026 and changed dates can extend the horizon. Obtain extra years as required. The engine excludes the start, includes the end and preserves zero-day offsets. Manual overrides take priority over imports, then weekly defaults. A single complete interval permits registry publication but does not prove full coverage. Linked v3 historical evidence must show no partial or unknown gaps on applicable calculations. Other assumptions can still produce provisional or incomplete results.

## C · Automatic scope

| Path | Current contract |
|---|---|
| Explicit IDs | [Forecast service](../../order/forecast_service.py) resolves ordered visible events at calculation time. A new Order with no recognized stage, cancellation, deletion, warehouse or bazaar exclusion gets no forecast. Explicit calls can reach closed or terminal Orders with evidence. The [coverage cohort](../../order/forecast_coverage.py) additionally excludes `is_over`, terminal stage and fully received Orders. Select explicit IDs from that cohort. |
| Events | [Hooks](../../order/scheduling_events.py) run after commit on default DB for relevant Order, workflow, GIO, Packing, transfer and weight changes including related documents. Raw/bulk gaps rely on daily reconciliation. Reassignment alone is ignored. A forward transition to تایید بازرگانی records `trade_entry`. A new pre-trade Order without a current forecast is skipped. |
| Daily | [Selector](../../order/scheduling_queue.py) includes open nondeleted, noncancelled, nonwarehouse, nonbazaar Orders with `is_over=False`, plus Orders with unfinished current arrivals even when closed or cancelled. The Order selector additionally requires a recognized stage or existing current forecast. Packing includes all nondeleted documents plus deleted ones with unfinished arrivals. Both exclude current actual arrivals. Backfill has broader legacy rules. |
| Returns | First eligibility starts at trade approval through payment/PACKING/GIO, subject to lifecycle and receipts. Stage changes reset the entry period. Returning before trade with prior forecasts requires reconciliation to incomplete, retaining the first trade fact. Returning within trade can invalidate GIO readiness until re-entry. Cancellation/exclusion cancels mutable arrivals. Actual arrivals stay frozen. |

**Owner-approved correction.** The previous broad automatic queue contract in [the review](REVIEW_ORDER_FORECAST_QUEUE.md) is historical. `automatic_order_ids` uses current forecast evidence or the same visible, ordered stage resolver as calculation. An Order without either is excluded from committed-event requests and daily enqueue. Daily retains the existing lifecycle, unfinished and actual filters. The event path scopes the workflow scan to affected IDs after related Packing collection. The daily scan groups history once and passes the resulting IDs to the existing queryset. These checks do not delete existing jobs. Manual sweep, backfill, explicit IDs, policy upgrades and Packing retain their existing scope. The private coverage baseline is 857 Orders and zero Packing. Daily also recognizes terminal order.done when is_over is false and the other lifecycle flags permit it. This preserves receipt checks for terminal Orders. Verify the exact daily set before activation.

## D · Existing deployment and read-only preflight

The [app](../../_keenthemes/celery_main.py) loads Django CELERY settings and autodiscovers [tasks](../../order/tasks.py). Redis broker and results use DB 2. The tracked Compose file runs an eventlet worker and a second combined worker/Beat with `--scheduler django`. Both, web, web_https and tlegram bind the checkout to `/app` and read `_keenthemes/.env`. The source declares no custom scheduling queue, concurrency or task time limits. Confirm the effective routes, worker subscriptions, pool sizes, time limits and timezone. Django uses Asia/Tehran. Static entries exist only with `WORKFLOW_SCHEDULING_AUTO_ENABLED` set to `1`, `true` or `yes`. Default is off. Both tasks check the flag. Daily enqueues at 02:00 Celery time. The static drain entry passes `limit=10` every 60 s. The task and manual CLI still default to 200 when called directly without a limit. Database Beat can retain rows and reload static defaults on restart. The explicit static keyword makes the bound part of the schedule definition. Five private periodic rows establish no live schedule.

**Owner read-only inspection.** Run from the actual production Compose project with its normal options. Use the actual service names and all replicas. Keep host paths, image IDs, node names and logs private. Return only matching/mismatching mounts, package compatibility, effective settings, queue names, worker counts and the scheduling rows. No raw environment, broker URL, task payload or customer data. Verify the actual Beat process and scheduler from the service definition and startup log locally.

```bash
dc() { docker compose "$@"; }
dc ps --services --status running
for service in web web_https celery celerybeat tlegram; do
  for container in $(dc ps -q "$service"); do
    docker inspect --format '{{.Name}} {{.Image}} {{.Config.WorkingDir}} {{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}}; {{end}}' "$container"
    docker exec -i "$container" python -B - <<'PY'
from importlib.metadata import version
from pathlib import Path
from hashlib import sha256
import os
for package in ('Django','celery','django-celery-beat','eventlet','redis','psycopg2'):
    print(package, version(package))
print('auto', os.getenv('WORKFLOW_SCHEDULING_AUTO_ENABLED','0').lower() in ('true','yes','1'))
print('source', Path.cwd())
for name in ('manage.py','order/tasks.py','order/scheduling_queue.py','workflow/scheduling/engine.py',
             'order/forecast_coverage.py','order/management/commands/audit_workflow_scheduling.py',
             'order/scheduling_seed.py','order/scheduling_adapters.py','order/scheduling_rules.py',
             'order/scheduling_events.py','order/forecast_service.py','order/allocation_milestones.py',
             'order/shipment_milestones.py','order/scheduling_milestones.py','_keenthemes/settings.py',
             'workflow/scheduling/calendar_data/hong_kong_2027.csv','workflow/scheduling/calendar_data/iran_1406.csv',
             'workflow/scheduling/calendar_data/hong_kong_2026.csv','workflow/scheduling/calendar_data/iran_1405.csv',
             'workflow/scheduling/calendar_data/china_2026.csv','workflow/scheduling/calendar_data/china_2027.csv',
             'order/templates/order/scheduling/history.html','assets/lang/fa.json','assets/lang/en.json'):
    path = Path(name)
    print(name,sha256(path.read_bytes()).hexdigest() if path.is_file() else 'absent')
PY
  done
done
dc exec -T celery celery -A _keenthemes inspect registered | grep -E '(^[^ ]|order\.scheduling\.)'
dc exec -T celery celery -A _keenthemes inspect active_queues
dc exec -T celery celery -A _keenthemes inspect stats | grep -E 'pool|concurrency|prefetch_count|implementation|^->'
```

Compare the hashes with the current source, then repeat against the release after mounting it. The READY-02 coverage module and new calendar files can be absent on the prior release. Compare package versions against the release requirements and imports, including the actual worker pool. Review worker replies locally for every node. Empty replies require investigation. Compare worker pool, concurrency, prefetch, queues and time limits against the actual startup arguments. For the Django database scheduler, inspect the scheduling rows and effective app configuration below. Use the existing production settings. This block reads configuration without instantiating a scheduler or sending a task. Confirm the effective service flags and the broker and result store locally on every process.

```bash
dc exec -T web python -B manage.py shell <<'PY'
from django.db import connection, transaction
from django.conf import settings
from django_celery_beat.models import PeriodicTask
from _keenthemes import celery_app as app
from urllib.parse import urlsplit
import json
app.autodiscover_tasks(force=True)
for label, endpoint in (('broker',app.conf.broker_url),('results',app.conf.result_backend)):
    url = urlsplit(endpoint or '')
    print(label,url.scheme,'database 2',url.path == '/2')
names = {'workflow-forecast-drain':'order.scheduling.drain','workflow-forecast-daily':'order.scheduling.daily'}
print('timezone',settings.TIME_ZONE,app.timezone,'default queue',app.conf.task_default_queue)
print('limits',app.conf.task_time_limit,app.conf.task_soft_time_limit,'prefetch',app.conf.worker_prefetch_multiplier)
print('auto',getattr(settings,'WORKFLOW_SCHEDULING_AUTO_ENABLED',False))
for name, entry in app.conf.beat_schedule.items():
    if name in names or entry.get('task') in names.values():
        print('static', name, entry['task'], entry['schedule'], entry.get('kwargs',{}).get('limit'))
for task in names.values():
    queue = app.amqp.router.route({},task).get('queue')
    print('route',task,getattr(queue,'name',queue))
    if task in app.tasks:
        job = app.tasks[task]
        print('task limits',job.time_limit,job.soft_time_limit)
with transaction.atomic():
    with connection.cursor() as cursor:
        cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    for row in PeriodicTask.objects.select_related('interval','crontab'):
        if row.name in names or row.task in names.values():
            print('database',row.name,row.task,row.enabled,row.interval,row.crontab,
                  row.queue,getattr(row.crontab,'timezone',None),row.one_off,row.start_time,row.expires,row.last_run_at,
                  'limit',json.loads(row.kwargs).get('limit'),'positional count',len(json.loads(row.args)))
PY
```

Check one enabled entry per task upon activation, including alternate names, positional overrides, routing, interval, crontab timezone and expiry. Compare each process against the approved mounted source and installed packages. Confirm the static and database scheduler interaction on the installed version. A baked-only image, unsupported dependencies, an unsubscribed route or another Beat blocks this path. [Celery periodic task behavior](https://docs.celeryq.dev/en/v5.3.6/userguide/periodic-tasks.html) · [Database scheduler entry handling](https://django-celery-beat.readthedocs.io/en/latest/_modules/django_celery_beat/schedulers.html) (2.5 reference, verify installed version).

**Actual live evidence pending.** Repository and private results cannot establish production mounts, image identity, effective flag, installed versions, Beat rows, concurrency, queue consumption or production timezone. Use this inspection before scheduling a release window.

## Existing lab · owner execution

**Accepted outcome.** Attempt 03 passed 1/1 focused and 152/152 full PostgreSQL tests with teardown. Attempt 04 passed the scope and calendar checks. Attempt 05 verified rollback. Attempt 06 finished 857 paired previews and six explicit upgrades in 2,871.888 seconds. The saved sample log confirms 22 verified intraday shifts. Both audits passed, with 5,142 of 5,142 allocation targets and zero missing, contradictory, stale or pending forecasts. The 84-table inventory comparison preserved protected records. The six upgrades added 63 revisions and preserved nine actual milestone pins. The final mixed inventory has 851 v1 and six strict v2 arrivals, with 325 provisional and 532 incomplete. The full preview totals are recorded in [READY-07](PROD-FORECAST-READY-07.md). Retain these results and use the new runner on the accepted lab. The earlier attempts and commands below document the completed sequence.

The owner’s first clean PostgreSQL 19 run executed 152 tests in 46.579 seconds. 151 passed, one failed and zero errored or skipped. The monitored command took 185.267 seconds including test database setup and teardown. The saved `readiness-06/attempt-01/clean.log` shows the conditional-calendar fixture calculated its first forecast after publishing the new policy. The service selected the newest effective policy as designed. The corrected test establishes the original pin before publication and checks ordinary refresh, explicit preview without writes, and explicit upgrade with preserved initial date and prior history.

The owner’s attempt 02 executed 152 tests in 48.442 seconds. 151 passed with one error, zero failures or skips. The saved `readiness-06/attempt-02/clean.log` shows `KeyError: 'packing_origin'` at the first direct forecast with the original draft object. Configuration and publication saved separately loaded policy instances. The original instances retained legacy unknown settings while the related timing query read the new country rules. The test now reloads both policies, checks their published status and `MARK_INCOMPLETE` settings and verifies China and Hong Kong routing on virtual and recorded Packing. The conditional case creates a single v2 Order draft. The four existing historical tests prepare their own separate legacy draft.

**Attempt 03 · owner accepted.** PostgreSQL 19 on the isolated checkout passed the focused 1/1 in 1.335 seconds and the full 152/152 in 46.537 seconds with zero failures, errors or skips. The saved clean log and the subsequent target check confirm teardown of the dedicated test database. The read-only scope assertion stopped execution before calendar imports. It combined a count and a set comparison. Its log contains neither the live counts nor the differing groups. The accepted test results supersede the earlier rerun instructions.

**Attempt 04 · owner accepted scope and imports.** The repeatable-read inspection found 857 coverage Orders, 1,352 daily candidates, 857 in both, zero coverage-only, zero daily pre-trade and zero Packing. All 495 sweep-only Orders were terminal order.done with is_over false, no deletion, cancellation, warehouse or bazaar flag and no current forecast or unfinished reconciliation. The 1,558 pre-trade Orders included 15 with prior recognized stages. The earliest entry was 2026-08-08. The supplier counts were 40 CHN, 49 HKG and 768 unknown.

The import transaction passed the calendar boundaries and preserved protected records. The saved after.json records five drafts, eight imports and 213 dates. These are 39 + 34 Chinese, 17 + 17 Hong Kong, 26 + 27 Iranian and 26 + 27 independent customs baseline dates. The later publication and sample transaction raised AssertionError at embedded line 68. The sample validator populated a QuerySet cache when it collected the original rows. It reused those cached rows after the explicit upgrade, including for the count. The log lacks the first milestone and row values. A fresh query is required to verify the persisted result. [Django 4.2 QuerySet.all](https://docs.djangoproject.com/en/4.2/ref/models/querysets/#all)

**Attempt 05 · rollback verified.** A fresh query confirmed the explicit upgrade of first GIO registration from incomplete v1 calculation 2 to incomplete v2 calculation 3. First Packing readiness changed from provisional v1 calculation 2 to provisional v2 calculation 3. The preview status also was provisional. The exact date comparison failed. The saved log contains only the boolean difference. The before and rollback inventories match attempt 04 across 84 table fingerprints, five drafts, eight imports, 213 dates, both v1 policies, 10,284 original forecasts and an empty queue.

**Owner resume from publication.** Use the isolated checkout and keep the lab exclusive. The private runner verifies the saved evidence, tested source hashes, lab identity, isolation, empty test target, pending migration plan and live rollback fingerprints. Only the private runner hash may differ. The 6 GiB floor, lab lock and numbered private evidence directories apply. This command skips test execution, scope selection, restore, migrations and imports.

```bash
cd /home/mojtaba/w/micmod_ai-prod-forecast-ready
python3 -B tools/run_forecast_ready06.py --resume-policy
```

The previous sample-first sequence is superseded. Inside the private transaction publish the five existing versions, clone both v1 policies, link and publish the v2 policies. Compare all 857 pinned v1 and latest v2 dry runs before selecting or writing any sample. The existing dry-run service takes row locks. A SQL guard permits reads and savepoints during preview. Expect progress every 25 Orders and elapsed reports every ten seconds. Require the availability complete marker and all 32 group and milestone totals. The runner prints these results before the sample and saves availability.json from the monitored log even if the sample fails and rolls back.

Select up to two Orders per active supplier group across distinct stages from the accepted current arrivals. Take a fresh v2 preview immediately before each explicit upgrade and measure the elapsed window. Read current revisions again. The first step of a calculated route starts at its exact calculation time. For a first receipt the route comes from the complete arrival. The engine retains the time of day when adding working days. The history fingerprint uses local dates for calculated timestamps. The attempt 05 mismatch requires a replay to identify its cause.

For each differing calculated estimate the runner records both timestamps, local times, preview route start, persisted as_of, persisted route start, elapsed time and the stage, calendar, remaining duration and local start and end dates of each component. The only permitted difference is a positive shift exactly equal to the route start delta, within the measured per-Order window and capped at 60 seconds. The cap is one drain interval. Both calculations must start on the same Tehran day, finish on the same Tehran day and have equal day-normalized routes. Replay each component using its linked calendar and compare its local days. Any other difference stops the sample. The runner checks first Packing readiness first.

Actual trade and still-valid GIO entries retain the same revision, version and exact timestamp. Retained capacity observations, declarations and initial dates require exact timestamps. Each mutable target requires a new revision, v2 pin, calculation version 3 and the correct linked snapshot. A warning, pin mismatch, changed local day or missing target rolls back the transaction. Confirm rollback fingerprints after a failed sample. On success check the upgraded inventory, both audits, complete allocation coverage and empty queue. Keep raw logs and exact timing details local. Return aggregate availability, the timing classification, pin results and final phase status.

**Availability decision.** The 857 paired previews measured 327 complete arrivals under v1 and 60 under strict v2. First and full Packing readiness each fell from 855 to 690. All 267 lost arrivals and 165 lost dates per readiness milestone were in the unknown-country group. The owner selected provisional CHN defaults for missing origin in READY-07.

## No-build owner sequence

Use the [READY-08 integration and rollout guide](PROD-FORECAST-READY-08.md) for the final checkpoint and publication. The [READY-07 release checklist](PROD-FORECAST-READY-07.md#no-build-production-rollout) covers the approved policy. The detailed commands here remain the reference for the individual host operations.

The commands below use the tracked service names. Substitute actual services, project options and mount locations. Run each step separately after its applicable owner approval. Stop on errors or unexpected counts. Keep production IDs, filenames, account names, tokens and reports local.

### 1 · Local checkpoint

Use the isolated checkout. The [READY-07 checkpoint](PROD-FORECAST-READY-07.md#checkpoint-and-integration) supersedes the staging example below. The live GitHub account and remote were verified as `mejomba` and `mejomba/micmod_ai`. HEAD, published `mejomba_dev` and backup matched `57bf4c0033125acf43e09eb1e17848b89cf37415` with tree `1126c4f60376e978488b274024156dbaba8a88d6`. Recheck before staging. The earlier coverage command and test source hashes match the accepted manifest. The coverage module itself changed for origin evidence and needs fresh focused testing. The new queue, settings and calendar changes have a separate focused gate. Keep the existing private runners and lab intact. Their pre-phase checkout allowlists are historical and intentionally fail closed on additional paths.

```bash
cd /home/mojtaba/w/micmod_ai-prod-forecast-ready
git status --short --branch
git rev-parse HEAD HEAD^{tree} backup/pre-prod-forecast-ready-02-57bf4c00
git diff --cached --name-only
git diff --check
files=(order/forecast_coverage.py order/management/commands/audit_workflow_scheduling.py order/test_forecast_coverage.py)
files+=(docs/scheduling/{ACTIVE_TASK,ARCHITECTURE,OPERATIONS,README,ROADMAP,TEST_MATRIX,PROD-FORECAST-READY-0{2,3,4,5,6,7}}.md)
files+=(_keenthemes/settings.py order/scheduling_{queue,events}.py order/management/commands/recalculate_workflow_forecasts.py)
files+=(order/test_forecast_history.py order/test_operational_scheduling.py workflow/test_calendar_days.py)
files+=(order/FORECAST_HISTORY.md workflow/scheduling/calendar_data/{README.md,iran_1405.csv,iran_1406.csv})
files+=(order/{allocation_milestones,forecast_service,scheduling_adapters,scheduling_milestones,scheduling_rules,scheduling_seed,shipment_milestones,test_scheduling_calendar_history}.py)
files+=(workflow/management/commands/provision_schedule_calendars.py workflow/scheduling/calendar_provisioning.py)
files+=(workflow/scheduling/calendar_data/hong_kong_{2026,2027}.csv)
git add --dry-run -- "${files[@]}"
```

The 38-path release includes fifteen runtime files, five tests, four calendar CSVs and fourteen documents. The nine untracked QA scripts under `tools/` are owner-only. Keep them locally with their evidence. Following technical and manual acceptance or an explicit documented exception, stage only the approved list. Verify the staged paths and diff before an authorized local commit.

```bash
git add -- "${files[@]}"
git diff --cached --check
git diff --cached --stat
git diff --cached --name-only
git commit -m "Prepare bounded automatic forecasts and provisional origin calendars"
git rev-parse HEAD
```

### 2 · Publication after approval

The following example is historical. The [READY-08 owner command](PROD-FORECAST-READY-08.md#owner-publication) selects the exact final commit from the dedicated local branch.

Recheck `gh api user --jq .login` and `git ls-remote origin refs/heads/mejomba_dev`. Require the exact base and reviewed local descendant. Use a normal fast-forward only after explicit integration approval. A changed target requires reassessment. The owner separately controls main and the production release SHA.

```bash
git merge-base --is-ancestor 57bf4c0033125acf43e09eb1e17848b89cf37415 HEAD
git push origin HEAD:refs/heads/mejomba_dev
git ls-remote origin refs/heads/mejomba_dev
```

### 3 · Verify production image and source

Run [preflight](#d--existing-deployment-and-read-only-preflight). Compare current and approved release trees, dependency files, settings and service definitions. Check the real served templates, translated assets, static CSS/JS and media volume. Use `python manage.py findstatic css/scheduling-policy-tables.css lang/fa.json lang/en.json` with the approved mounted release. Compare the served files with the release, including all six translation files. If the deployment serves collected assets, use its existing approved static delivery procedure. Verify direct bind mounts, image identity, release hash and imports before reopening traffic. Avoid any image pull or build.

### 4 · Recovery point and disabled rollout

Record the existing release, image digests, service definitions, flag, Beat settings and current policy/queue counts where the tables already exist. Quiesce writes and take the normal production database and media backup. Verify timestamps, checksums, target, readable archive and tested recovery procedure. Preserve the prior mount and static release. Stop the single Beat and drain in-flight work gracefully before source changes. Keep `WORKFLOW_SCHEDULING_AUTO_ENABLED=0` in every effective environment. Use the existing approved source deployment to the verified mount. Record the approved release SHA and verify it locally with `git rev-parse HEAD` when the mount is a checkout. Recreate only affected processes using existing images. A restart alone retains old environment variables.

```bash
dc stop celerybeat
dc stop celery web web_https tlegram
dc up -d --no-deps --no-build --pull never --force-recreate web
```

Keep web behind maintenance controls for checks. Confirm the image IDs and disabled flag. Use the application's actual service list. If the same image tag now resolves to a different image, stop.

### 5 · Exact migration plan

```bash
manage() { dc exec -T web python -B manage.py "$@"; }
manage check
manage makemigrations --check --dry-run
manage showmigrations --plan
manage migrate --plan
```

Private baseline had 874 history rows and ten forward operations. Compare the live ordered plan with the reviewed release. Already-applied steps require history and schema agreement. Stop for unexpected drift, reverse operations or a different graph. Reconcile historical names and duplicate Beat rows using [READY-03](PROD-FORECAST-READY-03.md). Check the three field-only migrations with `manage sqlmigrate micmod_base 0111`, `manage sqlmigrate order 0151` and `manage sqlmigrate transportation 0017` for the same no-DDL result on the matching baseline.

```text
micmod_base.0111_alter_quotation_can_observe
order.0147_order_allocation_events
order.0148_scheduling_saved_view
order.0149_packing_proposal
order.0150_packing_comment
order.0151_alter_order_pay_operator
transportation.0017_alter_packing_transportation_method_and_more
workflow.0014_calendar_registry
workflow.0015_calendar_day_data
workflow.0016_policy_calendar_link
```

After approval of the exact pending plan only, run `manage migrate --noinput` if needed, then `manage migrate --plan` and `manage check`. Expect an empty plan, original history plus only approved rows and intact guards. Verify the nine scheduling guards, allocation capture/guard, registry, day data and calendar-link triggers against the applied migrations. Keep automation off.

### 6 · Recreate approved configuration

Use an active authorized operator. Inspect both policy families, existing pins, central registry and queue first using the inventory block below. On an empty policy inventory, create both initial **drafts**. If published policies already exist, use `clone_policy` on each explicitly selected published version, retaining the original. Never seed over an existing draft. For an exact approved legacy-only rollout, the seed command supports `--publish` only on first creation. The calendar-linked route below uses draft publication after linking.

```bash
read -r -p 'Authorized scheduling username: ' OP
manage provision_schedule_calendars --user "$OP" --include-hong-kong
manage provision_schedule_calendars --user "$OP" --include-hong-kong --apply
manage seed_workflow_scheduling --username "$OP"
```

The registry preview must show five expected definitions with no conflicts. Record actual draft IDs. Reuse an approved published version or use `clone_calendar_version` for changes. Provisioning needs add-definition and add-version permissions. Import needs change-version and import-holidays. Use one preview per approved file, reviewing new, changed and removed dates, digest, completeness and gaps. Apply only with its matching token.

```bash
import_days() {
  local version=$1 file=$2 source=$3 reference=$4 start=$5 end=$6 token
  local args=(--user "$OP" --version-id "$version" --file "$file" --source "$source" --reference "$reference" --start-date "$start" --end-date "$end" --completeness complete)
  manage import_schedule_holidays "${args[@]}" || return
  read -r -p 'Reviewed preview token (blank to stop): ' token
  test -n "$token" || return 1
  manage import_schedule_holidays "${args[@]}" --apply --preview-token "$token"
}
read -r -p 'China draft version ID: ' CHINA
import_days "$CHINA" workflow/scheduling/calendar_data/china_2026.csv 'State Council General Office 2025 No. 7' 'https://www.beijing.gov.cn/cs/gncs/zcwj/202603/t20260327_4568275.html' 2026-01-01 2026-12-31
import_days "$CHINA" workflow/scheduling/calendar_data/china_2027.csv 'State Council General Office 2026 No. 10' 'https://www.shache.gov.cn/scx/c118335/202611/6dbd74b2ceba40f886c7decc9a81e527.shtml' 2027-01-01 2027-12-31
```

Import the two Hong Kong schedules. Use the Iranian annual files for two separate versions with independent import records and overrides.

```bash
read -r -p 'Hong Kong draft version ID: ' HK
import_days "$HK" workflow/scheduling/calendar_data/hong_kong_2026.csv 'Hong Kong Government general holidays 2026' 'https://www.info.gov.hk/gia/general/202505/16/P2025051300353p.htm' 2026-01-01 2026-12-31
import_days "$HK" workflow/scheduling/calendar_data/hong_kong_2027.csv 'Hong Kong Government general holidays 2027' 'https://www.info.gov.hk/gia/general/202605/15/P2026051400300.htm' 2027-01-01 2027-12-31
read -r -p 'Iran draft version ID: ' IRAN
import_days "$IRAN" workflow/scheduling/calendar_data/iran_1405.csv 'University of Tehran Calendar Center 1405' 'https://www.avazehgostar.com/file/pdf/calendar_1405' 2026-03-21 2027-03-20
import_days "$IRAN" workflow/scheduling/calendar_data/iran_1406.csv 'University of Tehran Calendar Center 1406' 'https://roozane.app/fa/holidays/1406/' 2027-03-21 2028-03-19
read -r -p 'Iranian customs draft version ID: ' CUSTOMS
import_days "$CUSTOMS" workflow/scheduling/calendar_data/iran_1405.csv 'Iran national baseline for customs 1405' 'https://www.avazehgostar.com/file/pdf/calendar_1405' 2026-03-21 2027-03-20
import_days "$CUSTOMS" workflow/scheduling/calendar_data/iran_1406.csv 'Iran national baseline for customs 1406' 'https://roozane.app/fa/holidays/1406/' 2027-03-21 2028-03-19
```

Verify the separate customs imports against the national baseline. Files must be accessible inside the existing web container. For documented exceptions use `set_calendar_override` with change-version and manage-overrides permissions. No official import for continuous. Validate the approved ranges before publishing.

Run this inventory before creating drafts and again before publication. Use separate invocations with the actual IDs. A published version requires `workflow.publish_schedule_calendar`. Policy cloning needs add-policy. Linking needs change-policy, change-calendar and view-calendarversion.

```bash
schedule_shell() { dc exec -T -e "SCHEDULE_OPERATOR=$OP" web python -B manage.py shell; }
schedule_shell <<'PY'
import os
from django.contrib.auth import get_user_model
from workflow.scheduling.calendars import publish_calendar_version, clone_calendar_version
from workflow.scheduling.policies import clone_policy
from order.scheduling_seed import configure_arrival_calendars
from workflow.scheduling.scheduler import publish_configured_policy
from workflow.scheduling.models import WorkflowSchedulePolicy, WorkflowForecast, WorkflowForecastRefresh
from workflow.scheduling.calendar_models import CalendarVersion
print('forecast rows', WorkflowForecast.objects.count(), 'jobs', WorkflowForecastRefresh.objects.count())
user = get_user_model().objects.get(username=os.environ['SCHEDULE_OPERATOR'], is_active=True)
for version in CalendarVersion.objects.all():
    print(version.definition.code,version.pk,version.status,
          list(version.holiday_batches.filter(active=True).values_list('start_date','end_date','completeness')))
for policy in WorkflowSchedulePolicy.objects.filter(code='central-arrival'):
    print(policy.workflow_key,policy.pk,policy.status,policy.version,
          list(policy.calendars.values_list('code','pk','central_calendar_version_id')))
    for timing in policy.stage_timings.select_related('calendar').prefetch_related('rules'):
        print(timing.workflow_key,timing.stage_key,timing.calendar.code,timing.default_duration,
              [(rule.name,rule.effect_json.get('calendar')) for rule in timing.rules.all()])
PY
```

Use the same imports and operator in each shell. Execute only approved calls with the inspected IDs. For an existing published calendar requiring changes, use `clone_calendar_version(version_id, user=user)` before import.

```python
publish_calendar_version(version_id, user=user)
clone_policy(published_policy_id, user=user)
versions = {'iran_working': iran_id, 'china_working': china_id, 'hong_kong_working': hk_id,
            'customs_working': customs_id, 'continuous': continuous_id}
configure_arrival_calendars(draft_policy_id, versions, user=user, provisional_origins=True)
publish_configured_policy(draft_policy_id, user=user)
```

Use the same explicit version map on both drafts. The configuration service requires change-policy, add/change-calendar, change-stage-timing, add-timing-rule and view-calendarversion permissions. It validates a legacy draft with the initial stage layout, attaches the published calendar snapshots and checks policy compilation. Review any customized policy separately. Check the stage, duration and rule map in `/workflow/scheduling/<draft>/`. Confirm the production lead-time component and shipping use `calendar`, and the base Iranian stages use `working`. Preview both families for permitted documents. Compare CHN, HKG, missing origin, unsupported origin, holiday and makeup routes. Check USE_DEFAULT CHN and the evidence guards before publication. Publish with `workflow.publish_schedule_policy` after approval. Keep the shared flag disabled throughout. Avoid **Apply to open documents**. Existing pins require explicit upgrades.

### 7 · Baseline and live scope

```bash
manage audit_workflow_scheduling
manage audit_workflow_scheduling --order-coverage
manage recalculate_workflow_forecasts --sweep --dry-run --limit 5
```

The limited manual sweep preview uses the broader manual scope. It is a diagnostic only. It can lock rows during calculation. Run it in the authorized maintenance window. The separate cohort query below uses a read-only transaction. For the actual cohort use the read-only inspection below. Keep its file private. The report separates open trade eligibility from automatic candidates and identifies received and reconciliation exceptions. Never reuse private-copy IDs.

```bash
umask 077
cohort=$(mktemp)
dc exec -T web python -B manage.py shell >"$cohort" <<'PY'
from collections import Counter
from itertools import islice
from django.contrib.contenttypes.models import ContentType
from django.db import connection,transaction
from django.utils import timezone
from order import forecast_coverage as cov
from order.scheduling_queue import sweep_candidates
from order.scheduling_rules import ORDER_DONE, quantity
from order.models import Order, Packing
from workflow.scheduling.models import WorkflowForecast
from django.db.models import Count, Min, Max
with transaction.atomic():
    with connection.cursor() as cursor:
        cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    now = timezone.now()
    ct = ContentType.objects.get(app_label='order',model='order')
    ContentType.objects.get(app_label='order',model='packing')
    lifecycle, active = Counter(), Counter()
    orders = cov._active_orders(ct,now,lifecycle,active)
    eligible, received = set(), set()
    entry_dates = []
    while batch := list(islice(orders,cov.BATCH_SIZE)):
        ids = {order.pk for order,state in batch}
        arrivals,_,_,_,gios,items,transfers,weights,states = cov._evidence(ids,ct,now)
        for order,state in batch:
            pk = order.pk
            portions,contexts = cov._portions(order,gios[pk],items[pk],transfers,weights,states,set())
            amount = sum(q for q,actual,_ in portions.values() if actual)
            if amount and amount == quantity(order.final_quantity) and not contexts:
                received.add(pk)
                continue
            eligible.add(pk)
            if state.entered_at:
                entry_dates.append(state.entered_at)
            print('candidate',pk,state.stage,arrivals[pk].forecast_status if pk in arrivals else 'missing')
    print('earliest recognized entry',min(entry_dates,default=None))
    sweep = set(sweep_candidates('order'))
    print('eligible',len(eligible),'received',len(received),'unknown',active['unknown_workflow'])
    print('daily order',len(sweep),'outside eligible',len(sweep-eligible),'eligible omitted',len(eligible-sweep))
    print('daily packing',sweep_candidates('packing').count())
    prior = WorkflowForecast.objects.filter(is_current=True)
    arrivals = set(prior.filter(content_type=ct,target_stage=cov.TARGET,target_event='exit').values_list('object_id',flat=True))
    outside = sweep - eligible
    states = dict(cov._order_states(ct,now))
    groups = Counter()
    for order in Order._base_manager.filter(pk__in=outside):
        state = states.get(order.pk)
        if order.pk in received:
            group = 'received'
        elif order.is_deleted or order.cancel or order.sales_admin_cancel or order.is_over or order.is_wh or order.is_bazar:
            group = 'lifecycle exclusion'
        elif state and state.stage == ORDER_DONE:
            group = 'terminal'
        elif not state or not state.stage:
            group = 'unknown or pre-trade'
        else:
            group = 'review'
        groups[group,order.pk in arrivals] += 1
    print('outside scope by reason and prior arrival',groups)
    print('live pins',list(prior.values('policy__workflow_key','policy_version','calculation_version').annotate(rows=Count('pk'))))
    print('current dates',prior.aggregate(earliest=Min('effective_estimated_at'),latest=Max('effective_estimated_at')))
    print('packing documents',Packing._base_manager.count())
PY
```

Reconcile with the coverage audit. Review the extra candidates by lifecycle, recognized stage and previous forecast. Compare existing actuals with receipts, outstanding retries and pending upgrades. Review Packing scope and any real receipt cases. The explicit-ID path avoids automatic sweep and backfill during initialization.

### 8 · Limited production calculation

Select a small owner-approved sample from the fresh missing candidates, spanning stage, transport, GIO and missing inputs. For each batch use only approved positive Order IDs. Review the preview before the write. Keep private outputs local.

```bash
read -r -p 'Approved Order IDs (up to 10): ' -a ids
preview_orders() {
  args=()
  (( ${#ids[@]} >= 1 && ${#ids[@]} <= 10 )) || return 1
  for id in "${ids[@]}"; do
    [[ $id =~ ^[1-9][0-9]*$ ]] || return 1
    args+=(--order-id "$id")
  done
  manage recalculate_workflow_forecasts "${args[@]}" --dry-run
}
preview_orders
```

Only after successful preview and separate authorization for that selection, run `manage recalculate_workflow_forecasts "${args[@]}"`. Verify 12 current targets per new eligible Order, both audits, explicit policy pins, coverage, date status and source. An incomplete result with missing weight is expected. Review any skipped, conflicting or missing target. Preview a selected upgrade only with `--latest-policy --dry-run` and use `--latest-policy` for the same IDs only after separate authorization.

### 9 · Controlled completion

Repeat step 8 in batches of at most ten, measuring wall time and checking each result. The public command commits per document. The `--limit` switch bounds a drain or sweep preview only. A non-preview sweep enqueues its full population. After a partial failure, re-audit before selecting remaining IDs. Recheck eligibility on live changes. Require no unexplained missing bundles, invalid pins, contradictory or stale cases, and no unexpected jobs. Preserve the existing queue and actuals. Keep flags off until the daily population and operational capacity are approved.

### 10 · Enable existing automation

The shared flag starts Order and Packing event enqueue, daily and drain. Daily inserts in groups of 500 with conflict suppression, preserving existing reason and retry delay. Its total is uncapped. The worker claims one ready row in a transaction using `SELECT FOR UPDATE SKIP LOCKED`. Concurrent drains can work on different jobs. A failed calculation rolls back its savepoint and retains the job with a 2, 4, 8 … 1,024 minute delay. A new event resets attempts and can preserve a pending upgrade. A killed transaction releases its claim. The persistent queue enables recovery by later drains. There is no global drain lock.

At the slowest observed batch mean, 200 Orders would take about 488 s. A 60 s tick could overlap eight subsequent dispatches. Worker concurrency, prefetch and shared queues may delay unrelated work. Start with **10 per minute** as an operational trial, about 24 s at that mean. This gives a theoretical 600 per hour and roughly 86 minutes for 857 jobs or 136 minutes for 1,352 jobs without other work. Individual runtimes and daily refresh costs may differ. Measure before increasing. The static schedule supplies 10 explicitly. The direct task default remains 200.

For the verified Django database scheduler only, start in a quiet window away from 02:00 with an empty queue, quiet producers and a single Beat. Confirm from installed scheduler source how static entries affect database rows. If the startup defaults could run against queued work before the limit is verified, keep automation off. Set `WORKFLOW_SCHEDULING_AUTO_ENABLED=1` in the effective environment after owner approval. Recreate existing processes with the same images and keep traffic paused.

```bash
dc up -d --no-deps --no-build --pull never --force-recreate web web_https tlegram celery
dc up -d --no-deps --no-build --pull never --force-recreate celerybeat
```

Require one reviewed row per task after registration. Verify the static and database entries both carry ten, one drain dispatch per minute and one daily dispatch at 02:00 in the confirmed timezone. Check again after a normal Beat restart with quiet producers. A prior pause may leave the two rows disabled. Only in that case, after reviewing the schedules and under the activation authorization, enable the same two rows through their model saves.

```bash
manage shell <<'PY'
from django.db import transaction
from django_celery_beat.models import PeriodicTask
from django.conf import settings
import json
with transaction.atomic():
    if not settings.WORKFLOW_SCHEDULING_AUTO_ENABLED:
        raise RuntimeError('Automation disabled')
    tasks = PeriodicTask.objects.select_for_update()
    for name,task in (('workflow-forecast-drain','order.scheduling.drain'),
                      ('workflow-forecast-daily','order.scheduling.daily')):
        row = tasks.get(task=task)
        if row.name != name or json.loads(row.args) != []:
            raise RuntimeError('Review the effective task configuration')
        if task.endswith('.drain'):
            if json.loads(row.kwargs) != {'limit': 10} or not row.interval_id or row.interval.period != 'seconds' or row.interval.every != 60:
                raise RuntimeError('Review drain schedule')
        elif json.loads(row.kwargs) != {} or not row.crontab_id or (row.crontab.hour,row.crontab.minute) != ('2','0'):
            raise RuntimeError('Review daily schedule')
        if not row.enabled:
            row.enabled = True
            row.save()
PY
```

If the installed scheduler loses the bound or has duplicate rows, keep automation off and use manual batching. Confirm the effective entries before reopening traffic.

### 11 · Monitor and reconcile

Repeat the preflight and both audits after the first few ticks and after the first daily cycle. Inspect queue age and available capacity every minute initially. Use worker logs locally to measure task duration and overlapping runs. Review shared workload latency and worker availability. Share aggregates only.

```bash
manage shell <<'PY'
from django.db.models import Count, Min, Q
from django.utils import timezone
from workflow.scheduling.models import WorkflowForecastRefresh
now = timezone.now()
for row in WorkflowForecastRefresh.objects.values('workflow_key').annotate(
        total=Count('pk'), ready=Count('pk',filter=Q(available_at__lte=now)),
        retry=Count('pk',filter=Q(attempts__gt=0)), upgrades=Count('pk',filter=Q(latest_policy=True)),
        oldest=Min('requested_at'), oldest_ready=Min('requested_at',filter=Q(available_at__lte=now))):
    print(row)
PY
manage audit_workflow_scheduling
manage audit_workflow_scheduling --order-coverage
```

Stop on duplicate dispatch, unexpected scope, repeated overlapping drains, starvation, growing oldest-ready age after the initial burst, errors or unexpected upgrades. Require a declining backlog after the sweep, no unexplained failures and reconciled current coverage. Investigate stale and receipt conflicts directly. An empty queue alone is insufficient.

### 12 · Safe pause and recovery

Stop Beat first. Set the effective flag to `0` everywhere. Recreate web and producers and both workers on the verified existing images. Allow running work to finish or roll back. For Django Beat disable only the two approved scheduling rows before restarting Beat. Preserve queued work and retry metadata. Verify all processes report off, exactly one Beat remains for unrelated periodic tasks and both audits reconcile.

```bash
dc stop celerybeat
dc stop celery web web_https tlegram
dc up -d --no-deps --no-build --pull never --force-recreate web
manage shell <<'PY'
from django.conf import settings
from django.db import transaction
from django_celery_beat.models import PeriodicTask
if settings.WORKFLOW_SCHEDULING_AUTO_ENABLED:
    raise RuntimeError('Check environment')
with transaction.atomic():
    for row in PeriodicTask.objects.select_for_update().filter(
            task__in=('order.scheduling.daily','order.scheduling.drain')):
        row.enabled = False
        row.save()
PY
dc up -d --no-deps --no-build --pull never --force-recreate web_https tlegram celery
dc up -d --no-deps --no-build --pull never --force-recreate celerybeat
```

The activation transaction can explicitly enable the two reviewed rows after a pause. After diagnosis, an approved manual recovery can use `manage recalculate_workflow_forecasts --drain --limit 10` with the flag off. This processes the shared queue, including pending upgrades. Inspect scope first. For a source rollback, restore the previous approved mount and assets only after compatibility with the additive schema is confirmed. Preserve published policies, history and operational data. A database recovery requires separate owner authorization and reconciliation of later writes.

## Manual acceptance · READY-06

No new UI or listener. Direct checks use the private evidence and read-only preflight. Existing portal checks belong to the separate approved private system. Confirm the loopback binding `http://127.0.0.1:19081` before proceeding. Use isolated copies and permitted local sample IDs. For missing fixtures record BLOCKED. Use read-only pages.

1. **Evidence.** Check attempt 03 for the focused 1/1, full 152/152 including the corrected test and teardown. Check attempt 04 for zero omissions, 495 terminal-only extras, zero pre-trade daily candidates and zero Packing. Confirm the five drafts and 213 imported dates. Check the saved attempt 05 rollback, 857 paired previews and availability.json from attempt 06 before sample validation. Compare the first readiness timestamps, local dates, as_of difference and route days. Verify the fresh pins, exact initial and actual dates, guarded sample and both audits. Compare lost, gained and shifted dates by group, including first and full readiness. Compare both audits, the nine batch totals, protected inventory, 20 replay cases and the table above. Confirm the live preflight, approved stock and stage assignments, remaining calendar evidence and automatic scope. Fail on any unreconciled count, unexpected write or incompatible deployment.
2. **Policy.** As an active `workflow.view_workflowschedulepolicy` viewer open `http://127.0.0.1:19081/workflow/scheduling/`. Select each central-arrival version and verify `/workflow/scheduling/<policy-id>/`. Check the header version, status and route, then calendars, stage timing, rules and transitions against the reviewed map. In the linked drafts verify five calendars, HKG rules at supplier approval, draft and handover, and the two origin fields under Unknown values. Apply the [READY-07 checks](PROD-FORECAST-READY-07.md#manual-acceptance) for the final default and evidence guards. Use the document preview for CHN, HKG and missing-origin fixtures. Expect the appropriate local calendars and preserved independent stage facts. Reload and verify no forecast or job was created by preview. Published records are read-only. Verify no edit or publish control for the viewer. Reload and compare. Avoid the privileged Apply to open documents action.
3. **Order centre.** With `workflow.view_workflowforecast`, `order.view_order` and document access open `http://127.0.0.1:19081/order/scheduling-center/?kind=order&milestone=complete_receipt&lifecycle=open&lang=en`. Use the Order tab, Document/item, Open, Complete receipt and Apply filters. Expand Choose table and Excel columns. Check Document, SKU/part, stage, assignee, transport, initial, valid effective date, actual, status, variance, days until due, refresh and History. Add Calculated, Declared, Source, Last calculated and Forecast/policy revision. Compare one provisional and one incomplete record. Use Unknown / review, Refresh pending and Reset. An incomplete row has no valid ETA. Pending planned dates are withheld. Verify actuals stay visible where present. Check Closed and Cancelled separately.
4. **History and detail.** Select View in History or open `http://127.0.0.1:19081/workflow/scheduling/history/order/<id>/?milestone=complete_receipt&lang=en`. Expand Calculation queue for request, availability, attempts and reason. Use Milestone and Show history for complete receipt and the six allocation targets. Check revision, policy, calculation time, dates, source, status, variance and reason. Open a prior revision and reload. At `http://127.0.0.1:19081/order/view/safe/<id>/` compare the scheduling panel, stage, assignee, age, arrival variance, quantities, milestone cards and queue indicator. Confirm stored values survive refresh.
5. **Access and layout.** Repeat in English LTR 1440 px and Persian RTL 375 px with `lang=fa` or the language menu. Require readable dates, aligned controls, contained scrolling and consistent filters, pagination and export. Verify an unauthorized account cannot see the document or history. Compare forecast, allocation, queue and document fingerprints before and after the reads. Fail on unexpected writes or visibility.
6. **Warehouse.** On the separate authorized disposable portal only, use a `wh_user` assigned to a warehouse-stage Packing with two unlocked items, plus a viewer with read-only scope. Open `http://127.0.0.1:19081/order/quick_packing/<packing-id>/`. In the warehouse header choose central 2, then in Selected Items set one row's Destination warehouse to 73. Leave receipt quantities unchanged. Save and reload. The two destinations must persist independently. Check the viewer sees labels without editable selectors. Invalid codes and locked rows must be rejected. Check the two destinations against the local transfer preview only with valid quantities and item codes. Never send a transfer. For missing fixtures record BLOCKED. Use a disposable copy because saving warehouse information can lock stage return.
7. **Record.** Report PASS, FAIL, BLOCKED or NOT RUN per case with date, role, environment and sanitized exceptions. Owner acceptance remains open. Keep the [deferred integration checks](INT-MEJOMBA-01-PORTAL.md) separate.

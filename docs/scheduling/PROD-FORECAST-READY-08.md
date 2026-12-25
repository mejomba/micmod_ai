# PROD-FORECAST-READY-08 | Integration and rollout

**2026-12-25 · Technical validation accepted.** The owner executes publication, workspace transition and deployment. The supervisor accepted the READY-07 technical results. Manual portal acceptance and live production checks remain open. This checkpoint makes documentation changes only. The temporary checkout and private lab remain available through production acceptance.

## Accepted technical evidence

The owner reported the following outcomes on the existing isolated PostgreSQL 19 lab. The saved logs and inventories corroborate them. The 35-file source manifest matched the isolated checkout. All 26 non-tool entries in the manifest matched the approved review commit. The private evidence stays on the owner host.

| Check | Accepted result |
|---|---|
| Clean database | 2/2 focused in 4.585 s, then 26/26 including those two in 25.135 s. Zero failures, errors or skips. One clean lifecycle and successful teardown. |
| Private v3 sample | Six of six explicit upgrades. Five provisional arrivals and one incomplete with missing weight. The missing-origin, upstream and earlier strict cases regained provisional dates. Confirmed CHN and HKG retained their expected routes. |
| History | Both families retain published v1, strict v2 and final v3. The five registry versions were preserved. The six upgrades added 61 revisions, from 10,347 to 10,408. The runner verified earlier pins, actual facts and initial dates. |
| Protected records | All 75 protected fingerprints matched across the 84-table inventory. Changes were confined to the policy and forecast tables. |
| Audits | Both passed. 857 eligible Orders, 5,142 of 5,142 allocation milestones, no missing, contradictory, stale or pending forecasts and an empty queue. |

The mixed private inventory has 847 v1, four strict v2 and six v3 current arrivals. It contains 326 provisional and 531 incomplete arrivals. The full v3 availability count remains unmeasured. The [accepted policy and validation details](PROD-FORECAST-READY-07.md) include the strict comparison and the final provisional CHN assumption. The [READY-06 record](PROD-FORECAST-READY-06.md) preserves the earlier technical evidence. Neither private forecasts nor private policies are transferred to production.

## Checkpoint

The isolated checkout remains on prod-forecast-ready-02 at the approved base 57bf4c0033125acf43e09eb1e17848b89cf37415 with the matching backup/pre-prod-forecast-ready-02-57bf4c00. The tested review branch prod-forecast-ready-07-review points to 0bb4a8b153515fa6263c4f86a1bdcbd496149a19, tree fff1c7352a1662e11e37b4b871889c21d264b158. The final local branch prod-forecast-ready-08 adds a single documentation commit on that review. The final tree has the same application, test and calendar content. The [approved 38-path review](PROD-FORECAST-READY-06.md#1--local-checkpoint) gains this one guide. All nine private tools, database files and evidence remain outside the release.

## Owner publication

The read-only check found account mejomba and the published mejomba_dev tip at the approved base. The owner command rechecks both and verifies the parent, documentation-only difference and fast-forward ancestry. Run it from the isolated checkout only after the remaining manual acceptance or an explicitly recorded exception and owner publication approval. If the remote has changed, stop and compare its exact tip and ancestry before any new integration decision.

```bash
(
set -eu
cd /home/mojtaba/w/micmod_ai-prod-forecast-ready
base=57bf4c0033125acf43e09eb1e17848b89cf37415
review=0bb4a8b153515fa6263c4f86a1bdcbd496149a19
release=$(git rev-parse --verify refs/heads/prod-forecast-ready-08)
test "$(gh api user --jq .login)" = mejomba
test "$(git rev-parse "$release^")" = "$review"
git merge-base --is-ancestor "$base" "$release"
git diff --exit-code "$review" "$release" -- . ':(exclude)docs/scheduling/*.md'
git diff --check "$base" "$release"
git show -s --format='%H %T %P' "$release"
remote=$(git ls-remote --exit-code origin refs/heads/mejomba_dev)
printf '%s\n' "$remote"
test "$remote" = "$(printf '%s\trefs/heads/mejomba_dev' "$base")"
git push origin "$release:refs/heads/mejomba_dev"
test "$(git ls-remote --exit-code origin refs/heads/mejomba_dev)" = "$(printf '%s\trefs/heads/mejomba_dev' "$release")"
printf 'Published %s\n' "$release"
)
```

## Return to the original workspace

After successful publication, the original checkout can move from its existing feature branch to a new local branch at the published commit. The original HEAD e09dc7b34a48940f261967c461011f2b72b77be0 is an ancestor of the review. The tracked versions of docker-compose.yml and dockerfile match the review, so the two local edits can travel with the switch. There are nine untracked files. The command records their names and metadata locally, checks the Docker file digests and refuses unexpected changes. It avoids reading the backup archive contents.

The local mount inspection found portal-test-web-1, micmod_ai-celerybeat-1 and micmod_ai-celery-1 using the original checkout at /app. The private lab and coverage web containers mount the isolated checkout read-only. Recheck all running bind mounts immediately before switching. Pause the local test workload and let worker jobs finish. The following owner command stops only the three identified source consumers if still running, Beat first, and checks again before the switch. It leaves databases, Redis, volumes, the isolated checkout and its lab in place. If an unexpected mount appears, review it before proceeding.

```bash
(
set -eu
release=$(git -C /home/mojtaba/w/micmod_ai-prod-forecast-ready rev-parse --verify refs/heads/prod-forecast-ready-08)
cd /home/mojtaba/w/micmod_ai
git fetch --no-tags --no-recurse-submodules origin refs/heads/mejomba_dev
test "$(git rev-parse FETCH_HEAD)" = "$release"
git merge-base --is-ancestor HEAD "$release"
git diff --exit-code HEAD "$release" -- docker-compose.yml dockerfile
git diff --cached --exit-code
test -z "$(git branch --list forecast-ready-integrated)"
python3 -B - "$release" <<'PY'
from pathlib import Path
import hashlib, json, subprocess, sys
root = Path('/home/mojtaba/w/micmod_ai')
if Path.cwd() != root:
    raise SystemExit('Wrong checkout')
def run(*args):
    return subprocess.check_output(args, text=True)
def inventory():
    files = run('git','ls-files','--others','--exclude-standard','-z').split(chr(0))[:-1]
    if len(files) != 9:
        raise SystemExit('Review untracked files')
    edits = set(run('git','diff','--name-only').splitlines())
    if edits != {'docker-compose.yml','dockerfile'}:
        raise SystemExit('Review local edits')
    hashes = {p:hashlib.sha256(Path(p).read_bytes()).digest() for p in edits}
    artifacts = {p:(Path(p).lstat().st_ino,Path(p).lstat().st_size,Path(p).lstat().st_mtime_ns) for p in files}
    return hashes, artifacts
def mounted():
    ids = run('docker','ps','-q').split()
    if not ids:
        return set()
    rows = run('docker','inspect','--format','{{json .Name}} {{json .Mounts}}',*ids).splitlines()
    result = set()
    for row in rows:
        name, mounts = row.split(' ',1)
        for mount in json.loads(mounts):
            if mount['Type'] != 'bind':
                continue
            source = Path(mount['Source']).resolve()
            if source == root or root in source.parents or source in root.parents:
                result.add(json.loads(name).lstrip('/'))
    return result
before = inventory()
order = ('micmod_ai-celerybeat-1','portal-test-web-1','micmod_ai-celery-1')
active = mounted()
print('Original checkout consumers', sorted(active), flush=True)
if active - set(order):
    raise SystemExit('Review unexpected bind mounts')
for name in order:
    if name in active:
        subprocess.run(['docker','stop','--time','-1',name],check=True)
if mounted() or before != inventory():
    raise SystemExit('Review mounts or changed artifacts')
subprocess.run(['git','switch','--no-overwrite-ignore','-c','forecast-ready-integrated',sys.argv[1]],check=True)
if run('git','rev-parse','HEAD').strip() != sys.argv[1] or before != inventory():
    raise SystemExit('Review the switched checkout')
print('Published revision verified. Both Docker edits and nine local files preserved.')
PY
git status --short --branch
)
```

Keep those local consumers stopped until the owner verifies their configuration and database compatibility with the new source. If the switch reports a conflict, preserve the original branch and resolve the overlap before retrying. No cleanup or reset is required.

## Read-only production preflight

Use the real production Compose project and its normal options. The service names below follow the tracked deployment. Compare every replica with the approved source and existing images. Keep host paths and identifiers local. The inspection sends no work tasks and uses a read-only database transaction. Confirm the installed scheduler type from the running command and startup log. Do not copy raw process arguments, environment variables, credentials or customer data into the review.

```bash
dc() { docker compose "$@"; }
dc ps --services --status running
for service in web web_https celery celerybeat tlegram; do
  for id in $(dc ps -q "$service"); do
    docker inspect --format '{{.Name}} {{.Image}} {{.Config.WorkingDir}} {{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}} {{end}}' "$id"
    docker exec -i "$id" python -B - <<'PY'
from importlib.metadata import version
from pathlib import Path
from hashlib import sha256
import os,sys
print('python',sys.version.split()[0],'auto',os.getenv('WORKFLOW_SCHEDULING_AUTO_ENABLED','0').lower() in ('1','true','yes'))
for package in ('Django','celery','django-celery-beat','eventlet','kombu','redis','psycopg2','tzdata'):
    print(package,version(package))
for name in ('_keenthemes/settings.py','order/tasks.py','order/scheduling_queue.py','order/scheduling_seed.py','order/scheduling_adapters.py','order/forecast_coverage.py'):
    path=Path('/app') / name
    print(name,sha256(path.read_bytes()).hexdigest() if path.is_file() else 'absent')
PY
  done
done
dc exec -T celery celery -A _keenthemes inspect registered | grep -E '(^->|order[.]scheduling[.])'
dc exec -T celery celery -A _keenthemes inspect active_queues
dc exec -T celery celery -A _keenthemes inspect stats | grep -E '(^->|pool|concurrency|prefetch_count|implementation)'
dc exec -T -e PGOPTIONS='-c default_transaction_read_only=on' web python -B manage.py shell <<'PY'
from django.conf import settings
from django.db import connection,transaction
from django_celery_beat.models import PeriodicTask
from _keenthemes import celery_app as app
import json
app.autodiscover_tasks(force=True)
tasks=('order.scheduling.drain','order.scheduling.daily')
print('timezone',settings.TIME_ZONE,app.timezone,'auto',getattr(settings,'WORKFLOW_SCHEDULING_AUTO_ENABLED',False))
print('limits',app.conf.task_time_limit,app.conf.task_soft_time_limit,'prefetch',app.conf.worker_prefetch_multiplier)
for name in tasks:
    task=app.tasks.get(name)
    queue=app.amqp.router.route({},name).get('queue')
    print(name,'registered',bool(task),'queue',getattr(queue,'name',queue),'limits',getattr(task,'time_limit',None),getattr(task,'soft_time_limit',None))
for key,entry in app.conf.beat_schedule.items():
    if entry.get('task') in tasks or key in ('workflow-forecast-drain','workflow-forecast-daily'):
        print('static',key,entry['task'],entry['schedule'],entry.get('kwargs',{}).get('limit'))
with transaction.atomic():
    with connection.cursor() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    for row in PeriodicTask.objects.select_related('interval','crontab'):
        if row.task in tasks or row.name in ('workflow-forecast-drain','workflow-forecast-daily'):
            print('database',row.name,row.task,row.enabled,row.interval,row.crontab,getattr(row.crontab,'timezone',None),
                  row.queue,row.one_off,row.start_time,row.expires,'limit',json.loads(row.kwargs).get('limit'),
                  'positional count',len(json.loads(row.args)))
PY
dc exec -T -e PGOPTIONS='-c default_transaction_read_only=on' web python -B manage.py showmigrations --plan
```

Compare packages against the release requirements and verify the actual imports, served templates and static assets using the [detailed checks](PROD-FORECAST-READY-06.md#d--existing-deployment-and-read-only-preflight). Missing release files can be expected on the prior mount. Recheck the approved mounted release before activation. Require matching images and mounts, one Beat, both tasks on subscribed queues, compatible worker capacity and the verified local timezone. The source defaults to automation off. A disabled flag omits static scheduling entries. Persistent database rows require independent inspection. When enabled, verify one 60-second drain with limit 10 and one daily task at 02:00, including after a Beat restart. The direct drain default is 200. Review duplicate rows, stale arguments, time limits and overlap before allowing automatic work.

## No-build rollout after separate approval

Use the [READY-07 production configuration](PROD-FORECAST-READY-07.md#direct-configuration-on-an-empty-production-policy-inventory) and the [detailed owner commands](PROD-FORECAST-READY-06.md#no-build-owner-sequence). Each stage requires the applicable production authorization. No production host result is recorded yet.

1. Record the approved release, current mounts and image IDs. Quiesce writes and verify a restorable database and media backup, checksums and prior source and assets. Stop Beat first and let work finish. Set WORKFLOW_SCHEDULING_AUTO_ENABLED=0 everywhere. Mount the approved release using the existing delivery path.
2. Use the existing Compose services with no build or pull. Keep web behind maintenance controls. Verify the mounted source and packages, then run the checks below. Compare the exact pending plan against the [ten reviewed operations](PROD-FORECAST-READY-06.md#5--exact-migration-plan). Reconcile existing migration history and guards. Apply pending migrations only after approval of the actual plan. Recheck the empty plan and Django checks.

```bash
dc() { docker compose "$@"; }
manage() { dc exec -T web python -B manage.py "$@"; }
dc stop celerybeat
dc stop celery web web_https tlegram
# Mount the approved release and confirm the disabled environment before recreation.
dc up -d --no-deps --no-build --pull never --force-recreate web
manage check
manage makemigrations --check --dry-run
manage migrate --plan
```

3. Inspect the live inventory. Use the [reviewed holiday imports](PROD-FORECAST-READY-06.md#6--recreate-approved-configuration) and the final policy directly. On an empty installation publish only the final pair. Preserve existing published policies and pins. Verify coverage of every consumed date, including the observed horizon through September 2027. Run both audits and the [live scope check](PROD-FORECAST-READY-06.md#7--baseline-and-live-scope).
4. Preview a small approved live sample, then calculate those Orders only after approval. Verify actuals, initial dates, provisional defaults and incomplete weight cases. Process the remaining approved cohort in explicit batches of at most ten with automation off. Review the [batch commands](PROD-FORECAST-READY-06.md#8--limited-production-calculation). Reconcile both audits before activation.
5. Under separate activation approval, set the shared flag to 1 and recreate the existing processes with the same images. Validate the [two scheduling entries](PROD-FORECAST-READY-06.md#10--enable-existing-automation) before resuming traffic. Recheck after a normal Beat restart. Monitor queue age, retries, overlapping drains and both audits after the first ticks and daily cycle. The daily task enqueues the full automatic population.
6. On unexpected behavior stop Beat first, set the flag to 0, disable the two persistent rows and recreate the existing processes. Use the [pause and recovery commands](PROD-FORECAST-READY-06.md#12--safe-pause-and-recovery). Preserve queued work and immutable history. Restore a previous compatible source mount only with approval. Database recovery requires separate authorization.

## Manual acceptance

No new UI. Manual acceptance remains open. On the separate authorized portal confirm the loopback binding http://127.0.0.1:19081. Record PASS, FAIL, BLOCKED or NOT RUN per case. Use the [full portal checklist](PROD-FORECAST-READY-07.md#manual-acceptance) and [warehouse and access cases](PROD-FORECAST-READY-06.md#manual-acceptance--ready-06).

1. As a policy viewer with document and forecast permissions open /workflow/scheduling/. Inspect both final policy versions, five calendar links, unknown inputs and rules. Preview missing, CHN, HKG, conflicting and missing-weight cases. Check dates, status, assumptions, read-only access and unchanged queue counts.
2. As an authorized Order viewer open /order/scheduling-center/?kind=order&milestone=complete_receipt&lifecycle=open&lang=en. Compare provisional and incomplete arrivals and both readiness milestones. In History check the earlier CHN assumption, later Hong Kong route, original initial date and preserved actual facts.
3. Repeat at English LTR 1440 px and Persian RTL 375 px. Verify alignment, scrolling, access refusal and no writes on reload. On a disposable warehouse fixture check independent item destinations and local transfer preview only. Record missing fixtures as BLOCKED.

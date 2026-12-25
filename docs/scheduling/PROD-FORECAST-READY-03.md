# PROD-FORECAST-READY-03 | Private restore and Order coverage

**Supervisor approved the private restore. Owner execution only.** This is a backend-only recovery and audit exercise. There is no new UI. No Docker, database, restore, Django, migration or audit operation was executed by the implementation agent. No Production access, publication, seed, recalculation, enqueue, drain, worker activation or backfill is authorized.

The [host runner](../../tools/run_forecast_restore.py) and [private inventory helper](../../tools/forecast_restore_inventory.py) are owner QA tools. The runner reuses the approved [READY-02 Compose settings](../../tools/run_forecast_coverage_qa.py) without changing that file. No application, model, migration, dependency or service configuration changed. The new tools are outside the deployment scope.

## Evidence and boundaries

The active checkout is `/home/mojtaba/w/micmod_ai-prod-forecast-ready`, branch `prod-forecast-ready-02`, baseline `57bf4c0033125acf43e09eb1e17848b89cf37415`, tree `1126c4f60376e978488b274024156dbaba8a88d6`. The backup ref `backup/pre-prod-forecast-ready-02-57bf4c00` matches. The accepted uncommitted READY-02 files and runner hashes are checked on the host and inside the web container. Review the [coverage contract](PROD-FORECAST-READY-02.md).

The owner supplied the PostgreSQL 19 READY-02 results, **11/11 KeepDB and 11/11 CleanDB passed**. The earlier NOT RUN entries describe the implementation agent's checks before that handoff. Preserve the prior QA evidence and the [accepted integration rehearsal](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-13). The [separate private portal gate](INT-MEJOMBA-01-PORTAL.md) remains open. This lab has no portal listener.

The completed restore used the authorized TAR file `/home/mojtaba/private/portal-prod-backup/portal__db_backup__2026_12_25__14_05_21.sql`. The agent verified the regular file and size of **2,263,142,400 bytes**. The supervisor supplied the initial TAR, toc.dat and PGDMP verification. A locally computed SHA-256 establishes a reference for this copy. Compare with any authenticated export checksum available to the owner. Never copy the archive into Git, unpack it into another full backup, or upload it. Keep the private catalog, schema, logs and every error payload local. Share only aggregate evidence and non-identifying findings.

The owner reports a second PostgreSQL Custom archive with gzip compression and the same TOC inventory. It is an alternative for future recovery only. Matching inventories establish structural correspondence. They do not prove identical row data. A future use requires its own checksum, format and compatibility validation and a fresh isolated target. The current runner remains bound to the TAR file. The Custom archive was not inspected or restored by the implementation agent.

## One owner command

Run from the approved checkout on the Docker host. The owner authorized the ten forward migrations on the verified isolated database in `pfr03caa2ab75d703`. The current command supersedes the earlier guard-only resume and separate migration confirmation for this lab.

```bash
cd /home/mojtaba/w/micmod_ai-prod-forecast-ready && python3 -B tools/run_forecast_restore.py resume --lab "$HOME/.local/state/micmod-forecast-restore/pfr03caa2ab75d703"
```

The saved TAR restore completed in 57.704 seconds with exit zero and no abort. The second foreign guard exited zero and the restored inventory is present. The runner verifies the original evidence, archive, current approved source hashes, image IDs, network, mounts and exact container IDs. It continues on the existing database without a new restore. Isolation and the 6 GiB free-space stop remain in force.

### Migration history reconciliation

The original runner completed Django checks, drift detection, the graph and `migrate --plan`. It stopped before writing `pending.json`. Its read-only executor probe used this assertion on line 11.

```python
assert not (set(executor.loader.applied_migrations) - set(executor.loader.disk_migrations))
```

The saved history and graph establish a nonempty difference. The original runner retained no traceback. Resume captures the exact failure in `history-assertion.log` and requires an `AssertionError` at that line. A different failure stops processing. Django’s history consistency and conflict checks remain active.

The restored history contains 874 rows, 872 distinct names and 862 applied graph nodes. The current graph has 872 nodes including ten pending operations. The two repeated Beat names are `0006_auto_20180210_1226` and `0008_auto_20180914_1922`. Each appears twice in the history and once in the graph. The runner checks the actual Beat schedule tables and retains both copies.

| Historical names outside the graph | Reconciliation with current migrations and physical schema |
|---|---|
| extra_data 0041 province Sepidar ID | The current 0041 adds group and location identifiers. The restored province retains its separate unique Sepidar ID. Primary and unique keys are checked. |
| extra_data 0127–0129 customer flags | Current 0126 creates the flags and 0127 merges branches. The old branch tightened assembly, item and PCB to non-null booleans. The restored columns and current model agree on non-nullability. |
| factor 0025 official factor field | The old branch used text. Current 0025 adds collecting end time and 0049 declares a 255-character field. The restored Factor column is text and its historical counterpart is varchar(255). This difference is retained outside the authorized migration scope. |
| order 0090–0093 arrival and trade fields | Current 0090 combines the quantity, shortage and trade-user changes. Current 0092 removes arrived_quantity. The restored schema has ruined_quantity, is_kasri and the trade-user foreign key, with no arrived_quantity. Current 0093 successor tables exist. |
| sepidar 0009 options | Current 0009 also changes field definitions. The local API, Device and SalesHistory columns match the recorded types. Ordering options have no independent physical column. |

The full names are pinned in the runner and written to `history-review.json`. The reader checks the saved and live catalogs, protected records, triggers, migration rows, duplicate multiplicity and target absence. The live plan must match the ten saved forward steps in order. The three field-only operations retain the SQL check. The runner applies normal Django migrations once, verifies the original history prefix and exactly ten new rows for a total of 884, then checks the nine new empty tables, calendar links, guards and original fingerprints.

The restored scheduling policy table is empty. Both audits may return a deployment failure for missing Order and Packing policies. The runner still captures both reports and verifies the before/after fingerprints. Preserve those outcomes. No policy creation or forecast calculation is part of this phase.

Offline checks compared saved schema definitions, history, graph and plan. Simulated execution covered the authorized sequence and rejection of changed history, duplicates, plan, schema, fingerprints or assertion location. The owner subsequently completed the ten approved forward migrations and preserved all 874 historical records. Both pre-seed audits returned the expected missing-policy result. See the [current guide](PROD-FORECAST-READY-06.md).

### Earlier bootstrap recovery

The owner recovered from the PostgreSQL 19 locale failure before the successful restore. The inventory helper reads `datcollate` and `datctype` from the current database row. The original preflight, `bootstrap.failed.log`, `rollback.log` and `recovery.json` preserve the evidence. The earlier conditional bootstrap retry applied only to an empty target before pg_restore began.

### Foreign schema handling

The owner’s earlier preflight stopped on external objects. The saved catalog identifies PostgreSQL 16.1, pg_dump 16.2, 192 ordinary TABLE DATA entries, one public postgres_fdw extension, one server, one mapping and one foreign table in a separate schema. The original preflight artifacts remain sensitive. Keep them private.

The runner preserves TOC order, all ordinary entries and the foreign table definition, including its 26 column-name options. It excludes the original server and mapping entries and related grants, comments and security labels. It creates the wrapper extension locally. The server declaration is processed in memory to verify the wrapper and retain only the identifier. The revised runner never renders user mapping SQL. It saves the selected list and filtered schema, then checks the list digest before passing it on standard input to pg_restore. Foreign data, unexpected server types, unsafe options and unsupported archive objects stop the command. Policy publication text in local functions is allowed. Actual replication objects remain blocked.

The private owner creates a server with the required name and a disabled endpoint at `127.0.0.1:1`, database `pfr03_disabled`, without any user mapping. The internal network and existing service isolation remain in force. After restore the owner revokes foreign relation access from PUBLIC and the reader. The catalog guard checks the wrapper, exact endpoint, zero mappings, expected foreign definitions, denied reader privileges and absence of inheritance. It runs before inventory and each audit. The foreign table is inspected only through PostgreSQL catalogs. Counts and fingerprints use ordinary and partitioned local tables. The coverage audit uses local Portal models under the restricted reader.

### Restore history and remaining stages

Steps 1–3 and the foreign guard are complete for this lab. Resume continues from the verified inventory and saved plan.

1. **Preflight.** Verify the checkout, source hashes and original file identity. Read TAR headers and the toc.dat signature, stream SHA-256 from the original, record Docker root, image IDs and actual free space. Inspect the archive with `pg_restore --format=tar --list` and `pg_restore --format=tar --schema-only --file=-` in temporary networkless containers without a database server. Use only `postgres:19`, `redis:7-alpine` and `portal-test-app:local`. No build or pull. Preserve `archive.sha256`, `preflight.json`, `restore.list`, `catalog.private` and `schema.private`. Incompatible versions, unrecognized extensions, unexpected ownership dependencies or unsafe archive objects stop the command automatically.
2. **Isolation.** Create the private project with only db, redis and idle web, an internal network, fresh PG, cache and media volumes, and no published ports. Bind the checkout read-only at `/app` and the archive read-only at `/backup.tar` on db. Shop, Sepidar, Product and SMS use loopback port 9. External database aliases are disabled, SMTP has no outbound route, and automatic scheduling is off. No worker, Beat or HTTP server runs. Check container IDs, image identities, mount sources, permissions, membership and ports. Create the private PostgreSQL roles in the empty database. `pfr03_owner` owns the target. `pfr03_reader` has SELECT through default privileges, no administrative rights and database-specific read-only defaults. Confirm empty `pfr03_private` and extension availability automatically. Save `identity.json`, `bootstrap.log` and `initial-empty.log`.
3. **Restore.** Recheck the archive checksum and empty target. Restore directly from the original mount. The effective `pg_restore` options are

```text
--host=127.0.0.1 --port=5432 --username=pfr03_owner --dbname=pfr03_private
--format=tar --no-password --exit-on-error --single-transaction
--use-list=/dev/stdin --no-owner --no-acl --no-tablespaces /backup.tar
```

Ownership and SQL grant suppression applies to PostgreSQL objects only. Application users, groups and permission mappings restore normally. Preserve `restore.log`, `restore.json`, `foreign-guard.log`, exit status and the unchanged original hash. Check warnings locally.

4. **Verify and plan.** After a successful restore the runner records `restored.json` with identity, version, schema, installed history, extensions, trigger definitions, policies, forecasts, representative counts and fingerprints. The integrated graph requires nine history guards, two registry guards, four calendar-data guards, two link guards, five allocation capture triggers and one allocation ledger guard. The original source SHA-256 and pre-migration inventory are the recovery reference.

Review `check.log`, `drift.log`, `graph.log`, `plan.log`, `pending.json`, any isolated SQL files and the plan SHA-256. The runner checks for model drift, history conflicts, unknown applied migrations and reverse steps. The only recognized forward steps come from the earlier ten-migration set covering Order 0147–0151, Workflow 0014–0016, micmod_base 0111 and transportation 0017. Field-only SQL for the three corrective migrations must contain only comments and optional transaction boundaries. An unexpected plan stops for review.

5. **Result.** The current resume command applies only the authorized ten steps on the named lab after successful reconciliation. A different plan stops automatically. Both audits follow verification of the upgrade.

### Free-space control

The supervisor authorized proceeding with currently available disk space. This supersedes the earlier estimate requirement. The size of the archive does not predict physical growth. The runner checks the actual free bytes on the Docker data root and evidence filesystem and uses the lower value. It polls every two seconds during the restore, inventory scans, any later authorized migration and the audits. At or below **6 GiB free** it stops the isolated project and preserves the volumes and logs. The stop is best effort. PostgreSQL's 1 GiB `max_wal_size` is a soft checkpoint target. The runner records observed minimum free bytes for each monitored operation.

## Authorized migration execution

The owner’s authorization covers only the named lab and the exact ten forward migrations. The previous manual confirmation sequence is superseded for this lab. The runner checks the actual executor plan again and uses normal Django `migrate --noinput` only for an authorized nonempty plan. Verify `migration.json`, `migration.log`, `post-check.log`, `post-graph.log` and `upgraded.json`. Require an empty remaining plan, preserved trigger definitions and original records, and only the authorized migration delta. The comparison projects original columns, including a protected ordered prefix for migrations, permissions and content types that Django may append. No fake migrations, repairs, data edits, reseeds or reverse migrations.

## Read-only forecast audit

The actual commands inside web use `python -B manage.py audit_workflow_scheduling` and `python -B manage.py audit_workflow_scheduling --order-coverage`. The reader is checked before each call. Its role and connection default to read-only, with no table writes or schema creation. The opt-in audit opens its own repeatable-read read-only transaction. Both results are captured even when the deployment audit reports a policy failure. Inspect `default-audit.log`, `order-coverage.log`, their JSON exit and duration files, reader checks and database statistics before and after each command. PostgreSQL statistics are cumulative and may lag. They provide a rough I/O profile, not an exact query count.

Compare `before-audit.json` and `after-audit.json`. Require matching counts, ordered SHA-256 fingerprints, triggers, migration history, schema and extensions. The inventory hashes each projected row inside PostgreSQL then streams only digest bytes ordered by primary key. Check workflow/receipt evidence, allocations, payments, GIO, Packing, queue, policies and user permissions. Review the aggregate calendar maps, active ranges, override counts, timings, pinned versions and queue partitions. Reconcile all [READY-02 denominators](PROD-FORECAST-READY-02.md#counting-rules). Distinguish stale evidence from unverifiable freshness. No forecast calculation is part of this phase.

## Stop and recovery

For a normal stop after inspection set `LAB` to the exact printed lab path and use

```bash
python3 -B tools/run_forecast_restore.py stop --lab "$LAB"
```

Confirm the exact project token. During a restore interruption use Ctrl+C in the monitored runner or the exact scoped emergency stop command printed after isolation. Preserve the original archive, evidence and all volumes. If the runner cannot verify identity, review the recorded container IDs and project labels before stopping only those containers. The named bootstrap retry applies only before any restore attempt. An unsuccessful restore, interrupted migration, storage stop, drift or unverified privilege is a blocker. Do not retry on the same target. Recheck the original checksum and obtain a fresh project and separately approved recovery path. No removal or reset of other environments is permitted.

## Manual acceptance

No new UI and no web listener in this lab.

1. Verify the printed lab path and the original `restore.json` exit zero. Inspect the latest `foreign-guard-resume-*.log` and its JSON result for session clearance, successful stub verification and zero mappings. If a session persists, retain the evidence and allow the connection to finish before retrying the same resume command. Never query the foreign table.
2. Check `history-assertion.log`, `history-review.json`, `history-schema.log`, `pending.json` and `plan.log`. Require the ten expected steps. Check `migration.json` for exit zero, `upgraded.json` for 884 history rows and `post-graph.log` for an empty remaining plan. Inspect both audit logs and matching before/after fingerprints.
3. The owner must record the command outcome, exit codes, identity, free-space minimum, reconciliations, policy exceptions and before/after fingerprints. Unexpected writes, unexplained differences or missing evidence fail this gate. An empty migration plan with successful audits still requires owner review of coverage and exceptions.

Existing portal regressions remain deferred to the authorized separate private portal. Verify the proposed base `http://127.0.0.1:19081` there before browsing. Use a permitted sample, an active user with `workflow.view_workflowforecast`, `order.view_order` and document scope, plus a restricted account.

1. Open `http://127.0.0.1:19081/order/scheduling-center/?kind=order&milestone=complete_receipt&lifecycle=open&lang=en`. Filter by Document/item and use Apply filters. In Choose table and Excel columns add Calculated, Declared, Source and Forecast/policy revision. Compare effective, actual, status, variance and refresh cells with saved evidence. Check Refresh pending and Unknown / review, then Reset and Cancelled. Queued and incomplete planned dates remain unavailable. Cancelled review displays its warning.
2. Use View in History or open `http://127.0.0.1:19081/workflow/scheduling/history/order/<id>/?milestone=complete_receipt&lang=en`. Expand Calculation queue and select each allocation milestone with Show history. Compare revision, policy, timestamps, status, source, variance and reason. Reload a prior revision.
3. At `http://127.0.0.1:19081/order/view/safe/<id>/` inspect Order scheduling, current stage, age, milestone cards, quantities, variance and queue badge. Repeat centre and history in Persian RTL at 375 px and English LTR at 1440 px. Check alignment, readable dates and scrolling. A restricted user must receive denial or see no document. Record observations separately and verify zero report-triggered operational changes. No manual result has been recorded here.

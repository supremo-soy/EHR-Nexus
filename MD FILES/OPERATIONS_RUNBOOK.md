# EHR Nexus operations runbook

For the current local-only Phase 7 workflow, use [PHASE_7_LOCAL_OPERATIONS.md](PHASE_7_LOCAL_OPERATIONS.md). Hosting is deferred. The collector and disabled schedule plan are delivered but not activated; historical deployment procedures below do not imply deployment occurred.

Use isolated staging first. These are operator procedures, not evidence that live deployment/migration occurred. Replace paths/projects with reviewed values; keep patient exports, encrypted bundles and keys outside the checkout.

## Runtime and rollout

Use Python 3.12/Node 24.15, Python lock files and `npm ci`. Both Python services need the adjacent `clinical_core`. API, AI and calculation worker are separate processes; `START_NEXUS.bat` starts four development services including the web client. Start optional `python backend-api/report_worker.py` separately when materialization is enabled.

Production uses `compose.production.yml`; `docker-compose.yml` is development only. Set explicit HTTPS `ALLOWED_ORIGINS`, public `VITE_FIREBASE_*` configuration and external absolute `FIREBASE_SERVICE_ACCOUNT_KEY_PATH`/`INTERNAL_AI_SECRET_FILE` paths. The shared internal secret must contain at least 32 random characters. Make mounted files readable to UID 10001 without public access. Prefer workload identity/ADC on managed hosts; provided Compose mounts explicit runtime secrets. Verify upload-volume ownership and persistence.

Only the frontend proxy exposes loopback port 8080; configure an external HTTPS ingress. Redis, gateway, worker and AI have no production host ports. Verify TLS/firewalls/IAM/rules with the deployment owner: client Firestore rules do not restrict Admin SDK access.

1. Build all three images on a Docker host, run CI image/import/nginx checks and inspect contents for credentials, `.env`, uploads and datasets. Hosted CI and images are not locally verified.
2. Deploy reviewed Firestore rules/indexes to staging. Wait for indexes and execute actual directory/task/dashboard/audit queries; the emulator does not enforce production composite indexes.
3. Start with optimization flags false. Probe `/api/v1/health` and `/api/v1/ready`. Readiness checks Firestore, worker heartbeat younger than 150 seconds, Redis and writable upload storage; enabled reports require publication younger than five minutes. Docker health is liveness; configure external readiness probes separately.
4. Complete reviewed migration below, then enable `DIRECTORY_INDEXED=true` and verify active/archive/gender/prefix/cursor behavior.
5. Enable `DASHBOARD_MATERIALIZED=true` for gateway and reports service. Require initial publication/readiness, compare actor/clinic counts and Manila date to known source fixtures, test pending-refresh labels and expired-report failures. Measure background cost and capacity.
6. Test complete role workflows, disabled/demoted accounts, worker restart, retries, duplicate completion, file downloads and audit outages. Complete clinical/usability/recovery acceptance before directing real users to the release.

Environment edits require process/container recreation. Keep a verified previous release/configuration for rollback; rollback does not undo migrations. Check schema compatibility before rollback, and restore into an isolated target only.

## Worker startup: missing indexes

`worker_cycle_failed ... cause=missing_index` means the configured project has not enabled the two `tasks` composite indexes: `status ASC, availableAt ASC` and `status ASC, leaseUntil ASC`, collection scope. Both are declared in `firestore.indexes.json`; local declaration and emulator success do not create deployed indexes. Create them in Firebase Console for the exact configured project and wait for Enabled. Alternatively, an authorized deployment operator can deploy the reviewed index configuration using Firebase CLI with an explicit project. This runbook does not automatically deploy anything.

After index readiness, restart the worker from `backend-api` with `.\venv\Scripts\python.exe worker.py`. Avoid launching a second complete stack while existing web/API services run. The worker uses keyword field filters, reports safe error type/stage/cause, backs off 30 seconds on failure, suppresses identical repeated errors and logs recovery. Its heartbeat advances only after a successful cycle; persistent queue failures eventually make readiness fail instead of appearing healthy.

## Reviewed metadata migration

Prepare an authorized collection-oriented JSON export: `{ "patients": { "id": { ... } }, "tasks": { ... }, "auditLogs": { ... } }`. Recovery bundles use a different typed format and are not migration inputs. Restrict export/proposal access and retention. Complete Phase 2 canonical/identity/laboratory review first.

```powershell
python backend-api/scripts/phase5_migration.py C:/restricted/export.json --output C:/restricted/proposal.json
python backend-api/scripts/apply_phase2_migration.py C:/restricted/proposal.json --project reviewed-staging-project
```

The second command is review-only without `--apply-reviewed`. Inspect inventory, proposed fields, actor mappings, ambiguous dates and legacy-job failures. Do not guess timezone or identity. Verify counts/references and approve the proposal. Application compares each source hash; changed records conflict instead of being overwritten. Re-export/re-review conflicts. Some records may already commit before a later conflict; retain the same reviewed plan for safe resumption.

Take and verify an encrypted backup, quiesce API writes (`MAINTENANCE_MODE=true` and recreate gateway), stop workers/projector, drain requests and prevent every external SDK/admin writer. `--quiesced` is an operator assertion, not an automatic global lock. With no conflicts and deployed indexes ready:

```powershell
python backend-api/scripts/apply_phase2_migration.py C:/restricted/proposal.json --project reviewed-staging-project --apply-reviewed --activate-directory --quiesced
```

Activation verifies all patient directory fields before its version-3 marker/audit. Hold maintenance throughout this scan and activation. Recheck counts, patient/encounter/file links, statuses and indexed queries; then restart workers, remove maintenance and enable indexed reads. Do not use historical seed/delete scripts for recovery.

## Encrypted backup and isolated restore

Bundles contain Firestore documents/subcollections and regular files in the flat local upload directory. Supported typed values include timestamp nanoseconds/references/bytes/geopoints. Attachment hashes and canonical patient/encounter links are checked. Firebase Authentication, IAM, rules/indexes, secrets and external object stores require separate backup/reconciliation. Historical unresolved references require review beyond this canonical validator.

Assign backup scheduling, retention/access and separate key custody to an owner. The CLI needs explicit Firebase credentials/ADC in its operator shell; it does not load deployment `.env`. After stopping all writers/workers and verifying the source project:

```powershell
python backend-api/scripts/recovery.py keygen --key-file C:/restricted-keys/recovery.key
python backend-api/scripts/recovery.py backup --key-file C:/restricted-keys/recovery.key --bundle C:/restricted-backups/clinic-2026-10-09.enc --uploads C:/restricted-uploads --project reviewed-source-project --quiesced
python backend-api/scripts/recovery.py verify --key-file C:/restricted-keys/recovery.key --bundle C:/restricted-backups/clinic-2026-10-09.enc
```

Use the actual deployment upload-volume path. Keygen refuses overwrite; generate keys according to an approved policy. AES-GCM authenticates encryption; verification checks file sizes/hashes before ending maintenance. Restrict Windows ACLs separately: POSIX 0600 is not a Windows ACL policy. Keep keys separate and rehearse retrieval. Snapshot/bundle buffering is in memory; measure size and use managed Firestore backup plus attachment manifests at larger scale.

Restore only to a designated **empty isolated** staging project and empty uploads directory, with credentials for that target:

```powershell
$env:RECOVERY_STAGING_PROJECT='reviewed-recovery-staging'
python backend-api/scripts/recovery.py restore --key-file C:/restricted-keys/recovery.key --bundle C:/restricted-backups/clinic-2026-10-09.enc --uploads C:/restricted-restore --project reviewed-recovery-staging --quiesced --apply-reviewed
```

Integrity/path/reference/emptiness checks precede writes. Restore creates attachments and batches 300 documents; the complete operation is not atomic. After any write failure, keep the target isolated, discard/recreate that recovery target using the approved operator procedure, and rerun into a fresh empty target. Never publish partial recovery or merge it into a live database.

Compare typed document counts/values, nested signed-note addenda, attachment bytes/hashes and references. Restore rules/indexes separately; reconcile expired tasks/leases and regenerate reports. Verify Auth/account links and configuration independently. Exercise role authorization, clinical reads and downloads with synthetic accounts before reopening. Record snapshot time, restore start/end, measured RPO/RTO and sign-off. Agree recovery objectives with clinic owners: emulator equality does not establish production recovery time. Scheduling/retention/paging are not installed by these source changes.

## Monitoring and incidents

Logs emit endpoint/status/duration/request ID and instrumented query-document counts. These are not billing totals: direct/batched reads, projections and aggregates need platform metrics. Avoid body/token/query-URL logs in external proxies/providers. Active administrators can read `/api/v1/admin/operations` for readiness, aggregate pending/older-than-60-seconds/expired-lease/recent-failure task counts and upload free-space percentage, without task payloads. Connect an external monitor and paging receiver before release.

| Initial threshold to review with operators | Response |
| --- | --- |
| Readiness 503 for two minutes or stale worker/report | Check dependency/worker/projector, credentials and volume access; preserve visible unavailable state. |
| Any required audit failure | Resource commit is aborted; verify audit IAM/database and authoritative state before retry. |
| HTTP 5xx above 1% for five minutes | Correlate endpoint/request IDs; inspect dependencies and consider maintenance/rollback. |
| Directory p95 above one second/unexpected read growth | Check actual indexed queries, index readiness and scope. This is a proposed staging target, not a verified SLA. |
| Queued work older than 60 seconds, expired leases or recent task failure | Inspect worker/AI, deadline/backoff and capacity; scale only within measured resource limits. |
| Upload free space below 15% | Restore capacity/retention; verify backup before operator deletion. |

Capture incident time, release/configuration, request IDs and aggregate symptoms with restricted evidence access. Stop writes/workers if consistency is uncertain. Keep clinical payloads out of general logs/tickets. Reconcile authoritative commits/idempotency before retries. Reconcile Firebase Auth/Firestore explicitly after account-compensation failure; never infer identity from email. Recover into isolation, validate, and obtain deployment-owner reopening authorization. Record affected scope/root cause and add a meaningful regression. Alert receivers/thresholds, IAM and clinical release remain operator acceptance tasks.


## Admin readiness follow-up - 16 October 2026

The admin operations endpoint previously returned 503 for every service when any queue aggregate failed. Real read-only probes reproduced missing composite indexes for `tasks(status, created_at)` and `tasks(status, updated_at)`. The declared indexes were submitted successfully to `ehr-nexus-14c3b`; asynchronous index construction must finish before the affected queries work. No patient records or rules were changed by that deployment.

Queue aggregates now fail independently: unavailable counts are null, `queueErrors` contains sanitized per-metric causes, and confirmed service checks remain visible. Disk telemetry failure marks upload storage unhealthy without hiding unrelated checks. The dashboard labels incomplete queue telemetry as Partial results and never substitutes zero or claims all checks passed. Authentication and Administrator-only authorization remain unchanged. Local verification: 49 backend regressions, 13 admin frontend tests, and the production build passed. The existing large-bundle warning remains.

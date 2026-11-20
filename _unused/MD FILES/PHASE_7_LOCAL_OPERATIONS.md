# Phase 7 local operations and recovery

Hosting setup and deployment are excluded at the user's request. This phase supplies local configuration checks, a monitor with administrator incident handling, verified encrypted backup jobs, a disabled Windows backup schedule plan, guarded backup retention and isolated restore checks. It does not provision servers, register scheduled tasks, start services, export real records or enable live payments.

## Local monitoring

The administrator overview now has **Local operations & recovery**. It reports monitor freshness, the last verified backup and active incidents. An acknowledgement records that an administrator has seen an incident; it leaves the incident active until a later collector check confirms recovery. Recurrence starts another incident and clears the old acknowledgement. Missing queue metrics cannot silently resolve an existing backlog or low-space warning. Old collector results cannot replace a newer observation.

The explicit monitor process checks database access, worker and payment-maintenance heartbeats, enabled report freshness, the rate limiter, upload permissions/free space, AI health, queue delays/leases/failures and verified-backup age. Heartbeats dated in the future cannot report a worker as ready. Thresholds live in `backend-api/config/operations.local.json`: checks every 60 seconds, stale after 180 seconds, backup warning after 24 hours, low-space warning below 10%, and review after three recent failed jobs. These are configurable operating thresholds, not measured service guarantees.

Incidents and transitions are stored in `operational_alerts` and `operational_events`. API access is administrator-only; acknowledgement uses a revision and an audit event. Direct client reads/writes remain denied. This is local administrator-inbox delivery, not email/SMS/paging. If the database or collector fails, a small local `monitor.json` records collector unavailability without exception messages, credentials, URLs or clinical data. A stale inbox explicitly says health is unconfirmed.

Run these commands from `D:\EHR NEXUS`, with reviewed operator configuration. Substitute your actual project and restricted state paths; no secret value belongs on the command line:

```powershell
backend-api/venv/Scripts/python.exe backend-api/scripts/check_local_operations.py --env-file backend-api/.env
backend-api/venv/Scripts/python.exe backend-api/operations_worker.py --project YOUR_PROJECT --env-file backend-api/.env --state-dir C:/EHR-Operations/state --backup-receipt C:/EHR-Operations/backups/latest.json --once
```

The preflight reads configuration and optional mounted secret files, reports check names/booleans, and does not initialize Firebase or make network requests. It checks local environment separation, boolean/query flags, credential shape, upload directory, AI origin/internal authentication, payment mode and required rules/index/lock/model-version artifacts. It does not prove credential validity, deployed indexes or clinical model approval. Omitting `--once` runs the monitor loop; keep one collector for the selected local environment. The source change does not automatically launch it.

## Verified backups and local scheduling

Backups contain typed Firestore records, nested signed-note addenda and flat uploaded files. AES-GCM encryption, attachment checksums and reference validation remain in place. The new job writes a temporary encrypted file, flushes it, replaces the final file, reads it back for verification, then publishes per-bundle and `latest.json` receipts. A failed new backup does not prune or replace earlier encrypted backups. Separate directories are required for uploads, backups and the encryption key; mixed-project backup directories are refused.

Local bundles and expanded containers are limited to 256 MiB, with entry-count and duplicate/unlisted-entry checks. This is an in-memory local tool. Larger datasets require another reviewed backup mechanism; increasing the cap is not evidence of capacity. A backup on the same physical drive does not protect against loss of that drive. Keep a verified encrypted copy on an approved separate/offline device and hold the key separately. Windows ACLs must be checked by the operator; POSIX mode bits alone do not establish Windows access control.

The job requires an explicit project match, `MAINTENANCE_MODE=true`, no recent calculation/payment worker heartbeats, `--quiesced`, and a fresh one-use maintenance ticket. Stop the API's writers, calculation/payment workers, report projector and every external SDK writer first; hold that window through successful backup verification. The CLI cannot prove that an unrelated writer was stopped. Changing a flag in the job's shell does not stop an already-running API.

A restricted maintenance ticket has this shape; use a new filename each window and UTC instants no more than 30 minutes apart:

```json
{
  "project": "YOUR_PROJECT",
  "issuedAt": "2026-10-17T14:00:00+00:00",
  "expiresAt": "2026-10-17T14:20:00+00:00",
  "allWritersStopped": true,
  "apiMaintenanceConfirmed": true
}
```

These example dates must be replaced at the actual approved window. The ticket is consumed before capture and cannot be replayed. A missed or failed scheduled invocation needs another reviewed maintenance window; it must not copy a busy database merely because the clock reached backup time.

```powershell
backend-api/venv/Scripts/python.exe backend-api/scripts/local_backup_job.py --project YOUR_PROJECT --env-file C:/EHR-Operations/maintenance.env --key-file C:/EHR-Keys/recovery.key --uploads D:/EHR-Uploads --destination C:/EHR-Operations/backups --maintenance-ticket C:/EHR-Operations/windows/window-001.json --quiesced
```

Create the key separately with the existing `recovery.py keygen` command and approved key custody. The backup job never includes Firebase Auth credentials, service credentials or private keys in receipts. Rules, indexes, dependency locks and model-card fingerprints are included in the encrypted recovery context so restoration can detect a release/configuration mismatch.

`scripts/plan_local_backup_schedule.py` generates a Windows Task Scheduler XML plan without registering it. Its input JSON has exactly `project`, `keyFile`, `uploads`, `destination`, `envFile` and `maintenanceTicket`; all file/directory values must be absolute paths. It uses the virtualenv Python executable directly, quotes arguments, disables overlapping instances, has a two-hour execution limit, and defaults both the trigger and task to disabled. It stores no login password and expects an operator-selected account. The job still requires a fresh maintenance ticket at each invocation.

```powershell
backend-api/venv/Scripts/python.exe backend-api/scripts/plan_local_backup_schedule.py --config C:/EHR-Operations/backup-task.json --start 2026-10-17T23:00:00 --output C:/EHR-Operations/backup-task.xml
```

Choose the date/time for the approved clinic maintenance window. Importing, assigning the account, checking ACLs and enabling this plan are separate local activation steps. No task was registered or enabled here. Synthetic XML was accepted by Windows Task Scheduler's local task-definition API without registration. An initial UTF-8 declaration was incompatible with its in-memory XML interface; the plan now uses UTF-16 and passed that validation.

## Backup retention

Retention affects only this tool's verified encrypted backup copies and matching receipts. It does not delete clinical records, audit events, payment history or uploads. The default preview considers copies older than 30 days while retaining at least the two newest verified copies. Unrecognized, corrupt, changed or symlinked files are not deletion candidates. Review the clinic's approved backup-retention policy before applying a plan.

```powershell
backend-api/venv/Scripts/python.exe backend-api/scripts/local_backup_retention.py --destination C:/EHR-Operations/backups --plan C:/EHR-Operations/retention-plan.json
backend-api/venv/Scripts/python.exe backend-api/scripts/local_backup_retention.py --destination C:/EHR-Operations/backups --plan C:/EHR-Operations/retention-plan.json --apply-reviewed
```

The second command rechecks the exact candidates and hashes before removing flat owned files. If the directory or contents changed, produce another preview. Retention is not automatically applied by the backup job or generated schedule.

## Isolated restore and readback

Restore into an empty designated demo/staging project and an empty real upload directory. A non-demo source project cannot restore over itself; symlinked upload targets are refused. Keep the target isolated and all writers/payment workers disabled until review. Restore is batched, not globally atomic; a failed partial restore must not be reopened or merged into a live database.

The recovery CLI now reads back every typed document and attachment after restoration. It compares signed history/addenda, file counts/bytes and captured configuration fingerprints. `--verify-auth` separately reads the target Firebase Auth UID directory and checks restored user/patient links; it does not recreate accounts, passwords or factors. Those require separately protected Auth recovery. IAM, deployed rules/index readiness, authorized domains and external stores are also separate checks.

```powershell
backend-api/venv/Scripts/python.exe backend-api/scripts/recovery.py restore --key-file C:/EHR-Keys/recovery.key --bundle C:/EHR-Operations/backups/SELECTED.enc --uploads C:/EHR-Operations/restore-uploads --project YOUR_ISOLATED_TARGET --quiesced --apply-reviewed --verify-auth
backend-api/venv/Scripts/python.exe backend-api/scripts/recovery.py verify-restored --key-file C:/EHR-Keys/recovery.key --bundle C:/EHR-Operations/backups/SELECTED.enc --uploads C:/EHR-Operations/restore-uploads --project YOUR_ISOLATED_TARGET --quiesced --verify-auth
```

Designate the isolated non-demo target with `RECOVERY_STAGING_PROJECT` as described in the existing runbook. Exit 1 means failed integrity/operation; exit 2 means data integrity passed but identity/configuration checks remain incomplete; exit 0 means these local mechanical checks completed. None certifies a production recovery objective. Legacy bundles without configuration fingerprints remain verifiable but cannot pass the new complete-local-check gate automatically.

Before reopening, test staff/patient authorization and owned versus foreign downloads, reconcile Auth and signed-record links, review rules/indexes, handle stale leases and reconcile provider sessions/refunds. Keep the original environment stopped and payment workers disabled until duplicate-execution risk has been reviewed. Reopening is an operator/clinic decision, not an automatic restore action.

## Local incidents and continuity

| Trigger | Operator action |
| --- | --- |
| Missing database or stale collector | Treat health as unknown. Check the local state file and credential/network status; preserve pending work and do not invent empty records. |
| Missing worker / backlog / expired lease | Stop duplicate processes, inspect stage/type diagnostics, restore the dependency and restart one worker. Durable leases reject stale results. |
| AI unavailable | Continue doctor-entered documentation; leave optional AI unavailable. Do not represent an unavailable calculation as a normal result. |
| Provider unavailable / uncertain payment | Keep the saved attempt or refund ID. Resume authenticated reconciliation when available; never create a second charge/refund to hide uncertainty. |
| Upload storage full | Stop new uploads, preserve existing files, verify the last backup and free space through reviewed retention. Do not delete patient files as cleanup. |
| Failed backup / overdue receipt | Preserve older verified bundles. Confirm key access, storage capacity and a new stopped-writer window; rerun and verify. |
| Bad local release | Stop writers, retain current records and use a reviewed compatible previous source/configuration. Do not revert clinical or financial state by deleting new records. |

Keep minimal clinic-approved downtime notes under restricted access, record pending appointments/payment references without marking them paid, and reconcile them after recovery. The secretary records administrative work; the doctor reviews clinical entries. The administrator owns technical escalation. No external message was sent and no external alert receiver was configured.

## Acceptance boundary

The local fault checks cover dependency failure metadata, backlog/lease alerts, interrupted writes/storage-full simulation, backup retention safeguards, restored signed records and attachments, UID/configuration mismatches, alert recurrence and stale-result rejection. Existing worker child-deadline and real lease-recovery tests exercise termination/restart boundaries. Simulated outages are not a claim that the running clinic services were killed or a physical disk filled.

Current counts and evidence are recorded in [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Hosting, deployed staging/CI, external notification delivery and full infrastructure failure tests are deferred. Local schedule/monitor activation, Windows ACL and separate-device/key checks, clinic-approved retention and recovery targets, actual Auth recovery and a production-sized restore rehearsal still require operator evidence. RPO of 24 hours and RTO of four hours remain planning targets with `clinicApproved: false`.

# Consolidated reliability Phase 4: integrated verification and rollout

Date: 25 October 2026. This closes the local automated verification work for the
seven confirmed failures in the four-phase reliability plan. It is separate from
the older ten-phase quality and security roadmaps. Hosting remains deferred.

## Repeatable local gate

From the repository root in PowerShell:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/check_reliability_rollout.py
```

The command runs the named acceptance scenarios, full backend suite, full web
suite, production web build, affected web lint checks and Android JVM tests.
It uses installed dependencies and the existing local Node, JDK and Android
caches; it does not install or update dependencies. Android uses the offline
Gradle wrapper and its normal source-sensitive up-to-date checks.

Each run creates a new `.cache/reliability-phase4/<UTC timestamp>/` folder.
`report.json` records stage outcomes, counts, durations, logs, source hashes and
explicitly outstanding external acceptance. `scenarios-results.json` records
the outcome of each named scenario and test. Backend bootstrap uses the existing
in-memory Flask fixture with local environment-file loading suppressed; process
credentials, environment-file pointers and SMTP/provider settings are not
inherited. Payment resources are mocked; files and restore targets are temporary.

A missing dependency, failed test, skipped required scenario, incomplete stage,
missing test results, timeout or source change during the run cannot pass the
gate. Independent stages still run after a failure so the report shows the full
result. An interrupted run retains its partial report. A local pass never sets
`rolloutComplete=true` or asserts production or clinical readiness.

## Acceptance coverage

| Original failure | Acceptance evidence |
| --- | --- |
| Notification recipient failure blocks verified payment | Payment persists once during delivery failure; retry preserves read state; overflow excludes inactive/other-clinic recipients |
| Unresolved refunds occupy every poll slot | Twenty unknown outcomes are deferred while a later provider-backed refund settles without a second provider submission |
| Manual replacement retains obsolete generated source | A source addendum followed by a manually reviewed replacement clears only active source binding, preserves its audit and requires fresh approval |
| Missing original prevents a consistent backup | Recovery and replacement release produce a verifiable encrypted artifact with an explicit historical gap; isolated restore stays incomplete |
| Retained upload prefix hides unused files | Continuation reaches eligible bytes past retained metadata and survives deletion of its anchor |
| Merge removes historical records from dashboard totals | A real version-guarded merge preserves direct and projected metrics and patient history while stored encounter references remain unchanged |
| Closed history disables large worklists | More than 1,000 records remain traversable with bounded pages, status filters, actor binding and authorization |

Connected tests also cover payment replay, delivery recovery and refund progress
on the same records; generated-to-manual replacement followed by missing-file
recovery, release, backup and isolated restore; and attachment between cleanup
selection and the transactional deletion claim. The last case must skip the
newly linked candidate and preserve its bytes while deleting an unrelated unused
candidate. Four-role request reads and unrelated-patient denials are exercised
through real Flask endpoints in the synthetic fixture.

Web checks cover on-demand pagination, empty continuation pages, cursor reset
after filters, account changes and later-page errors. Android checks ensure
empty pages do not end traversal and repeated cursors cannot produce a successful
partial clinical list. The native history screen fetches full notes before
opening them for editing.

## Compatibility and indexes

- Restart the API before using the new web or Android callers. Cursor responses
  are objects; legacy non-cursor list calls keep their bounded array contracts.
  Do not remove `LEGACY_QUERY_LIMIT` to work around an old caller.
- Request and consultation-history page controls load on demand. Other complete
  context callers stop explicitly above 10,000 records or 200 pages; they do not
  silently treat one page as all records. Cursor ordering is stable record ID,
  not a promise of newest-first global ordering. Refresh to see inserts behind
  a current position.
- The phase 1-3 queries use existing automatic single-field indexes, including
  document ID, `nextAttemptAt`, `mergedInto`, patient/doctor equality and the
  global staff request status filter. The local index definition has no disabled
  single-field overrides. Existing refund polling indexes remain required.
  These phases add no new composite index. Actual deployed index readiness has
  not been inferred from this source review or synthetic query fixtures.
- Deploy the updated backup and restore tools together. Healthy older version-5
  bundles remain supported; declared incomplete history needs the updated
  completeness checks. Exit code 2 is an incomplete-history result, not a complete
  recovery or an instruction to discard the original metadata.

## Local startup and role acceptance

No EHR listener was found on local ports 5000, 5001, 5173 or 4040 during this
phase's rollout inspection. No running service was stopped or claimed restarted.
The gate does not launch services, send mail, create charges/refunds or apply
cloud migrations.

1. Preserve the verified source revision and the gate report. For an existing
   installation, schedule a maintenance window and preserve a verified complete
   backup using the established stopped-writer procedure. An incomplete-history
   artifact does not replace the required complete backup.
2. Start `START_NEXUS.bat` using the existing local configuration. On an already
   running installation, close only its identified EHR terminals before starting
   the replacement processes. Do not open duplicate calculation/payment workers.
   The launcher also starts the configured sandbox ngrok callback tunnel.
3. If `DASHBOARD_MATERIALIZED=true`, separately run the report worker and wait for
   a successful publication before accepting dashboard values:

   ```powershell
   .\backend-api\venv\Scripts\python.exe backend-api/report_worker.py
   ```

   The calculation/payment worker does not replace this projector. If the flag
   is false, dashboards use direct reads and this separate worker is unnecessary.
4. Confirm API readiness at `http://127.0.0.1:5000/api/v1/ready`, AI health at
   `http://127.0.0.1:5001/health`, and the frontend at `http://localhost:5173`.
   A ready response is a service check, not evidence of payment settlement or
   clinical accuracy. Confirm worker heartbeat and payment-delivery progress in
   the administrator's operational views.
5. Refresh the web client and install a rebuilt Android app. In each supported
   role, use designated test records to verify access, request visibility and
   pagination. Doctor approval must bind the exact replacement PDF; the patient
   must see the released replacement without internal drafts or signature data.
6. Provider sandbox acceptance remains a separate controlled check: confirm the
   test webhook endpoint and verified ledger outcome. Returning from hosted
   checkout alone does not confirm payment. No live-money operation is part of
   this rollout.

Record operator, timestamp, environment, source/report reference and outcome for
service startup, each role, provider sandbox and a physical Android device.
Unperformed checks stay pending. Do not mark `rolloutComplete` from test counts.

## Existing records requiring review

The synthetic gate does not inventory or repair a live database. There is no
claim that a real installation has zero unresolved entries. Review these
existing operational conditions separately:

| Condition | Supported response |
| --- | --- |
| `creating`/`unconfirmed` refund without provider ID, or `reconciliationRequired=true` | Check provider evidence and use the existing explicit reconciliation flow. Keep its fund reservation until resolved; never automatically resend an uncertain submission. |
| Failed notification delivery job | Keep the existing calculation/payment worker running; investigate its delivery retry log and recipient access. Do not replay or recreate a payment to fix a bell notice. |
| Unreleased request with missing/changed prepared file | Use **More > Recover unavailable document**, providing reason/current revision, then prepare a replacement and obtain fresh clinical approval. Released requests remain closed. |
| Declared historical attachment gap | Retain the upload metadata and private recovery audit. Keep `attachmentsComplete=false` until exact original bytes are recovered; a replacement PDF is not those original bytes. |
| Unexplained historical loss, missing expiry or untracked legacy file | Use reviewed integrity reconciliation; do not infer permission to delete or forge a historical-integrity declaration. The existing offline `phase3_integrity.py` tool can inspect a separately authorized export and file manifest. |
| Meaningful conflicting clinical facts in a proposed merge | A doctor must reconcile facts through versioned edits; reload both records and have the administrator review the merge again. Do not rewrite signed historical records. |
| Old cursor or changed role/aliases/filter | Refresh from page one. Do not replay an old page decision with a silently substituted fresh revision. |

The encrypted source export, attachment manifests, provider evidence and review
IDs belong in authorized private operational storage, not committed reports.
The gate's JSON contains synthetic outcomes and source fingerprints only.

## Rollback boundaries

Stop a rollout if a required stage fails, role access changes unexpectedly, a
replacement can bypass approval, payments/refunds duplicate, or a report labels
incomplete history as complete. Preserve the failed stage log and report.

Prefer a reviewed forward fix. Reverting to pre-repair financial/document code
can restore the original seven failures. Do not delete outbox jobs, payment
ledgers, refund reservations, recovery audits, historical declarations or merge
references to make older code appear healthy. If a code rollback is necessary,
review compatible API/client and backup-tool versions together, rerun the gate,
and retain authoritative records. Database restore uses the existing isolated,
explicitly reviewed target procedure, never an overwrite of the live project.


Phase 4 local verification passed: 755 backend tests, 706 web tests, 32 Android JVM tests and all 13 targeted acceptance tests across 12 named scenarios. The production web build passed; affected ESLint checks had zero errors and two existing effect-state warnings. The gate recorded sourceUnchangedDuringChecks=true and automatedChecksPassed=true. Evidence: `.cache/reliability-phase4/20261025T081929052746Z/report.json` and sibling stage logs/results. These are local synthetic results; rolloutComplete remains false because actual service startup, provider sandbox callbacks, deployed index readiness, physical-device and clinician acceptance were not performed by this run.

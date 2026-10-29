# Phase 5: database operations and release checks

> Historical implementation evidence. For the current four-role scope, contracts, engine/payment limits, and release acceptance, see [QUALITY_CONTRACTS_AND_PERMISSIONS.md](QUALITY_CONTRACTS_AND_PERMISSIONS.md) and [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Historical test counts and pending items below are not current release status.

Source implementation and local verification, 9 October 2026. No live clinical data, deployed rules, migrations or production services were changed. See [the operations runbook](OPERATIONS_RUNBOOK.md) for rollout and recovery.

| Issue | Implemented | Remaining acceptance |
| --- | --- | --- |
| O01: inconsistent metadata/indexes | Offline inventory and schema-v3 operational proposals; hash-checked repeatable application; ambiguous-date warnings; derived directory metadata with complete-backfill activation; indexes use the actual `auditLogs` collection. Clinical schema-v2 contracts remain separate. | Review actual exports, reconcile counts/references, apply to staging and verify deployed indexes. |
| O02: scans/pagination | Optional indexed directory filters before cursor pagination, 1-100 rows and ID tie-breaker. Doctor compatibility queries scope by doctor and batch patient enrichment. Optional dashboard projector publishes doctor/clinic snapshots with freshness labels; API reads two documents. Operational queue counts use aggregates. | Measure production latency/read cost. Other list routes retain bounded compatibility reads; not every scan or per-addendum read is removed. |
| O03: non-atomic audit | Mutation audits share the resource transaction; read-audit failures surface as unavailable. Events contain actor ID, role, resource paths, action and request ID, without submitted clinical values/tokens/email. Audit CSV export quotes cells and guards spreadsheet formulas. | Verify IAM, deployed client rules, retention and alert delivery. Firebase Auth plus Firestore is not a distributed transaction: new accounts have compensating deletion on profile failure; provider outages require reconciliation. |
| O04: volatile tasks | Task/private payload commit before HTTP 202; owner-scoped polling; atomic claim, UUID lease fencing, 120-second lease, 90-second child deadline, at most three attempts/backoff and expiry cleanup. One child per worker replica. | Exercise deployed restart/capacity and install monitoring. Reviewed migration explicitly fails legacy in-process jobs for resubmission. |
| O05: incomplete release checks | JSX lint configuration and real hook dependencies fixed; random render IDs removed; isolated authentication browser smoke updated. CI includes web/Python/rules/integration/Docker/Android checks. PDF dependencies split into smaller chunks. | Run hosted CI, enforce branch requirements, and complete authenticated role/device/accessibility acceptance. |
| O06: deployment/runtime gaps | Python 3.12/Node 24.15 aligned; dependency locks; explicit Docker copies/exclusions; non-root services, runtime secrets, private ports, HTTPS-origin/shared-Redis guards, liveness/readiness. | Build/run images on a working Docker host, inspect contents and verify ingress, volume access, secrets and IAM. |
| O07: unverified recovery/monitoring | Typed Firestore/subcollection plus local-upload backup, AES-GCM encryption/separate key, attachment hashes/reference checks; empty designated staging-target restore. Sanitized request metadata and admin-only aggregate operational signals. | Install scheduling/retention/paging; separately protect Auth/IAM/configuration/external storage; complete production-shaped staging restore and agree measured RPO/RTO. |

## Flags and capacity limits

`DIRECTORY_INDEXED=false` is the default. Enable only after reviewed backfill, deployed indexes and `operations/directory.version=3`. Indexed search matches a **name prefix**; compatibility search previously accepted substrings. Verify expectations before rollout. Cursor changes return 409 and require refresh. Archived/deleted entries are excluded before default pagination.

`LEGACY_QUERY_LIMIT=1000` caps compatibility list reads. Exceeding it returns 503 instead of a falsely complete list; consultation addenda have a separate 100-record bound. Larger histories need explicit cursor work rather than unbounded reads.

`DASHBOARD_MATERIALIZED=false` is the default. Enable with `report_worker.py` running (production `reports` service). The projector scans in 200-document pages every 30 seconds and computes staff/doctor clinic snapshots. A clinical-write generation increments in the same transaction as source changes; publication checks it transactionally and discards snapshots crossed by mutations. Reports display snapshot time and pending-refresh state. Another Manila clinic day or age above five minutes causes 503; readiness includes publication freshness. Queue/recent previews include only five entries with minimal demographics/context.

Projection moves scans off API requests, but retains background read cost. Current limits: 450 report scopes per publication, 750 KB per report and in-memory collection computation. Sustained writes can prevent publication; measure global generation contention, age, memory and billed reads. Direct administrative SDK writers must increment `operations/dashboard_generation` in their transaction, or run in a stopped/quiesced window followed by a full refresh. A partitioned/incremental projector is a later capacity change if needed.

Required mutation-audit failures abort the resource commit. Repeated task execution calculates results only; lease fencing prevents stale workers publishing. No clinical mutations run in this calculation worker. Document creation retains the separate idempotent encounter/document workflow.

## Verification evidence

Detailed outputs are in ignored `.cache/phase5-*.log` files. Synthetic fixtures use mocked provider authentication or the strict loopback `demo-ehr-nexus` emulator; no live patient data is accessed.

- Backend: **97 passed**, including leases/retries/deadline, audit rollback, private polling, backup integrity, account compensation and report scope/expiry/labels.
- Real Firestore emulator integration: **17 passed**, including concurrency, migration, indexed paging, encrypted database/attachment restore, report invalidation and projection race rejection.
- Web component/contract tests: **39 passed**. Client rules: 16 passed. Browser: four authentication/session/reset/error smoke tests passed against a production bundle with synthetic provider responses.
- AI contracts: **seven passed**; privacy: **two passed**.
- Lint/build: **passed**, with **zero errors and 26 advisory** `set-state-in-effect` warnings. Hook ordering, purity and exhaustive dependencies remain enforced; React Compiler is not enabled.
- Android: unchanged Phase 4 evidence includes nine JVM tests and debug/release/instrumentation-source compilation. Phase 5 adds CI coverage; no physical device acceptance is claimed.

The final 2,000-record indexed fixture returned 50 active rows using **51 query documents in 0.141 seconds** locally. This verifies a read bound in the emulator, not a production latency SLA or deployed index. Browser smoke does not cover every authenticated clinical workflow.

Docker/Compose/CI YAML is locally parseable, but this host has no usable Docker installation. Image builds and hosted CI have not run here. Production IAM, migration, paging, recovery, usability and independent clinical acceptance remain release gates. ML stays disabled until the Phase 3 approved-release requirements pass.

## Worker startup follow-up

A bounded read-only probe of the configured Firebase project confirmed both worker candidate queries require deployed composite indexes. Worker filters now use keyword FieldFilter; failure logs identify safe cause/stage/type, suppress identical repeats and back off 30 seconds. Heartbeats advance only after successful cycles. Follow-up verification: 94 backend and 17 demo-emulator integration tests passed. Creating the two indexes was approved by the user, but the configured server credential received Firebase PermissionDenied; no indexes or clinical records were changed by that attempt. That attempt was followed by user-approved Firebase Console creation using the signed-in project account: the pending-job index was already building when the resumed session opened, and the abandoned-lease index was created there. Both indexes reached READY on 9 October 2026; bounded pending-job, abandoned-lease and expiry queries succeeded. Server-credential permissions were not broadened. This verifies the two worker indexes only, not every production index or release gate.

## Local launcher follow-up

The development launcher now dispatches service modes through a quoted batch-file call, prefers the AI virtual environment when present, and checks AI imports/authentication before opening the stack. The missing pinned Uvicorn 0.34.0 dependency was installed in the workspace backend environment used by the existing launcher. Local AI can reuse only the gateway shared-secret settings when its own/root/environment settings are absent; production never inherits that development fallback. Worker startup/ready messages make idle operation visible; notification queries use keyword filters. Verification: 97 backend and seven AI tests passed, the actual Windows batch dispatch/preflight passed, and an actual AI launch returned health 200, correct-secret synthetic request 200, wrong-secret request 401; backend readiness was 200. The temporary verification AI process was stopped afterward to avoid a duplicate service on port 5001.

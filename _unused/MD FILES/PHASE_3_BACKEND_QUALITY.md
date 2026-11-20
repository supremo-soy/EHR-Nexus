# Phase 3: backend integrity, pagination, and recovery

Implemented against the quality roadmap on 16 October 2026. This document covers the current backend quality work; `PHASE_3_CLINICAL_AI.md` is historical work with a different scope. Local synthetic evidence is distinct from hosted CI, deployed staging, provider acceptance, and production capacity.

## Delivered behavior

| Area | Change and expected behavior | Evidence |
| --- | --- | --- |
| Patient edits | GET/list/create responses expose an opaque `version`. Staff PUT requires `expectedVersion`. Two clients cannot overwrite the same stale source; rejected writes return 409 and preserve saved data. Both web callers send the version. | Endpoint regression and real Firestore competing edits |
| Input contracts | Unsupported profile fields are rejected rather than silently ignored. Patient IDs, merge depth, scheduling IDs, patient statuses, observation aliases and result-date types fail explicitly. Known legacy adapters remain documented; display names/email never establish identity. | Unit/endpoint suite and canonical contracts |
| Encounter links | Draft creation checks patient/appointment/doctor/payment state inside the writing transaction. Completed/cancelled appointments cannot start another draft through this endpoint. Signed content remains immutable and duplicate addenda create one record. | Signing/addendum transaction tests |
| Auth/Firestore boundary | Account creation reserves an explicit UID and durable operation before Auth IO, creates Auth disabled, commits profile/patient together, then activates. Access changes serialize with a per-account lock. Unknown commit outcomes are read back, never treated as proof of rollback. | Lost-ack, failed compensation, revocation failure and collision tests |
| Recovery control | Administrator -> User management -> Review account recovery. Inspect operation, supply a reason, confirm reconciliation. Pending operations retain a five-minute execution/recovery lease; concurrent/stale recovery is fenced. Only orphan UIDs reserved by creation can be deleted; committed profiles are retained. Custom claims unrelated to role are preserved. | Restricted endpoints, audit regression, component tests, real Auth browser journey |
| Patient directory | Indexed prefix search/filter applies before paging; name plus document ID provides deterministic ties. Opaque cursors freeze the sort anchor and bind filters, and remain usable after the anchor is deleted. `includeArchived=true` without a status includes active/inactive/archived/deleted rows, excluding merged aliases. | Real emulator duplicate-name, removed-anchor, changed-filter and archive cases |
| Bounded reads | Compatibility scans fail explicitly above the configured cap; they never return a truncated authoritative list. Appointment date filters reach Firestore before the cap. Identity traversal and upload cleanup are bounded. Reports project only needed fields, enforce a collection capacity limit, and retain generation/freshness fencing. | Limit/date regressions and real report invalidation tests |
| Upload recovery | A lost metadata commit acknowledgement never causes deletion of a committed or uncertain source file. Cleanup uses indexed expiry candidates and refuses linked/historical attachments. Rows without expiry and untracked disk files require review; they are not automatically deleted. | Lost upload acknowledgement and retained-link regressions |
| Worker fairness | Pending and abandoned calculation jobs alternate first priority. Payment expiry/refund maintenance runs in an independent thread inside the existing worker process; long OCR cannot occupy that lane. Each maintenance state has a bounded time budget checked between provider calls; individual provider calls retain their own timeout. Expiry failure does not starve refunds. Payment heartbeat is separate and visible when sandbox payments are enabled. | Queue fairness/recovery transaction checks and payment maintenance regression |
| Integrity review | Offline export audit reports missing/cyclic identity links, conflicting aliases, wrong-patient/doctor links, missing attachments/parents, inconsistent completion states and legacy snapshot concerns. It proposes only derived directory/expiry changes. It never invents clinical facts, links accounts by name/email, rewrites signed snapshots, or labels payments settled. | Dry-run non-mutation and reference tests |
| Migration rehearsal | Derived changes use compare-and-swap, private immutable preimages, audit events, idempotent replay and guarded rollback. Rollback refuses any record changed after migration. Rehearsal is restricted to an empty dedicated demo emulator, not a live project. | Exact apply/rollback and later-edit refusal on real Firestore |

## Operator workflow

For interrupted accounts, refresh users first, confirm the original request has stopped, then use the recovery panel. If the request may still be executing Auth calls, quiesce/restart the API through the deployment procedure before reconciliation; expiration of a lease alone is not proof that an external call stopped. A failed operation can already have committed; never create a replacement account or manually delete its Auth identity based only on a failed response. Recovery reconciles Auth to the current Firestore profile, revokes sessions and preserves the original access decision. Primary profile commits check the operation token, lease and per-account lock inside the transaction, so an obsolete request cannot commit after recovery took ownership. If Auth lacks an authoritative existing identity, a profile is unsupported, or source ownership conflicts, investigate instead of reconstructing credentials automatically. New passwords and tokens are never written to the operation journal.

The recovery list shows at most 50 unfinished operations and an explicit `hasMore`; resolve and refresh to reach further records. The API contracts are administrator-only GET `/api/v1/admin/account-recovery` and POST `/api/v1/admin/account-recovery/{id}/reconcile` with `{expectedRevision, reason}`. Direct client Firestore access to journals, locks and migration checkpoints is denied by the existing default-deny rules. Admin SDK access remains an infrastructure/IAM responsibility.

For historical data, obtain a quiesced, authorized export with the shape `{collectionName: {documentId: record}}`. Include all relevant collections; nested addenda can use `consultations/{id}/addenda` as the collection key. Reports contain record paths and issue codes; proposals and checkpoint preimages still require protected storage and retention. No live export was read during implementation.

Run a read-only report from the repository root:

```powershell
backend-api/venv/Scripts/python.exe backend-api/scripts/phase3_integrity.py synthetic-export.json --output .cache/quality/phase3-integrity-report.json
```

Optionally supply `--upload-manifest filenames.json`, a JSON list of actual filenames captured with the same export. Without that list the report does not certify disk existence. Offline mode does not initialize Firebase. `--rehearse-demo` requires `GCLOUD_PROJECT=demo-ehr-nexus`, `FIRESTORE_EMULATOR_HOST=127.0.0.1:48089`, and an empty emulator database; it seeds the supplied synthetic export, applies derived patches, then rolls them back. It refuses an occupied target and does not reset it. Rehearsal preimages/audit records remain in the isolated test environment for inspection.

Run repeatable checks:

```powershell
backend-api/venv/Scripts/python.exe security-tests/quality/baseline.py --suite backend
backend-api/venv/Scripts/python.exe security-tests/quality/baseline.py --suite web
cd security-tests
npm run test:workflows
npm run test:quality
```

The ordinary workflows script uses its configured isolated test emulator; the implementation runs used the dedicated quality config on port 48089. Keep emulators and the synthetic harness separate from the clinic backend and worker.

## Deployment prerequisites and remaining acceptance

- `firestore.indexes.json` includes the new `account_operations` state + createdAt index. Deploy that reviewed index and wait until enabled before using the recovery list on a hosted environment. This task does not deploy indexes, migrate clinic data, or restart user services.
- Keep `DIRECTORY_INDEXED=false` until the full reviewed directory backfill, existing indexes and activation marker are accepted in staging. Changing the flag without the marker returns 503. Compatibility mode remains capped (default 1,000, permitted 1-5,000) and cannot support an arbitrarily large directory. Other legacy list endpoints still deliberately fail above their documented compatibility budget; their loaded-list filters are complete only within a successful bounded read. Do not advertise unbounded search or silently raise the budget to avoid migration work.
- `REPORT_RECORD_LIMIT` defaults to 20,000 records per projected collection (permitted 1-100,000). Larger datasets require partitioning/streaming before activation. Publication still rejects a changed generation and stale reports remain unavailable or visibly refresh-pending. This limit bounds memory, not a demonstrated production workload.
- Restart the worker through the normal deployment process to run the independent payment lane. Readiness includes a payment-maintenance heartbeat when sandbox payments are enabled. A document-worker heartbeat cannot make a failed payment lane healthy.
- Untracked physical files left by an ambiguous upload/write crash are retained for operator review. No automatic filesystem-wide deletion was added. Legacy records lacking a trustworthy creation date require manual expiry review.
- A synthetic 2,000-row indexed-directory probe returned a 50-record page using 51 query documents. This is a local query-bound check, not p95 production evidence. Forecast volume, peak concurrency, hardware/network profile, production-shaped p95 reads <=1s / writes <=2s, and approved staging-copy rehearsal are still required for the roadmap's capacity exit criteria. Emulator contention delays do not establish hosted latency.
- Hosted clean-checkout CI, reviewed staging rollout/rollback, real-provider reconciliation and full production data audit remain pending. No 9/10 score, clinical accuracy, live-money readiness or deployment completion is inferred.

Final suite results and remaining gates are recorded in [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md).

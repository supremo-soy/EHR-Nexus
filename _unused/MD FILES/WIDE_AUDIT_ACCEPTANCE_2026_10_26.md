# Wide-audit implementation acceptance - 26 October 2026

This record covers the seven confirmed findings W01-W07 and the six phases in
[the implementation plan](WIDE_AUDIT_IMPLEMENTATION_PLAN.md). It preserves the
older quality/security/reliability evidence as historical evidence.

## Implemented contracts

| Finding | Implemented repair | Retained regression |
| --- | --- | --- |
| W01 | Authoritative mutations atomically enqueue minimal delivery references; the existing worker resolves authorized recipients in bounded pages. | test_wide_phase2; competing-worker Firestore acceptance |
| W02 | Native mapper separates measurements from patient clinical facts; API rejects misplaced incoming vital fields. | test_wide_phase1; ClinicalPayloadsTest |
| W03 | Signed amendments enter authorized AI context/fingerprints and native readers; amended historical notes require review and are excluded from automatic historical scoring. | test_wide_phase4; SignedAddendumTest; Firestore timestamp acceptance |
| W04 | Doctor-only clinical fields also apply to reviewed merge payloads. | test_wide_phase3 |
| W05 | Queue/private drafts resolve canonical identities without rewriting signed references; retained draft collisions block automatic resume. | test_wide_phase3; test_wide_phase5 |
| W06 | Current clinic-day/assignment queries precede bounded legacy continuation; web batches, counts and reset behavior match the API. | test_wide_phase5; consultationQueue.test.mjs; Firestore query acceptance |
| W07 | Shared prescribing metadata validation runs before signing/review; malformed frozen prescriptions require review/reissue. | test_wide_phase1 |

No model activation, numerical accuracy claim, hosting change, live payment
activation, automatic clinical correction or bulk command replay is included.

## Historical reconciliation

The bounded read-only inventory inspected the configured database: 14 patients,
53 consultations and zero document jobs. All three collection scans completed
within their declared budgets. It found zero records in its checked categories:
misplaced patient/signed-snapshot clinical facts, retained merge facts requiring
review, and malformed frozen prescription job payloads. Database writes: zero.

Private evidence: `.cache/wide-phase6-inventory/live-report.json`.
This is not a database snapshot or proof about all historical prescriptions.
There were no document jobs to assess, and original legacy records without
clinical snapshots cannot provide missing signing provenance. No clinical truth
was inferred and no correction/backfill was needed in this inspected scope.
The script has no apply/write mode. Future findings carry review references and
fixed actions; a Doctor must establish truth before a separate versioned edit,
merge review or supported prescription correction/reissue.

Read-only deployed query probes passed for scoped current-day queue reads,
legacy assignment continuation and due workflow notifications. Evidence:
`.cache/wide-phase6-inventory/index-probes.json`, including the index declaration
hash. No index deployment occurred. This verifies those query shapes, not every
deployed query/index. Emulator success alone does not establish deployed indexes.

## Reproduce local acceptance

From the project root in PowerShell:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/check_reliability_rollout.py --output .cache/wide-audit-acceptance
```

The gate includes every retained wide-audit reproduction and earlier financial,
document, backup and identity protections; all backend/web tests; web build;
affected lint; Android compilation/JVM tests; and an owned isolated Firestore
emulator. Source fingerprints include clinical_core, API, clients, tests,
integration tests and declared rules/indexes. Source changes during the gate,
failed stages and skipped required checks cannot approve it.

The cached emulator requires Java 21 or later on PATH (this machine has Java 23).
Android keeps its separate Java 17 runtime. The emulator runner uses a free
dedicated loopback port and a demo project, stops only its owned process, and
never reuses/resets an existing listener or configured database.

Read-only historical inventory, when needed:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/inventory_wide_audit.py --live --max-records 5000 --output .cache/wide-review/report.json
```

Keep inventory references in restricted local evidence. An incomplete/error
report cannot be interpreted as zero affected records.

## Rollout and manual acceptance

After reviewing the gate, use the existing START_NEXUS.bat service launcher in a
local restart window. The backend API and worker must use the repaired source;
the worker is required for ordinary workflow notices even when payments/AI are
idle. The AI service must also use the same clinical_core source. Reload the web
client and install the newly compiled Android build for native reader changes.

Confirm with authorized test accounts: booking/follow-up/document request and
notice delivery; reviewed prescribing and signing/PDF/reload; addendum and new
analysis; Doctor reconciliation/merge and canonical draft access; all queue
batches including empty legacy pages. Recheck query readiness after an index
configuration change. Unknown payment/refund outcomes still require provider
reconciliation; signed records, ledgers and original files remain immutable.

No application services were started/restarted by this implementation run.
Physical-device, provider sandbox callback and clinician acceptance are pending.
Those checks remain separate from local automated acceptance and read-only query
probes. This record does not certify that the whole system is bug-free.

## Final gate evidence

The final unchanged-source gate passed all seven stages:

- 35 targeted acceptance tests across 18 named scenarios (included in backend coverage).
- All 777 backend tests, with no failures, errors or skips.
- All 709 web tests across 66 files.
- Production web build passed; affected lint had zero errors and two existing effect-state warnings.
- Android compilation/JVM verification passed: 38 tests. Gradle's valid up-to-date checks were allowed; the Phase 4 native build compiled the amended models/readers and ran all 38 tests freshly.
- Three real Firestore emulator tests passed: query continuation, competing notification delivery transactions and timestamped amendments. The owned emulator stopped successfully.

`automatedChecksPassed=true` and `sourceUnchangedDuringChecks=true`.
Evidence: `.cache/wide-audit-final-20261026/report.json` and sibling stage
logs/results. `rolloutComplete=false`: service restart, physical-device,
provider callback and clinician acceptance remain pending as described above.
The separate bounded deployed query probes and historical inventory are linked
in this record; they performed zero database writes.

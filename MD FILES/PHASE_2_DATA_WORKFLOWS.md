# Phase 2: patient data and clinical workflows

> Historical implementation evidence. For the current four-role scope, contracts, engine/payment limits, and release acceptance, see [QUALITY_CONTRACTS_AND_PERMISSIONS.md](QUALITY_CONTRACTS_AND_PERMISSIONS.md) and [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Historical test counts and pending items below are not current release status.

Implemented locally on 8 October 2026. No live patient records, production rules, migrations or deployments were changed. The Phase 1 access controls remain in place. This document covers D01-D11 in `SYSTEM_REMEDIATION_PLAN.md` and the remaining rollout work.

Phase 3 extends these contracts: completion commands containing prescriptions now require a fresh server prescribing review. See [Phase 3 review contract and clinical release gates](PHASE_3_CLINICAL_AI.md) before integrating a prescribing client.

## Patient contract and identity

Patient writes use schema version 2. Canonical fields include `f_name`, `m_name`, `l_name`, `dob`, `contactNumber`, email, address, insurance provider/policy number, allergies, active problems and `chronicConditions`. Transitional aliases support older registration and profile clients. Unsupported fields and conflicting aliases produce errors rather than disappearing silently.

DOB is stored and age is derived using the clinic date, including the birthday boundary. Signing freezes encounter age and its provenance. A reported age is distinguished from an unverified legacy age. Unrecorded DOB, age, gender, allergies and clinical measurements remain unknown. An empty allergy list does not mean no known allergies; that requires explicit `allergyStatus: "none-known"`.

Administrative identity links use protected account-to-patient mappings. Matching email grants no access. Explicit links reject competing mappings. Reviewed merges require a reason and reviewed patient fields, retain both original record snapshots and a merge review, and resolve historical aliases. Signed encounters and their original references are retained. Different patient identities cannot be merged automatically.

## Draft, sign and recovery

Private workspace saves stay in the authenticated clinician's server draft. Creating or editing a clinical Draft does not complete a booking or change `lastVisit`. Draft edits require the last known revision; a concurrent edit returns a conflict.

Signing uses `POST /api/v1/consultations/complete` with an actor-scoped `idempotencyKey`, patient ID, complete SOAP, final diagnosis and optional encounter/appointment IDs, expected revision, structured medications, lab requests, clinical patient updates and follow-up. The web and Android clients save the exact command privately before submission and retain it when a response is uncertain. Retry the same command and key; changing a command under the same key is rejected.

One Firestore transaction validates relationships and writes the signed encounter, patient updates/last visit, completion of the specifically linked appointment, follow-up reservation, orders, medications, prescription document jobs, command receipt and audit event. Conflicting follow-up bookings abort the entire operation. Read-time and commit-time transaction conflicts are retried; exhausted contention is a recoverable 503. Clients show completion only after a `Finalized` acknowledgment.

Signed SOAP is immutable. The signing doctor can append separately timestamped, idempotent addenda through `POST /api/v1/consultations/{id}/addenda`. General create/update endpoints cannot bypass signing. New prescriptions are issued through encounter completion rather than the generic Orders form.

PDF generation occurs after the clinical transaction, through `POST /api/v1/orders/{id}/document`. A durable job holds signing-time patient and doctor snapshots; leases and fencing prevent a stale attempt from publishing over a newer one. Failure leaves the encounter signed and the document visibly retryable. Repeated successful requests return the same document. Orders reads do not generate documents. Generation is currently an explicit action; a supervised background worker is Phase 5 work. Configure `CLINIC_DOCUMENT_INFO` in the backend application before issuing clinic-branded documents.

## Booking and lab results

Appointments use `YYYY-MM-DD`, normalized `HH:mm`, a duration and `Asia/Manila` timezone. A doctor/day reservation lock serializes overlap checks and writes, including legacy appointments. Booking checks the doctor's schedule and blocked dates. Patient bookings start pending and are scoped to the patient's protected identity. Cancellation retains the record and releases the slot; rescheduling checks the destination atomically. Completed slots remain occupied. Unassigned appointments share the clinic reservation resource. Multi-clinic configuration remains future work.

Uploads carry uploader, filename, content type, size, expiry and attachment state. `POST /api/v1/orders/{id}/results` binds an uploaded report to its order and patient in one transaction. The uploader must own the attachment; a patient can submit only their own order. One file/result cannot claim competing orders, and one order cannot receive competing result submissions. Patient-submitted files are `submitted`, not automatically completed or verified.

Canonical `laboratory` results preserve patient/order/encounter context, specimen dates, source report, extracted observations, actual units, source reference ranges, OCR provenance and review metadata. Legacy `laboratories` reads use an adapter and `unreviewed-legacy` state. OCR does not supply assumed units, generic reference ranges or a fabricated Normal result. Authorized clinical review uses expected revision; verification completes the linked laboratory order, and a verified result is immutable. Trend charts use only verified observations with matching patient, marker and unit.

Unattached uploads can be removed by their uploader or administrator. Administrative cleanup defaults to a dry run and considers expired, unlinked uploads only; historical linked documents are retained. Automated cleanup scheduling and durable file storage/backup remain Phase 5 work.

## Incomplete AI inputs

Both AI execution paths preserve unknown facts. ML eligibility requires recorded supported age/gender; clinical calculations reject missing inputs and return incomplete/unavailable results. Cardiovascular factors require explicit recorded booleans rather than inferred smoking, diabetes or treatment. Verified laboratory values need compatible known units. The diagnostic UI displays incomplete NEWS2, qSOFA and ASCVD outputs without converting them to normal/low-risk scores.

These changes establish input completeness; they do not validate clinical equations, model calibration, diagnostic probabilities or prescribing safety. Phase 3 still requires clinical reference cases, model/runtime alignment and a shared implementation. AI tests reported saved-model/runtime scikit-learn version warnings, which remain part of that validation work.

## Reviewed migration and rollout

1. Back up the database and attachments, then export a staging copy. Supply JSON maps named `patients`, `laboratories` and `users`, keyed by document ID. Normalize Firestore timestamps to ISO strings consistently. Keep exports and proposals out of source control and restrict their access.
2. Run the offline proposal builder: `backend-api\venv\Scripts\python.exe backend-api\scripts\phase2_migration.py staging-export.json --output reviewed-proposal.json`. It does not connect to Firebase. Review aliases, invalid DOB warnings, unknown allergy placeholders, missing lab identities and duplicate candidates. Names/DOB are candidate evidence only; no automatic identity merge occurs. Remove or repair unresolved proposals before applying them.
3. The apply script does nothing without `--apply-reviewed`. After review, run against staging with explicitly configured staging credentials: `backend-api\venv\Scripts\python.exe backend-api\scripts\apply_phase2_migration.py reviewed-proposal.json --project YOUR_STAGING_PROJECT --apply-reviewed`. The configured project must match exactly. Each record checks its exported source hash; changed records and destination collisions are conflicts. A run can partially apply valid records; retain its proposal/output, re-export conflicts and review again. Reapplying the unchanged proposal is idempotent.
4. The migration copies legacy labs to canonical records, records their original source and retains the originals. Patient patches retain legacy fields. Adapters remain available during rollout. Use the administrative identity-link and reviewed-merge endpoints for individually confirmed identities. Do not rewrite signed notes to resolve a duplicate.
5. Verify staging counts, historical references, scoped report downloads, doctor schedules, indexes, patient registration/reload and full web/Android workflows. Test timeout/retry, cancellation, signing rollback, document failure/retry and lab review using synthetic records. Coordinate API and client releases because signed completion now requires the version 2 workflow.
6. Apply the reviewed production proposal only after staging acceptance and a restore drill. Preserve originals, review files and backups for recovery. Do not undo a signed encounter by deleting its command receipt; corrections require addenda. Reverting UI code alone cannot undo clinical changes or migration patches.

## Local verification

- Backend: 51 unittest cases passed, including access, patient contracts, birthday age, identity links/merges, draft/sign separation, revision conflicts, signing rollback/retry, attachments, migration proposals and document recovery.
- Actual local Firestore emulator: 7 integration cases passed. These exercise simultaneous booking, repeated completion, result claims, revision conflicts, all-or-nothing follow-up conflict, reviewed migration conflicts and real PDF generation/scoped download.
- Firestore access rules: 15 cases passed. Browser tests: 15 draft/completion/trend cases and 2 privacy cases passed, including preservation of the completion command on HTTP timeout. The web production build passed; its existing large-bundle warning remains.
- AI service: 6 authentication/completeness tests passed.
- Android: debug, release and instrumented-test Kotlin compilation passed; 7 JVM unit tests passed. Instrumented tests have not been run on a device. Builds are run sequentially to avoid exhausting this host's memory.

Device acceptance, staging/production migration and deployed runtime/index verification are still required. Full-repository lint debt, large web bundles, clinical validation, performance work and unattended workers remain in later phases.

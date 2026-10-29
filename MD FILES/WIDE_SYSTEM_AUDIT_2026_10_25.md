# Wide system audit: confirmed remaining workflow failures

25 October 2026. Scope: the current local EHR Nexus checkout after consolidated
reliability Phases 1-4. This report records seven confirmed issue groups, not new
feature requests. Application code was not changed during this audit.

The earlier passing acceptance gate proves its covered cases, not absence of
defects in every caller or payload. In particular, fixing the dashboard did not
fix its separate consultation queue, and separating financial notifications did
not separate ordinary appointment/request notifications.

## Findings

### W01 — High: synchronous notifications still block core workflows

Locations: `backend-api/services/request_tracking.py:38`,
`services/appointment_notifications.py:69`, `routes/appointments.py:107,179`,
`routes/requests.py:134`, `services/encounters.py:116`.

Reproduction: add 101 inactive Secretary profiles to a synthetic store. Ordinary
staff appointment creation and patient document-request creation both return 503
with "Notification recipients need administrative review". No appointment is
created. Signing an otherwise valid encounter with a follow-up also returns 503,
leaving zero signed encounters. The recipient limit applies before inactivity or
clinic filtering. These transactions still resolve recipients synchronously.

Impact: old/inactive staff accounts can block booking, record-request submission
and completion with a follow-up. Financial settlement outbox fixes remain valid;
these are additional callers of the older notification pattern.

Fix: extend durable, bounded notification delivery to ordinary appointment,
follow-up and request/document mutations, preserving recipient permissions,
atomic job creation and stable delivery IDs. Nine mutation call sites across
appointment/request/document services share this synchronous pattern; document
intake/reading callers were traced in source but not each independently executed.

Acceptance: the three reproduced commands commit their authoritative records
once despite recipient overflow/outage, and authorized notices recover later.

### W02 — High: Android signing saves selected clinical facts in the wrong fields

Location: `android-app/app/src/main/java/com/example/ehrnexus/ui/screens/doctor/ConsultationScreen.kt:573`.

The signing command combines the entire `clinicalInputs` map into `vitals`, while
only `isPregnant` is separately copied to its patient-level field. The same screen
offers sex-at-birth and cardiovascular input controls and sends them at the
correct level during AI analysis, so analysis and saved patient context diverge.

Reproduction: submit the exact signing payload shape for `sexAtBirth=female` and
`cardiovascularInputs.isSmoker=true`. Signing returns 200. Both facts are stored
inside `patient.vitals`; their authoritative patient-level fields remain null.

Impact: a successful mobile signing operation can silently fail to record the
selected clinical context for subsequent visits or risk calculations. The API
accepts these misplaced keys because vital validation does not reject them.

Fix: share an explicit typed completion mapper across analysis/review/signing,
separate actual vital fields from patient clinical fields, and reject misplaced
clinical keys at the server boundary. Preserve existing facts when unmeasured.

Acceptance: deserialize an actual Android completion request, sign it, reload the
patient and verify the selected facts at their authoritative fields and snapshot;
no clinical-context objects are hidden inside vitals.

### W03 — Medium: signed amendments do not reach AI context or Android note views

Locations: `backend-api/services/clinical_context.py:25`,
`clinical_core/correlator.py:40`, Android `data/model/Models.kt:258` and
`ui/screens/doctor/ConsultationListScreen.kt:793`.

Backend reproduction: append a signed correction through the real addendum
endpoint (201). Before/after `assemble_context` values are exactly equal and the
correction is absent. The context builder reads consultation documents but not
their addenda, and correlation extracts historical findings from original SOAP.

Native reproduction: feed an API-shaped full note containing an addendum through
Gson and the actual compiled `ConsultationHistoryItem` class. The raw response
contains the correction; the deserialized model drops it. The class has no
addenda field and the native note view has no addenda display. Web full-note
retrieval already includes addenda; this finding does not claim that the web
history hides them.

Impact: a physician's correction can be absent from historical AI context and
mobile clinical reading even though it was saved successfully.

Fix: preserve signed amendment provenance in authorized AI context/fingerprints
and the native model/display. Do not silently rewrite original signed SOAP or
assume free text is an automatically adjudicated replacement diagnosis.

Acceptance: a new amendment changes the analysis context fingerprint and is
visible with its author/time in mobile full-note reading; original notes remain.

### W04 — Medium: a merge can overwrite conflicting recorded sex without doctor reconciliation

Locations: `backend-api/services/clinical_permissions.py:4,10,18` and
`services/patient_identity.py:90`.

Merge compatibility explicitly includes `sexAtBirth`, but the field is absent
from the doctor-only mutation set enforced against `reviewedPatient`.

Reproduction: source sex-at-birth is male, target is female. Administrator sends
current versions plus `reviewedPatient.sexAtBirth=male`. Merge returns 200 and
overwrites the target's value, with no doctor reconciliation. Direct versioned
Secretary and Administrator edits of the same field also return 200.

Impact: the documented merge protection can be bypassed for this clinical input,
despite working for allergies and the other protected facts. The merge compares
the source against the already overwritten effective target.

Fix: consistently classify and enforce this field through normal edits, merges
and clinical snapshots; a conflicting merge must follow the existing explicit
doctor reconciliation procedure. Distinguish any intentionally staff-editable
administrative gender field from the physiological input used by clinical logic.

Acceptance: administrator `reviewedPatient` cannot reconcile this conflict by
overwriting the target. A Doctor's separately reviewed versioned edit permits a
subsequent version-guarded merge.

### W05 — Medium: patient merges still remove bookings from the consultation queue

Location: `backend-api/services/consultation_queue.py:52`.

Reproduction: today's confirmed appointment is visible in the doctor's queue.
Perform a valid version-guarded merge through the administrator endpoint (200).
Queue entries drop from one to zero although the appointment remains stored.

Impact: the repaired dashboard and the consultation worklist can disagree;
today's retained booking disappears from the place used to start care. This queue
loads raw patient IDs and excludes source records marked `mergedInto` rather
than resolving them. Its draft-summary path uses the same raw patient map.

Fix: canonicalize queue patient identities and draft/appointment comparisons
without rewriting signed or historical references; keep owner/assignment rules.

Acceptance: after a real merge, queue, dashboard, appointment linkage and owned
draft visibility remain consistent for the same encounter.

### W06 — Medium: closed global history still disables the consultation queue

Location: `backend-api/services/consultation_queue.py:27`.

Reproduction: add 1,001 closed historical appointments assigned to another
doctor and one open appointment for the current doctor today. GET
`/consultations/queue` returns 503 under the normal compatibility cap.

Impact: the new paginated appointment list works, but the web consultation start
screen calls this separate unpaginated queue. Historical activity unrelated to
the current doctor can disable it. This is separate from W05's identity bug.

Fix: scope and bound the operational queue by relevant clinic day/assignment,
with a deliberate legacy-date compatibility path and bounded draft continuation.
Do not remove the safety cap or scan the entire database without a budget.

Acceptance: thousands of closed/unrelated appointments cannot disable today's
own queue; all applicable current entries and owned drafts remain reachable.

### W07 — Medium: prescription metadata passes signing without domain validation

Locations: `backend-api/services/encounters.py:18-29` and
`backend-api/routes/pdf_generator.py:168`.

Two API-level reproductions with valid medication review acknowledgements:

- `quantity=-5` signs with 200 and stores a negative issued quantity.
- A non-text object in `sig` signs with 200. Generating its prescription PDF
  returns 503, and retry also returns 503 with the document job still failed.
  The renderer calls string operations on the unvalidated object retained in the
  frozen prescription snapshot.

Impact: malformed accepted signing data can permanently break that issued PDF
until an explicit clinical correction/reissue; retrying the same frozen payload
does not fix it. This demonstrates an API contract bug, not a claim that the
current web form normally sends object-valued instructions or negative quantity.

Fix: validate optional instruction text and quantity type/range before signing;
retain renderer safeguards and immutable signed history. Define the supported
positive quantity/unit contract rather than guessing a dosage policy.

Acceptance: invalid metadata is rejected before encounter, ledger, prescription
or document-job writes; valid instructions and quantity generate a usable PDF.

## Evidence and coverage

Executable, synthetic audit artifacts:

- `.cache/wide-audit-20261025/probe.py`, `probe.log`, `results.json`.
- `NativeAmendmentProbe.java` and `native-amendment.log` in the same directory:
  actual compiled Kotlin model plus Gson, not a substitute Java schema.
- `source-sha256.json`: fingerprints of the primary reviewed application files.
- `regression-final.log`: 118 existing access, invitation, upload/scanning,
  authorization, payment/refund, document approval and presentation tests passed.

The initial regression command named one nonexistent test module; the corrected
run above passed. This was a test invocation error, not an application defect.
The earlier Phase 4 full run (755 backend, 706 web, 32 Android tests) remains the
baseline evidence for its covered cases; it was not rerun or represented as a
fresh whole-system execution during this audit.

Source review traced role/session boundaries, clinical completion/prescribing,
appointment/refund/notification coupling, document generation/backup contracts,
AI context, worklist clients and native request/model contracts. A filename
inventory is not proof of full inspection of every source line. No live
Firestore/provider/mail action, external clinical validation, browser walkthrough
of a running deployment or physical-device journey was performed. The Android
mapping finding is confirmed against the emitted payload shape and API; a full
device reproduction remains an acceptance step after repair.

A separate PDF remote-image suspicion did not produce a network request in the
tested runtime and is **not reported as a confirmed SSRF finding**. The probe
used a harmless loopback-only image server and temporary bytes. No actual
secrets or clinical images were accessed.

## Repair order and stopping rule

1. Fix clinical preservation/validation and the merge permission inconsistency:
   W02, W03, W04, W07. Keep original signed history immutable.
2. Remove remaining synchronous notification dependencies: W01 across all traced
   appointment, follow-up, request and document callers, not just one endpoint.
3. Repair both consultation-queue paths together: W05 and W06.
4. Convert the executable reproductions into retained regression tests, extend
   the Phase 4 acceptance matrix, run the complete gate and perform the pending
   role/device/provider checks appropriate to the changed scope.

No feature additions or cosmetic redesign are needed to address these findings.
Do not create a new speculative backlog after these repairs. Report additional
issues only when a concrete reproduction or directly demonstrated contract
violation supports them, and keep limits/budgets and external acceptance distinct
from actual software defects.

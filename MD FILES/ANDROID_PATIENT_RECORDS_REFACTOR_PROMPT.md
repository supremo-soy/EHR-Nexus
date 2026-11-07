# Prompt: Refine the Android patient records experience

You are working in the EHR Nexus repository. Refactor and improve only the **Android patient-user** experience for these areas: **Clinical Diagnoses, Medications, Visit History, and Records & Certificates**. The Android app already has patient-specific screens and ongoing implementation work. Inspect the current work first, preserve correct behavior, and improve the rough or incomplete parts without rebuilding the app or adding unnecessary complexity.

The web patient portal is the reference for patient-facing workflows, status meanings, validation, and visual language. Study it thoroughly before changing Android. Translate the useful patterns into simple, native Android screens; do not copy the desktop layout literally. Keep the experience easy to understand, calm, mobile-first, and focused on what a patient needs to read or do.

## Strict scope: inspect broadly, edit narrowly

- You may read web, backend, and Android doctor code for reference, but **do not edit any file under `frontend-web/`**. Web is read-only reference material for this task.
- Make changes only to Android code that is clearly patient-specific. Do not alter the Android doctor experience, doctor navigation, doctor state/workflows, or role-shared behavior.
- Do not modify backend code, shared API clients/models, shared navigation, shared themes/components, or other shared code if it could affect web behavior or the Android doctor experience. If a shared change appears necessary, leave it untouched and report the smallest proposed change separately.
- Do not remove or replace an existing patient screen until confirming its route, state, and behavior are unused or duplicated. Avoid broad refactors and opportunistic cleanup.
- Do not overwrite, discard, or revert pre-existing user changes. Before editing, inspect the working tree and keep your changes isolated.

At completion, inspect the diff and changed-file list. Every changed source file must be demonstrably limited to the Android patient experience. If that cannot be achieved without a shared change, stop at that boundary and explain the blocker.

## Inspect the web reference thoroughly

Read the complete relevant patient pages, presentation/validation helpers, components, and their API calls—not just screenshots or headings. At minimum inspect:

- `frontend-web/src/pages/patient/PatientDiagnosis.jsx` and `frontend-web/src/utils/patientDiagnoses.js`.
- `frontend-web/src/pages/patient/PatientMedications.jsx`, `frontend-web/src/utils/patientMedications.js`, and relevant medication/prescription presentation helpers.
- `frontend-web/src/pages/patient/PatientHistory.jsx`, `frontend-web/src/utils/patientHistory.js`, and related clinical history/measurement formatters.
- `frontend-web/src/pages/patient/PatientRecords.jsx`, `frontend-web/src/components/labs/PatientDocuments.jsx`, `frontend-web/src/components/records/RecordRequestModal.jsx`, `RequestHistory.jsx`, and the document/request presentation helpers.
- Patient layout/navigation and the corresponding `FrontendAPI` operations used by those screens.

Inspect the matching backend routes and contracts read-only to confirm patient ownership, status rules, finalized-record boundaries, request validation, secure document access, upload scanning/review, and response shapes. Treat the backend as authoritative if client behavior differs. Never implement a new clinical rule by guessing from a label.

## Inspect the Android implementation before designing changes

Trace active routes from `android-app/app/src/main/java/com/example/ehrnexus/ui/EhrNexusApp.kt`, then inspect the patient navigation and relevant implementations, including:

- `ui/screens/patient/PatientCareScreens.kt` and `PatientScreens.kt`.
- `ui/state/PatientRecordsState.kt`, patient upload/request state, and the patient-owned/session scope used by the screens.
- `ui/components/PatientNavigationDrawer.kt`, `data/model/NativeNavigation.kt`, and relevant patient-specific components.
- The relevant authenticated endpoints in `data/api/EhrApiService.kt` (read their implementations/call sites; do not change shared API definitions for this task).
- Existing patient tests and bug reports/failure handling related to these screens.

Verify which screens are active, what is already implemented, which patient destinations are reachable, and which loading, retry, empty, paging, detail, upload, or download states already exist. Identify the smallest actual gaps before editing.

## Patient workflow and design requirements

### Clinical Diagnoses

- Show only diagnoses from clinician-finalized visits, following the web helper’s record filtering and date/clinician presentation. Never present drafts, in-progress notes, or AI suggestions as an established diagnosis.
- Keep the diagnosis clear and easy to scan. Let patients expand assessment/care instructions and see later clinician addenda as separate dated updates, not as silent edits to the signed record.
- Support useful search/filtering and pagination only if they fit the current Android data model and are needed to navigate real records. Display dates consistently in the clinic timezone used by the system (Asia/Manila).
- Explain simply that these are past records and direct correction questions to the care team. Do not add diagnosis, treatment, or interpretation functionality.

### Medications

- Match the web portal’s record selection, newest-first presentation, medication-status mapping/filtering, and display of drug, dose, frequency, duration, instructions, prescriber, and dates when those fields exist.
- Make missing fields understandable without fabricating values. Distinguish active from completed/discontinued records using the web/backend meanings.
- Do not add refill, stop, dosage-change, or medication-advice actions. State that medication information reflects the clinic record and direct changes/questions to the care team.
- Keep useful search/status filtering and loading, refresh, empty, stale-data, and retry behavior clear and simple on a phone.

### Visit History

- Follow the web visit-history presentation and status mapping. A patient may see visit date, clinician, visit type, and status; show diagnosis, notes, care plan, measurements, and dated addenda only when the web/backend rules allow those finalized clinical details to be shown.
- Keep drafts/in-progress, completed historical entries, cancelled entries, unknown status, and finalized visits distinct. Do not expose draft clinical content. Preserve original signed/finalized content as read-only and present later addenda separately.
- Make a visit card easy to scan and its details easy to expand. Keep search, year/status filtering, pagination, and deep links only where they map cleanly to current Android navigation and actually help the patient.
- Handle missing dates, clinician names, measurements, and note fields gracefully. Avoid crashing on malformed or partial records.

### Records & Certificates

- Study how the web page distinguishes patient-uploaded documents/lab reports from requests for official clinic-issued documents. Do not combine or relabel different record types in a way that confuses patients.
- Support the same patient-visible request types, reason validation/limits, request status labels, request history/details, release information, and retry/error/empty states as the web/backend contract.
- Allow access/download only for the exact authorized document that the backend says is released/available. Handle missing or expired files safely and show an understandable error. Never expose raw storage URLs, internal metadata, or another patient’s documents.
- For patient uploads, preserve the current allowed file types and size limit, Android system file picker, safe submission/recovery, scanner/quarantine state, replacement linkage, and clinic review/verification status. Clearly tell patients that uploading does not mean the clinic reviewed or verified the document.
- Determine whether the current Android destinations already cover uploads, lab documents/results, certificates, requests, request details, and downloads. Create a new screen only when a specific patient task is impossible or materially confusing in the existing screens. Before adding one, document the missing task, why an existing destination cannot handle it, and the smallest screen/navigation addition that solves it. Prefer a clear patient-only section or detail state over a duplicate standalone screen.

## Validation, data consistency, and error review

- Mirror relevant web field requirements, allowed request types, text length limits, status filters, date formatting/timezone behavior, file validation, and API error behavior. Use backend enforcement as authoritative and present its rejection in patient-friendly language.
- All patient records must continue to use the existing authenticated API and the same configured EHR Nexus backend as the web portal. Do not add mock data, Android-only clinical storage, direct Firestore access, or a parallel source of truth.
- After a request/upload/detail action, refresh the relevant authoritative data and display the server-confirmed result. Refresh appropriately when the patient returns to a screen so web changes become visible on Android. Keep any local persistence limited to safe operation recovery already used by the app; it must not override current server records.
- Trace and double-check likely bugs: wrong patient scoping, duplicate or missing records across pages, wrong finalized/status filtering, stale data after refresh, loading that never ends, retry paths that cannot recover, paging key collisions, broken back/navigation, empty/error state overlap, malformed/null fields, date/time inconsistencies, keyboard/scroll clipping, document download failure, upload/replacement state loss, and accidental clinical-content exposure.
- Fix confirmed bugs within patient-only Android code. Do not conceal a backend or web defect by silently changing the displayed record or weakening validation. Report out-of-scope defects without editing their files.
- Run focused existing Android checks/tests relevant to these patient features, and add or adjust patient-only tests when needed to protect changed behavior. Do not modify web or doctor tests. Report the exact checks run and any environmental limitation; do not claim a check passed unless it did.

## Keep the Android UI uncomplicated

- Use native Compose patterns, clear section titles, concise labels, readable cards, appropriate spacing, touch targets, TalkBack labels, and ordinary back/scroll/keyboard behavior.
- Keep each screen focused: a brief explanation, the records or action the patient came for, and only the controls needed to navigate those records.
- Preserve a small, consistent set of patient destinations. Do not duplicate destinations across tabs, More, and the drawer unless the existing app intentionally provides that route.
- Provide clear first-load loading, retryable failure, no-records, no-matches, refreshing/stale, and success feedback where applicable. Do not show a blank screen or infinite spinner after a failed request.
- Prefer concise, plain language and familiar patient terms. Avoid internal API terms, verbose policy copy, decorative counters that do not help patients, complex filter stacks, and unnecessary confirmation screens.
- Keep clinical information factual and attributed to the care team. Do not add patient-facing diagnosis interpretation or treatment advice.

## Completion checklist

1. You inspected the web source and backend contracts for all four areas before editing Android.
2. You identified actual patient Android gaps and preserved correct progress and safeguards already in place.
3. Android diagnoses, medications, visit history, and records/certificates follow the web/backend patient workflows, record filters, status meanings, and validation, presented simply for mobile.
4. Any new screen is justified by a specific missing patient task and is the smallest useful addition; no duplicate or speculative screens were added.
5. Confirmed Android patient bugs were fixed or clearly reported; appropriate existing patient checks were run and their results reported.
6. No file under `frontend-web/`, backend source, Android doctor flow, or risky shared code was changed. State this explicitly and list all changed files.
7. Summarize the key web patterns followed, Android UX decisions, validation/data-scope decisions, bugs found/fixed, tests/checks run, and any out-of-scope issue left for separate work.

Before finishing, review the complete diff and verify every modified file is within the strict patient-only Android scope. Do not overwrite or revert user changes.

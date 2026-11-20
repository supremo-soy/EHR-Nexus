# Prompt: Refactor the Android doctor portal from the EHR Nexus web reference

You are working in the EHR Nexus repository. Improve only the **Android doctor-user portal** in `android-app/`. The web doctor portal in `frontend-web/` is the reference for doctor workflows, visual hierarchy, user-facing statuses, validation, filters, and data behavior.

First inspect the web doctor implementation thoroughly, then inspect the current Android doctor implementation and its in-progress changes. Preserve the working pieces. Refactor Android only where it does not yet provide a clear, usable, native equivalent of the doctor workflow. Do not make the Android app more complex merely to reproduce desktop layout.

## Strict scope boundaries

- Read all relevant web and backend code, but **do not edit any file in `frontend-web/`, `backend-api/`, `Ai-System/`, or `clinical_core/`**.
- Do not change patient-role Android screens, patient navigation, patient state, patient workflows, or their presentation. Keep the patient portal working exactly as it is.
- Restrict edits to Android doctor-specific screens, doctor-specific state/presentation, and the Android app shell/navigation only where needed to replace the doctor bottom navigation with a doctor left-side navigation.
- Do not change shared API contracts, backend validation, Firebase security rules, or server data models. If a missing shared/API/backend capability blocks accurate Android parity, leave it untouched and report the smallest required change separately.
- Do not revert, overwrite, or discard existing user changes. Inspect `git status` first and treat existing changes as owned by the user.
- Do not create mock records, parallel storage, or Android-only versions of clinical data.

At completion, inspect the diff. Every changed source file must clearly serve the Android doctor experience or the Android shell required for doctor-only sidebar navigation. Explicitly state that web, backend, and patient-role code were not changed.

## Inspect the web portal before implementation

Read the full doctor portal flow, supporting components, helpers, and API operations. Do not rely only on page labels or screenshots. At a minimum inspect:

- `frontend-web/src/layouts/DashboardLayout.jsx`: doctor navigation, global patient search, notifications, account/settings behavior, responsive layout, and the doctor menu structure.
- `frontend-web/src/pages/DoctorDashboard.jsx` and the dashboard components it uses: care metrics, waiting-room queue, charts, alerts, actions, loading, refresh, error, and empty states.
- `frontend-web/src/pages/Appointments.jsx`, `Orders.jsx`, `Consultation.jsx`, `Laboratory.jsx`, and `PatientRecord.jsx`.
- `frontend-web/src/pages/doctor/DocumentApprovals.jsx`, `StaffManagement.jsx`, and `FeedbackReview.jsx` when each is a reachable doctor destination.
- `frontend-web/src/pages/workspace/`, `frontend-web/src/components/workspace/`, `frontend-web/src/components/consultations/`, `frontend-web/src/components/orders/`, `frontend-web/src/components/appointments/`, and doctor-specific utilities/services under `frontend-web/src/utils/` and `frontend-web/src/services/`.
- The web routes and `FrontendAPI` calls used by each doctor task.

Trace the matching backend routes and services read-only. Confirm authorization, doctor/patient assignment scope, server-side validation, concurrency/revision checks, idempotency/recovery, document access, clinical signing, order and medication rules, appointment/payment restrictions, and diagnostic-review safeguards. The backend is authoritative where web and Android differ.

## Inspect Android before designing changes

Trace the active doctor routes from `android-app/app/src/main/java/com/example/ehrnexus/ui/EhrNexusApp.kt`. Then inspect all current doctor screens, state classes, models, navigation, API call sites, and doctor tests, including:

- `ui/screens/doctor/DoctorDashboardScreen.kt`, `PatientListScreen.kt`, `DoctorChartScreen.kt`, `ConsultationListScreen.kt`, `ConsultationScreen.kt`, `ClinicalOrdersScreen.kt`, `SchedulingScreen.kt`, `DiagnosticsScreen.kt`, `DiagnosticSourceScreen.kt`, `DiagnosticAnalysisPanel.kt`, `DocumentApprovalsScreen.kt`, `StaffManagementScreen.kt`, `WorkspaceEditorScreen.kt`, and supporting dialogs.
- Doctor state under `ui/state/`, including workflow, scheduling, orders, clinical history, approvals, clinic staff, diagnostic source, and diagnostic analysis state.
- `data/model/NativeNavigation.kt`, `ui/components/DoctorNavigationDrawer.kt`, `NativeChrome.kt`, and all doctor navigation handling in `EhrNexusApp.kt`.
- `data/api/EhrApiService.kt`, session/auth code, Firebase initialization/configuration, and existing test contracts. Read these to understand integration; do not alter shared API definitions unless the file is demonstrably doctor-only and no patient behavior can be affected.

Identify actual gaps first. Retain established security, ownership, recovery, and clinical safeguards. Do not delete working screens or create duplicate destinations just because a desktop page has a different layout.

## Doctor left-side navigation

Replace the doctor role's bottom navigation with a left-side navigation that reflects the web doctor portal’s main destinations:

1. Dashboard
2. Patients
3. Consultations
4. Clinical Orders
5. Diagnostics
6. Scheduling
7. Document Approvals
8. Staff Management, if the signed-in doctor is authorized for it

Use the existing doctor drawer/sidebar components when they are suitable, but integrate them into the active app shell rather than leaving them unused. Maintain a clear selected state, brand area, clinician identity, settings/account access, notifications, and sign-out action. Do not expose a destination that the current doctor lacks permission to use.

Make the sidebar responsive and usable:

- On wider displays, keep the doctor navigation visibly anchored on the left.
- On narrow phones, provide a discoverable, accessible left-side drawer opened from the top bar. Do not force a permanently narrow sidebar that makes clinical content unusable.
- Remove the doctor bottom bar only after every doctor destination remains reachable from the left navigation.
- Preserve back behavior for editors and detail screens. Do not treat an unsaved consultation, order, schedule, or review as a safe tab switch without keeping existing unsaved-work safeguards.
- Do not alter patient navigation while making this change.

## Functional parity, without copying desktop literally

For every reachable doctor area, compare Android to web and make Android follow the same server-backed process, validations, filters, and state transitions. Use a concise phone-friendly presentation with native Compose patterns.

### Dashboard and patient directory

- Match the web dashboard’s clinically useful metrics, queue/worklist, refresh, loading, error, stale-data, and empty states where data is supported by Android’s existing APIs.
- Provide patient search and directory filtering that respect the same doctor scope and status rules as web. Do not match patients by name/email outside server-authorized results.
- Ensure patient selection opens the correct doctor-scoped chart/workspace and cannot leak a record outside the doctor’s allowed assignment/scope.

### Consultations and patient chart

- Preserve the same staged workflow as the web: patient context, history, assessment, consultation notes, orders, review, required validation, clinical completion/signing, and safe recovery of interrupted work.
- Match required fields, limits, date/measurement formatting, status meanings, source-data provenance, signed-note immutability, addenda behavior, and revision/concurrency handling.
- Show only clinical information authorized for the doctor and selected patient. Do not expose draft content to unrelated views or accept an untrusted patient ID from the UI.
- Keep forms readable on phones: logical sections, progressive disclosure where useful, keyboard-safe scrolling, clear field errors, and a visible review/confirmation before irreversible clinical actions.

### Clinical orders and medications

- Follow the web rules for creating, editing, linking, submitting, cancelling, and displaying orders, prescriptions, lab requests, and associated documents.
- Implement the same meaningful search, filters, statuses, pagination/loading-more behavior, retry paths, and empty states that the web provides for the available endpoint data.
- Preserve order assignment, patient/consultation linkage, idempotency, document-status handling, and server confirmation. Do not show a local submission as final before the server confirms it.

### Scheduling and appointments

- Match the web appointment workflow: availability, clinic-local dates/times, allowed duration, status changes, expected revision/conflict handling, cancellation/reschedule restrictions, and any payment-related state visible to a doctor.
- Use server-returned availability and current appointment state. Do not derive availability or financial eligibility from stale local values.
- Make day/list views, filters, appointment details, and doctor actions clear on both phone and tablet.

### Diagnostics, source documents, and AI-assisted work

- Follow web/backend scope and review rules for diagnostic sources, uploaded originals, scan/processing state, document review, observation verification, findings, AI analysis, clinician review/correction, and feedback.
- Keep AI outputs clearly separated from clinician-approved information. Require the same review and confirmation steps as web before clinical use.
- Do not expose raw storage links, hidden metadata, another patient’s document, or unverified conclusions.

### Document approvals, staff, feedback, notifications, settings

- Reproduce doctor-accessible web workflows only where the Android app has supporting API contracts. Keep role/clinic authorization, request status transitions, signing/approval restrictions, document release behavior, staff-invitation checks, and feedback review rules aligned with web/backend.
- Ensure every visible action has its working handler, current loading state, server error state, disabled/busy state, confirmation when needed, and an understandable success or recovery state.
- Keep notifications and account/settings connected to the existing signed-in account/session, not separate local data.

## Firebase and data integration

The Android and web portals must show and change the same records through the existing EHR Nexus authenticated architecture.

- Inspect the existing Firebase initialization, `google-services.json` setup, Firebase Authentication session handling, token refresh/session invalidation, API base URL selection, Retrofit authorization interceptors, and backend identity resolution.
- Confirm Android uses the same Firebase project/configuration and authenticated identity expected by the configured backend. Do not insert secrets in source, create a second Firebase app/project, or switch clinical data to direct Firestore reads.
- Follow the current architecture: if clinical data is served through the authenticated backend API, keep it there. Firebase authentication/session state must support those API calls; it must not become a bypass for backend authorization or Firestore rules.
- Refresh authoritative server data after successful doctor actions and when returning to active worklists/screens, so web changes appear on Android and Android changes appear on web. Do not let cache data override a newer server record.
- Preserve existing session expiry, reauthentication, logout, role checks, safe errors, and patient-ownership/doctor-assignment protections.

## Design, accessibility, and quality

- Follow the web’s visual character: clear white/surface cards, restrained clinical color cues, readable hierarchy, meaningful status badges, and calm professional copy. Adapt it to Android instead of copying desktop grid density.
- Use consistent text styles and adjust typography when needed for readability on small screens. Avoid tiny text, horizontal clipping, crowded rows, and unexplained icons.
- Use large touch targets, TalkBack labels, focus-safe controls, keyboard/inset-safe forms, visible loading/error/empty states, and sensible screen-reader status messages.
- Each filter, search, sort, pagination/load-more, refresh, primary action, secondary action, and button shown in the doctor UI must work. Remove a control only if its task is unavailable under the current server contract and the UI gives a clear explanation where needed.
- Check null, malformed, partial, and stale API records; rapid repeated taps; rotation/recreation if covered by the current architecture; pagination duplicates; failed upload/scan/retry; failed save/submit; conflicting updates; expired sessions; navigation/back behavior; and all doctor role/clinic scope boundaries.
- Keep product wording concise and clinically appropriate. Do not add medical advice or make an AI result sound like a final diagnosis.

## Verification and delivery

1. Run `./gradlew.bat compileDebugKotlin` and resolve compiler errors and newly introduced warnings.
2. Run `./gradlew.bat testDebugUnitTest`; add focused Android doctor tests only where they protect changed behavior, such as sidebar routing, date/status presentation, validation, or safe workflow state. Do not alter web or patient tests.
3. Inspect `git status` and `git diff`. Confirm source changes are restricted to Android doctor-specific files plus the Android shell/navigation files needed for doctor sidebar behavior. Confirm no files under `frontend-web/`, backend services, or patient-role code changed.
4. Provide a concise summary of: web workflows inspected; Android doctor gaps addressed; sidebar behavior on wide and narrow screens; data/Firebase/session verification; validation and workflow parity decisions; bugs found and fixed; files changed; tests/checks run; and any blocked backend/shared contract gap left untouched.

Before finishing, review every changed doctor button and filter against its web counterpart and confirm it has a valid server-backed action, safe busy/error behavior, and the same data scope.

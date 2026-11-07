# Prompt: Refine Android doctor dashboard, patient directory, and consultations from the web reference

You are working in the EHR Nexus repository. Improve only the **Android doctor portal** UI and workflows in `android-app/`, concentrating on the doctor dashboard, doctor navigation, patient directory/patient chart, and consultations. The web doctor portal under `frontend-web/` is the source of truth for doctor-facing design, visible features, validation, filters, workflow steps, status meanings, date/time presentation, and data behavior.

The Android doctor portal already has recent work in progress. Inspect it first, preserve working behavior, and refactor only confirmed gaps. The result must feel like one coherent mobile adaptation of the web portal: clear, professional, responsive, and simple to use. Do not copy desktop spacing or dense layouts onto a phone.

## Strict scope and safety boundary

- Read the web and backend code thoroughly, but **do not edit anything under `frontend-web/`, `backend-api/`, `Ai-System/`, or `clinical_core/`**.
- Do not change Android patient screens, patient navigation, patient data/state, or patient workflows.
- Limit source edits to Android doctor-specific screens/state/presentation and the Android app-shell or doctor sidebar components required for this doctor-only navigation/UI refinement.
- Do not alter shared API contracts, backend business rules, Firebase project/security configuration, server data models, or Firestore rules. If a web feature needs missing server support, leave it unimplemented and report the smallest needed backend/shared contract change separately.
- Do not replace authenticated API data with direct Firestore reads, mock data, local clinical data stores, or hard-coded workflow states.
- Inspect `git status` before editing. Preserve all pre-existing changes; do not revert, overwrite, or discard them.

Before completion, inspect `git diff` and verify every changed file belongs to Android doctor UI, doctor state/presentation, or doctor-only app-shell navigation. State explicitly that web, backend, Firebase configuration/rules, and patient Android code were not changed.

## Inspect web first, in full

Read and trace the actual rendering, helpers, and API calls before changing Android. At minimum inspect:

- `frontend-web/src/layouts/DashboardLayout.jsx`: web doctor sidebar, header, global patient search, notifications, account/settings behavior, and responsive design.
- `frontend-web/src/pages/DoctorDashboard.jsx` plus the dashboard cards, waiting-room queue, charts, and AI insights components it uses.
- `frontend-web/src/pages/PatientRecord.jsx` and the patient directory/list page or component used by the doctor portal, including patient filters, search, paging, status edits, add-patient flow, and record-opening behavior.
- `frontend-web/src/pages/Consultation.jsx`, `frontend-web/src/pages/workspace/`, `frontend-web/src/components/workspace/`, and consultation components/utilities for workflow tabs, draft/recovery, validation, review, signing/completion, notes, history, diagnoses, orders, and diagnostics.
- The relevant `FrontendAPI` operations and helpers under `frontend-web/src/services/` and `frontend-web/src/utils/`.

Read backend routes/services only to verify doctor scope, authorization, ownership, validation, idempotency/recovery, revision conflicts, clinical signing, documents, and data shapes. The backend is authoritative when the web and Android behavior differ.

## Required Android refinements

### Doctor dashboard

- Remove the Android-only **“Your clinic is connected”** content/card/section. It has no equivalent in the web doctor dashboard.
- Match the web dashboard’s structure and information hierarchy as closely as the available Android data/API supports: clinical overview heading, welcome/context, refresh, Find Patient, Start Consultation, dashboard metric cards, waiting-room/up-next content, activity/chart content, and alerts/insights.
- Do not invent metrics or dashboard sections that the web does not use. Preserve only data-backed, useful mobile summaries.
- Make every displayed dashboard card/action navigate to the matching doctor destination and use current authorized server data.
- Keep clear loading, refresh, error, stale-data, and empty states consistent with web wording and behavior.
- Remove the floating or bottom-right **“New Visit”** button. Use the web-equivalent Start Consultation/Find Patient paths instead.

### Notifications and doctor sidebar

- Remove **Notifications** from the doctor sidebar navigation. Notifications must not appear as a sidebar destination.
- Add the existing notification action to the dashboard’s top-right/header area, using the current authenticated notification source and unread-count behavior. It must open the existing notification screen and refresh/update its unread state safely.
- Keep left-side doctor navigation for the doctor role. On tablets/wide displays it should remain visibly anchored to the left; on a narrow phone it should be an accessible left drawer opened from the top bar.
- Ensure the sidebar still contains the web-equivalent doctor destinations: Dashboard, Patients, Consultations, Clinical Orders, Diagnostics, Scheduling, Document Approvals, and Staff Management when authorized.
- Keep profile/settings and logout accessible. Do not change patient navigation.
- Every sidebar selected state, top-bar menu action, notification action, and route must work. Preserve editor/detail back behavior and existing unsaved-work safeguards.

### Patients and patient chart

- Thoroughly compare Android’s doctor patient directory and patient chart against the web doctor patient UI. Make Android use the same useful hierarchy: patient identity, MRN, demographics, active problems/status, contact details where authorized, concise record actions, and clear routes into the clinical chart/workspace.
- Match web search, patient status and gender filters, paging/load-more behavior, refresh, add-patient action, status update validation, optimistic/concurrent update safety, and failure recovery wherever the Android API contract supports them.
- Keep the phone layout readable. Use cards or an adaptive list rather than desktop table density. Avoid excessive nested panels, cramped controls, tiny typography, horizontal clipping, and controls that require precision tapping.
- Ensure every visible button, filter, paging control, search clear action, patient status control, and patient card action has a working server-backed handler and disabled/busy/error state.
- Preserve doctor/patient authorization. Patient search and chart selection must use server-authorized records and cannot reveal patients outside the doctor’s permitted scope.

### Consultations

- Inspect the web consultation list and workspace in detail, then make Android’s consultations list, patient selection, active/draft workflow, history, clinical notes, assessment, orders, diagnostics, review, and completion/signing behavior follow the same validated process.
- Match web validation requirements, field limits, dates/times, status labels, warning/review steps, draft recovery, revision/conflict handling, idempotency, and final signed-record boundaries. Treat server validation as the authority.
- Do not reveal finalized clinical content where the web/backend does not permit it, and do not present a draft save or local action as clinically complete until the backend confirms it.
- Use a logical, phone-friendly sequence rather than squeezing desktop workspace columns onto mobile. Keep the current workflow state visible, sections easy to reach, forms keyboard-safe, and validation errors placed near their relevant field/action.
- Make consultation queue filters, search, pagination/load-more, patient selection, dates, status badges, retry states, and empty states match web behavior as closely as available Android data permits.
- Review every consultation action: start, resume, save/recover draft, navigate between sections, create/update orders, open diagnostic evidence, review, sign/complete, exit/back, and retry. It must either work through the current backend contract or be omitted with a clear reason.

## Visual and accessibility quality

- Follow the web’s visual tone: calm clinical surfaces, restrained colors, meaningful status badges, clear titles, and readable hierarchy. Adapt it for Android screens.
- Adjust fonts, line heights, spacing, button labels, and card layout where needed to prevent crowding. Prefer concise plain language.
- Use accessible tap targets, labels for TalkBack, keyboard/inset-safe scrolling, content that wraps instead of clipping, and visible focus/loading/error state.
- Do not add decorative cards or dense filter rows that make common doctor work harder. Use filters only when they correspond to web behavior and available server data.

## Data, Firebase, session, and cross-client consistency

- Inspect the existing Android Firebase Authentication/session setup, current API authorization flow, Retrofit/session invalidation, and configured Firebase project. Confirm that Android doctor actions use the same authenticated identity and backend records as web.
- Preserve the existing architecture. Clinical data must remain in the existing authenticated backend/API path if that is how web works; Firebase authentication must support the API session and must not bypass backend authorization through direct Firestore reads.
- Refresh authoritative server data after mutations and on return to active doctor screens so data created or changed in web appears on Android and Android changes appear in web.
- Preserve role checks, doctor assignment scope, token/session expiry, reauthentication, safe error messages, and logout behavior.

## Bug review and verification

Check and fix confirmed Android doctor-only bugs involving:

- dead sidebar/header/dashboard buttons;
- notification badge/action errors;
- wrong navigation or back behavior;
- cramped/reflowing layouts on phone widths;
- filters/searches that do not reset paging or return stale data;
- duplicate/missing records across pages;
- loading states that never clear;
- server errors without retry/recovery;
- null/malformed records and date/time inconsistencies;
- rapid taps and duplicate submissions;
- stale draft/revision conflicts;
- patient/doctor authorization scope mistakes;
- Firebase/session/API mismatch and expired-session handling.

Run `./gradlew.bat compileDebugKotlin` and resolve errors and newly introduced warnings. Run `./gradlew.bat testDebugUnitTest`; add focused doctor Android tests only when they protect changed dashboard/navigation, patient-directory, consultation presentation, validation, or workflow behavior. Do not modify web or patient tests.

Before finishing, inspect `git status` and the complete diff. Provide a concise report of web screens inspected, Android doctor changes, removed dashboard/sidebar elements, notification placement, data/session integration checks, bugs fixed, changed files, and exact verification results.

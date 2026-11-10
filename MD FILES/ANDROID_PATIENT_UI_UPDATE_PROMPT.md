# Prompt: Simplify and align the Android patient portal with EHR Nexus web

You are working in the EHR Nexus repository, which contains both `frontend-web` and `android-app`. Inspect the current implementation before changing anything. Update the **Android patient experience only** so it is easy to use on a phone and follows the patient-facing web portal’s established design, workflows, business rules, and validation. Keep the Android experience focused and uncluttered; do not reproduce the web layout literally or add features just to make the screens look equivalent.

## Strict scope boundary

You may read the web and backend code to understand expected patient workflows, validation, and API behavior, but **do not edit any files under `frontend-web/`**. Do not change web screens, styling, validation, services, tests, or configuration.

Within `android-app/`, limit edits to the **patient role’s** screens and behavior. Do not change doctor-role screens, navigation, state, workflows, or behavior. Do not modify shared Android components, navigation, API clients/models, themes, or other shared code if the change could alter or risk affecting the doctor experience. Prefer patient-specific implementations. If a shared-code or backend change appears necessary, stop short of making it; explain the need and propose the smallest change separately for approval. Do not make broad refactors or opportunistic cleanup outside the patient-only scope.

Before editing, identify the exact files that are patient-only and confirm that shared files are not required. At completion, review the changed-file list and diff: every changed file must be clearly limited to the Android patient experience or this prompt. Revert any out-of-scope edits you introduced, without disturbing pre-existing user changes.

## Start with the current implementation

Read the web patient portal and Android patient screens, state/view models, navigation, API service, and relevant backend endpoints before editing. In particular, inspect:

- Web: `frontend-web/src/layouts/PatientLayout.jsx`, `frontend-web/src/pages/patient/`, `frontend-web/src/components/appointments/PatientAppointmentList.jsx`, `RequestAppointmentModal.jsx`, `AppointmentCheckoutModal.jsx`, and the patient/appointment presentation and validation helpers under `frontend-web/src/utils/`.
- Android: `android-app/app/src/main/java/com/example/ehrnexus/ui/EhrNexusApp.kt`, `data/model/NativeNavigation.kt`, `ui/components/PatientNavigationDrawer.kt`, `ui/screens/patient/PatientCareScreens.kt`, `PatientBookingScreens.kt`, `PatientScreens.kt`, the patient state classes under `ui/state/`, and `data/api/EhrApiService.kt`.
- Backend: read the routes/services that implement patient records, appointments, quotes, availability, booking changes, payments, documents, and requests. Treat backend validation and authorization as authoritative; do not edit backend files under this task.

The Android app already has a native Compose patient portal, a compact bottom navigation with a More destination, paged care-record screens, appointment request/recovery and hosted sandbox checkout flows, and safeguards for uncertain submissions. Preserve useful existing behavior. Some older screens in `PatientScreens.kt` may be legacy; confirm which routes are active before modifying or deleting anything.

## Patient-facing outcome

Make the patient’s common tasks easy to find and complete with clear labels, readable cards, sensible spacing, accessible tap targets, and plain-language status messages. Use the web portal as the source of truth for visual tone and patient workflow, while using Android-native patterns such as Compose components, bottom navigation, system date/file pickers, back behavior, and lifecycle-aware refresh.

Keep the primary navigation short and predictable. Use the existing bottom tabs and More menu where appropriate; avoid duplicating every section across the bottom bar, drawer, and More. Make sure every existing patient destination remains reachable. Prefer familiar patient labels such as **Home**, **Appointments**, **Medications**, **Records**, **Visit history**, and **Orders** over internal terminology. A patient should be able to recognize whether an appointment is requested, awaiting clinic approval, confirmed, awaiting payment, or complete.

Keep the main dashboard concise: a welcome/health overview, a useful next appointment or request action, a small set of meaningful care summaries, and clear paths to the patient’s records. Avoid excessive counters, decorative sections, repeated explanations, or exposing technical terms. Keep long lists searchable/filterable only where that is genuinely useful, and make pagination or loading of more records obvious.

## Web workflow and validation parity

Compare actual web and backend behavior, then make Android follow the same rules and explain them clearly:

- **Appointments:** show upcoming and historical appointments with consistent status wording, clinic-local dates/times, useful search/filtering, loading/error/empty states, refresh, and clear retry actions. Requesting a visit must use server-provided doctor/clinic choices, current availability, a server fee quote and policy, explicit acceptance of the quoted policy, and the same appointment creation semantics as web. Show that a request is not confirmed until the clinic approves it.
- **Appointment edits and payments:** match the web/backend eligibility rules for cancellation, rescheduling, approval, and payment. Obtain live availability for a selected date; never accept a stale or unavailable slot. Preserve revision/conflict handling, policy/quote acceptance, payment deadlines, and restrictions for paid or checkout-attached bookings. Payment must remain hosted and sandbox-only wherever the current system is sandbox-only. Never treat returning from a payment provider or opening a URL as payment proof; show only backend-verified status. When an outcome is uncertain, retain/recover the exact operation and prevent accidental duplicate bookings or payments.
- **Patient records:** diagnoses, finalized visit notes, medications, orders, documents, and document requests must use the same patient scope, status filters, record meanings, and authoritative API data as web. Present signed/finalized clinical information as read-only, keep amendments distinct, and do not imply that a patient upload is clinically verified. Preserve the existing upload file type/size, scanning, review, and replacement safeguards.
- **Validation and feedback:** mirror web field limits and validation, date/time-zone rules, required/optional fields, server errors, retry behavior, and confirmation steps. Validate input for usability on-device, but rely on backend validation for enforcement and display server rejections safely. Avoid silently dropping invalid data or presenting stale content as current.

Do not infer or hard-code a business rule from a screen alone. Trace it to the web helper and backend contract. If web and Android currently disagree, use the backend as the authority, align the Android patient experience within the strict scope above, and document any web/backend defect without changing web, backend, or doctor-role code.

## Shared data and cross-device consistency

Web and Android must read and write the same patient records through the existing authenticated backend/API and the same configured EHR Nexus environment. Do not create a parallel Android-only record store, mock source of truth, Firebase direct-read path, or client-side duplicate of clinical data. Do not change API payloads, shared Android API code, or backend behavior in this task. If inspection reveals a necessary shared contract change, leave those files untouched and report the smallest proposed change separately.

After a successful mutation, refresh the authoritative server data and show the saved server response. Refresh on returning to a patient screen and after relevant operations so changes made in web appear on Android and changes made in Android appear on web. Keep any locally retained operation data limited to safe idempotency/recovery needs already supported by the app; do not let cached clinical data override newer server data. Preserve patient ownership checks, role/session scoping, safe error handling, and privacy protections.

## Design and implementation constraints

- Keep the interface calm, mobile-first, and accessible; use concise copy, clear hierarchy, readable contrast, and adequately sized touch targets.
- Provide distinct loading, first-load error with retry, empty, stale/refreshing, and success feedback states where relevant.
- Do not put long workflows into an unstructured wall of fields. Use a short, understandable sequence with a clear review and confirmation when the action has meaningful consequences.
- Keep medical information factual and attributed to the clinic; do not add diagnosis, treatment, refill, or clinical decision behavior.
- Avoid broad refactors or changes to doctor, secretary, admin, backend, or web code while doing this patient Android task.
- Reuse existing Compose components, state classes, API operations, and models when they are correct. Remove or consolidate only verified dead/duplicate patient UI code.
- Keep accessible labels and meaningful status text for TalkBack, and ensure screens work on narrow devices, with scrolling and the soft keyboard visible.

## Completion criteria

1. Android patient navigation is simple, consistent, and all patient workflows remain discoverable.
2. Dashboard, appointment, medication, diagnosis, orders, visit-history, document, and request screens have clear loading, failure, empty, and success states appropriate to their data.
3. Appointment requests, edits, quote/policy acceptance, and payment feedback follow the same validated backend process as web, including safe handling of conflicts and uncertain outcomes.
4. Patient data displayed or changed on either client comes from the same authenticated backend records and is refreshed so cross-device changes become visible.
5. No patient-facing Android change weakens authorization, privacy, clinical record immutability, upload review, or payment safeguards.
6. Every implementation change is confined to Android patient-specific code. Summarize changed files, behavior parity decisions, any remaining web/backend mismatch, and the verification performed. List any shared-code changes that would be needed as recommendations only; do not apply them.

Before finishing, review the diff for patient-scope correctness, unintended workflow changes, duplicate navigation, and any UI copy that could make a pending request, unverified upload, or unconfirmed payment sound final.

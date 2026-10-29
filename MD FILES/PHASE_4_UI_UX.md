# Phase 4: UI behavior and usability

> Historical implementation evidence. For the current four-role scope, contracts, engine/payment limits, and release acceptance, see [QUALITY_CONTRACTS_AND_PERMISSIONS.md](QUALITY_CONTRACTS_AND_PERMISSIONS.md) and [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Historical test counts and pending items below are not current release status.

Implemented locally on 8 October 2026. This release corrects the Phase 4 source issues U01-U06 and adds regression coverage. Real clinician usability, screen-reader/viewport acceptance, physical Android device tests, password-reset delivery, and staging/deployment acceptance remain open. No live patient records or deployed services were changed. Clinical ML remains disabled pending the Phase 3 release gate.

## Changes

| Issue | Implemented behavior |
| --- | --- |
| U01: Draft reliability | Private server drafts carry a revision. Writes and clears check it in a Firestore transaction. An outdated tab/device receives 409 and cannot overwrite or resurrect a cleared note. Autosave reports acknowledged persistence, pending edits, offline/failure and conflicts. Recovery retains local text until Restore is explicitly chosen. Browser close and navigation out of an unsaved encounter are guarded. |
| U02: Accurate metrics | Dashboard figures use persisted records, explicit Asia/Manila clinic days, actor/available clinic scope, active/archive filters, ordered appointments and signed activity. Chart selectors change the actual dated dataset. Simulated growth, infrastructure throughput/load, and claimed AI/database readiness were removed. Directory name-prefix/status/gender filters run before pagination, including explicit inactive-record selection. |
| U03: Visible request failures | Shared JSON handling preserves HTTP status/message and distinguishes unreadable responses. Failed reads reject instead of returning empty datasets or fabricated zeros. Dataset boundaries show denied/not-found/offline/unavailable states and Retry. Older failed reads do not replace newer successful data. Lab/history/summary, search and notification failures have visible recovery surfaces. |
| U04: Accessibility and narrow layouts | Workspace and portal sidebars have narrow-screen selectors; primary headers wrap and the content can shrink. Shared dialogs have names, modal semantics, initial focus, Tab/Shift-Tab trapping, Escape, focus restoration, background isolation and nested-dialog handling. Login/profile/clinical fields have connected labels or accessible names. Draft, request and notification statuses have live announcements; keyboard focus and reduced-motion styles are supplied. Charts include readable data tables. |
| U05: Working controls | Password recovery calls Firebase with generic account confirmation. Remember selects session/local Firebase persistence before sign-in; session persistence is the shared-device default. Inactivity logout still applies. Unimplemented prescribing PIN, treatment/notification switches, two-factor controls and admin settings navigation were removed; display/theme controls work. |
| U06: Clinical context | A persistent patient/DOB/encounter/allergy banner remains visible in the workspace. Step navigation retains booked appointment context. Temperature explicitly displays C/F; weight/height and other inputs identify their supported units. Optional AI summaries/rankings can be opened intentionally. Feedback review records a documented outcome with server revision checks and does not update models. Signed structured measurements with known units supply vital charts; free-text guesses are excluded. |

## Draft contract and recovery

`GET /patients/{patientId}/draft` returns `{ draft: null | { formData, savedAt, revision }, revision }`. Existing drafts without a revision begin at zero. Expiry hides recovery content but retains the stored revision. A write sends `{ formData, expectedRevision }`; a clear sends `DELETE .../draft?expectedRevision=N`. Both return the next revision. A clear keeps an empty tombstone to protect against stale writes. Stored content remains private to its actor and patient; each actor/patient has one private draft, rather than multiple parallel draft slots. Recovery displays its source appointment or unscheduled encounter.

The web queue serializes writes and advances its revision only after acknowledgement. A response for older content cannot label newer edits as saved. A conflict pauses autosave. Reload fetches the current server version for explicit review; it does not immediately replace local text. Restore replaces the editor contents with the selected recovered draft. Discard is revision guarded. Save-and-leave requires an acknowledgement for the current content; refresh/tab-close warns while edits or a save are pending.

Android signing recovery reads and advances the same revision for saves and clears. A conflict instructs the clinician to reopen the encounter. A failed draft cleanup cannot undo a successful signed consultation. Private autosaves do not themselves create unsigned public consultation records.

## Dashboard definitions

- Today appointments: supported open/completed statuses on the current Asia/Manila date, excluding archived/merged/deleted/inactive patients. Cancelled/declined appointments do not count.
- Draft consultations: persisted consultation documents with status Draft in the displayed scope. Private autosave slots are separate from these clinical records.
- Results awaiting review: canonical linked results in submitted, extracted or legacy ready state. Verified results and unresolved legacy identities do not count. Original legacy collections require the reviewed Phase 2 migration before appearing as canonical records.
- Active patients: active resolved records; a doctor's dashboard is limited to patients linked through that doctor's appointments, consultations or orders. Other authorized staff see available clinic records.
- Chart: unique patients with finalized consultations per signed clinic day, with separate last-seven-day and previous-seven-day datasets. Multiple signed notes for a patient on one day count once. Missing dates are not converted into invented activity.
- Recent patients: dated signed activity ordered descending. Today's open appointments are ordered by actual parsed start time and carry appointment IDs when opened.

If a user profile has a clinicId, or CLINIC_ID is configured on the gateway, dashboard queries select matching record clinicIds. If neither exists, the UI explicitly identifies the single-clinic database assumption. This reporting filter does not establish organization isolation across every API. Do not enable it against unassigned records and interpret excluded records as no workload; review/backfill identifiers in staging first. Full organization authorization, indexed queries and aggregates remain operational work.

The compatibility directory reads and filters records before slicing stable name/ID pages, so archived records cannot shorten pages. Unpaginated reads no longer silently stop at 50 records. Indexed bounded queries and read-cost/latency acceptance remain in Phase 5.

## Requests and account behavior

Reads have a 20-second request timeout; mutations have 60 seconds. A timeout reports an unconfirmed result. There is no automatic mutation replay. Signing retains its idempotent command for a retry; other changes must be checked against server state before resubmitting. Server-denied actions remain denied. Optional AI suggestions wait for the actual task outcome and report failure/timeout instead of inserting undefined text.

The password-reset code is tested with mocked Firebase calls; no email was sent during this work. Shared-device sign-in selects browser session persistence; choosing remember selects browser local persistence. Neither writes clinical note content to browser storage. The existing 15-minute inactivity policy remains, with an accessible warning and an explicit extension action.

Theme settings persist their existing nonclinical preference. Unsupported security, notification and prescribing switches are absent. AI feedback review is available to Doctor/Administrator roles at the dashboard feedback page and to administrators in their portal. The gateway still requires a linked prediction, a pending review status, a reviewed outcome and a specific rationale. Reviewed feedback remains trainingEligible=false.

## Verification

Local synthetic checks passed:

| Check | Result |
| --- | --- |
| Backend unit/endpoint suite | 73 tests |
| AI service authenticated contract suite | 7 tests |
| Web draft/completion/prescribing/UI/API/session suite | 39 tests |
| Browser-storage privacy suite | 2 tests |
| Real demo Firestore workflow suite | 9 tests |
| Android JVM suite | 9 tests |
| Total | 139 tests |
| Web production build | Passed; existing large-bundle warning remains |
| Phase 4 core web lint | Passed for changed core routing, draft/navigation hooks, shared dialog/request/navigation components, API/session helpers, dashboard/chart, feedback review and clinical history/command helpers |
| Android Kotlin compilation | Debug, release and instrumented-test sources passed; device instrumentation was not executed |

Regression cases exercise actual Flask endpoints and React behavior. The emulator test races two real Firestore draft transactions: one commits, the other returns 409. A clear advances the revision and blocks stale resurrection. Other checks cover owner scope, invalid revisions, pagination across archives, filtered pages, UTC/clinic date boundaries, exact doctor/clinic counts, duplicate signed visits, no fabricated trends, denied/HTML/offline/timeout responses, stale-request recovery, session ordering, generic password-reset confirmation, nested focus trapping, focus restoration, browser-history blocking and explicit measurement units.

Repository-wide legacy lint debt remains in Phase 5. Automated component tests do not establish full WCAG conformance or clinician acceptance.

## Coordinated rollout and acceptance

1. Release gateway, web and Android draft-contract changes together in staging. Older writers without the current expected revision will receive conflicts or invalid-clear responses instead of overwriting current notes. Test recovery of existing revision-zero drafts and old signing commands before rollout.
2. Verify doctor, healthcare-worker, secretary, patient and administrator journeys using synthetic staging records. Confirm the selected clinic/day, linked patient IDs, archive filters, appointment context, lab review, feedback review, signing and document recovery. Check profile reload without changing unknown sex/pregnancy/allergies into assumed facts.
3. Exercise two tabs/devices, delayed acknowledgement, dropped connection after commit, conflict reload, clear/recreate, changing patients/appointments, browser back/forward, refresh and inactivity logout. Confirm the currently displayed patient and encounter match the intended record.
4. Test keyboard-only completion, actual screen readers, zoom/reflow and 360/390/768/1280-pixel viewports in light/dark themes. Confirm long names/IDs, form errors, dialog focus and all signing actions remain readable and reachable. These manual checks were not performed in this local run.
5. Verify Firebase reset-email configuration/delivery and the remember/session behavior on a real shared-device staging browser. No PIN or two-factor capability should be inferred from the removed controls.
6. Obtain representative clinician/staff/patient usability feedback, finish the independent Phase 3 clinical acceptance, and complete Phase 5 operational/release checks before production approval. Preserve backups and reviewed migration evidence; keep clinical ML disabled until its evidence-based release gate passes.

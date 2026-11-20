# Android completion implementation plan - Doctor and Patient

Prepared 28 October 2026; status updated 29 October 2026, Asia/Manila. Phases 1-2 retain their earlier acceptance records. Phases 3-9 are implemented in source. Phase 10 release preparation, feature inventory, evidence gates and handover are implemented; native compilation/JVM, emulator/device, signed artifact and authentic clinician/provider acceptance remain pending. No release-ready claim is made while those checks are deferred. See ANDROID_COMPLETION_PROGRESS.md and ANDROID_COMPLETION_RELEASE_HANDOVER.md.

Source: [Android/web parity audit](ANDROID_WEB_PARITY_AUDIT_2026_10_28.md). This is a native completion roadmap, separate from the completed wide-audit repair phases and the general pre-deployment plan. Its phase numbers refer only to this document.

## Scope and definition of finished

**Supported Android roles: Doctor and Patient only.** Reject Secretary, Administrator and retired roles at login/navigation, and preserve server authorization on every operation. Do not build Secretary/Admin portals, global user management, financial reconciliation/refund administration, audit administration or identity-merge tools.

A Doctor may manage their own clinic staff/invitations from their Doctor account. That is an existing Doctor permission, not a Secretary or Administrator mobile role. Document approvals/clinical verification remain Doctor actions; Patient reads and uploads remain restricted to their own account/authorized record identities.

For this plan, finished means the included Doctor/Patient web capabilities have usable native journeys with the same authoritative data, permissions, review/version/idempotency boundaries and recovery behavior. Screens may use a mobile layout; pixel-for-pixel web copying is unnecessary. Provider-hosted checkout, email reset/setup pages and OS file pickers may legitimately run in a browser/OS surface. Sending the whole core workflow to the web portal for another login is a documented interim handoff, not completed native parity.

No new backend business rules, clinical model, autonomous treatment, push-notification service or general offline signing system is required. Add or adjust backend contracts only for a demonstrated gap in an existing authorized workflow. Keep payments sandbox/disabled and clinical ML disabled until their separate release approvals. Do not widen data access to achieve parity.

## Phase 1 - Correct native truthfulness and broken contracts

Addresses A01-A05 before expanding functionality.

Implement:

1. Replace NewOrderDialog's fabricated ORD success with validated authoritative response handling. A rejected or malformed response keeps inputs and explains failure; an unknown outcome requires reconciliation, not automatic replay.
2. Map human labels to canonical order types. Imaging / Radiology must submit the supported Imaging value. Use stable request IDs for non-prescription creation and include intended consultation linkage; preserve prescriptions through the signed encounter path only.
3. Centralize logout. Remove child-screen credential clearing before root revocation, make logout double-tap safe, perform bounded server revocation and always clear locally afterward. When offline, show local-only sign-out accurately; late responses cannot restore the account.
4. Correct Patient diagnosis/active-order counts and previews using web-equivalent clinical/status semantics. Missing data remains unavailable; terminal orders do not appear active.
5. Distinguish queued/generating/ready/retryable-failed/requires-review documents. A requires-review/409 outcome explains correction/reissue and never promises repeated rendering can repair a signed snapshot.
6. Audit other native mutation handlers for the same exact unconfirmed-success pattern and retain concrete reproductions; do not invent an unrelated backlog.

Acceptance:

- Fake API tests cover rejection, malformed success, timeout, successful creation/reload and every supported type. No synthetic ID or success appears after rejection.
- An emulator API journey proves Imaging creates exactly the intended server order and a lost response does not cause automatic duplicate submission.
- Every Doctor drawer logout attempts revocation while credentials still exist, clears locally on failure and passes account/refresh race tests.
- Patient dashboard uses deliberately different visit/diagnosis counts and cancelled/completed/pending orders correctly.
- Requires-review recovery is visible and original prescription/clinical data remains unchanged.

Exit: all five traced defects have meaningful retained regressions and pass connected native/API checks.

## Phase 2 - Shared native contracts, paging and lifecycle foundation

Addresses C05/C06 foundations and prevents additional screens from repeating legacy patterns.

Implement:

- Introduce typed API result/state models and repositories for real existing response envelopes, revisions, cursors, command IDs and error states. Keep current BoundSession generation checks, no implicit HTTP retries/redirects and safe request-ID errors.
- Retain identity/provenance fields required by workflows: canonical patient identity, age provenance, sexAtBirth, cardiovascular facts, pregnancy, appointment payment/quote/expiry, order/result links, clinical snapshots, author/time and document review states. Serialize Gson tests against actual endpoint fixtures.
- Use bounded, visible continuation rather than loading all pages before rendering. Respect each endpoint's distinct envelope: queue appointments/drafts, ordinary items pages, notification notifications/nextCursor and patient-directory pagination. Handle empty pages with continuation.
- Add lifecycle-aware state holders for active screens, cancel obsolete reads/polls and prevent old account/server/day/filter responses from repopulating state. Do not convert unreadable or partial responses to healthy empty datasets.
- Define form/lifecycle recovery: retain inputs during configuration change, protect sensitive display state and clear it on account change. Process-death recovery restores only a confirmed private server draft or deliberately supported encrypted state; no clinical text in ordinary preferences, saved-instance bundles or logs.
- Maintain release origin validation and role-appropriate native destination guards. A notification/deep link is navigation input, never authority.

Acceptance:

- DTO fixtures retain optional/legacy fields, false/unknown values and signed metadata without inventing defaults.
- Large-list tests cover more than 1,000 rows, empty continuation, deleted anchors, filter/day changes, transient errors and account/server switches.
- Rotation/background/recreate tests preserve a safe active workflow; sign-out clears its sensitive state. Existing refresh/logout/permission regressions still pass.

Exit: new modules can reuse safe loading, mutation and identity patterns without blanket whole-history downloads.

## Phase 3 - Native account settings, recovery and notifications

Addresses C01-C04.

Implement:

- Native Forgot password through the existing generic backend recovery route, with cooldown/rate-limit and delivery-uncertainty messaging. Keep Firebase validation; do not request staff-set or shared passwords.
- Deliberate native reauthentication for expired/sensitive sessions, with unsaved form preservation and explicit retry of failed mutations. Browser reauthentication must not be mistaken for refreshing the native account/session.
- Profile/settings for both roles using existing /account and role details APIs and expected revisions. Include name/contact, add/replace/remove photo, Patient allowed details and Doctor professional/signature fields only where supported by the existing contract.
- Display/revoke server sessions, account preference controls, notification preferences and existing Help/report-problem workflow. Use version conflict refresh/review rather than overwriting another device's settings.
- Read light/dark/follow-device, text size/density from account preferences. Replace fixed-color uses that break dark mode/readability in the touched native screens. Preserve user changes when opening settings.
- Implement a paginated in-app notification inbox, unread badge, mark-one/all and allowlisted Doctor/Patient record destinations. Refresh on appropriate app resume; no Firebase Cloud Messaging dependency is necessary for web parity.
- For activation/reset returns, use verified trusted origins and one-time-code validation where applicable. Do not put bearer/session tokens or unnecessary patient data in URLs. Native enrollment remains invitation-based, not public staff registration.

Acceptance:

- Native/web settings round-trip without permissions changing; conflicting revisions are handled; photo removal actually persists.
- Own notifications only, correct unread behavior, correct destination after sign-in and no cross-role/cross-account link execution.
- Disabled/expired sessions and offline recovery show explicit outcomes; no failed write repeats automatically.
- Large-text, dark-mode and TalkBack checks cover login, recovery, settings and notifications.

Exit: both roles can maintain their own account and see actionable notifications without a portal-only dependency.

## Phase 4 - Doctor directory, chart, queue and scheduling

Addresses D01-D03/D08, building on Phases 1-3.

Implement:

- Replace legacy getPatients preload with the supported bounded directory contract, with server-backed filters/search, correct archived behavior and honest counts.
- Build a full Doctor patient chart: demographics/provenance, medical/allergy/problem context, observations, signed visit/addendum history and linked orders/documents. Add only supported Doctor-authorized versioned edits and medication status reconciliation. Do not add admin merge authority.
- Add current backend /consultations/queue to the native API and render appointments plus owned saved drafts. Use clinicDate, canStart, canResume, canonical identities, blockedReason and continuation; stop deriving clinical-day eligibility from device-local display strings.
- Connect dashboard actions/worklist to the exact patient/appointment/order/document IDs. A scheduled consult must retain appointment linkage; do not turn it into an unscheduled encounter silently.
- Complete Doctor scheduling capabilities actually permitted by web/API: availability, clinic/date/duration, appointment creation/confirmation/reschedule/cancel as authorized. Use expectedRevision and payment-aware policy/preview for affected bookings; never bypass existing payment checks.

Acceptance:

- Same synthetic Doctor sees the same authorized chart/queue on web and native, including merged identity, blocked duplicate draft, other-Doctor restriction, legacy date and many-page cases.
- Device timezone change/midnight/resume cannot change server clinic-day authority; cursors reset on scope changes.
- Slot contention, stale revision, rejected payment-state changes and closed bookings do not show false success. Scheduling preserves existing reservation/idempotency behavior.

Exit: Doctor can find/read the correct chart, resume their correct draft and manage authorized bookings natively at realistic data sizes.

## Phase 5 - Complete native consultation, drafts, prescribing and documents

Addresses D04/D05/D07/D09 and preserves existing transactional signing.

Implement:

- Define a compatible versioned private draft format for web/native. Add normal Save Draft, restore and discard before signing. Keep the exact immutable pending completion command and idempotency key distinct from editable draft fields.
- Handle a normal web draft deliberately in native: display its origin/revision, restore supported fields or block with precise unsupported-field information; never throw away unknown clinical fields or silently overwrite the draft. Complete parity requires migration/compatibility evidence, not removing the current safety block.
- Complete clinical inputs already present on the web, including appropriate sex-at-birth/cardiovascular/age/pregnancy context and vitals/unit fields. Unknown stays unknown, false remains false and unmeasured facts remain unchanged. No newly invented risk calculator or PREVENT implementation.
- Complete prescribing metadata and review mapping, including optional instructions/quantity and supported ingredients/generic fields. Review and signing must describe the same normalized regimen. Preserve server conflict IDs/acknowledgments and signed snapshot provenance.
- Provide editable assessment/plan, lab/order proposals, clinical summary and explicit follow-up date/availability/slot selection rather than relying only on fixed relative intervals/free-text time.
- Build read-only full signed SOAP, original context and addendum history; keep append action separate. New corrections retain actual author/time. Do not edit original signed notes.
- Finish clinical order state actions and document generation/recovery. Build a role-scoped authenticated PDF/image viewer and deliberate export/print/share where authorized, using app-private short-lived files and safe Android content URIs; never pass authenticated API URLs/tokens to an arbitrary viewer.

Acceptance:

- Web save -> native restore/edit/save -> web reload and reverse direction retain all supported facts. A concurrent edit produces review/conflict, not combined clinical text.
- Process loss/network timeout around signing restores the exact command, confirms outcome once and does not duplicate consultation, prescriptions, bookings or document jobs.
- Native input -> prescribing review -> sign -> PDF -> reload round-trip preserves false/unknown, regimen and provenance; malformed inputs produce no authoritative writes.
- Original signed SOAP remains readable with amendments; PDF ready/retry/review-required states behave distinctly.

Exit: complete Doctor consultation and prescription/document journey works natively without routine portal recovery.

## Phase 6 - Doctor diagnostics, source review and AI evidence workflows

Addresses D06/D10.

Implement:

- Original document preview through the protected transport, extraction/scan status and source page/line/time/unit provenance. Support authorized manual corrections and source-linked review versions.
- Add existing laboratory detail/review/intake/retry-reading/document-review contracts as required for Doctor actions. Preserve exact checksum/generation/revision boundaries; only clean, current, correctly assigned originals can be clinically verified.
- Show missing/changed originals, multi-patient/ambiguous-source flags and unverified observations explicitly. Patient uploads or OCR output never self-verify.
- Retain the full diagnostic result contract: prediction/context/task IDs, finding evidence and corrections, coverage/abstention, laboratory provenance, amended-history policy and risk limitations. Do not reduce it to condition names and confidence alone.
- Implement existing finding correction and clinician feedback/review flows, using the exact stored prediction/context; hide invalid/stale controls and keep feedback separate from diagnosis/signing.
- Preserve/resume the known analysis task after native recreation, invalidate stale results when inputs change and avoid launching a new task merely because the 20-second UI polling window elapsed. Poll with bounded lifecycle-aware behavior; no automatic clinical treatment or model activation.

Acceptance:

- Real protected-original read -> correction -> Doctor verification -> new AI context is traceable; stale/checksum-conflicting or unauthorized attempts fail without promotion.
- Signed amendment/new inputs invalidate prior analysis context; the native reader exposes the review warning and structured evidence.
- Denied/failed/slow calculation, activity recreation and stale finding review cannot display old results as current or silently duplicate requests.

Exit: Doctor can review originals and evidence, not just read summaries, while retaining existing clinical decision boundaries.

## Phase 7 - Patient booking, appointments and payment completion

Addresses P02/P03.

Implement:

- Doctor/clinic/service selection, current availability, allowed duration/date and accepted quote/policy. Submit an idempotent appointment request with the existing backend contract; show pending approval rather than implying immediate confirmation.
- Model paymentVersion, eligibility/state, fee/quote/currency, deadline, saved checkout and payment/refund history needed for Patient viewing. Keep payment states distinct from booking states.
- Use existing Patient-permitted change/cancel/reschedule operations with expectedRevision and approved policy. If the backend does not grant a mutation to Patient, preserve that boundary and explain clinic contact rather than exposing Secretary/Admin actions.
- Launch a validated provider-hosted checkout via a trusted external browser/Custom Tab. Do not collect card/wallet secrets in native UI or ship merchant keys in the APK.
- On return/app resume, retrieve authoritative payment status. Returning does not confirm payment. Preserve the same existing checkout under uncertainty and show pending/reconciliation accurately, without a second POST.
- Add verified return links where supported and a manual refresh path when the provider/browser does not return to the app. Email/payment browser surfaces remain normal integrations, not permission bypasses.

Acceptance:

- Native request -> clinic web approval -> Patient payment -> verified backend update -> Doctor queue works across accounts without duplicate bookings/payment attempts.
- Sandbox cancellation/decline/abandonment, delayed callback, duplicate return, network loss/restart and expired reservation preserve uncertainty and authoritative status.
- Disabled collection and unsupported methods remain explicit; refund/reconciliation permissions are not added to Patient or Doctor mobile roles.

Exit: Patient can complete the included appointment/payment journey from native UI with hosted provider checkout; separate live-provider approval remains required.

## Phase 8 - Patient records, original uploads, orders and longitudinal history

Addresses P01/P04-P08 and remaining shared document foundations.

Implement:

- Complete Patient orders and diagnosis destinations. Show all own authorized orders with visit grouping, prescriptions/instructions, lab requests/results and protected documents; diagnoses come from clinician records, not AI suggestions or the number of visits.
- Implement native Records requests: permitted types/reason, stable request key, status/history and released document download. Preview only the exact version the Patient is allowed to receive; no draft/other-patient leakage.
- Native document selection/upload through existing multipart, quarantine/scan and submission APIs. Apply supported type/size limits, bounded reading, task/progress recovery and retry semantics; persist known upload references rather than upload duplicates after uncertainty.
- Link results to the intended patient/order/encounter, support authorized replacement and show reviewed/verified/unreviewed clearly. No native scanner bypass or Patient verification action.
- Full visit detail with original signed SOAP, measurements/context and amendments, plus linked orders/documents. Match the authorized web visibility rather than exposing arbitrary backend fields.
- Medication list/detail with complete instructions/duration, active/past/discontinued status, search/filter/refresh and source visit/prescriber. Do not promise refill eligibility without supporting backend behavior.
- Update dashboard counts/previews from these canonical presentation rules and route every card to the full corresponding native module.

Acceptance:

- Patient invitation -> native sign-in -> document request/upload -> Doctor review/approval -> permitted release/download is end to end and cross-device consistent.
- Unclean uploads, changed originals, denied versions, deleted records, large histories and cancelled requests show correct state. Downloads use safe private transport/cache cleanup.
- Another Patient cannot view a guessed ID, notification link, local cached artifact or previous account's records.

Exit: Patient daily records/care workflows operate natively with no routine portal handoff.

## Phase 9 - Doctor clinic staff and document approvals

Addresses D11/D12. This phase does not add Secretary/Admin Android accounts.

Implement:

- Own-clinic staff roster and invitation state using current doctor-scoped invitation APIs, not the unused legacy createSecretary model as proof of completion.
- Native invite/resend/cancel with exact expiry/mail readiness, current authorization and sensitive-action reauthentication where required. Invitation recipient privately chooses password; cancellation/expiry is enforced by server.
- Doctor document approval queue, exact prepared source/document preview, version/hash-bound approve/return actions and relevant history/reasons.
- Preserve preparation/front-desk release as Secretary web duties. Do not move those permissions to Doctor merely to make the mobile queue easier.
- Connect relevant notifications/dashboard items to these native destinations and refresh after web changes.

Acceptance:

- Doctor A cannot manage Doctor B's clinic invitations, choose staff passwords or invoke administrator-only features.
- Invite/resend/cancel races, expired/session-changed actions and delivery failure retain correct state with no invented send/activation success.
- Document replaced while preview is open cannot be approved using stale review data. Patient receives only the actually approved and released version.

Exit: remaining Doctor-authorized clinic management and approval workflows no longer depend on a portal-only screen.

## Phase 10 - Mobile acceptance, signed release and handover

Addresses C06 and validates all preceding phases; no numerical completion score substitutes for evidence.

Implement and verify:

1. Audit both role navigation inventories against every row in the parity audit. Label each native complete, accepted external provider/OS surface, explicitly deferred by owner or still blocking. A core portal handoff remains incomplete unless the owner explicitly narrows scope.
2. Run focused JVM/DTO/state tests, shared backend regressions and actual emulator/native/API journeys for each mutation. Re-run the current full backend/web build/test gate for shared contract changes, preserving web behavior.
3. Add meaningful Compose instrumentation for real Doctor/Patient navigation/forms/error states; existing login/handoff/session tests do not cover these completed journeys. Exercise activity recreation, process loss, reconnect, cancellation and account switches.
4. Validate small/large screens, keyboard, font scaling, light/dark/follow-device and human TalkBack traversal. Preserve privacy/screenshot/backup controls, role-safe content URIs and sensitive cache cleanup.
5. Produce a signed release artifact with explicit versioning, verified HTTPS API/web origins and correct public Firebase configuration. Keep signing key custody, merchant/API secrets and service credentials outside source/APK. Record artifact hash and reproducible build inputs; review distribution requirements at release time.
6. Install/update the release build on the clinic-agreed physical-device/Android-version matrix and a separate network. Debug compilation alone is not release acceptance.
7. Complete real email/checkout return tests and clinical review of signed notes, prescriptions, lab provenance and amendments with genuine reviewers. Record remaining provider/hosting scope in the general deployment plan.
8. Update README/system memory, supported feature matrix, recovery instructions and operator/device test evidence. Freeze/rebind candidate evidence after changes.

Exit: all included Doctor/Patient feature rows have accepted evidence, release artifact is installable and connected to the correct environment, physical-device and clinician acceptance are authentic, and no blocking clinical/authorization/data-loss defect remains. Any deferred module is explicitly excluded from the release claim.

## Sequence, deliverables and progress

Implement Phase 1 first. Phase 2 establishes contracts/state used by later work; Phase 3 completes shared account foundations. Then execute Phases 4-9 in order, preserving focused tests at each phase. Phase 10 is the completion gate. Patient work can be brought forward by user priority after shared foundations, but dependencies and required acceptance do not disappear.

| Phase | Result | Initial status |
| --- | --- | --- |
| 1 | Truthful native writes, correct type/logout/status behavior | Implemented; 54 JVM + 777 backend + 3 Firestore tests passed |
| 2 | Shared typed contracts, identity/paging and lifecycle state | Foundations verified before Phase 3; later native integrations pending acceptance |
| 3 | Account/recovery/settings/notifications for both roles | Source implemented; build and automated/runtime acceptance pending |
| 4 | Doctor chart/directory/queue/scheduling | Source implemented; 41 focused backend checks passed; native build/emulator acceptance pending |
| 5 | Doctor consultation/drafts/prescribing/orders/documents | Source implemented; native acceptance pending |
| 6 | Doctor original-source diagnostics and AI evidence review | Source implemented; native acceptance pending |
| 7 | Patient native booking/payment lifecycle | Source implemented; native/provider acceptance pending |
| 8 | Patient records/uploads/orders/diagnoses/medications/history | Source implemented; native acceptance pending |
| 9 | Doctor own-clinic staff invitations/document approvals | Source implemented; native/provider acceptance pending |
| 10 | Complete native acceptance and signed release | Release/evidence tooling implemented; native build/device/artifact/human gates pending |

Each implementation phase must record: affected contracts, reproduced gaps/defects, changed source, focused test/device evidence and remaining scope. Source inspection, existing 38 JVM tests or a successful build alone cannot close all phases. Do not deploy hosting, send real invitations, charge money or publish an app merely to mark a phase complete without the corresponding user-authorized action and reviewed target.

## Related records

- [Confirmed source audit and comparison matrix](ANDROID_WEB_PARITY_AUDIT_2026_10_28.md)
- [General pre-deployment plan](PRE_DEPLOYMENT_IMPLEMENTATION_PLAN.md)
- [Existing limited native scope/safeguards](PHASE_9_DOCUMENT_MOBILE_QUALITY.md)
- [Wide-audit accepted source repairs](WIDE_AUDIT_ACCEPTANCE_2026_10_26.md)
- [Release acceptance and pilot evidence](PHASE_10_RELEASE_ACCEPTANCE.md)

Phase 10 handover: [release and acceptance instructions](ANDROID_COMPLETION_RELEASE_HANDOVER.md), [current feature matrix](ANDROID_COMPLETION_FEATURE_MATRIX.md), and [machine-readable source inventory](../android-app/acceptance/feature-matrix.json). Earlier implementation-phase test reports are not substitutes for current signed candidate/device acceptance.

29 October follow-up: the Doctor Orders C05 compatibility-collector/patient-selector limit is repaired in source with bounded page windows, indexed patient search and exact-ID recovery. Native build/JVM/emulator/device acceptance remains deferred; see the updated progress and feature matrix. Earlier Phase 10 evidence needs rebinding after the repair.

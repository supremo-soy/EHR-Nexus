# EHR Nexus: roadmap to a verified 9/10 quality standard

Created: 16 October 2026. Updated: 17 October 2026. Engineering delivery now covers Phases 1?10. Current acceptance is recorded in [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md); Phase 10 release/pilot instructions are in [PHASE_10_RELEASE_ACCEPTANCE.md](PHASE_10_RELEASE_ACCEPTANCE.md). Independent acceptance and the actual clinic pilot remain pending. Hosting is deferred by the user.

## Objective and scoring

Raise frontend usability, backend reliability, security, AI engineering, testing, and operations to at least 9/10 against an agreed, evidence-based rubric. A score is an assessment of demonstrated quality within a defined scope, not a warranty, clinical certification, or diagnostic accuracy percentage. Do not assign a passing score merely because a phase was coded or its unit tests passed.

Preserve the existing rebuild. Complete remaining gaps and verify deployed behavior before expanding features. The supported roles are Doctor, Secretary, Patient, and Administrator. There is no clinical-staff/healthcare-worker portal to restore. The secretary manages administrative workflows; clinical interpretation, verified results, prescribing, and signing remain the doctor's responsibility. Patients may upload their own documents through authorized paths.

The following comparison was the provisional estimate at roadmap creation on 16 October 2026. It is not a post-implementation score; Phase 10 requires fresh independent reassessment:

| Area | Before rebuild | Estimate at roadmap creation | Required target evidence |
| --- | --- | --- | --- |
| Frontend and usability | 4/10 | 8/10 | Phase 4 plus complete cross-role and accessibility acceptance |
| Backend and data integrity | 3/10 | 7.5/10 | Phases 2-3, concurrency, recovery, and production-shaped load evidence |
| Security and privacy | 3/10 | 7.5/10 | Phase 5 and independent release review |
| AI engineering and safeguards | 3/10 | 7/10 | Phases 8-9, deployed parity and clinically governed release evidence |
| Testing and operations | 2/10 | 6.5/10 | Phases 1-2, 7, and 10; reproducible release and restore evidence |

Clinical diagnostic accuracy is **not currently rateable**. The model card remains `not-approved`; no independent clinical evaluation or established calibration is recorded. AI engineering can improve while diagnostic inference stays disabled. If approved inference is a release objective, the missing clinical evidence is a blocking dependency, not a coding task that can be marked complete.

## Rules for all phases

- Start with isolated emulator/staging environments and synthetic data. No unreviewed production migrations, live account mutations, real-money tests, or enabling clinical ML.
- Preserve signed encounters, payment history, audit history, patient identity links, and historical records associated with retired roles. Never label historical payments as paid without evidence.
- Keep server authorization, amount calculation, clinical state transitions, and payment confirmation authoritative. A client success screen or provider return URL is not sufficient evidence.
- Track findings as confirmed defects, missing acceptance evidence, or enhancements. Include reproduction, affected roles, severity, owner, regression check, rollback, and evidence links.
- Verify fixes at the layer where a failure occurs. Use actual endpoints/Firestore transactions for integrity tests and real browser workflows for UI connections; avoid tests that simply copy implementation logic.
- Maintain one current acceptance register. Earlier phase documents remain historical evidence and must not be mistaken for today's deployment status.
- A phase is complete only after its exit criteria pass. External dependencies can remain explicitly blocked; do not weaken thresholds to obtain a score.

## Phase 1 - Establish the current release baseline and contracts

Purpose: make the scope, deployment state, and remaining defects reproducible.

Work:

1. Inventory all visible routes, navigation links, enabled controls, API endpoints, background jobs, persistent collections, indexes, storage, and Android equivalents for the four supported roles.
2. Create a feature/permission matrix covering registration, identity linking, appointments, approval, payment, consultation drafts, assessment, orders, summary, follow-up, signing, documents, result review, administration, and audit.
3. Map each user action through UI -> API -> authorization -> persistent state -> background/external dependency -> UI refresh. Identify detached buttons, obsolete endpoints, field mismatches, and misleading empty/success states.
4. Run the complete current lint/build/unit/component/emulator/AI suite and a clean-checkout CI run. Record environment, revision, configuration flags, runtime versions, and results without secrets or clinical payloads.
5. Reconcile historical documentation with current source. Mark outdated role references, engine versions, payment setup instructions, and superseded acceptance results.
6. Define canonical field names, enums, measurements/units, timestamps, error shapes, revisions, and idempotency behavior. Document intentional web/Android differences.

Exit criteria:

- Every supported visible feature has an owner, contract, and acceptance scenario; unavailable capabilities are clearly disabled or absent.
- A reproducible baseline and prioritized defect register exist. No undocumented P0/P1 issue is deferred.
- Feature flags and deployed/local differences are explicit. Test totals are attributed to suites and runs, not added across overlapping historical runs.

Primary touchpoints: `frontend-web/src/App.jsx`, layouts, `frontend-web/src/services/api.js`, backend blueprints, `clinical_core`, Android navigation/network layer, `.github/workflows/ci.yml`, `MD FILES`.

## Phase 2 - Prove complete cross-role journeys

Purpose: catch loose connections that component tests cannot establish.

Work:

1. Add isolated authenticated browser fixtures for Doctor, Secretary, Patient, and Administrator. Do not add a production authentication bypass or use live clinic accounts.
2. Automate the primary journey: create/link patient -> request appointment -> secretary approval -> sandbox checkout -> authenticated payment confirmation -> confirmed schedule -> doctor consultation -> notes/assessment/orders -> editable full-input summary -> follow-up -> signed encounter -> authorized patient records.
3. Add the document journey: patient upload -> attachment linked to the correct order/patient -> OCR extraction -> doctor source review/corrections -> verified observations -> authorized clinical context and record access.
4. Add admin creation/deactivation, revoked-session behavior, audit visibility, feedback review, and document-request/release journeys.
5. Exercise refresh, browser back/forward, patient switching, two tabs, delayed acknowledgements, server errors, offline periods, duplicate clicks, and dropped connections after commit.
6. Assert persisted outcomes and cross-portal refresh behavior, not just toast text. Confirm stale tabs cannot restore cleared drafts or change signed data.

Exit criteria:

- Every critical journey passes repeatedly in staging and in CI where deterministic; provider acceptance is separately identified.
- No wrong-patient/wrong-encounter writes, silent data loss, duplicate financial/clinical commits, false saved/paid/finalized messages, or unauthorized reads/writes.
- Tests cover allowed and denied operations for each role. All failed workflows provide a truthful recovery action.

## Phase 3 - Complete backend integrity, pagination, and recovery

Purpose: keep data correct under concurrency, legacy records, and dependency failure.

Work:

1. Review all create/update/read paths against canonical contracts. Reject unsupported fields explicitly; round-trip every intentionally collected patient, clinical, scheduling, and result field.
2. Verify identity mappings, encounter/appointment links, attachment ownership, signed snapshots, addenda, and historical references. Produce a dry-run migration report; rehearse reviewed changes and rollback on an isolated staging copy.
3. Extend real Firestore transaction races for appointment approval/expiry/rescheduling, draft revision conflicts, signing/idempotent replay, order attachment, payment events, and refunds.
4. Make crash recovery explicit at external-system boundaries. Test Firebase Auth/Firestore compensation failures and provide restricted, audited reconciliation procedures.
5. Replace remaining compatibility scans where capacity requires it with scoped indexed cursor queries. Implement server-wide search/filter semantics where UI currently searches only loaded pages. Verify pagination across archived/legacy rows and timestamp ties.
6. Review bounded reads, aggregate/report freshness, transaction contention, upload orphan cleanup, worker fairness, retry budgets, and query cost. Separate payment and long document work if measured delays breach agreed deadlines.

Proposed performance acceptance targets, to freeze with the deployment baseline:

- Under an agreed workload starting at twice the forecast first-year record volume and twice expected peak concurrency, normal non-file API reads have p95 <= 1 second and writes p95 <= 2 seconds, excluding external provider latency.
- Query reads and memory have documented bounds; no endpoint silently truncates authoritative results or presents a partial count as a total.
- Fault injection yields either a confirmed commit or an explicit recoverable state with no duplicate effects. No unresolved data-integrity defects remain.

## Phase 4 - Finish frontend consistency, accessibility, and performance

Purpose: make the whole application easy to use, not only recently redesigned pages.

Work:

1. Audit each role's pages against shared buttons, status badges, tables, forms, dialogs, typography, spacing, and light/dark colors. Keep the current compact layouts; do not use width increases as the default fix.
2. Establish consistent loading, empty, permission-denied, unavailable, stale, saving, saved, and failed states. Preserve input after recoverable errors and explain the next action plainly.
3. Keep patient and encounter identity visible across the consultation. Distinguish editable source inputs, full-input summary, doctor review, and immutable signed output. Summary edits must update the authoritative draft or clearly identified summary field without silently rewriting source data.
4. Keep secretary screens administrative. Remove duplicate clinical-review work from administrative flows; patient uploads remain visibly unverified until doctor review.
5. Test 360/390/768/1280/1920 pixel viewports, 200% zoom, long names, large text, keyboard-only navigation, actual screen readers, modal focus/restore, validation announcements, and all primary actions in both themes.
6. Measure route performance before optimization. Split heavy chart/PDF/OCR/admin code where useful; review the current approximately 827 kB main JS bundle. Refactor the large API bridge by domain while preserving existing public contracts.
7. Review the 41 current source lint warnings individually. Resolve defects and unnecessary effect-driven renders; document narrowly justified exceptions without blanket rule suppression.

Exit criteria:

- All supported critical workflows are usable at target sizes and by keyboard/screen reader; no unresolved serious/critical accessibility findings in the supported scope.
- Representative doctor, secretary, and patient users complete each critical task without assistance, identify the patient correctly, and understand payment/review/save status. Record observations and repeat after fixes.
- Proposed page targets on a documented mobile/network profile: LCP <= 2.5 seconds, INP <= 200 ms, CLS <= 0.1. Lab measurements are preliminary; field evidence is collected during the pilot before claiming sustained compliance.
- All lint errors are zero; every remaining warning has a reviewed disposition. Build passes, and route/bundle budgets prevent regression.

## Phase 5 - Verify security, privacy, and access lifecycle

Purpose: demonstrate that improved access controls survive real session and deployment conditions.

Work:

1. Expand the permission matrix into endpoint, Firestore-rule, storage/download, task-polling, feedback, billing, export, and document-release tests. Include guessed IDs, cross-patient/clinic access, retired roles, disabled users, and direct client writes.
2. Verify sign-out, token refresh/revocation, role changes, admin self-protection, account-switch cleanup, shared-device persistence, and password-reset delivery in staging.
3. Review privileged-account protections and determine supported MFA/reauthentication requirements for account access changes, payment reconciliation, sensitive exports, and administrative recovery. Implement only supported, operationally recoverable flows.
4. Review upload type/content checks, malicious files, HTML/CSV export handling, dependency vulnerabilities, secrets, logs, browser storage, rate limits, CORS, transport security, service-to-service auth, and build image contents.
5. Verify minimal IAM, private AI/Redis connectivity, audit immutability, retention/access policies, and alerting for denied access or repeated privileged failures.
6. Obtain an independent security review of the release candidate and track remediation/retest evidence. Use applicable local privacy obligations and the clinic's approved retention/disclosure policy; do not infer compliance from test success.

Exit criteria:

- No unresolved critical/high security findings in release scope; medium findings have owners and accepted mitigations.
- All negative authorization cases pass against the actual staged rules and API configuration.
- No secrets or clinical payloads in public builds/logs; no cross-user residual drafts; revoked access is enforced within a measured, documented interval.

## Phase 6 - Finish payment acceptance and implement a separate live release

Purpose: make online billing reliable before accepting real money.

Work:

1. Complete the provider-connected sandbox matrix for enabled GCash, Maya, and cards. Record success/failure/abandonment, available authentication challenges, delayed/duplicate/out-of-order events, invalid signatures, expired reservations, and return-before-webhook behavior. Mark provider-unsupported simulations as unverified, with an alternative acceptance method.
2. Verify resume checkout and lost-response recovery using saved provider IDs. Ambiguous outcomes remain visible and reconcilable; never create another payable attempt to bypass uncertainty.
3. Test full/partial refunds where supported, refund failures/retries, price-changing reschedules, late payment, clinic cancellation, reconciliation after downtime, and server restart. Verify centavo totals and provider references across patient/secretary/admin views.
4. Review clinic-approved fees, policy versions, cancellation/no-show rules, merchant ownership, enabled payment methods, refund authority, receipt wording, and settlement/accounting responsibility.
5. Design and implement production mode separately: isolated sandbox/live credentials and webhook secrets, strict environment/reference matching, HTTPS return/webhook origins, secret rotation, provider channel configuration, live feature flags, audit, and rollback. Preserve the current sandbox-only rejection until those gates pass.
6. Add daily settlement/ledger reconciliation and exceptions for paid-but-unconfirmed visits, unmatched events, stuck refunds, provider fee differences, and unresolved session creation. Assign the secretary's worklist and administrator escalation responsibilities.
7. After explicit clinic-owner authorization, perform a controlled low-value live transaction and refund, verify posting/settlement evidence, then approve a limited rollout. Do not execute real transactions automatically as part of this plan.

Exit criteria:

- Every enabled payment method has appropriate provider acceptance evidence; verified payment/refund amounts match the internal ledger with no unexplained discrepancy.
- No duplicate charge/refund or manually invented paid state; unresolved outcomes have a staffed exception process.
- Merchant, configuration, policy, reconciliation, and live-release approvals are recorded. Changing environment keys alone cannot bypass the gate.

## Phase 7 - Establish deployment, monitoring, backup, and disaster recovery

Current scope adjustment (16 October 2026): hosting and deployment are deferred by the user. Local monitoring, incident handling, guarded backup/retention and isolated recovery tooling are delivered in [PHASE_7_LOCAL_OPERATIONS.md](PHASE_7_LOCAL_OPERATIONS.md). Service/schedule activation and clinic recovery approval require separate operator evidence; the original hosted exit criteria below remain future work.

Purpose: operate the system without depending on a developer's computer or ngrok.

Work:

1. Choose and document the deployment topology. If the frontend uses Vercel, separately provision the supported backend, durable worker/report processes, shared persistent upload storage, AI service, and Redis as needed. Verify host execution limits before selecting a service; do not assume frontend hosting runs long-lived workers.
2. Build all images from a clean checkout and run hosted CI. Verify startup/readiness, database access, secrets, HTTPS, CORS, webhooks, persistent files, indexes, scheduled jobs, worker leases, and coordinated service versions in staging.
3. Add deployment manifest checks for payment variables, service credentials, model/version flags, directory/report flags, storage paths, and environment isolation. Fail closed with actionable diagnostics.
4. Configure external availability/error/queue/storage/report/payment monitoring, alert delivery, escalation ownership, restricted logs, and a versioned incident/rollback runbook. A green dashboard alone is insufficient.
5. Schedule backups and retention, separate encryption-key custody, and rehearse restoring database plus attachments into an isolated target. Verify counts, bytes, signed history, Auth links, indexes/rules, and authorized downloads before reopening.
6. Run dependency outage, worker kill/restart, backlog, storage-full, provider outage, and rollback drills. Define degraded-operation and manual clinic-continuity procedures.

Exit criteria:

- Deployed release passes readiness and fault recovery with verified alert delivery to the assigned operator.
- Clinic owner approves achievable recovery objectives; initial planning targets are RPO <= 24 hours and RTO <= 4 hours, subject to measured restoration of a production-sized dataset.
- A restore drill meets the approved objectives. Backup/restore and deployment evidence is repeatable, not inferred from scripts or emulator tests.

## Phase 8 - Validate AI, calculators, medication checks, and release governance

Implementation status: local technical safeguards and evidence tooling are delivered in [PHASE_8_CLINICAL_VALIDATION.md](PHASE_8_CLINICAL_VALIDATION.md). Independent clinical evidence and named approval remain absent, so clinical ML stays disabled and clinical readiness remains unscored. Synthetic verification does not meet the clinical exit criteria below.

Purpose: establish evidence for intended clinical use rather than merely improve output appearance.

Start evidence preparation early; implementation completion elsewhere cannot substitute for it.

Work:

1. Have a qualified clinical reviewer define intended population/use, exclusions, covered conditions, unsupported inputs, escalation boundaries, and clinically acceptable errors. The secretary is not the clinical approver.
2. Verify dataset provenance and lawful use; construct independently reviewed, deidentified evaluation cases separated from training/tuning by patient, site, and time. Determine sample sizes with clinical/statistical input; do not pick an arbitrary accuracy target to obtain a 9/10 score.
3. Evaluate the complete versioned hybrid pipeline, including symptom/negation handling, missing-input abstention, verified laboratory context, out-of-scope cases, and local/remote parity. Report per-condition precision/recall, false-positive/negative harms, coverage, subgroup results, uncertainty intervals, and difficult-case failures.
4. Maintain the model card, exact runtime/artifact hashes, ranking policy, reviewed evaluation, and named release decision. Keep probability claims unavailable unless independently calibrated and approved for the intended use.
5. Clinician-review NEWS2/PCE reference cases, input eligibility, units, thresholds, missingness, and local escalation/usage policy. Recheck current clinical references at implementation/release time.
6. Audit the limited medication formulary and regimen/allergy coverage with a clinician/pharmacist as appropriate. Either integrate an approved maintained knowledge source with scoped dosing checks, or keep explicit limitations and manual review. No-conflict detection must not become a blanket safety guarantee.
7. Validate feedback review, dataset curation, independent reevaluation, release approval, monitoring, and rollback. Feedback must not automatically retrain or promote a model.

Exit criteria:

- Clinically agreed evaluation thresholds are met with adequate evidence and documented limitations; named approval exists for the exact artifacts/use.
- No fabricated probabilities, explanations, or unsupported safety claims; incomplete/out-of-scope inputs reliably abstain.
- If evidence is unavailable or a threshold fails, ML remains disabled and the release is scoped to explicitly limited tools. AI clinical readiness remains unscored/blocked rather than artificially rated 9.

## Phase 9 - Validate document extraction and close cross-client gaps

Implementation/evidence: [PHASE_9_DOCUMENT_MOBILE_QUALITY.md](PHASE_9_DOCUMENT_MOBILE_QUALITY.md). Local safeguards and benchmark/device tooling are delivered. Synthetic results do not meet independent document clinical acceptance; physical-device and human screen-reader acceptance remain pending. Hosting remains deferred.

Purpose: prevent extraction errors and web/mobile differences from bypassing the safeguards.

Work:

1. Build a reviewed OCR benchmark of representative local lab formats: photographs/PDFs, rotation, low contrast, decimals, units, reference ranges, multi-page/multi-patient reports, and ambiguous labels. Use authorized/deidentified or synthetic documents.
2. Measure field-level analyte/value/unit/range/date/patient-assignment errors and abstention separately from text-recognition confidence. Clinician-review high-consequence decimal/unit mistakes; extraction confidence is not clinical accuracy.
3. Preserve original documents and provenance; make uncertain fields explicit, allow corrections, and require doctor verification before extracted values enter verified clinical context. Test patient uploads, attachment recovery, duplicate uploads, and unauthorized downloads.
4. Agree benchmark thresholds per field/error severity before evaluation. No wrong-patient assignment or silent promotion of unverified observations is acceptable; numerical OCR quality goals require clinically reviewed evidence and confidence intervals.
5. Audit the Android client against current backend contracts, payments, retired-role removal, error states, units, session lifecycle, and permitted writes. For unsupported features, provide a truthful web handoff rather than a dead control or guessed result.
6. Execute physical-device/emulator instrumentation, screen-reader and layout tests, release network/security checks, token refresh/logout, and cross-device draft-conflict recovery. Compilation alone is not acceptance.

Exit criteria:

- Document linkage, review boundaries, and correction provenance are preserved through reload/signing/download; OCR benchmark results meet the agreed scope.
- Supported Android workflows pass on designated devices. Unimplemented parity is documented and safely unavailable, not silently inconsistent.

## Phase 10 - Independent acceptance, pilot, and score reassessment

Implementation status: offline candidate/evidence gates, pilot accounting and score/release review templates are delivered in [PHASE_10_RELEASE_ACCEPTANCE.md](PHASE_10_RELEASE_ACCEPTANCE.md). No pilot observations or independent approvals are fabricated; acceptance remains blocked until the real reviews and observation period are completed. Hosting remains excluded from this implementation.

Purpose: demonstrate sustained quality and decide what can be released.

Work:

1. Freeze a release candidate with reproducible source/build/configuration versions and evidence from all applicable phases. Rerun required checks after material fixes.
2. Run independent security and clinical reviews, cross-role acceptance, accessibility checks, load/fault tests, provider reconciliation, and restore acceptance. Close critical/high issues and retest affected journeys.
3. Conduct a supervised pilot with a doctor, secretary, representative patients, and an assigned administrator/operator. Keep unsupported AI/live features off. Avoid expanding to all users before pilot evidence is reviewed.
4. Observe at least a planned two-week pilot window, extending it if transaction/workflow coverage is insufficient. Track availability, task failures, reconciliation exceptions, failed saves, duplicate attempts, support incidents, task completion, and user comprehension. A short quiet period is not sufficient evidence.
5. Update current guides and remove obsolete promises. Record remaining limitations, ownership, rollback, training, release approvals, and follow-up dates.
6. Reassess each category separately. A strong UI score cannot compensate for a security or clinical release blocker.

Exit criteria:

- All release-critical gates pass; zero unresolved critical/high defects within the approved release scope.
- At least 95% unassisted completion of agreed usability tasks in a representative acceptance sample, with no patient-identity confusion or misunderstood saved/paid/signed state; sample design and limitations are recorded.
- Proposed pilot availability objective >= 99.5% during agreed clinic service hours, measured externally. Observe longer before making an ongoing service-level claim.
- Every quality category has evidence supporting >= 9/10. Any unsupported clinical accuracy claim remains prohibited, regardless of engineering score.

## Dependencies and execution order

1. Implement Phases 1-2 first: establish the baseline and expose end-to-end failures before broad refactoring.
2. Use Phase 2 findings to drive Phases 3-5. Fix authorization/data-integrity defects before cosmetic work in the same flow.
3. Start the clinical reviewer/dataset work in Phase 8 and the deployment/merchant decisions in Phases 6-7 early; these external dependencies can take longer than coding.
4. Complete payment and deployed operational acceptance before live collection. Complete AI clinical release evidence before enabling approved inference.
5. Complete Phase 9 against stabilized contracts, then Phase 10 against the exact release candidate.

Recommended implementation batches: **1-2**, **3**, **4**, **5**, **6**, **7**, **8-9**, **10**. Reassess findings at each boundary rather than promise that every phase has a fixed duration. Estimate effort after the Phase 1 inventory; external approvals and evidence collection determine the critical path.

## Responsibility and evidence register

| Responsibility | Owner needed | Evidence |
| --- | --- | --- |
| Code/contracts/regressions | Engineering | Reviewed changes, CI, test cases, build manifests |
| Administrative workflows/payment exceptions | Secretary and clinic owner | Task acceptance, reconciliation and escalation records |
| Clinical inputs, prescribing, calculators, verified observations | Doctor; specialist/pharmacist/statistician where appropriate | Reviewed cases, limitations, approved policies |
| AI dataset and release | Named clinical reviewer plus engineering/data reviewer | Provenance, independent evaluation, signed release decision |
| Deployment/backup/security | Assigned operator and independent reviewer | Staged configuration, restore/incident drills, security retest |
| Live collection/policy/go-live | Clinic merchant owner | Merchant/configuration acceptance and explicit release approval |

Each acceptance record should include: phase/finding ID, exact revision and environment, synthetic/provider/clinical evidence category, scenario, expected result, observed result, timestamp, reviewer, open limitations, and artifact location. Redact credentials and patient details.

## Completion definition

The roadmap is complete when the agreed release scope passes the gates above and independent reassessment supports the target scores. It is not complete when all UI screens look finished, tests pass only with mocks, credentials are present, or a model produces plausible diagnoses. Failed or unavailable external evidence remains visible in the acceptance register until resolved or the release scope is explicitly reduced.

# Security hardening implementation plan

Prepared 17 October 2026. Status: Phases 1–7 implemented locally, with external credential/email verification, MFA operator configuration and controlled historical-upload backfill tracked separately; Phase 8 has local dependency/build implementations with container release acceptance blocked by recorded high-severity base-image findings; Phase 9 is implemented and verified locally with hosted Linux/Windows matrix results pending; Phase 10 has integrated local verification tooling and regression repairs; release acceptance remains blocked by high findings and external gates. This follow-up covers the security assessment after quality roadmap Phases 1 through 10. Hosting remains deferred; payment tests stay in sandbox and clinical ML stays disabled.

The doctor keeps the ability to create and manage secretary invitations through the existing staff workflow. For assessment item 3, the change is an invitation and password-setup flow: the secretary chooses their own password and the doctor never enters, receives or sees it. Do not move this feature exclusively to Administrator.

## Evidence and corrected findings

The latest local assessment passed 563 backend tests, 77 selected web tests and 18 Firestore rules tests. The mobile contract and bounded public-artifact scan passed. Current advisory queries reported no known frontend runtime or Python lockfile vulnerabilities; the frontend development graph retained five high and two moderate findings. These counts describe local checks, not deployed security or penetration-test acceptance.

| Assessment item | Supported finding | Planning consequence |
| --- | --- | --- |
| 1 Credentials | A historical service-account file exists in Git history. A different current local key contains private-key material; it and backend `.env` inherit broad Windows access. Current cloud key validity and misuse were not checked. | Treat historical credentials as disclosed until revocation is verified; rotate and restrict current secrets. A filename or local private-key field alone does not establish that a cloud credential is active. |
| 2 Clinical permissions | Administrator is part of shared `CLINICAL_ROLES` and several clinical mutation routes. Some doctor-only service checks already exist, including lab verification. Administrator oversight is an existing supported function. | Split oversight reads from clinical mutations and audit every endpoint/service; preserve explicitly authorized oversight. |
| 3 Secretary creation | Doctor-created secretary accounts are a required feature. The current form accepts a password chosen by the creator. | Keep doctor access and replace password entry with an invitation lifecycle. |
| 4 Uploads | Structural validation exists; metadata explicitly records that malware scanning was not performed. | Add quarantine, actual scanning, controlled release and failure handling. |
| 5 Errors | Several handlers construct raw exception messages, but the Flask response hook already replaces HTTP 500 bodies with a generic response. The AI service constructs detailed internal errors. | Verify responses end to end, preserve central scrubbing and remove unsafe handler patterns. Do not claim a confirmed public Flask 500 disclosure from source text alone. |
| 6 Recent authentication | Five-minute confirmation already covers selected account, audit and finance actions; identity linking, merging and archival are outside that list. | Extend explicit high-impact boundaries and keep web/Android precondition behavior aligned. |
| 7 Sessions | Session headers are optional. Explicit logout additionally revokes `auth_time`, which is checked without the header. A logout bypass was not demonstrated. | Enforce session expiry and registration consistently; retain and retest timestamp revocation. A session key remains a bearer secret, not cryptographic device binding. |
| 8 Dependencies | Seven frontend development dependency findings remain in the Tailwind 3 chain; runtime audits are clean at assessment time. | Migrate or patch the build chain with layout and supply-chain checks. |
| 9 AI tests | FastAPI TestClient requests hung in the sandbox; a deprecation warning appeared. The root cause was not isolated. | Diagnose sandbox, runtime and test-client compatibility before choosing dependency changes. |

## Delivery sequence

Phases 1 and 2 establish the security baseline and permission contracts. Phase 3 retains the doctor's staff workflow. Session enforcement and recent authentication follow the client and invitation contracts. Dependency changes and the test-harness diagnosis can proceed independently, then converge in Phase 10.

| Phase | Scope | Completion evidence |
| --- | --- | --- |
| 1 | Secrets and exposure containment | Cloud revocation verified by operator; local permissions checked; source/history/artifact scans redacted and reproducible |
| 2 | Clinical permissions and administrator oversight | Endpoint and service negative tests match the reviewed permission matrix |
| 3 | Doctor secretary invitations | Secretary sets their own password; expiry, replay, resend and partial failures tested |
| 4 | Upload quarantine and scanning | Quarantined or unknown files cannot be viewed, parsed, linked or verified; actual scanner acceptance passes |
| 5 | Safe error handling | Synthetic secret/error sentinels absent from public responses and normal logs |
| 6 | High-impact action confirmation | Stale sign-ins blocked before mutation; valid confirmation preserves and safely submits the original command |
| 7 | Required application sessions | Missing, invalid, expired, mismatched and revoked sessions denied consistently across supported clients |
| 8 | Dependency and build security | Full dependency graph has no unresolved high/critical advisories; UI/build regressions pass |
| 9 | AI authentication test reliability | Bounded authentication tests complete in supported local and CI environments |
| 10 | Integrated security verification | Cross-role attack cases pass; exact candidate and unresolved external gates documented |

## Phase 1 Secrets and exposure containment

Local protection and tooling are implemented; cloud rotation/revocation and history remediation remain open. See [Phase 1 credential protection](SECURITY_PHASE_1_CREDENTIAL_PROTECTION.md) for actual changes, tests, restart requirements and operator steps.

Engineering inventories secret locations, key identifiers, history exposure and consumers without printing values. Add a redacted preflight that checks secret placement and permissions. Prefer managed workload identity at deployment; for local operation support secret files outside the checkout with access limited to the service owner, administrators and SYSTEM. Preserve working paths until replacements are verified, then update the local configuration with a recoverable transition.

The Firebase operator verifies revocation of the historical key, rotates the current key and reviews relevant cloud audit activity. Separate development and future production identities with the minimum required permissions. Review PayMongo, internal AI and backup secret storage under the same policy; rotate any credential actually disclosed. Rotation cannot be established by editing a local file.

Add secret scanning for tracked files, relevant Git history and distributable artifacts; include pre-commit and CI enforcement without printing matched values. Git history cleanup, if needed, is a separately coordinated operation after key revocation; it is not a substitute for revocation and must not silently rewrite shared history. Remove operational seed/delete scripts from release images or explicitly guard them against non-demo targets.

Acceptance: old credentials demonstrably fail under operator verification; replacement credentials work for the intended service; ordinary local users cannot read secrets; secrets stay absent from images, bundles, logs and test artifacts. Preserve the least-privilege replacement during rollback rather than reactivating exposed keys.

## Phase 2 Clinical permissions and administrator oversight

Implemented locally; see [Phases 2 and 3 implementation and setup](SECURITY_PHASE_2_3_PERMISSIONS_AND_INVITATIONS.md) for the permission matrix, verification and remaining operator acceptance.

Replace the overloaded clinical-role constant with explicit permissions for clinical reads, oversight reads, clinical mutations, administrative intake and account operations. Doctor-only actions include clinical draft edits, clinical outcome review, interpretation, order creation/cancellation, medication reconciliation and clinical verification. Existing doctor-only signing remains enforced.

Keep Administrator account management, audit, operations, payment exceptions and authorized read-only oversight. Scope oversight response fields to its purpose and record sensitive access. Secretary retains registration, scheduling, administrative document intake and permitted finance actions. Patient access remains bound to server-managed identity links. Doctor-created secretary invitations are explicitly retained.

Update backend routes and service checks together with UI actions, Android contracts and direct Firestore rules. Test calls that skip the UI, guessed IDs, retired roles, disabled accounts, changed roles and attempts to elevate permissions through submitted fields. Verify required audit events in the same durable mutation boundary. Document the single-clinic scope; affiliation labels do not create tenant isolation.

Acceptance: an Administrator can perform supported oversight but cannot clinically prescribe, alter a doctor's private draft, cancel clinical orders, reconcile medications or approve clinical findings. Existing doctor and secretary workflows continue to work with their intended permissions.

## Phase 3 Doctor secretary invitations

Implemented locally with captured-mail tests. Actual delivery remains disabled until the clinic configures its secure mail provider and verifies a controlled invitation end to end. See [invitation configuration and recovery](SECURITY_PHASE_2_3_PERMISSIONS_AND_INVITATIONS.md).

Keep the doctor's Add secretary entry and existing authorized Administrator entry. Replace creator-entered password fields with name, email and existing clinic details plus Send invitation. The form shows invited, pending setup, active, expired, revoked or delivery failed states with clear resend/cancel actions. Existing active secretaries retain access.

Use Firebase-supported password-setup action links with a server-owned invitation record binding the reserved account, invited email, Secretary role, permitted clinic, inviter and expiry. Choose the provider mechanism after verifying its actual one-time and expiry behavior. Access remains pending until the intended recipient completes setup and any required email verification; setting a password alone must not activate an unrelated invitation. Activation must verify the authenticated reserved UID, email and current invitation state transactionally. Clients cannot choose a role or activate themselves.

Create accounts without a password supplied by the doctor. Never return setup links to the doctor or ordinary API callers, store raw action codes, or log passwords, links or email bodies. Send links only to the invited address through a configured mail service with an allowlisted HTTPS destination. Use sandbox mail capture during automated tests. Live invitation sending requires configured delivery and the authorized invitation action.

Persist intent and account identity before external operations. Do not reuse the administrator-only recovery function without preserving its authorization checks; create a narrowly scoped invitation operation for the doctor flow. Use durable delivery states and idempotency so retries, existing email addresses, ambiguous Auth/Firestore responses or lost mail acknowledgements cannot create duplicate accounts or delete an established account. Existing accounts require an explicit safe reconciliation path and must never gain Secretary access merely because an invitation uses their email.

Resend/cancellation must invalidate the prior invitation activation path; test what happens to already issued Firebase action links. Do not promise provider link invalidation until verified. Enforce server expiry and single activation even if a password-reset link remains usable. Restrict resend frequency and audit creation, delivery outcome, resend, revocation and activation using minimal metadata.

Acceptance: a doctor invites a secretary, the secretary sets their password through the private link and gains exactly Secretary access. Expired, revoked, superseded, wrong-account and replayed invitations cannot activate access. Mail failure, account switching and concurrent resend/activation recover without duplicate or elevated accounts. Physical inbox delivery and provider link behavior need operator acceptance in addition to synthetic tests.

## Phase 4 Upload quarantine and scanning

Implemented locally, including actual local antivirus acceptance. See [Phase 4 behavior, configuration, verification and historical backfill](SECURITY_PHASE_4_UPLOAD_QUARANTINE.md). No historical cloud apply or deployment was performed.

Add server-owned scan states: quarantined, scanning, clean, rejected and scan failed. Store incoming files in private quarantine outside any static directory, retain ownership metadata and source hashes, and scan exact bytes through an isolated scanner adapter. Record the scanner/version, signature update time and result. The existing structural checks continue before acceptance.

Gate every consumer: authenticated download, preview, OCR, attachment linking, document release and clinical verification must require an eligible clean result. Scanner outage, stale signatures, timeouts and ambiguous results keep the file unavailable with a retry state; never label a bypass as clean. Worker jobs need leases, bounded resources and idempotent transitions.

Inventory historical uploads and classify them as unscanned rather than silently clearing them. Plan a controlled scan/backfill while preserving signed records, original sources and audit history. Keep generated documents under an explicit trusted-generation policy with their own provenance; do not create an unrestricted client-settable exemption.

Acceptance: harmless test documents clear successfully; EICAR and authorized malformed fixtures are rejected or quarantined; test the actual scanner as well as mocks. Another patient cannot access scan metadata or bytes. Hash changes invalidate clearance. Retrying a scan cannot duplicate records, erase the source or bypass verification.

## Phase 5 Safe error handling

Implemented locally. See [Phase 5 behavior, disclosure tests and restart instructions](SECURITY_PHASE_5_SAFE_ERRORS.md). Verification passed 620 backend tests, 644 browser tests and 20 Android JVM tests, plus native compilation, web lint/build, artifact scans and source-inventory checks. The separate AI TestClient diagnosis remains Phase 9.

Consolidate public error responses using a request ID and safe message, preserve meaningful HTTP status codes and retain existing Flask 500 scrubbing and CORS headers. Separate reviewed validation messages from unexpected exceptions. Apply equivalent controls at the private AI service boundary and gateway fallback; credentials, provider payloads, clinical inputs and internal paths must not enter ordinary logs.

Inspect background task errors, issue submissions, exports, frontend console output and Android error screens. Add synthetic sentinels to forced failures in routes, OCR, Firebase, provider adapters and AI calls; verify response headers, bodies and captured logs rather than searching source alone. Do not turn forbidden access or dependency failures into successful empty responses.

Acceptance: a useful request ID remains available for recovery, expected validation stays actionable, and synthetic secret/clinical sentinels do not escape through responses, task polling or normal logs.

## Phase 6 High-impact action confirmation

Implemented locally. See [Phase 6 protected actions, tests and MFA operator review](SECURITY_PHASE_6_ACTION_CONFIRMATION.md). Verification passed 627 backend tests, 654 browser tests, 41 real local Firestore integration tests and 21 Android JVM tests, plus native compilation, web lint/build and artifact/contract checks. MFA enrollment and recovery configuration remain an explicit operator task.

Extend the existing five-minute recent-authentication policy to patient archival, identity linking/merging, invitation cancellation and privileged invitation recovery where applicable. Preserve Doctor access to secretary invitations. Check confirmation before any mutation or external operation and recheck authoritative permissions in the transaction when concurrent role changes could matter.

Use existing `428 RECENT_AUTH_REQUIRED` handling: preserve the original form, confirm the same account, refresh the token and retry only that refused precondition once. Do not automatically replay timed-out or uncertain mutations. Android must either implement the same explicit confirmation or give a secure web handoff with a separate sign-in.

Review MFA for privileged staff as an operator configuration task, including enrollment, recovery and loss of a factor. Do not present password confirmation as MFA or enable unsupported project features.

Acceptance: stale or malformed authentication timestamps block sensitive actions; cancellation performs no mutation; successful confirmation submits exactly once; a changed account or role cannot complete the original command.

## Phase 7 Required application sessions

Implemented locally. Protected APIs require registered sessions, with 15-minute idle expiry, an eight-hour absolute sign-in limit and bounded renewal. Web and Android bootstrap, recovery, account switching and server switching enforce the session boundary while retaining unsaved work. Patient appointment updates now use the API; local Firestore client rules deny direct access. Cloud rule deployment remains pending and is required before the direct-access protection applies to the cloud database.

Verified: 637 backend tests, 664 browser tests, 42 real local Firestore integration tests, 20 rules tests and 25 Android JVM tests passed. Web lint/build and native compilation passed. See [Phase 7 implementation and operational acceptance](SECURITY_PHASE_7_REQUIRED_SESSIONS.md).

Require a registered application session on protected API routes, with an explicit minimal bootstrap exception for authenticated session registration and any indispensable profile setup. Public health and signed provider webhooks keep their separate security boundaries. Trace web and Android startup to remove accidental bootstrap loops and update both clients before enforcing the requirement.

Bind session registration to the verified UID and sign-in timestamp; validate account ownership, expiry, revocation and authentication generation on every request. Keep existing sign-in timestamp revocation, refresh-token revocation checks and direct Firestore protections. Registration must not let an old token renew access indefinitely by inventing fresh keys: define and enforce an absolute sign-in age plus bounded renewal and fresh-authentication requirements.

Specify idle versus absolute expiry, renew sessions deliberately and provide a clear reauthentication path that preserves unsaved work. Handle refresh, account switching, sign-out, multiple tabs and Android server changes consistently. Direct Firestore subscriptions currently rely on token/profile rules rather than the custom header; either move sensitive subscriptions behind the API or implement an enforceable equivalent without assuming rules can read HTTP headers.

Acceptance: missing/empty/invalid/expired/revoked/cross-account headers fail; header omission cannot avoid expiry; revoked sign-in tokens cannot register replacements; an otherwise old sign-in cannot extend its lifetime indefinitely. Test session renewal, direct subscriptions and same-second authentication behavior. The session key is an additional bearer credential and must be protected accordingly.

## Phase 8 Dependency and build security

Implemented locally with release acceptance still blocked. Tailwind 4.3.3/Vite, patched Firebase test tooling, immutable action/base-image pins and fail-closed full dependency/image gates are delivered. Verified: 644 backend tests, 665 browser tests on the existing and recommended Node runtimes, four-role two-theme desktop/mobile checks, 42 real Firestore integrations, 20 direct-denial checks and two watcher compatibility checks. Web/Python lock audits are clear; five moderate CLI findings have an exact-lock review expiring 31 October 2026. The selected Python, Node build and Redis Linux images still report 44, four and two high advisories respectively; no high/critical waiver or release clearance was added. Full built-image CI/device acceptance remains pending. See [Phase 8 evidence and remaining release blockers](SECURITY_PHASE_8_DEPENDENCIES_AND_BUILD.md).

Migrate the Tailwind 3 build chain to a supported patched graph, or use a reviewed compatible upstream patch if available. Recheck current advisories when implementation starts and avoid forced upgrades without functional review. Update CSS/PostCSS configuration, locks and related build scripts together.

Run lint, web tests, production build, bundle budgets and representative screenshots across doctor, secretary, patient and administrator screens, both themes and mobile widths. Verify focus indicators, dialogs, typography and status/button contrast. Reaudit both full and runtime dependency graphs and Python locks. Check security-test tooling and release container/OS dependencies as well as the shipped browser graph.

Make CI fail on unresolved high/critical build findings, pin critical CI actions to reviewed immutable revisions and retain a redacted dependency report. Any unavoidable exception requires an owner, exposure analysis, mitigation and expiry rather than a blanket successful audit claim.

Acceptance: no unresolved high/critical findings in the reviewed release/build scope, no accidental dependency downgrades and no UI or build regression.

## Phase 9 AI authentication test reliability

Implemented locally. A bounded isolated runner, safe watchdog diagnostics, controlled TestClient/loopback lifecycle and Linux/Windows CI jobs are delivered. The historical request hang did not reproduce locally; sandbox process creation is denied before Python starts, so no dependency incompatibility was asserted and runtime locks were retained. Verified: 655 backend tests and 21 AI tests in both the combined and clean AI-only environments, with pip compatibility checks passing. Regressions exposed and fixed internal-credential redirect forwarding and non-ASCII wrong headers causing 500 instead of 401. Hosted matrix execution and independent release acceptance remain pending. See [Phase 9 evidence and supported commands](SECURITY_PHASE_9_AI_AUTH_RELIABILITY.md).

Reproduce the hung TestClient request in a bounded isolated test process with a test secret and ML disabled. Collect safe thread diagnostics and compare sandbox, ordinary local and Linux CI runs. Check FastAPI, Starlette, httpx, AnyIO and Python compatibility; a warning alone is not proof of the hang's cause. Stop only owned test processes and ensure fixture teardown completes.

If dependency incompatibility is confirmed, update a tested compatible set. If the issue is sandbox-specific, fix the supported test runner/environment rather than weakening authentication. Add a bounded CI timeout that reports a hung request as failure. Keep tests independent of live models, Firebase, actual secrets and provider networks.

Acceptance: missing secret returns 503; absent/wrong header returns 401 for every clinical AI route; valid internal credentials succeed for valid synthetic input; malformed input retains 422; gateway and fallback preserve the security boundary. The suite completes and cleans up under the documented local and CI commands.

## Phase 10 Integrated security verification

Local implementation and reproducible verification are documented in [Phase 10 integrated verification](SECURITY_PHASE_10_INTEGRATED_VERIFICATION.md). Release acceptance remains blocked; consult the new frozen candidate and its findings rather than treating historical packets as current approvals.

Run the full backend and web suites, Firestore negative tests, Android session tests and the connected four-role browser journeys against isolated emulators. Add adversarial scenarios from Phases 1 through 9: invitation replay, guessed record IDs, administrator clinical writes, missing sessions, role changes during actions, quarantine bypass, scanner outage, provider replay, rate-limit exhaustion and forced error disclosure. Confirm meaningful limits on costly upload/OCR/invitation operations and the shared-store behavior without flooding user services.

Exercise the complete workflow with synthetic patients: doctor invites secretary, secretary activates, patient registers/requests/uploads, secretary approves and performs intake, sandbox checkout reconciles, doctor reviews/signs, patient retrieves released records, administrator reviews audit and recovery. Verify rejected actions leave no partial mutation or false success state.

Update the permission contract, feature inventory, security register and runbooks with exact results and unresolved items. Source changes invalidate previous frozen candidate evidence; create a new candidate after remediation and retain old packets as historical evidence. Review scan retention, invitation cleanup, account recovery, audit access, backup restoration and incident response with the operator.

For eventual deployment, an independent reviewer verifies HTTPS/headers, actual Firebase IAM and deployed rules, service egress, secret permissions, MFA recovery, private storage, scanner operations, alert delivery and provider sandbox behavior. Hosting configuration remains deferred until requested. Record real provider/identity outcomes separately from simulated results.

Acceptance: critical/high findings are resolved and retested for the exact candidate, all supported roles complete their intended workflows, and external operational items remain visibly pending until actually verified. Engineering completion does not manufacture an independent score or approval.

## Implementation handoff and rollback

Implement each phase with its code, UI states, server authorization, meaningful tests and updated operational instructions. Keep the existing dirty worktree and user data intact. Use synthetic accounts, demo emulators and sandbox providers for verification; do not send invitations, rotate cloud credentials, deploy rules, alter IAM or rewrite shared Git history merely by implementing local support.

Before introducing quarantine or session enforcement, test the migration and client ordering against a recoverable test copy. Preserve original uploads, signed records, audit logs, payment references and invitation/account recovery journals. Rollback must retain exposed-key revocation and reject unsafe or revoked access; it must not silently mark unknown scans clean or disable permission checks to restore availability.

Suggested execution batches: Phases 1 and 2; Phase 3; Phases 4 and 5; Phases 6 and 7; Phases 8 and 9; Phase 10. Phase 1 cloud credential work and Phase 10 independent acceptance have explicit operator dependencies even when local implementation is complete.

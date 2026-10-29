# EHR Nexus pre-deployment implementation plan

Prepared 28 October 2026, Asia/Manila. Status: planned; implementation and external acceptance have not been performed by creating this document.

This plan covers the remaining work before deployment approval. It does not reopen the seven repaired wide-audit findings or assert new defects. A failed acceptance check becomes a repair task only with a reproducible failure and an affected workflow.

## Starting evidence and release scope

The last verified candidate, checked on 26 October, passed 777 backend tests, 709 web tests, 38 Android JVM tests, 35 targeted acceptance tests and three Firestore integration tests, plus web build and affected lint. Those results belong to that candidate; changed source/configuration requires fresh evidence. See [wide-audit acceptance](WIDE_AUDIT_ACCEPTANCE_2026_10_26.md).

Production readiness remains unconfirmed. The configured database's bounded historical inventory and selected query probes passed, but services were not restarted and physical-device, provider and clinician acceptance were not completed. Existing Compose files and release scripts are implementation assets, not evidence that hosting or deployment has been verified.

Use two release decisions:

1. **Staging acceptance:** restricted access, synthetic/deidentified data, sandbox payments and disabled clinical ML. This is the environment for deployment testing.
2. **Production pilot approval:** the same reviewed release artifact/configuration, operational protections and authentic owner/clinical acceptance. Start with an agreed restricted clinic pilot before broader rollout.

Live collection is a separate decision. If payments are excluded, keep collection disabled and verify that users can follow an explicitly approved payment-free booking workflow; do not assume disabling a flag makes awaiting-payment bookings usable. If that workflow is not supported, resolve the scope before release. Enabling sandbox payment on a production host is not approval to charge real patients. Clinical ML remains disabled unless separately validated and approved.

## Phase 1 - Freeze scope and create a reproducible candidate

Owner: developer/release maintainer, with clinic owner decisions.

Work:

- Record target clinic/users, included web roles, whether Android and online payments are included, intended concurrent workload and who approves release.
- Confirm the hosting target, domain/API origin, operating region, budget and responsible operator before provisioning. No provider or paid purchase is assumed by this plan.
- Review the existing dirty checkout and select the intended changes. Preserve unrelated work; never reset it to obtain a clean build. Create a reviewed release revision/tag or equivalent reproducible source archive containing all required untracked source, migrations and configuration templates, excluding secrets/data.
- Verify dependency lock files and runtime versions from the candidate. Build web/API/AI/worker images and the native release artifact from a clean checkout. Keep matching clinical_core source in both Python services.
- Review image contents and build context for credentials, .env files, patient uploads, datasets and development tooling. Record immutable artifact hashes and the exact public web/native configuration.
- Rerun the consolidated acceptance gate on the final candidate. Use the existing release_acceptance.py freeze/assess process described in PHASE_10_RELEASE_ACCEPTANCE.md after frozen guides are finalized. Do not fabricate independent review evidence.

Deliverables: scope/owner record, reproducible release revision, artifact hashes and fresh gate/release packet.

Exit gate: all required automated checks pass for the exact candidate. A skipped/failed check is unresolved. Later source/configuration changes invalidate dependent evidence and require an appropriate rebuild/retest.

## Phase 2 - Verify restart and complete local role journeys

Owner: developer with clinic representatives.

Work:

- Identify running processes before restart. In an agreed local window restart only the intended API, AI service and worker with the repaired source; refresh the web client. Use START_NEXUS.bat for local verification, not as the production process supervisor.
- Verify health/readiness and admin operational checks, including Firestore, worker heartbeat, upload storage and configured rate limiter. If materialized reports are enabled, verify their projector separately; otherwise keep the feature disabled.
- Exercise linked synthetic journeys across roles, not isolated screen rendering:

| Role/journey | Required observation |
| --- | --- |
| Doctor | Patient chart -> consultation draft/resume -> prescribing review -> signing -> PDF -> reload; signed addendum -> new AI context; staff invitation management remains limited to the Doctor's clinic. |
| Secretary | Register patient -> invitation -> scheduling/approved payment workflow -> document request/preparation/release; cannot sign clinical notes or overwrite clinical facts. |
| Patient | Activate own account -> booking -> permitted payment path -> verified status -> own history/addenda and authorized downloads; no other patient's records. |
| Administrator | Staff/account oversight, operational readiness, permitted reconciliation; cannot bypass Doctor-only clinical mutations. |
| Shared boundaries | Merge -> canonical queue/draft/chart; every queue batch including empty legacy pages; stale revisions, repeated signing and expired/disabled sessions behave safely. |

- Restart the worker during pending synthetic jobs. Confirm recovery, bounded retries and single authoritative outcomes. Verify ordinary workflow notifications with AI/payments idle; the worker is still required.
- Record actual outcomes, candidate/configuration, test account references and failures. Keep clinical contents and credentials out of general logs/reports.

Deliverable: role acceptance matrix and restart/recovery observations.

Exit gate: all included journeys work end to end after restart; no permission leak, lost signed note, duplicate charge/signing or unresolved blocking failure.

## Phase 3 - Establish and verify restricted hosted staging

Owner: deployment operator/release maintainer.

Work:

- Review compose.production.yml, Dockerfiles and reverse proxy against the chosen host. Provision isolated staging with an explicit Firebase target and synthetic data; verify project identity before rules/index commands.
- Configure HTTPS ingress/domain, certificate renewal, exact allowed origins, Firebase authorized domains and deployed public client/API settings. Replace localhost invitations/reset/return URLs with the correct environment origins. Verify links from a separate device/network.
- Supply API, worker and AI configuration through protected runtime secrets/identity; validate actual Compose wiring for SMTP, uploads/scanner, OCR and payment settings. Do not assume a setting from the local external .env reaches containers.
- Verify required outbound Firebase/SMTP/provider connectivity, internal service connectivity and private-only exposure for Redis/AI/worker. Verify AI internal authentication and public reverse-proxy header/client-address handling.
- Verify persistent uploads and Redis storage, UID/file ownership, read-only mounts and each process's actual storage needs. Configure Linux upload scanning and Tesseract where required; test actual clean, rejected and unavailable-scanner behavior. An unavailable scanner must not silently admit files.
- Review and deploy required rules/indexes to the explicit staging target, wait for readiness, and run actual query shapes. Keep optimization flags disabled until their reviewed metadata migration/projector checks pass. Never use unrestricted scans as a missing-index fallback.
- Establish production process supervision, startup after host reboot and readiness-based routing. Verify recovery from a service/container restart. Restrict staging access and avoid real patient data during acceptance.

Deliverables: reviewed deployment configuration, reproducible deployment instructions, staging URL and dependency/index/readiness evidence.

Exit gate: candidate operates on staging with HTTPS, durable storage, correct secrets/configuration and working dependencies; no unintended internal service exposure. Hosting configuration is verified rather than inferred from Compose syntax.

## Phase 4 - Validate email and the selected payment scope

Owner: developer/operator; clinic accounting owner for payment acceptance.

Email work:

- Verify actual secretary and patient invitations, activation, resend, cancellation and expiry; recipients choose their own passwords. Test existing/shared-email conflicts without automatically merging identities.
- Verify Forgot password delivery, generic responses and code/link handling from another device. Confirm the correct sender/domain, usable HTML layout and environment-specific URLs.
- Exercise invalid/used/cancelled links and delivery outages/rate limits. Document the current non-durable password-recovery delivery queue: an API restart can lose an unsent email; the user must be able to request a fresh link after applicable cooldowns. Decide whether that documented behavior meets clinic needs before proposing additional mail infrastructure.

Payment work, only if included:

- Follow PHASE_6_PAYMENT_ACCEPTANCE.md and the payment release configuration. Keep test/live credentials and webhook secrets separate; do not enable live collection while testing.
- Verify actual provider sandbox success, decline, abandonment, return-before-callback, delayed/duplicate/out-of-order notifications and invalid signatures for each included payment method.
- Verify saved checkout recovery, missed callback retrieval, worker restart, unknown submission outcome and no second checkout/refund submission under uncertainty.
- Exercise approved cancellation/reschedule, expired reservation/late payment, applicable full/partial refunds and refund recovery. Record provider limitations accurately; mocks are not provider acceptance.
- Assign reconciliation/accounting responsibility. Before any live collection, approve merchant methods, fees/refund terms and settlement/bank reconciliation evidence. Unimplemented statement ingestion must not be claimed as verified settlement.

Deliverables: real email observations; either verified payment-free release behavior or provider sandbox evidence plus a separate live-collection decision.

Exit gate: included communication/payment paths work on the actual staging origins. Unsupported payment methods stay disabled. No real collection without explicit merchant/clinic release approval and its required evidence.

## Phase 5 - Physical devices, accessibility and clinical acceptance

Owner: Doctor/clinic reviewers, supported by developer and independent reviewers where required by the release packet.

Work:

- Install the intended signed Android release on a physical supported device. Verify deployed HTTPS endpoint configuration, installation/update, sign-in/out, patient/Doctor permissions, draft recovery, signing, amendments, uploads/downloads and session expiry. Check low connectivity and reconnect without duplicate completion or lost notes.
- Test the web portals on supported desktop/mobile browsers and a separate network. Complete representative keyboard, focus, zoom, contrast, readable errors and screen-reader checks for core journeys. Preserve the accepted layout; repair demonstrable usability barriers.
- Have the clinic Doctor review representative deidentified consultation, allergy, medication, prescription, lab/document, addendum and follow-up scenarios. Review age/sex provenance, units/timezone, signature/license metadata and correction/reissue behavior.
- Verify AI warnings, missing inputs, conflict/abstention behavior and amended-history review messaging. This is workflow/safety acceptance, not evidence of diagnostic accuracy or permission to activate clinical ML.
- Obtain the clinic's documented judgment on clinical correctness and workflow fit. Add independent security/recovery/accessibility evidence required by the existing release packet; do not substitute developer-authored test results for independent approval.

Deliverables: physical-device/browser matrix, accessibility observations, genuine reviewer evidence and clinical sign-off for the candidate's actual scope.

Exit gate: no unresolved critical clinical/authorization/usability failure; included platforms pass; required reviewers approve the scoped candidate. If Android is deferred, explicitly exclude its distribution instead of calling it verified.

## Phase 6 - Production security, backup and operating readiness

Owner: system/deployment operator, clinic data owner and designated security reviewer.

Work:

- Verify production least-privilege service identities/IAM, secrets access and rotation, exact origins, rate limiter/proxy behavior, firewall/TLS, private service exposure and upload scanning. Confirm no demo/default credentials, bypasses or test accounts remain authorized in the launch environment.
- Complete the applicable dependency/image/security review for the frozen artifacts; record findings and disposition. Confirm logs, proxies and error pages do not disclose passwords/tokens, raw reset URLs or unnecessary patient data.
- Assign data access, account recovery, staff offboarding, audit review, consent/privacy and retention responsibilities. Have the responsible clinic/privacy reviewer establish applicable requirements; this plan does not assert legal compliance or invent retention periods.
- Schedule protected encrypted database/attachment backups with separate key custody, retention and failure notification. Verify Auth/account recovery strategy separately; a Firestore/attachment bundle alone is not an Auth backup.
- Perform an actual restore into an empty isolated target using the existing recovery runbook. Compare document counts/values, nested addenda, original file hashes/references and account-link behavior; measure recovery time and acceptable data loss against clinic-agreed objectives.
- Configure external readiness/error monitoring, worker/queue age, disk capacity, backup age and certificate/secret expiry alerts. Test a real alert to the designated operator. Make unavailable metrics visible instead of substituting healthy values.
- Rehearse rollback with the previous artifact/configuration and schema compatibility. Do not restore a partial backup into live data or assume application rollback reverses migrations.
- Measure staging behavior at the agreed expected workload, including concurrent consultation signing, queues, document processing and uploads. Observe latency, error rate, worker backlog and resource use; set clinic-approved capacity limits from evidence.

Deliverables: security/operations review, verified backup/restore evidence with RPO/RTO, alert exercise, capacity results and rollback runbook.

Exit gate: required security findings resolved/explicitly accepted by the responsible owner; backups recover; operator receives alerts; tested recovery/capacity is adequate for the intended pilot.

## Phase 7 - Production preparation and controlled cutover

Owner: deployment operator and clinic release owner.

Prerequisite: Phases 1-6 accepted for the exact artifacts and agreed included features. Creating staging earlier is permitted; directing real users/patient data to production requires this gate.

Work:

- Complete the release packet with authentic candidate-bound evidence. Record the release owner, clinic approver, launch window, support contact, stop conditions and rollback authority.
- Prepare the separate production configuration/project/storage. Repeat environment-specific readiness, IAM, rules/index, email link, TLS and monitoring probes; staging approval does not prove production configuration.
- Review a private source inventory and any necessary migration dry run. Preserve current data and reviewed identity links. Take and verify the pre-cutover backup; quiesce all writers if migration/recovery procedures require it.
- Apply only reviewed required changes, with explicit target and source-version checks. No automatic clinical reconciliation, issued-prescription rewrite or bulk retry of uncertain payment/signing commands.
- Deploy the frozen artifacts, start required workers, verify readiness, and run authorized smoke tests on the actual production origins. Keep feature activation consistent with the release packet; live payments and ML remain off unless separately approved.
- If required checks fail, keep public access closed or enter maintenance and follow the rehearsed rollback/recovery procedure. Preserve uncertain financial/clinical state for reconciliation.

Deliverables: signed release decision, deployment record, smoke results and handover.

Exit gate: launch owner authorizes the limited pilot only after actual production checks pass. This phase performs deployment only when explicitly requested; this planning task does not deploy or purchase resources.

## Phase 8 - Supervised pilot and wider release decision

Owner: clinic lead and operator, with named support coverage.

Work:

- Run the clinic-agreed limited-user pilot and observation window. Record real, deidentified observations of registration/invitations, scheduling, consultation/signing, records, notifications and included payment workflows.
- Monitor readiness, failures, backlog, audit events, upload capacity and backup freshness. Confirm support can investigate safely and clinicians know the downtime/manual-work procedure.
- Pause expansion for any cross-patient disclosure, incorrect signed output, lost record, duplicate financial action, unrecoverable state or other clinic-defined critical incident. Assess affected scope and reconcile before reopening.
- Fix reproduced pilot defects, rebuild/retest and rebind changed candidate evidence. Do not carry approval from an obsolete candidate forward without review.
- Obtain clinic/operations acceptance to expand use, or keep the pilot restricted with documented reasons. Preserve accurate payment/AI limitations in user training and operations handover.

Deliverables: pilot observations, incident dispositions, acceptance decision and ongoing ownership schedule.

Exit gate: clinic and operator approve wider release based on observed operation; no unresolved launch-blocking issue remains. This does not guarantee absence of every future bug.

## Execution order and completion tracking

Execute Phase 1, then 2. Phase 3 enables hosted testing; Phase 4 and 5 may proceed independently once the required environment is ready. Phase 6 can be prepared alongside them, but all its acceptance gates must pass before Phase 7. Phase 8 follows the controlled cutover.

| Phase | Current status | Evidence needed before marking complete |
| --- | --- | --- |
| 1 Candidate/scope | Planned | Reviewed reproducible artifact and fresh candidate-bound gate |
| 2 Restart/roles | Pending | Actual running-service role and recovery observations |
| 3 Hosted staging | Pending target/configuration | Reviewed host/origins, images, storage, dependency and query checks |
| 4 Email/payments | Pending external acceptance | Delivered mail and included payment-path/provider evidence |
| 5 Device/clinical | Pending human/device acceptance | Physical-device and genuine reviewer decisions |
| 6 Operations/security | Pending target-environment acceptance | Security review, restore, alert, workload and rollback evidence |
| 7 Production cutover | Not authorized by this plan | Approved release decision and successful production smoke checks |
| 8 Pilot | Not started | Actual pilot observations and clinic/operations approval |

No new numerical readiness score is assigned. A phase is complete only when its exit evidence exists; source implementation, unit tests, a document or a checked box cannot stand in for a real provider/device/clinical/restore observation.

## References

- [Wide-audit implementation acceptance](WIDE_AUDIT_ACCEPTANCE_2026_10_26.md)
- [Operations and recovery runbook](OPERATIONS_RUNBOOK.md)
- [Release packet and supervised pilot](PHASE_10_RELEASE_ACCEPTANCE.md)
- [Payment acceptance and live-release constraints](PHASE_6_PAYMENT_ACCEPTANCE.md)
- [System run instructions](../README.md)


## Android scope clarification (28 October 2026)

Android supports Doctor and Patient only. Its feature parity is unfinished; compilation/JVM evidence is not completion evidence. Before including Android in the release, complete the [Android completion plan](ANDROID_COMPLETION_IMPLEMENTATION_PLAN.md) and its [confirmed comparison matrix](ANDROID_WEB_PARITY_AUDIT_2026_10_28.md). Alternatively explicitly exclude Android from an initial web-only release. Secretary and Administrator remain web-only; Doctor own-clinic staff management stays within Doctor permissions.

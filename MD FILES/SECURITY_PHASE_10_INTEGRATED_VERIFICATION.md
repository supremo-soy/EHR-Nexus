# Security Phase 10: integrated verification and release handoff

Implemented locally on 17 October 2026. This is engineering verification, not deployment approval, a penetration-test certificate or an independent 9/10 score. Hosting remains deferred, payments remain sandbox-only and clinical ML remains disabled. The new candidate packet and redacted verification record accompany this document; old packets remain historical evidence.

## Repairs and test infrastructure

Multipart uploads now retain `X-Web-Session` and the transport's original account ownership binding. Removing only the JSON content type lets the browser set the multipart boundary. This fixes patient uploads and secretary prepared-document uploads rejected after required-session enforcement. A regression verifies the exact request headers and multipart body.

Expensive operations now use transactional Firestore counters shared by API workers. Upload attempts and extraction/reading retries each allow 10 per minute and 60 per hour per account. Scan retries allow 5 per minute and 30 per hour. These are fixed-window limits; attempts, including invalid submissions, consume budget, and adjacent windows can burst. Exhaustion returns 429 before the expensive handler; an unavailable budget store returns 503 rather than permitting processing. Existing structural/file-size, quarantine, ownership and revision checks still apply. Secretary invitations already use a transactional 10-per-hour budget with idempotent retries.

Counters in `operation_budgets` contain hashed account identifiers, counts and an `expiresAt` two days ahead. Expiry metadata does not install a cloud TTL policy. Until the operator enables approved TTL cleanup, expired counters remain stored but cannot extend the active window. The operator must review these prototype limits against expected clinic volume before production use. This is application workload protection, not edge DDoS protection or proof of a configured production Redis limiter.

`security-tests/quality/security_verification.py` runs bounded core, Firestore, connected-browser, Android or dependency/history groups. It creates a new report directory for every label, records actual exit codes and output sizes, and compares the full candidate hash before/after. Failed, unavailable, empty or timed-out checks and source changes fail local verification. Reports always retain `releaseAccepted: false` and explicit external gates; an automated local pass cannot approve the system.

Connected tests use actual demo Auth and Firestore emulators with the real API and browser authentication/session code. Captured invitation mail and password setup use only emulator accounts. Payment transport and malware verdicts are synthetic dependencies. Browser tests cover all four roles, invitation activation/replay, booking, duplicate provider callbacks, reviewed signing after a lost acknowledgement, released document ownership, read failures, feedback permissions, payment recovery and incident acknowledgement. These tests do not certify PayMongo, SMTP or antivirus operation.

## Reproduce safely

From the repository root, use Python 3.12 with the backend lock installed and Node 24.22.0 with both npm lockfiles installed. Set `EHR_TEST_NODE` if the selected Node is outside PATH. Every `--label` must be new; old evidence is never overwritten.

```powershell
backend-api\venv\Scripts\python.exe security-tests\quality\security_verification.py --suite core --label core-review-01
backend-api\venv\Scripts\python.exe security-tests\quality\security_verification.py --suite firestore --label firestore-review-01
backend-api\venv\Scripts\python.exe security-tests\quality\security_verification.py --suite journeys --label journeys-review-01
```

Emulator runs require Java 21 or newer, available Firestore emulator binaries and writable Firebase CLI configuration/cache. Test project is `demo-ehr-nexus`; Firestore rule/workflow tests use loopback 8089; connected browser tests use Firestore 48089, Auth 19098, API 5509 and web 5189. Never substitute clinic destinations. Fixture guard tests reject missing, remote and non-demo settings before initialization. Run each emulator group serially. If the Firebase CLI leaves a Java child after shutdown, verify its exact cached emulator command, demo project and test port before stopping it; never kill all Java/Python/Node processes.

For Android, set `JAVA_HOME` to JDK 17 and `ANDROID_HOME` to the installed SDK; run `--suite android`. JVM tests and debug/release/test compilation are separate from physical-device acceptance. For audits use the environment installed from `security-tests/quality/requirements-audit.lock.txt` with `--suite audit`; known history findings intentionally return failure. Output logs stay in ignored `.cache/quality/security-phase10/<label>` and must not be published without review. Use synthetic data only.

## Adversarial evidence map

| Boundary | Executable regression coverage |
| --- | --- |
| Invitation replay, wrong recipient, expiry, delivery uncertainty and account races | `test_security_hardening_phase23.py`, real Firestore invitation concurrency and connected captured-inbox activation |
| Guessed IDs, patient ownership and administrator clinical-write denial | `test_phase1_access.py`, Phase 2/3 security tests, connected patient/secretary/admin denials |
| Missing/revoked sessions, account/role changes and recent-auth fencing | Phase 6/7 backend tests, `applicationSessions.test.mjs`, Android session tests and real transaction regressions |
| Quarantine bypass, changed bytes and scanner outage | `test_security_hardening_phase4.py`, `uploadSecurity.test.mjs`; simulated clean verdict only in connected fixture |
| Provider replay, lost acknowledgement and missed callback recovery | Payment backend and real Firestore tests; connected synthetic callback/reconciliation flow |
| Budget exhaustion and shared-store behavior | Phase 2/3 invitation budget, Phase 10 minute/hour/outage tests and real concurrent-client Firestore budget test |
| Error disclosure and internal authentication | Phase 5 sentinels and bounded Phase 9 AI authentication runner; no secret values in published reports |
| Candidate integrity and refusal to approve incomplete evidence | `test_quality_phase10.py` and `test_security_hardening_phase10.py` |

Rejected operations must not create clinical records, files or processing jobs. Budget accounting and security denial metadata may still be recorded. Service-level and emulator tests verify transactional rollback and race losers; browser checks verify visible failure rather than false empty/success views.

## Security register and external acceptance

| Item | State / owner / required evidence |
| --- | --- |
| Exact Linux image findings | **Blocked**, engineering: Phase 8 records 50 HIGH findings across Python, Node build and Redis base images. Resolve and scan exact built images; no high/critical waiver. Local Docker remains unavailable. |
| Historical disclosed Firebase private key | **Open high**, Firebase operator: verify revocation and review cloud audit activity. A clean current-source scan does not clear Git-history exposure. Do not restore exposed keys on rollback. |
| Firebase IAM, deployed rules, secrets and MFA recovery | **Pending**, independent security reviewer/operator: verify actual cloud configuration and recovery. Local deny-all rules are not proof of deployment. |
| Scanner and invitation mail | **Pending**, operator: actual scanner outage/recovery and controlled invitation delivery; review quarantine retention, signature freshness, expired invitation cleanup and pending-account reconciliation. Do not mark unknown files clean to recover availability. |
| PayMongo and private storage | **Pending**, payment/security reviewers: actual sandbox wallet/card/refund/late-event checks, webhook verification and storage access review. Browser return is not payment proof. |
| Backup, incident response and audit access | **Pending**, operator/clinic owner: demonstrate restored test data, controlled account recovery, audit-access review, alert delivery and rollback/training. Preserve signed records, original uploads and payment references. |
| Hosted CI, physical Android, accessibility and clinical review | **Pending**, appropriate independent reviewers: hosted Windows/Linux results, device sessions/recovery, human keyboard/screen-reader review and physician acceptance. |
| Hosting | **Deferred by user**; eventual HTTPS/headers/egress verification must precede deployment. |

Local implementation is complete only to the extent recorded by executable results. Release acceptance remains blocked while high findings or independent/operator gates are unresolved. A new source change requires a new candidate and affected retests; hashes identify evidence but do not authenticate professional reviewers.

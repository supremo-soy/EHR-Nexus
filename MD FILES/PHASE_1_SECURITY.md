# Phase 1 access and privacy implementation

> Historical implementation evidence. For the current four-role scope, contracts, engine/payment limits, and release acceptance, see [QUALITY_CONTRACTS_AND_PERMISSIONS.md](QUALITY_CONTRACTS_AND_PERMISSIONS.md) and [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Historical test counts and pending items below are not current release status.

Updated 8 October 2026. These changes are local source changes. No production rules, credentials, user mappings or clinical records were changed. Test requests use synthetic records and mocked Firebase access; rules tests use the `demo-ehr-nexus` emulator project.

## What changed

| ID | Implementation | Verification / release status |
| --- | --- | --- |
| S01 | Central patient access helper protects summaries, consultation and medication reads. Clinical-only CDS, AI and feedback routes. Feedback reads belong to the actor, with administrator oversight. Tasks persist owner and patient context; ownerless tasks and demoted clinical actors cannot retrieve results. Files require upload ownership or a stored patient-record relationship; filename prefixes grant nothing. | Backend boundary regression tests pass. Staff access remains single-clinic; organization isolation is not implemented. |
| S02 | Firestore private profiles permit only own-document reads. Client profile listing and writes are denied. The API doctor directory excludes email, signatures and disabled doctors. Profile editing cannot change role, account status or patient identity links. | Backend and emulator tests pass. Administrator profile management remains through its authorized API. |
| S03 | All direct clinical writes remain denied, including appointments. Appointment reads consult protected live profile roles and patient links. | Emulator tests pass. Rules must still be deployed to the intended Firebase project. |
| S04 | API permissions come from the current protected profile on every request. Tokens are checked for revocation; disabled and unknown roles are rejected. Admin role/status changes revoke refresh tokens. Healthcare workers can use patient management, clinical reads, AI and private drafts. Web signing is restricted to doctors. Patient booking impersonation and self-approval are denied. | Backend and emulator boundaries pass. API denies on the next request; existing UI navigation can remain stale until profile reload. Full role workflow acceptance in staging remains required. |
| S05 | Private server drafts are keyed by clinician and patient, preserve an existing consultation ID when supplied, and expire from recovery after seven days. Shared workspace autosave serializes requests and reports failure. Account/patient changes remount the workspace; draft requests verify the expected owner before and after token resolution. Browser note persistence is removed; auth transitions purge old draft keys. | Five hook tests, three API identity tests and two storage-cleanup tests pass. One working draft per clinician/patient is supported; multiple concurrent encounter drafts and cross-tab edit conflict handling remain Phase 2 work. Configure Firestore TTL for physical deletion of expired drafts. |
| S06 | AI routes require an internal secret; production refuses startup without it. Gateway sends that header and records fallback causes without payloads. AI and Redis host ports are removed from Compose. Environment files load before gateway constants. Docker build contexts exclude credentials and clinical uploads. | Four AI auth tests and backend gateway header/fallback tests pass. A shared secret must be configured at deployment. Compose still contains development frontend/backend defaults; production runtime hardening remains Phase 5. |
| S07 | Android release forbids cleartext traffic; debug allows local emulator HTTP. Request logging is removed. ID and refresh tokens use AES-GCM with an Android Keystore key, and session data is excluded from backup/transfer. Legacy plaintext sessions require sign-in. Authentication refresh retries once, preserves sign-out, and rejects invalid refresh credentials. Login no longer contains sample passwords or defaults to Doctor when profile lookup fails. | Android compiler/device results are recorded below. On-device encryption, refresh and backup acceptance are required before release. |

## Permission policy

The existing installation is treated as **one clinic**. There is no verified organization/tenant identifier across its records. Do not expose it as a multi-clinic service until an organization model and scoped queries are implemented.

| Capability | Patient | Secretary | Healthcare Worker | Doctor | Administrator |
| --- | --- | --- | --- | --- | --- |
| Own private profile | Yes | Yes | Yes | Yes | Yes |
| Manage other user roles/status | No | No | No | No | Admin API |
| Patient list/registration/editing | No; own profile only | Yes | Yes | Yes | Yes |
| Appointments | Own linked records; request/reschedule/cancel only | Clinic scheduling | Clinic scheduling | Assigned/unassigned reads; assigned updates | Clinic scheduling |
| Consultation/medication reads and summaries | Own linked records | No | Clinic | Clinic | Clinic |
| Clinical orders/lab read access | Own linked records | Clinic | Clinic | Clinic | Clinic |
| AI, CDS and feedback submission | No | No | Yes | Yes | Yes |
| Feedback history | No | No | Own | Own | All |
| Task result | No | No | Own | Own | All owned tasks |
| Private working drafts | No | No | Own | Own | Own |
| Create/update/sign consultation | No | No | No | Yes; encounter ownership checked on update/sign | No |
| Direct Firestore clinical writes | No | No | No | No | No |

Android currently has Doctor and Patient portals. Other roles receive an authorization message directing them to the web portal rather than being silently routed into a Doctor portal. Web access checks improve usability; API/rules checks enforce permissions.

Patient access recognizes the authenticated UID, a protected `users/{uid}.patientId`, and patient documents with a server-managed `uid` field. Matching email addresses never authorize access. The profile API returns the derived patient IDs for scoped appointment subscriptions. The patient UID route resolves an explicit patient link for compatibility. Broader schema consolidation and duplicate-resolution migration remain Phase 2.

## Rollout order

1. Save any required existing browser drafts into an authorized clinical record **before loading the updated web app**. The old localStorage keys have no trustworthy owner metadata, so they are purged instead of automatically assigned to the next user. This work did not open the live browser or purge its storage.
2. Review legacy patient-account links in staging. Set verified `patientId` or patient `uid` links using a privileged administrative process; do not create links automatically from email. Ensure active profiles have valid roles and account status. Confirm linked-record workflows with synthetic or approved staging data.
3. Generate a long random `INTERNAL_AI_SECRET` in your secret manager or ignored environment configuration and supply the same value to API and AI service. `.env.example` contains no actual secret. Check service-level `.env` files do not shadow intended settings. Restrict any separately deployed AI/Redis network listeners to the private service network.
4. Deploy backend changes, then deploy **both** `firestore.rules` and `firestore.indexes.json` to the verified Firebase project. The new feedback query requires its `doctorId` + `timestamp` index. Ownerless historical AI tasks must be resubmitted. Legacy downloads need a verified order/lab link or reviewed upload ownership metadata; filename-only grants are removed. Keep an approved previous rules/configuration revision for rollback; do not treat default-deny rules as replacing API authorization.
5. Enable TTL on `clinical_drafts.expiresAt`. Recovery already ignores expired documents, but TTL is needed to delete their stored contents. Deploy the web app after required legacy drafts are preserved.
6. Build Android release with JDK 17 and a clinic HTTPS endpoint, for example `gradlew.bat -PEHR_API_BASE_URL=https://your-clinic.example/api/v1/ assembleRelease`. Actual release signing and distribution are separate. Confirm encrypted persistence, invalid-ciphertext logout, expired-token refresh, revoked/disabled-user denial, absence of sensitive logs, and exclusion from cloud/device transfer on a test device.
7. Verify all supported role workflows, logout/account switching, client subscription errors and normal file downloads in staging. Deploying source/rules alone does not establish deployment IAM, restore capability or clinical safety validation.

## Local checks

Run from the indicated directories:

```powershell
# backend-api: mocked identity/storage, no live Firebase initialization
.\venv\Scripts\python.exe -m unittest discover -s tests -v

# Ai-System: in-process HTTP tests without model-loading lifespan
..\backend-api\venv\Scripts\python.exe -m unittest discover -s tests -v

# security-tests: install locked dev tooling, then synthetic tests
npm.cmd ci
npm.cmd run test:privacy
npm.cmd run test:drafts
npm.cmd run test:rules

# frontend-web
npm.cmd run build
```

On restricted Windows hosts, point `FIREBASE_EMULATORS_PATH` and `XDG_CONFIG_HOME` to writable task-local cache directories for emulator tests. Java 21+ is used by the installed Firebase emulator; Android compilation uses JDK 17. The test configuration is separate from the production Firebase configuration and always selects a demo project.

Verified locally: **36 backend tests, 4 AI authentication tests, 15 Firestore emulator tests, 5 draft hook tests, 3 draft API identity tests and 2 draft privacy tests passed** (65 tests total). New draft hook/privacy modules pass ESLint. The production web build passed, with an existing large-bundle warning. Existing repository-wide lint errors remain Phase 5 work.

Android **debug and release compilation passed**, the instrumentation test sources compiled, and the existing Android unit test passed. Initial concurrent builds exhausted the host paging file; the successful run used JDK 17, one worker, a 768 MB Gradle heap and `kotlin.compiler.execution.strategy=in-process`. Isolated instrumentation tests are provided in `SessionSecurityTest.kt`; they use separate synthetic preferences and do not alter an actual device session. Device tests have not been executed.

Android implementation references: [Keystore-backed encryption](https://developer.android.com/privacy-and-security/keystore), [Firebase ID token refresh protocol](https://firebase.google.com/docs/reference/rest/auth#section-refresh-token).

## Remaining scope

Phase 2 still needs canonical patient/encounter contracts, reliable signing transitions, atomic booking, idempotent completion, complete lab attachments, and protection against overlapping encounter edits. Phase 3 clinical validation and risk-score/medication-check accuracy are unchanged. No production deployment, live account migration, external publishing or device installation was performed.

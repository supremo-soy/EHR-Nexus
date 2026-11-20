# EHR Nexus

Electronic health records with a React web portal, Android app, Flask API, Firebase Authentication/Firestore and a private FastAPI decision-support service. Web portals serve doctors, secretaries, patients and administrators. A background worker handles calculations, document extraction and payment maintenance.

This guide runs the system **locally on Windows**. Payments stay in sandbox and clinical ML stays disabled pending approval. Hosting and production acceptance are separate work.

Patient portal invitations use the same configured email sender as secretary invitations. In the secretary portal, register a patient with their own email and select **Set up a patient portal invitation after registration**, then select **Send patient invitation** after the record is saved. For an existing record, open **Patients → View → Patient portal access**. Staff can refresh, resend or cancel pending invitations there. Patients set their own password and activate through `/patient/activate`; this links only the invited record. Existing accounts and shared email conflicts require administrator review. Pending, expired or cancelled invitations cannot grant portal access. With the default localhost invitation origin, activation must be completed on the computer running EHR Nexus.

Web **Forgot password** and Settings password-reset requests now use the configured Gmail invitation sender. Firebase still generates and validates the reset code; the backend formats the email from `backend-api/assets/email-templates/firebase-password-reset.html`. Firebase Console template editing is not required. Recovery requires the API, background worker, and invitation SMTP configuration. Requests use a generic reply without exposing account existence, and lookup/delivery happens after the response in a bounded background queue. Limits: 5 HTTP requests per minute per client address, 3 delivery requests per email per hour with a 60-second cooldown, 15 per client address per hour and 100 globally per hour. Delivery budgets are stored in the server-only `password_recovery_limits` collection. Accepted jobs are queued in the server-only password recovery delivery collection and survive API restarts. The worker expires jobs after 30 minutes and removes the recipient after processing. A successful request is not proof of delivery. Ambiguous SMTP failures are not automatically retried. Request a fresh link later if necessary. Restart the backend after changing email configuration or the HTML template.

## 1. Components

| Component | Purpose | Address / command |
| --- | --- | --- |
| Web frontend | All four web portals | http://localhost:5173 |
| Backend API | Authentication, records and workflows | http://127.0.0.1:5000/api/v1 |
| AI service | Private decision-support calculations | http://127.0.0.1:5001/health |
| Background worker | Calculation/document jobs and payment maintenance | `START_NEXUS.bat --worker` |
| Firebase | Authentication and Firestore | Configured project; internet required |
| Operations monitor | Administrator monitoring and incident freshness | Separate command in section 5 |
| Report worker | Materialized dashboard refresh | Only when `DASHBOARD_MATERIALIZED=true` |
| ngrok | Public HTTPS route for local payment callbacks | Started by the launcher when installed; port 5000 |
| Android app | Optional mobile client | Android Studio / emulator |

The main launcher starts **web, API, AI, the background worker and ngrok**. It reuses an existing HTTPS ngrok tunnel to local port 5000 when detected. If ngrok is missing or fails authentication, core services can still run, but payment callbacks require fixing ngrok. The launcher does not start the monitor, report worker, Redis or Android app. Keep each required process running while using its features.

## 2. First-time setup

If this computer already runs the project, preserve its existing configuration and continue with section 3.

### Prerequisites

- Node.js **24.22.0** recommended (the Node 24 line, matching `.nvmrc` and CI; package minimum remains 24.15.0).
- Python **3.12**, including the Windows Python launcher (`py`).
- A modern browser: Chrome 111+, Safari 16.4+ or Firefox 128+ (Tailwind 4 browser requirements).
- Git and a Firebase development/staging project with Email/Password Authentication and Firestore enabled.
- Microsoft Defender running on Windows for upload scanning. Linux environments need configured ClamAV. Uploads fail closed when scanning cannot complete.
- For server image/scanned-document OCR, Tesseract with English language data. Put the executable on `PATH`, or set `TESSERACT_CMD` to its full path in the external backend environment.
- Optional: Android Studio, Android SDK 34 and Java 17 for Android; Java 21 for Firestore emulator tests; ngrok for local payment callbacks.

Keep the repository layout intact: both Python services import the root `clinical_core` package. Commands below assume `D:\EHR NEXUS`; change that path for a different checkout.

### Install dependencies

Open PowerShell:

```powershell
Set-Location 'D:\EHR NEXUS'
py -3.12 -m venv backend-api/venv
.\backend-api\venv\Scripts\python.exe -m pip install -r backend-api/requirements.lock.txt
py -3.12 -m venv Ai-System/venv
.\Ai-System\venv\Scripts\python.exe -m pip install -r Ai-System/requirements.lock.txt
Set-Location frontend-web
npm ci
Set-Location ..
```

These commands use virtual-environment executables directly; activation is unnecessary. Resolve any installation error before starting the launcher.

### Configure backend secrets outside the checkout

**Existing installation:** keep the migrated secret files and existing `backend-api/.env` pointer. Do not overwrite them with examples.

**Fresh installation:** create an access-restricted folder outside the repository and AppData, for example `D:/EHR-Nexus-Private/secrets`. Restrict Windows permissions to the operating account and approved system/administrator accounts. Packaged desktop tools can redirect AppData writes into their private cache, making those files invisible to a normal Explorer-launched service. Place your Firebase service-account JSON in the protected folder. Copy `backend-api/.env.example` to a new `backend.env` there and edit it.

Create `backend-api/.env` with only this pointer, replacing `YOUR_USER`:

```dotenv
NEXUS_ENV_FILE=D:/EHR-Nexus-Private/secrets/backend.env
```

The external `backend.env` needs these local settings, in addition to the payment/invitation defaults in the example:

```dotenv
APP_ENV=development
FIREBASE_SERVICE_ACCOUNT_KEY_PATH=D:/EHR-Nexus-Private/secrets/firebase-service-account.json
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
PORT=5000
AI_SERVICE_URL=http://127.0.0.1:5001
INTERNAL_AI_SECRET_FILE=D:/EHR-Nexus-Private/secrets/internal-ai.key
RATELIMIT_STORAGE_URI=memory://
UPLOAD_FOLDER=D:/EHR NEXUS/backend-api/uploads
DIRECTORY_INDEXED=false
DASHBOARD_MATERIALIZED=false
MAINTENANCE_MODE=false
CLINICAL_ML_ENABLED=false
PAYMENTS_MODE=sandbox
PAYMENTS_SANDBOX_ENABLED=false
```

Replace the paths and credential filename. Generate a random internal AI secret of at least 32 characters and save it in `internal-ai.key` in that restricted folder. This command creates it without printing its contents; use it only for a new setup, not to replace an existing secret:

```powershell
.\backend-api\venv\Scripts\python.exe -c "import pathlib,secrets; p=pathlib.Path('D:/EHR-Nexus-Private/secrets/internal-ai.key'); f=p.open('x',encoding='utf-8'); f.write(secrets.token_urlsafe(48)); f.close()"
New-Item -ItemType Directory -Force -Path '.\backend-api\uploads' | Out-Null
```

The AI development launcher shares only the internal AI secret from the backend configuration when no separate AI secret is supplied. Any separately configured AI secret must match. Direct Python commands honor `NEXUS_ENV_FILE` from the process environment. For local Windows startup, `START_NEXUS.bat` uses the pointer saved in this checkout's `backend-api/.env` when present, so an old terminal or Explorer environment cannot select a stale external file. Operators who intentionally need process-based file selection can set `NEXUS_LAUNCHER_USE_PROCESS_ENV=1`. Other explicitly supplied process settings retain precedence; restart terminals/services after correcting stale values. External configuration and secret-file failures are reported separately from missing AI dependencies.

`START_NEXUS.bat --check` runs the same master preflight without opening service windows. A failed AI check records its specific reason in `.cache/startup/ai-last-failure.json`; successful checks preserve that failure record and update `ai-last-check.json`. These diagnostics contain status and reason codes, not credential values. If a tool can see the file but a normal desktop launch reports `ENV_FILE_MISSING`, check for AppData redirection rather than regenerating keys or weakening permissions.

`memory://` is for single-process local API development. For local Redis, run it separately and set `RATELIMIT_STORAGE_URI=redis://127.0.0.1:6379/0`. Production requires shared Redis. The root example's Docker-only `redis` hostname does not address a Redis service running on your Windows host.

### Configure frontend and Firebase

1. Copy `frontend-web/.env.example` to `frontend-web/.env` if it does not already exist.
2. Fill `VITE_FIREBASE_*` with the public web app configuration from the **same Firebase project as the backend**.
3. Keep `VITE_API_URL=http://localhost:5000/api/v1` for local use.
4. Configure Firebase Authentication's authorized domains for local sign-in. Staff need an active application profile and role as well as a Firebase Auth user. Use the clinic's existing account/invitation workflow; the doctor retains secretary invitation management.
5. Have the project operator deploy `firestore.rules` and `firestore.indexes.json` to the intended project, then wait for indexes to become enabled. Current protected data access goes through the API. Local rules deny direct Firestore client access; editing this checkout does **not** deploy those rules to Firebase.

An operator intentionally applying the cloud rules/indexes can use these commands. Replace `YOUR_FIREBASE_PROJECT_ID` explicitly; the deploy command changes that project's configuration:

```powershell
Set-Location 'D:\EHR NEXUS\security-tests'
npm ci
Set-Location ..
node security-tests/node_modules/firebase-tools/lib/bin/firebase.js login
node security-tests/node_modules/firebase-tools/lib/bin/firebase.js deploy --only firestore:rules,firestore:indexes --project YOUR_FIREBASE_PROJECT_ID
```

Keep private credentials out of source files, screenshots and every `VITE_*` variable: frontend values enter the browser bundle. See [credential storage](MD%20FILES/SECURITY_PHASE_1_CREDENTIAL_PROTECTION.md) and [staff invitations](MD%20FILES/SECURITY_PHASE_2_3_PERMISSIONS_AND_INVITATIONS.md) for operator requirements, including email delivery and outstanding identity-provider configuration.

## 3. Daily startup

For an existing database upgrading to scoped doctor order queries, normalize missing legacy assignment fields once before restarting the API. The first command reports counts only; `--apply` adds an explicit null assignment only where the field is absent, preserves existing assignments and clinical content, and records metadata audit events. Both commands use the configured backend environment:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/normalize_order_assignments.py
.\backend-api\venv\Scripts\python.exe backend-api/scripts/normalize_order_assignments.py --apply
```

From PowerShell:

```powershell
Set-Location 'D:\EHR NEXUS'
.\START_NEXUS.bat
```

You can also double-click `START_NEXUS.bat` in File Explorer. It checks AI imports/configuration and opens the four core service terminals plus ngrok when needed. Leave them open. The launcher finishing does not establish readiness; check section 4.

Open **http://localhost:5173** and sign in. Use a fresh sign-in after the required-session upgrade. By default, sessions have a 15-minute idle limit and eight-hour absolute sign-in limit; the reauthentication prompt lets you recover while retaining unsaved work. Selecting Disabled in Screen timeout removes both time limits for that account, while authentication, explicit sign-out and revocation remain enforced.

All four web portals provide **Settings > Security > Screen timeout**. Choose 5, 10 or 15 minutes (default), or **Disable screen and server session timeouts**. Timed choices retain the default 15-minute server idle and eight-hour absolute limits; 30- and 60-minute choices remain unavailable. Disabled removes browser inactivity locking and both server expiration limits for that account's currently valid sessions. Session records store explicit null deadlines with a server-owned disabled-policy flag, rather than a guessed future expiry. Expired or revoked sessions are not revived. Re-enabling a timed choice restores the original sign-in deadline; an older-than-eight-hours sign-in must be confirmed again. A one-minute warning offers **Stay signed in** for timed sessions; forms remain mounted during confirmation. Preference changes apply to the current tab from the authenticated save response and synchronize across tabs through a server-confirmed policy refresh. Invalid tokens, explicit sign-out, role/access changes, fresh-session bootstrap rules and sensitive-action password confirmation remain enforced. These preferences do not configure the native Android app's screen lock. After updating the backend, refresh and confirm an already-expired session once to adopt the new policy; no live account settings are changed by updating the source.

If some services are already running, start only the missing one. Each command below runs in its own terminal:

```powershell
.\START_NEXUS.bat --api
.\START_NEXUS.bat --ai
.\START_NEXUS.bat --worker
.\START_NEXUS.bat --web
.\START_NEXUS.bat --ngrok
```

Alternatively, run these commands without the launcher, **one terminal per command**, from the repository root:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/app.py
.\Ai-System\venv\Scripts\python.exe Ai-System/start_ai_service.py
.\backend-api\venv\Scripts\python.exe backend-api/worker.py
npm --prefix frontend-web run dev
```

## 4. Verify startup

From the root, run these configuration checks:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/check_local_operations.py --env-file backend-api/.env
.\Ai-System\venv\Scripts\python.exe Ai-System/start_ai_service.py --check
```

The first is an offline configuration check, not proof of valid Firebase credentials or payment delivery. The second checks AI imports and internal authentication configuration.

Then check the running services:

| Check | Expected result |
| --- | --- |
| http://localhost:5173 | Sign-in page / portal loads |
| http://127.0.0.1:5000/api/v1/health | API responds; this is liveness only |
| http://127.0.0.1:5000/api/v1/ready | `status: ready`, with all enabled dependency checks passing |
| http://127.0.0.1:5001/health | AI health response |
| Worker terminal | `worker_ready` after a successful cycle, without recurring stage errors |
| Administrator overview | Service checks update; local operations freshness requires the separate monitor below |

Readiness checks the database, recent worker heartbeat, rate limiter and writable upload storage. Enabled payments/reports also require their recent maintenance/publication heartbeat. HTTP 503 can occur during startup or a dependency failure; inspect the named checks. Allow the first worker cycle to finish before rechecking.

The AI startup message that ML is disabled is expected. It does not prevent other workflows from running and is not a reason to enable an unapproved model. Extracted lab observations still require review.

## 5. Optional supporting services

### Administrator operations monitor

The main launcher does not start this collector. To populate current local operations and incident information, use another terminal with the **same Firebase project ID** as the backend:

```powershell
Set-Location 'D:\EHR NEXUS'
.\backend-api\venv\Scripts\python.exe backend-api/operations_worker.py --project YOUR_FIREBASE_PROJECT_ID --env-file backend-api/.env --state-dir .operations-state
```

It repeats until stopped. Add `--once` for one collection. Optional `--backup-receipt` must point to a real verified backup receipt; missing backup evidence remains unconfirmed. The monitor does not start services or create backups. See [local operations and guarded backups](MD%20FILES/PHASE_7_LOCAL_OPERATIONS.md).

### Materialized dashboard reports

Leave `DASHBOARD_MATERIALIZED=false` unless reviewed database markers, backfill and index setup are complete. When enabled, also run:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/report_worker.py
```

`DIRECTORY_INDEXED` likewise stays false until its reviewed activation. See the [operations runbook](MD%20FILES/OPERATIONS_RUNBOOK.md).

### PayMongo sandbox and ngrok

Ordinary local portal use does not need ngrok. For payment callback tests, keep the API, background worker and ngrok running together. The launcher now opens ngrok automatically when installed, or reuses a detected HTTPS tunnel to local port 5000. Keep its terminal open.

1. Configure your ngrok account/authtoken once using its setup instructions. The normal launcher starts the tunnel. To start only ngrok, run:

   ```powershell
   .\START_NEXUS.bat --ngrok
   ```

2. Copy the displayed **HTTPS forwarding address**. In PayMongo's **test mode**, register this webhook endpoint, replacing the example origin:

   ```text
   https://YOUR-NGROK-DOMAIN/api/v1/payments/webhook
   ```

   Use `checkout_session.payment.paid` and `refund.succeeded` events and that test endpoint's signing secret.

3. Edit the restricted external `backend.env`, not the frontend environment:

   ```dotenv
   PAYMENTS_MODE=sandbox
   PAYMENTS_SANDBOX_ENABLED=true
   PAYMONGO_SECRET_KEY=YOUR_PAYMONGO_TEST_SECRET_KEY
   PAYMONGO_WEBHOOK_SECRET=YOUR_TEST_WEBHOOK_SIGNING_SECRET
   PAYMENTS_RETURN_ORIGIN=https://YOUR-DEPLOYED-WEB-DOMAIN
   PAYMENTS_WEBHOOK_ORIGIN=https://YOUR-NGROK-DOMAIN
   ```

   Replace all placeholders. Use the publicly reachable frontend origin for `PAYMENTS_RETURN_ORIGIN` when patients use the deployed site; use `http://localhost:5173` only for tests on the server computer. The secret API key must be a real `sk_test_` key. The public key is optional for hosted checkout; if configured, use the matching `pk_test_` key. Live mode and live API keys are rejected by this release. Previously created checkout sessions retain their original return URLs.

4. Restart the API and background worker to load settings. If ngrok later shows a different address, update the provider endpoint and configured origin.
5. Request an appointment as a patient. The clinic approves it first; then the patient opens payment and continues to hosted sandbox checkout. Use provider test wallets/cards only. Returning from checkout does not mark the appointment paid: verified provider confirmation is required.
6. Refresh patient/secretary/doctor views after confirmation. If a checkout is being reconciled, use the existing recovery workflow; do not create another payment to bypass it.

GCash and Maya are highlighted in the portal; cards are available through hosted checkout according to provider availability. See the [sandbox payment guide](MD%20FILES/APPOINTMENT_PAYMENTS_SANDBOX.md) for recovery and validation. This setup collects no real money.

### Android app

1. Open `android-app` in Android Studio with Java 17 and Android SDK 34 available.
2. Use the Firebase Android client configuration matching the backend project in `android-app/app/google-services.json`. This is not a service-account credential.
3. Start an Android emulator and run the debug app. Its default API address is `http://10.0.2.2:5000/api/v1/`, which reaches the Windows host from the emulator.
4. Sign in separately in Android. Web-only workflows need a configured HTTPS web origin through the `EHR_WEB_BASE_URL` Gradle property and a separate browser sign-in.

A physical phone cannot use `localhost` or `10.0.2.2` to reach this computer. Use the app's server configuration with an approved reachable HTTPS API endpoint. Physical-device acceptance is separate from JVM checks. Release builds require reviewed `EHR_API_BASE_URL` and optional `EHR_WEB_BASE_URL` Gradle properties; this guide does not configure a production endpoint.

## 6. Stop or restart

Press **Ctrl+C** in each service terminal, including optional monitor/report/ngrok terminals. Closing the master launcher alone does not stop its child terminals. Restart the affected process after changing its settings; restart API, AI and workers together when changing their shared secret. Restart Vite after frontend environment changes.

Finish or safely suspend active work before stopping. Backups/restores require stopping writers and following the recovery runbook; ordinary shutdown does not create a backup. Do not delete uploads, payment attempts or audit records to fix startup problems.

## 7. Troubleshooting

| Symptom | What to check |
| --- | --- |
| Port already in use | An existing service is running. Use its terminal or stop it before restarting; avoid duplicate launchers. |
| AI startup check fails | Install the AI lockfile in its virtual environment and verify the shared internal secret/file. |
| API cannot connect to Firebase | External credential path, matching project, IAM and internet access. CLI login alone does not configure the backend Admin SDK. |
| Worker reports `missing_index` | Read its named stage/index. Have the operator deploy the matching repository index and wait for Enabled; the worker retries automatically. |
| API readiness unavailable | Named failed check: worker, upload directory, database, Redis or enabled reports/payment maintenance. |
| Local operations unconfirmed | Start the separate monitor; readiness and monitor freshness are separate checks. |
| Upload rejected / extraction pending | Defender/ClamAV, writable storage, worker health and OCR installation. Scanning cannot be bypassed. |
| Session expired / required-session error | Sign in again or use reauthentication. Restart/rebuild older clients after the session upgrade. |
| Sandbox checkout disabled | Test keys, test webhook signing secret, enable flag and return origin; restart API/worker. |
| Provider reports paid but portal waits | ngrok, test webhook URL/signature secret and worker. Checkout return alone is not confirmation. |

Never include credentials or patient records in troubleshooting screenshots/logs. See [required sessions](MD%20FILES/SECURITY_PHASE_7_REQUIRED_SESSIONS.md) for expiry, retained work and cloud-rule deployment requirements.

## 8. Development checks

These checks are separate from normal startup. Run from the root:

```powershell
.\backend-api\venv\Scripts\python.exe -m unittest discover -s backend-api/tests -v
.\Ai-System\venv\Scripts\python.exe security-tests/quality/ai_auth_runner.py
npm --prefix frontend-web run lint
npm --prefix frontend-web run build
Set-Location security-tests
npm ci
npm run test:drafts
npm run test:privacy
npm run test:rules
npm run test:workflows
Set-Location ..
```

Firestore emulator commands use the isolated **`demo-ehr-nexus`** project and loopback port from `firebase.security-tests.json` (8089). Other quality runners use their own checked configurations. Never redirect synthetic/reset tests at the clinic database. Android JVM tests use `.\gradlew.bat testDebugUnitTest` from `android-app` with Java 17 configured. Browser smoke uses `npm run cy:run` from `frontend-web` against a synthetic-config web server.

## Deployment and records

`docker-compose.yml` is an alternative development setup, separate from the Windows launcher. `compose.production.yml` describes production services but requires separate HTTPS ingress, runtime secrets, scanner/storage configuration, cloud configuration and operational acceptance. Do not run both stacks on the same ports. Read the [operations runbook](MD%20FILES/OPERATIONS_RUNBOOK.md) before deployment, migration or recovery.

- [Security hardening roadmap](MD%20FILES/SECURITY_HARDENING_IMPLEMENTATION_PLAN.md)
- [Dependency/build security checks and remaining container release blockers](MD%20FILES/SECURITY_PHASE_8_DEPENDENCIES_AND_BUILD.md)
- [Bounded AI authentication checks](MD%20FILES/SECURITY_PHASE_9_AI_AUTH_RELIABILITY.md)
- [System evaluation](MD%20FILES/SYSTEM_EVALUATION.md) and [remediation plan](MD%20FILES/SYSTEM_REMEDIATION_PLAN.md)
- [Security/privacy](MD%20FILES/PHASE_1_SECURITY.md), [data workflows](MD%20FILES/PHASE_2_DATA_WORKFLOWS.md), [clinical AI acceptance](MD%20FILES/PHASE_3_CLINICAL_AI.md), [UI/UX](MD%20FILES/PHASE_4_UI_UX.md) and [operations](MD%20FILES/PHASE_5_OPERATIONS.md)

Local checks do not establish production readiness, independent clinical approval, cloud credential revocation or physical-device acceptance. Those remain explicit release tasks.

### Integrated security verification

Run the isolated test groups and review the release blockers in [Security Phase 10](MD%20FILES/SECURITY_PHASE_10_INTEGRATED_VERIFICATION.md). These checks do not start the clinic stack or deploy anything. Required sessions also apply to document uploads; restart the backend and refresh/rebuild the web client after this update.


### October 23 workflow corrections

Clinical weight/height validation now rejects impossible measurements at both API and web layers. Temperature controls follow the selected unit. Allergy removal reconciles structured reactions and the legacy list. Appointment creation and schedule/status changes generate private in-app notifications for linked patients and relevant clinic staff; these are not email/SMS reminders. The doctor header search refreshes after patient changes and on browser focus.

Invitation activation supports refreshing the same tab for 10 minutes using short-lived session storage of the invitation proof only, with no password storage. Successful activation, expiry or terminal refusal clears the saved proof; reopen the private email link if recovery is unavailable. Server invitation revocation and expiry remain enforced. Restart Python services after shared validation updates and refresh the web client.


### October 24 workflow boundaries

`POST /profile` is retired and returns 409. Authentication bootstrap still uses `GET /profile`. Save through the versioned account (`PUT /account`, `expectedRevision`), patient-details or doctor-details routes (`expectedVersion` from the matching GET); do not fetch a fresh revision automatically to replay an older edit.

Administrator patient merges share the clinical-field permission check used by ordinary patient edits. Staff can reconcile identity/contact information; changes to clinical values require a doctor.

Verified checkout payments for an archived, inactive or missing patient record are retained in the payment ledger and routed to `payment_review`, without confirming a visit or restoring clinical access. Staff review these through the payment worklist. Provider verification, quote matching and duplicate-event guards remain required.

For a request awaiting an inactive or removed doctor, staff can choose **More > Reviewer unavailable**, enter a reason and reopen preparation. Attach a new document, select an active reviewer and obtain fresh doctor approval before release. Active reviewers must use the existing return-for-changes action; approved or released requests cannot use this recovery action.

Restart the API and payment worker, then refresh the web client after loading these changes. Local regression checks do not replace real email/provider acceptance tests or an independent release review.


### Missing-document recovery, refund preflight and merge versions

Staff can choose **More > Recover unavailable document** for an unreleased request whose prepared file is missing, changed or blocked. The server rejects recovery of a healthy file. Recovery requires a reason and current request revision, retains the previous document/approval metadata in a private `requests/<id>/document_recoveries` audit subcollection, and returns the request to Processing. Prepare a replacement and obtain fresh doctor approval for clinical documents before release. The assigned doctor can return a missing draft for changes. Released requests remain closed.

Refund failures during original-payment lookup or other checks before the refund POST return the same reserved command to queued with a one-minute backoff. The payment worker or Refresh can retry after that delay. Failures once refund submission begins remain unconfirmed and require provider reconciliation; the system must not send a duplicate refund. Existing unconfirmed commands from older code cannot safely be reclassified without evidence from provider records.

Administrator merge requests now require `expectedSourceVersion` and `expectedTargetVersion`, using the versions returned when both patient records were reviewed. A missing or stale version returns 409 without changing records or links. Reload both records and explicitly review the merge again; do not fetch fresh versions silently to replay an older decision. No active web/Android merge caller needed migration.

Restart the API and payment worker, then refresh the browser to load these changes.


### Clinical review before identity merges

A merge now returns 409 if meaningful source clinical information would differ from or disappear behind the destination record. This includes allergies and structured reactions, chronic conditions (including legacy aliases), problems, vitals, blood type, history, pregnancy, cardiovascular factors and recorded sex at birth. Empty or unknown source values do not replace destination information. Matching clinical lists can differ in order. Administrators cannot use reviewedPatient to resolve clinical differences: a doctor must review and reconcile the records using normal versioned patient edits, then the administrator must reload both records and review the merge again. These safeguards do not rewrite historical records or automatically adjudicate clinical differences in previously merged records.

All administrator account access changes now require `expectedRevision` from the reviewed account directory row, including role changes and activation/deactivation. Missing or stale revisions return 409. The web admin screen already sends this revision. Refresh users and review the change again after a conflict; do not automatically replay it.


### Financial reliability Phase 1 (25 October 2026)

Verified payment settlement, reservation expiry, financial cancellation and paid rescheduling now save a private appointment notification job atomically with their financial/booking changes. Recipient lookup and bell delivery run separately in the existing payment-maintenance worker. Recipient lookup failures therefore cannot reject a verified payment transaction. Provider authentication, accepted quote/amount checks, ledger/event idempotency and refund protections remain enforced.

Delivery jobs contain appointment/identity/clinic routing references rather than fees, billing details, symptoms or clinical notes. The worker resolves authorized recipients in bounded pages, checks current account activity and patient identity, and saves notices with page progress in one transaction. Stable notice IDs preserve existing read status on retries. Failed pages back off for 30 seconds. Completed jobs retain history but omit nextAttemptAt, so the due-time query uses Firestore's automatic single-field index; no new composite index deployment is required. Notifications may arrive after payment status changes. Keep the calculation/payment worker running even when no AI work is being submitted.

Refund entries with no provider ID are marked reconciliationRequired and moved out of the immediate polling window for one hour; they are never resubmitted automatically. Later pollable refunds can then progress. Individual provider failures back off for one minute rather than stopping the rest of the batch. A matched provider outcome clears the reconciliation marker. Existing administrator reconciliation remains necessary for genuinely ambiguous provider submissions.

Restart the API and the calculation/payment worker to activate Phase 1. No frontend or Android interface contract changed.


### Document and backup reliability Phase 2 (25 October 2026)

Preparing a manual replacement clears the previous generated draftSource and active approval/final metadata. The previous source, document hashes and approval are retained in the private requests/<id>/document_recoveries audit subcollection. Generated replacements still bind to the selected source fingerprint; clinical replacements still require fresh doctor approval of their exact signed PDF before release.

Authorized request recovery or replacement now checks superseded linked attachments. Missing or changed original bytes are recorded as historicalIntegrity declarations on their upload metadata, tied to the private audit snapshot, original request and expected digest. The original metadata stays linked and retained. Exact bytes held in quarantine are considered retained when they match the original digest. Unreadable storage or unsafe paths are not silently treated as missing files. Existing unexplained or untracked legacy losses still require reviewed reconciliation; this repair does not automatically annotate old data or recreate lost originals.

Updated backup manifests include attachmentIntegrity.complete and encrypted exception details. A declared historical gap is accepted only when its upload declaration matches the retained audit snapshot and original hash and the lost file is no longer an active attachment. Unexplained missing/changed files and missing clinical references remain errors. Use the updated backup/restore tools for bundles containing these declarations. Healthy version-5 bundles without the additional completeness field remain supported.

A backup receipt's verified=true means its encrypted artifact passed readback verification. Check attachmentsComplete separately: false means historical attachment content is missing or changed. Such a backup is explicitly incomplete, does not count toward the minimum retained complete backups, and cannot satisfy the complete-backup freshness check. Automatic retention keeps these incomplete artifacts for separate operator review.

The backup job and recovery verification commands return exit code 2 for declared incomplete history, while reporting attachmentsComplete=false and a count of declaredAttachmentExceptions. Isolated restoration preserves all available records, files and declarations, but verify-restored keeps integrityPassed/localChecksComplete false until the actual completeness gap is resolved. It separately reports bundleIntegrityPassed for an exact copy of the available artifact. Restoring the exact original bytes can remove the physical gap without deleting its audit history.

Restart backend services to load the changes. No web or Android API contract changed.


### Cleanup, merged reporting and worklist reliability Phase 3 (25 October 2026)

Restart the API, web dev server and existing report worker after this update. Rebuild the Android app to use the new list contracts. No new Firestore composite index or cloud-data migration is required. Materialized dashboards pick up the merged-identity calculation on the worker's next successful refresh; existing report freshness limits still apply.

The affected list endpoints accept `paging=cursor`, `pageSize` (1-100), optional `status`, and `cursor`. Responses contain `items`, `hasMore`, `nextCursor`, `pageSize`, `scanned` and `ordering=record-id`. These are stable ID positions, not date-ranked snapshots. Each continuation rebuilds authorized queries and binds the position to the actor, role, resolved patient aliases and filters. Refresh from the first page after changing filters. A deleted anchor remains usable. An empty page with `hasMore=true` is not the end: continue using `nextCursor`. New records inserted before the current position appear on refresh.

Endpoints: requests/, orders, laboratory, appointments/ (also date), medications/<patientId>, consultations/<patientId>, and consultations/history (existing startDate/endDate/search/status filters). Patient access checks, document redaction, legacy lab migration deduplication and required read auditing still apply. List metadata reads are capped at 300 documents and 20 query calls per request; result serialization may also read bounded related addenda or patient/migration metadata. Legacy non-cursor calls retain their previous bounded compatibility behavior.

The staff request queue and web consultation history load pages on demand and reset continuation after server-filter changes. Loaded request counts, search, overdue filters and exports are explicitly labelled as loaded scope. Existing complete-context web and Android callers traverse the new bounded pages rather than treating the first page as a complete list. These compatibility collectors stop with an explicit error above 10,000 records, after 200 pages, on a repeated/missing cursor, on a later-page failure, or on account/session change; they do not return partial clinical context as a successful list. Other legacy screens still load complete context within these budgets rather than providing infinite scrolling. Native doctor history fetches a full record before opening notes for editing.

Administrator POST upload/cleanup-unattached accepts {"dryRun":true,"cursor":null}. Review `candidates`, `hasMore`, `nextCursor` and `scanned`; pass the returned cursor to continue through retained metadata. Use dryRun=false only for an intentional deletion run, starting at the first page and continuing until hasMore=false. Dry-run review does not advance or mutate shared state. Linked rows, result/order references and historical attachment protections remain enforced again during the transactional deletion claim. No expiry on legacy metadata is still not permission to delete it.

Dashboard metrics resolve valid merge chains in working copies of the data before counting records or deduplicating signed patients. Direct doctor reports load bounded forward identity links and reverse aliases for their cohort; the report projector uses the same metrics. Historical clinical patientId references remain unchanged. Archived, missing, cyclic and cross-clinic identity targets do not become active patients.


Phase 3 verification: the final full backend run passed 748 tests; all 706 web tests across 66 files passed; Android compilation and all 32 JVM unit tests passed. Seven new backend boundary tests cover large queues, role scope, alias deduplication, patient redaction, invalid/changed cursors, retained-upload prefixes and deleted anchors, history continuation and merge-safe counts. Two new Android tests reject repeated cursors and continue through empty pages. New web checks cover page resets, empty continuations and later-page failures. The final production web build passed. Targeted ESLint passed with zero errors and two existing effect-state warnings. A final status-index optimization passed the seven backend boundary tests again. No live Firestore/provider/storage smoke test was performed. Logs: .cache/phase3-backend-final.log, .cache/phase3-pages-last.log, .cache/phase3-web-all.log, .cache/phase3-web-last.log, .cache/phase3-android-final.log, .cache/phase3-build-final.log and .cache/phase3-lint-final.log.


### Consolidated reliability Phase 4: verification and rollout (25 October 2026)

Run the repeatable local acceptance gate from the repository root:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/check_reliability_rollout.py
```

This runs connected acceptance scenarios, all backend and web tests, the production web build, affected lint checks and Android JVM tests. It stores per-stage logs, counts, named outcomes and source fingerprints in a new `.cache/reliability-phase4/<UTC timestamp>/report.json`. An incomplete run or source change during verification cannot pass. Synthetic payment resources and temporary file/restore fixtures are used; process credentials and external environment-file settings are not inherited by the test workers.

Use [the Phase 4 acceptance and rollout runbook](MD%20FILES/RELIABILITY_PHASE_4_ACCEPTANCE.md) for the seven-failure acceptance matrix, compatibility/index review, startup order, role checks, existing records requiring reconciliation and rollback boundaries. If materialized dashboards are enabled, the separate report worker must run; the calculation/payment worker does not publish those reports. A passing local gate does not certify provider callbacks, deployed indexes, physical devices, clinical approval or a running service restart.


Phase 4 local verification passed: 755 backend tests, 706 web tests, 32 Android JVM tests and all 13 targeted acceptance tests across 12 named scenarios. The production web build passed; affected ESLint checks had zero errors and two existing effect-state warnings. The gate recorded sourceUnchangedDuringChecks=true and automatedChecksPassed=true. Evidence: `.cache/reliability-phase4/20261025T081929052746Z/report.json` and sibling stage logs/results. These are local synthetic results; rolloutComplete remains false because actual service startup, provider sandbox callbacks, deployed index readiness, physical-device and clinician acceptance were not performed by this run.


### Wide-audit Phase 1 implemented (26 October 2026)

W02/W07 source repairs are implemented. Android ClinicalPayloads explicitly separates measurements and patient-level clinical context and is used for analysis, prescribing review, signing and pending-command validation. Missing/null measurements do not invent facts; false remains false. Recovery only restores the numeric SpO2 enum representation after Gson roundtrip and rejects misplaced historical fields instead of silently changing an uncertain signing command. The current native UI exposes basic clinical choices; advanced sex/cardiovascular controls still belong to the web workflow. The mapper supports their valid contract shape without adding native controls.

The API rejects unknown/misplaced incoming vital keys. prescription_contract validates optional instructions and positive finite numeric quantity, excluding booleans/strings/nonfinite values and quantities beyond the common exact representation range (2^53-1). Positive fractional amounts remain supported; no unit or dosage conversion is inferred. Review/signing share normalization and web proposedMedications retains optional sig/quantity. Invalid nonfinite completion values return a validation error instead of a generic failure. Old signed snapshots remain immutable; invalid frozen metadata yields requires-review/409 with correction/reissue instructions rather than endless PDF retries. The orders UI explains this state.

Verification: all 760 backend tests, 37 affected web tests, and Android compilation plus all 36 JVM tests passed. New regressions cover misplaced facts, authoritative clinical snapshots, false/unmeasured values, invalid metadata with no authoritative writes, valid fractional quantity and PDF generation, frozen legacy review state, and actual Gson command roundtrip. Logs: .cache/wide-phase1-full.log, .cache/wide-phase1-focused.log, .cache/wide-phase1-web.log, .cache/wide-phase1-android.log. A further orders UI/build check follows the small review-state hint. No real clinical records or provider resources changed. Historical misplaced fields and malformed signed prescriptions require separately reviewed reconciliation; no automatic clinical rewrite was applied. Phase 2 notifications is next.


## Wide-audit Phase 2 implemented (26 October 2026)

W01 is repaired across all nine synchronous mutation call sites. Ordinary appointment/follow-up notifications now prepare minimal jobs for the existing appointment outbox. Record requests and uploaded-document intake/review/OCR-failure events prepare workflow_notification_jobs with routing references only; core transactions perform no recipient lookup. Shared writers persist jobs atomically with authoritative mutations. The existing calculation/payment-maintenance worker adds an independent workflow_notification_delivery stage. Keep that worker running even when AI/payments are not being actively used.

Delivery pages recheck current account activity, pending invitations, patient aliases and assigned/responsible doctors. Existing single-clinic intake staff scope is preserved; booking notices retain current/previous booking clinic scope. Patient upload acknowledgements remain allowed; reading-failure notices remain staff-only. Stable old-format notice IDs and atomic page progress preserve read flags and deduplicate replays. Completed jobs omit nextAttemptAt, so the automatic single-field due-time index is sufficient; no new composite index or data migration was added. Failed jobs back off 30 seconds and do not block later work. Authoritative job persistence failure still rolls back its parent change, as required.

The legacy HTTP fixtures now explicitly simulate the asynchronous worker after requests; new async tests disable that simulation and assert zero notices before actual delivery pages. Existing notification tests were adapted to drain the worker, not weakened to expect missing notices. Five new cases cover core writes with 140 inactive/35 active staff and unavailable recipient lookup, booking/follow-up/document intake, rollback/replay/read flags, disabled-account exclusion, backoff/fair progress and enqueue rollback. All 765 backend tests passed; an additional focused set passed 40 tests. Build passed and affected web lint had zero errors with one existing effect warning. Logs: .cache/wide-phase2-final.log, .cache/wide-phase2-focused-last.log, .cache/wide-build.log, .cache/wide-lint.log. Full web rerun is pending. No live records or notices were written and no service restart was performed.


## Wide-audit Phase 3 verified (26 October 2026)

W04/W05 repairs are implemented. sexAtBirth uses the Doctor-only clinical mutation boundary, including reviewed merge payloads. An administrator cannot resolve conflicting clinical values inside a merge; a Doctor must make a separate versioned edit before fresh merge review. Queue bookings and private draft summaries resolve retained aliases to the current patient without changing historical references. Canonical draft access preserves owner privacy and revision fences. Multiple retained drafts (including tombstones) produce an explicit review conflict rather than choosing or combining clinical text.

Verification: 40 focused regressions and all 768 backend tests passed (.cache/wide-phase3-focused-final.log and .cache/wide-phase3-full.log). The full web rerun passed all 707 tests across 66 files (.cache/wide-web-all.log). No live patient records were merged or rewritten.


## Wide-audit Phase 4 verified (26 October 2026)

W03 is repaired. Authorized AI context includes bounded, chronologically ordered signed addenda with note linkage, original text, author ID and timestamp. New amendments also retain the author name when available. Original SOAP is unchanged. Amendment changes affect the existing context/task fingerprint. Because arbitrary correction text cannot be safely adjudicated by software, amended historical notes are excluded from automatic historical evidence scoring and every result explicitly requests clinician review. Current findings remain eligible under existing rules; no clinical model was enabled. The combined context read budget and 100-addendum per-note cap fail explicitly rather than returning partial context.

Android Gson retains addenda, including legacy missing metadata. The Doctor note dialog, past-encounter view and patient visit history display amendment text and provenance. Unknown author/time stays explicit; old records do not borrow a current doctor's identity. All 771 backend tests and all 38 Android JVM tests passed; Android compiled successfully. Logs: .cache/wide-phase4-final.log, .cache/wide-phase4-focused-final.log, .cache/wide-phase4-android.log. An initial watchdog timing failure under concurrent compilation passed on focused and full reruns; a new synthetic fixture's missing doctor ID was corrected. No signed records or cloud resources were changed.


## Wide-audit Phase 5 verified (26 October 2026)

W06 is repaired. Consultation queue reads now prioritize the current Manila day and Doctor assignment, then private owner drafts, then legacy date/absent-assignment compatibility streams. Each request has a stable continuation, at most 100 selected metadata rows and at most 300 scanned rows/20 queries. Empty filtered pages may continue. No whole-history compatibility cap can disable the current day. Legacy traversal can require additional pages; it is explicitly not a complete global count. Linked draft bookings are checked by ID and are never added again to page counts or exposed as another Doctor's work. Canonical identities, owner privacy, alias draft collision checks and immutable historical references remain enforced across pages.

Web queue batches continue independently of the existing ten-row display controls; filters/counts are explicitly page-scoped. Refresh, filter and account changes reset continuations. Cursors bind the user, role and clinic day; assignment is rechecked on every page and mutation. The declared appointments(doctorId,date) index must be ready before rollout; missing-index errors are visible and do not trigger a full scan fallback. No cloud index deployment or backfill was performed. Verification: all 774 backend tests, 16 focused backend tests and 26 focused web tests passed. Affected lint had zero errors and two preexisting warnings. Logs: .cache/wide-phase5-full.log, .cache/wide-phase5-focused-final.log, .cache/wide-phase5-web-verified.log, .cache/wide-phase5-lint-final.log.


## Wide-audit Phase 6 local acceptance completed (26 October 2026)

All seven confirmed W01-W07 source repairs and six implementation phases are complete with local acceptance. The consolidated gate now retains all new regressions alongside prior financial, document, identity and backup protections, hashes clinical_core and integration tests as well as both clients/API, and includes an isolated Firestore query/contention stage. A connected signed-amendment -> actual AI submission test proves old analysis keys reject changed context and new durable task payloads retain the correction. No model was enabled and no signed history was rewritten.

Final unchanged-source gate: 35 targeted tests across 18 named scenarios; all 777 backend tests; all 709 web tests across 66 files; Android compilation/JVM verification with 38 tests; and three real Firestore integration tests passed. Web build passed and affected lint had zero errors with two existing warnings. The real emulator tested queue continuation after 1,200 unrelated bookings, atomic notification delivery with competing workers and timestamped amendments. It used the installed Java 23 independently of Android Java 17, and stopped only its owned process. automatedChecksPassed=true; sourceUnchangedDuringChecks=true. Evidence: .cache/wide-audit-final-20261026/report.json.

A bounded read-only inventory of the configured database inspected 14 patients, 53 consultations and zero document jobs, completing all three declared scans with zero findings in the checked categories and zero database writes. This does not certify missing legacy signing provenance or all historical prescriptions; no document jobs existed to assess. Separate bounded deployed probes passed the current-day queue, legacy assignment continuation and due workflow-notification query shapes. No index deployment, automatic correction or backfill occurred. Private ignored evidence: .cache/wide-phase6-inventory/live-report.json and index-probes.json. The inventory script has no write/apply mode; any later findings require Doctor review and a separate supported correction.

Application services were not started/restarted. Restart the API, worker and AI service with the same repaired source, reload the web client and install the updated native build in the local rollout window, then verify authorized role journeys, worker progress, physical device, provider callbacks and clinician acceptance. rolloutComplete remains false for those manual checks. Full acceptance and reproduction commands: _unused/MD FILES/WIDE_AUDIT_ACCEPTANCE_2026_10_26.md. This is evidence for the confirmed repairs, not a claim that the entire system is bug-free.


## Pre-deployment plan (28 October 2026)

The remaining release work is documented in [PRE_DEPLOYMENT_IMPLEMENTATION_PLAN.md](MD%20FILES/PRE_DEPLOYMENT_IMPLEMENTATION_PLAN.md): candidate freeze, running-service role acceptance, restricted hosted staging, email/payment acceptance, physical devices and clinical review, security/recovery/operations, controlled cutover and supervised pilot. This is a plan, not evidence that those activities occurred. Hosting and live-collection changes are not authorized by creating it; existing clinical ML/payment safeguards remain in force.


## Android completion scope and plan (28 October 2026)

Android is limited to Doctor and Patient; Secretary/Administrator native portals are excluded. Doctor own-clinic staff invitation management remains included as a Doctor capability. Read-only source comparison found partial native workflows and web handoffs for booking/payments, documents, staff management and advanced consultation/review; missing account/notification and Patient records/orders/diagnosis destinations; and concrete native order-success/type, logout-ordering, Patient-count and document-review-state defects. This was source inspection, not new device/provider acceptance.

The [Android parity audit](MD%20FILES/ANDROID_WEB_PARITY_AUDIT_2026_10_28.md) distinguishes missing features, partial behavior and actual traced defects. The [ten-phase Android completion plan](MD%20FILES/ANDROID_COMPLETION_IMPLEMENTATION_PLAN.md) starts with truthful writes/session behavior, then shared contracts, both-role settings/notifications, Doctor workflows, Patient workflows, own-clinic management and native release/device acceptance. No application code, permissions, providers or database records changed while preparing these documents. Earlier backend/web acceptance does not establish finished Android parity.


## Android implementation progress - 28 October 2026

Android completion Phase 1 is implemented and verified: 54 JVM tests, 777 backend regressions and three real isolated Firestore endpoint tests passed. Native order submission no longer invents a record after failure, display types map to canonical API values, logout attempts revocation before local clearing, Patient dashboard counts/previews use the intended record semantics, and prescription review-required state no longer suggests endless PDF retries.

Phase 2 foundations compile and pass all 70 Android JVM tests plus static API contracts: strict typed page contracts and provenance models, account/filter-bound paging, visible Patient appointment batches, lifecycle-aware order form state and encrypted recovery of submitted unknown order commands. Both app/test APKs assembled. Doctor history uses the supported 50-row page size, checked against the backend; profiles without a role fail closed. Keystore/UI runtime verification remains separate from these build results. Other legacy list consumers and the normal web/native consultation draft remain assigned to their later feature phases. The ten-phase Android plan is not complete, and Secretary/Admin native portals remain excluded. See [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md) for evidence and remaining work. No live records, real invitations or provider payments were changed by these implementation checks.


## Android completion Phase 3 source implementation (28 October 2026)

Doctor/Patient native account settings, role-specific details, photo/signature controls, appearance preferences, generic password recovery, explicit same-account reauthentication, active-session management, problem reports and a paginated notification inbox are implemented in source. Existing backend permissions and revision checks remain authoritative. Native Secretary/Admin portals were not added.

Static endpoint contracts, Python/fixture parsing and tracked whitespace checks passed. Compilation and behavior tests are deferred at the user's request after Windows exhausted available commit memory. The earlier 70-test result applies to the source before Phase 3; it does not verify this implementation. New regressions are authored but unexecuted. See [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md) for exact limitations, evidence and the build-only resume command. Phase 3 is not acceptance-complete, and Phases 4-10 remain unfinished.


## Android completion Phase 4 source implementation (28 October 2026)

Doctor directory, canonical patient chart, bounded visit/medication/order/document sections, versioned chart edits and medication reconciliation, authoritative consultation queue, exact dashboard references and payment-aware scheduling are implemented in source. Submitted Doctor booking commands have actor-scoped backend replay protection and encrypted native recovery. Existing Doctor/Patient permissions and payment restrictions remain authoritative; native Secretary/Admin portals were not added.

All 41 focused synthetic backend regressions and static endpoint checks passed. Android compilation/JVM/device tests remain deferred at the user's request, so this source is not native acceptance-complete and requires a fresh build before trying the new screens. See [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md) for coverage, remaining boundaries, source evidence and the build-only resume command. Phases 5-10 remain unfinished.

## Android completion Phase 5 source implementation (28 October 2026)

The Doctor consultation editor now includes normal versioned private draft save/restore/discard, immutable encrypted signing recovery, clinical-context/unit inputs, complete prescription metadata and prescribing review, labs, summary and server-backed follow-up slots. Signed readers retain original notes/context and separate attributed addenda. Order detail includes eligible revision-checked status actions and distinct document recovery states. Authorized PDFs/images have an app-private native preview with explicit export/share and PDF printing; no API bearer URL is sent to another viewer.

All 73 focused synthetic backend tests, two web/shared-fixture checks and static endpoint/Python/JSON/XML/whitespace checks passed. **Android build, JVM execution and emulator/device tests remain pending as requested.** The source is not native acceptance-complete; no new APK was built. See [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md) for evidence, deferred acceptance cases and the build-only resume command. Phases 6-10 remain planned.

## Android completion Phase 6 source implementation (28 October 2026)

Doctor Diagnostics now has a paginated source queue, protected originals, scan/extraction provenance, manual corrections, explicit patient/source comparison, separate document review/replacement and clinical verification, and versioned retry-reading. Consultation and standalone analysis retain exact encrypted requests/task IDs, check the same task through interruptions, expose full stored evidence and risk limitations, and support traceable finding corrections and prediction-linked feedback/outcome review. Currentness checks detect changed chart/history/verified sources and older engine/policy provenance before new review actions. No AI result signs a visit, prescribes treatment or activates a model.

All **116 focused backend tests**, **47 focused web/shared-contract tests** and static endpoint/Python/JSON/XML/whitespace checks passed. **Android build, JVM execution and emulator/device tests remain pending as requested.** No new APK was built, and native acceptance is incomplete. See [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md) for evidence and remaining verification. Phases 7-10 remain planned.

## Android completion Phase 7 source implementation (28 October 2026)

Patient appointments now include native doctor/clinic/availability selection, immutable fee/policy quotes, encrypted idempotent request recovery, eligible versioned cancellation/rescheduling, separate approval/payment status, hosted sandbox checkout and payment/refund history. The existing saved checkout is retained under uncertainty, and browser return/resume only refreshes authoritative status. Refund/reconciliation administration remains restricted. Provider returns currently use the configured web page and manual switch-back; no unverified native return link was added.

**150 focused backend tests**, **57 focused web/shared-contract tests** and static checks passed. **Android build, JVM execution and emulator/device tests remain pending as requested.** No new APK, real provider charge or hosting change was made. See [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md) for evidence and remaining acceptance. Phases 8-10 remain planned.

## Android completion Phase 8 source implementation (28 October 2026)

Patient Orders, clinician Diagnoses, full signed Visits, Medications, My documents and Record requests now have native paginated destinations. They preserve recorded instructions and source links, distinguish review/verification states, show honest loaded-row counts and connect dashboard/notification paths. Original uploads use the OS picker, bounded private files, stable encrypted command recovery, quarantine/scan checks, exact order targets and versioned replacements. Requests retain stable keys and expose only authorized released document versions, checked against final bytes and required approval. Patient actions do not gain Doctor/Secretary/Admin privileges.

**89 focused backend tests**, **99 focused web/shared-contract tests** and static endpoint/source checks passed. Eight JVM and two instrumentation cases were authored; the native inventory is 120 JVM/28 instrumentation annotations, **unexecuted**. **Android build, JVM execution and emulator/device tests remain pending as requested.** No new APK was built or installed. Evidence: `.cache/android-completion-phase8-backend/report.json`, `.cache/android-completion-phase8-web.json`, `.cache/android-completion-phase8-source/report.json`. The source report deliberately does not claim overall acceptance. See [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md) for cache/format limits, recovery behavior and deferred end-to-end acceptance. Phases 9-10 remain planned.

## Android completion Phase 9 source implementation (29 October 2026)

Doctor staff management now provides the own-clinic roster and private invite/resend/cancel workflow with actual email readiness, expiry, revision checks, recent-sign-in handling and encrypted command recovery. A native assigned-document queue provides exact draft/final previews, current source/profile review, generated signing or a cleared signed-PDF upload, version-bound approval/return/decline and history. Doctor dashboard/drawer/notifications connect to these screens. Front-desk preparation and release remain Secretary web duties; Android still supports Doctor and Patient only.

**104 focused backend tests**, **69 focused web/shared-contract tests** and static endpoint/source checks passed. Eight JVM and two instrumentation cases were authored; the native inventory is **128 JVM / 30 instrumentation annotations, unexecuted**. **Android builds, native test execution and emulator/device acceptance remain pending as requested.** No APK was built or installed and no live email/provider, clinical record or hosting operation occurred. Evidence: `.cache/android-completion-phase9-backend/report.json`, `.cache/android-completion-phase9-web.json`, `.cache/android-completion-phase9-source/report.json`. The source report intentionally does not claim overall acceptance. See [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md) for recovery limits and deferred journeys. Phase 10 remains planned.

## Android completion Phase 10 release preparation (29 October 2026)

The 31-row [current feature matrix](MD%20FILES/ANDROID_COMPLETION_FEATURE_MATRIX.md) and [release/acceptance handover](MD%20FILES/ANDROID_COMPLETION_RELEASE_HANDOVER.md) now cover Doctor and Patient source implementations, deliberate browser/OS surfaces and each pending acceptance gate. Phase 10 includes source-bound evidence inspection, blank authentic-review templates, an explicit external-key signed-APK runner and release configuration checks. Native Firebase sign-in/refresh/reauthentication use the packaged public project configuration. Four additional Compose/loopback screen journeys are authored but unexecuted; the native inventory is 128 JVM/34 instrumentation annotations, not passing results.

**Android build/JVM execution and emulator/device tests remain deferred by the owner.** No release key was created, APK built/signed/installed, device journey certified, live provider/email operation performed or app published. A signed artifact, agreed physical-device/network matrix, real email/sandbox return and clinician/accessibility acceptance are still required. The evidence inspector intentionally reports `releaseReady: false` while any required gate is missing. Current verification results and private evidence paths are recorded in [Android progress](MD%20FILES/ANDROID_COMPLETION_PROGRESS.md). The earlier Phase 9 note that Phase 10 was planned is historical; implementation of release preparation does not mean completion of native release acceptance.

Phase 10 final shared verification: **851 backend tests, 724 configured web tests (71 files), web production build and static contracts passed on unchanged source**. Evidence: `.cache/android-completion-phase10-final-shared/report.json`. The release review in `.cache/android-completion-phase10-release-review/report.json` remains `releaseReady: false`: native build/JVM, instrumentation, signed artifact and human acceptance are pending. The current matrix also documents the confirmed Doctor Orders compatibility-reader/patient-selector scale limit; C05 must not be accepted from a small demo. See the release handover before resuming acceptance or distribution.

## Doctor Orders scale repair (29 October 2026)

The Doctor Orders compatibility-reader/patient-selector limitation recorded during Phase 10 is now repaired in source. The order screen uses 50-row server status-filtered pages with explicit Next/Previous/retry/current-page refresh. Only the current row window and the latest 32 backward cursor positions are retained, so forward navigation has no accumulated 10,000-row/200-page ceiling. Search, sort, priority/type filters and counts explicitly describe the current page. Document/status actions use the existing exact order detail reader; closing details refreshes the current page.

The order form searches the active indexed patient directory by name prefix, displays independent 50-row result pages and preserves the selected record ID while browsing. Its new optional `directoryMode=indexed` API query requires the existing reviewed version-3 directory marker/index; it never silently falls back to legacy collection reads. Existing clients without that parameter retain their current contract. Missing setup returns an actionable service error; no live backfill, environment flag, index deployment or clinical record was changed. Interrupted order submission recovers through its exact actor/key-derived order ID and matching command fields, with no list traversal or replacement POST.

Verification: 53 focused synthetic backend tests passed, including all 10,501 own orders across more than 200 pages, bounded read budgets, empty filtered continuations, another Doctor's records, indexed patient selection beyond the legacy budget, changed-search cursors and exact-ID recovery. The complete synthetic backend suite also passed all 857 tests. Focused web directory/order/document regression results and current static evidence are recorded under `.cache/doctor-orders-window-*` and `.cache/android-completion-doctor-orders-window-backend`. Nine JVM and two additional Compose cases are authored but unexecuted: current native inventory is 137 JVM/36 instrumentation annotations, not passing results.

Android builds, native/JVM execution and emulator/device acceptance remain pending by the owner's instruction. Earlier Phase 10 source/artifact bindings are historical after this repair and need fresh evidence before release; this fix does not produce a signed APK or establish deployment readiness. The current feature matrix and release handover replace the earlier unresolved-scale note with the repaired source behavior and its pending native acceptance.

Doctor Orders repair final verification: **857 backend tests, 43 focused web tests and static source/API checks passed**. Evidence: `.cache/doctor-orders-window-source/report.json`, `.cache/doctor-orders-window-full-backend/backend-results.json`, `.cache/doctor-orders-window-web-final.json`. Native build/JVM execution and all 36 instrumentation cases remain unexecuted; 137 JVM annotations are also inventories, not passes. No live index migration or signed artifact was produced.


### Android cloud build and emulator tests

For PCs with limited memory, use the dedicated GitHub workflow described in [Android cloud testing](MD%20FILES/ANDROID_CLOUD_TESTING.md). [Run 40802530505](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40802530505) built both debug APKs and passed all **137 JVM / 36 API 36 emulator tests**, with no failures or skips. These synthetic debug checks supersede earlier native-test deferrals; physical-device, provider/clinician and signed-release acceptance remain separate. Test APKs use synthetic Firebase configuration and are not deployment builds.


For an installable debug APK using the **real shared Firebase project**, see [Android phone testing](MD%20FILES/ANDROID_PHONE_TESTING.md). The separate **Android phone-test APK** cloud workflow retains the real public client settings. The automated emulator workflow continues to replace them with synthetic settings; use the phone artifact for real-account integration testing. The backend/ngrok must be running and the app's Server Settings must point to its HTTPS `/api/v1/` URL.


### Native Android preview

The latest phone UI is `1.1.0-native-preview`: native bottom tabs, mobile home screens, app bars, calendar/selection sheets and keyboard-safe forms. [Scope and test evidence](MD%20FILES/ANDROID_NATIVE_UI.md); [phone setup](MD%20FILES/ANDROID_PHONE_TESTING.md). Its cloud build passed all **142 JVM / 43 API 36 emulator tests**, with no failures or skips. The real-Firebase test APK is `.cache/native-preview/EHR-Nexus-Native-Preview.apk`. Backend/ngrok and the app's HTTPS `/api/v1/` server setting are still required. These are debug/synthetic checks, not signed-production or clinician acceptance.


Latest Android phone preview: **1.1.1-ui-fix** (code 3), with a light login, transparent logo and brief bottom read-error feedback. Verified **142 JVM / 46 emulator tests passed**. APK: `.cache/native-preview/EHR-Nexus-Native-Preview.apk`. See [current scope and evidence](MD%20FILES/ANDROID_NATIVE_UI.md) and [phone setup](MD%20FILES/ANDROID_PHONE_TESTING.md).


Latest Android patient UI: **1.2.1-care-preview** (code 5), with a blue/teal care home, record tiles, appointment cards, grouped search and compact document previews. Real-Firebase APK: `.cache/care-preview/EHR-Nexus-Care-Preview.apk`. Verified **142 JVM / 50 emulator tests passed**. [Scope and evidence](MD%20FILES/ANDROID_NATIVE_UI.md); [phone setup](MD%20FILES/ANDROID_PHONE_TESTING.md).


Latest Android APK: **1.3.0-clinic-preview** (code 6), with matching Doctor and Patient native designs. File: `.cache/clinic-preview/EHR-Nexus-Clinic-Preview.apk`. Verified **142 JVM / 54 emulator tests passed**. [Current scope and evidence](MD%20FILES/ANDROID_NATIVE_UI.md); [phone setup](MD%20FILES/ANDROID_PHONE_TESTING.md).


Current Android APK: **1.3.1-clean-labels** (code 7), `.cache/clean-labels/EHR-Nexus-Clean-Labels.apk`, with internal IDs hidden from visible Doctor/Patient records and name/MRN patient selection. Verified **146 JVM / 56 emulator tests passed**. See [phone setup](MD%20FILES/ANDROID_PHONE_TESTING.md).


## Patient date defaults and secretary financial ordering

New patient document uploads default Report date to today's Asia/Manila calendar date. The date picker remains editable and optional. A replacement or resumed upload with a recorded report date retains that date; validation errors, upload retries and file changes do not reset a user's selection. New appointment requests also default to today in Asia/Manila. Selecting the clinic and doctor loads availability for that date; no-slot days remain selected until the patient chooses another day. Date changes clear the selected time, and stale availability responses cannot replace the current day's choices. Existing scheduling and server booking checks remain in force.

Secretary payment/refund histories sort newest first using the payment transaction/creation timestamp and refund request creation timestamp. Legacy payment rows may use their original ledger verification timestamp when neither transaction nor creation time was retained. Refund scheduling/status-update timestamps and appointment dates do not control financial order. Unknown dates appear last, with record IDs breaking ties. The combined booking worklist is ordered by each booking's latest payment or refund-request event before selecting cursor pages. It labels that financial timestamp separately from the visit date.

Worklist pagination reads projected transaction metadata across the ledger on each request and retains each appointment's latest event plus the next page. This supports mixed legacy date formats without a live backfill or a new composite index; read cost grows with ledger size. Pages and detail reads remain staff authorized, and all monetary calculations, refund reservations and provider actions are unchanged. No data migration, live payment/refund operation or deployment was performed for this update.

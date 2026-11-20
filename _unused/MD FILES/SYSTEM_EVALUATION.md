# EHR Nexus system evaluation

> Historical implementation evidence. For the current four-role scope, contracts, engine/payment limits, and release acceptance, see [QUALITY_CONTRACTS_AND_PERMISSIONS.md](QUALITY_CONTRACTS_AND_PERMISSIONS.md) and [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Historical test counts and pending items below are not current release status.

Reviewed on 8 October 2026. Scope: local source code, frontend production build and lint, backend unit tests, and isolated route probes using mocked authentication and an in-memory mock database. No live patient records were changed. The browser could not reach the local development server, so UI findings are based on source inspection rather than a completed visual or usability audit. The Android app was inspected but not built or exercised on a device. Deployed Firebase rules, IAM, backup settings, and clinical performance were not inspected.

## Assessment

EHR Nexus is an outpatient clinic EHR and workflow platform with clinical decision support. It connects patient registration, appointments, SOAP consultations, diagnostic suggestions, prescriptions, laboratory results, follow-up, patient access, staff management, and administrative audit views.

Its stack is React/Vite/Tailwind on the web; Flask for the principal API; Firebase Authentication and Firestore; a FastAPI AI service with a local fallback; and a Kotlin/Compose Android client. The clinical engine combines a Random Forest classifier, keyword and negation processing, deterministic clinical rules, risk calculators, and document extraction. I did not find evidence that the main clinical suggestions depend on a generative LLM.

My assessment is **a substantial prototype with useful workflow coverage, requiring security and data-integrity fixes before use with real clinical records**. The main weakness is consistency across UI promises, API contracts, stored data, and clinical calculations.

## Foundations worth keeping

- Role-specific doctor, patient, secretary, and administrator interfaces.
- A patient workspace organized around a consultation, with SOAP notes, orders, and follow-up.
- Flask blueprints and separated AI modules, rather than one large application file.
- Firebase token verification, role decorators, upload size limits, filename sanitization, file-header checks, field whitelists, rate limiting, and an audit helper.
- Lazy-loaded frontend pages, skeletons, empty states, toasts, reusable UI components, and HTML sanitization.
- Existing finalized-note protection and an addendum path. These need stronger transition enforcement, but the intended design is useful.
- A fallback that can preserve availability when the AI service is unreachable. Its status and input completeness need to be observable.

## Verification results

| Check | Result | Interpretation |
| --- | --- | --- |
| Frontend production build | Passed | The application bundles successfully. It does not establish workflow correctness. |
| Frontend lint | Failed: 243 errors and 14 warnings | Includes configuration issues, unused code, hook issues, and an unstable random prescription ID generated during rendering. |
| Backend existing unit suite | 12/12 passed using unittest | Covers validators, upload headers, and selected drug interactions. It does not cover the failures below. |
| pytest invocation | Could not run: pytest absent in local venv | The unittest-compatible suite was run successfully instead. |
| Bundling | Largest reported JS chunk about 673.5 kB, about 195.6 kB gzip | PDF generation is a candidate for further on-demand loading; measure real page performance before optimizing everything. |
| Additional mocked probes | Reproduced registration, appointment, finalization, upload, and scoring failures | All database writes in these probes targeted mocks. |

The CI job is called “Frontend Build & Lint,” but currently executes only the build. Cypress tests exist, but were not executed in this review; several expected labels/selectors differ from the current UI. The appointment unit test manually reimplements a collision comparison rather than invoking the booking endpoint or checking concurrency.

## Findings to fix first

### 1. Patient and resource authorization is incomplete — critical

`backend-api/app.py:124` allows any authenticated user to request note summaries for a supplied patient ID without checking access to that patient. The feedback read endpoint at line 302 is also only authentication-protected, and the task endpoint at line 328 returns a task result without checking its owner. Task documents contain no owner in `backend-api/utils/async_runner.py:18`.

`firestore.rules:14` allows every signed-in user to read every user document. Those documents can contain personal and health information and doctor signatures. Appointment rules also allow direct client writes, despite the README requiring clinical writes to pass through Flask.

**Improve:** centralize resource authorization and apply it to summaries, consultations, tasks, files, feedback, orders, and patient records. Store task owner and patient context. Restrict user-profile reads; expose a separate, minimal doctor directory. Deny direct clinical writes if API-only writes remain the design. Use a role/resource permission matrix and test both allowed and denied cases.

Firestore server/Admin access bypasses client security rules, so API checks are essential: [Firebase server access documentation](https://firebase.google.com/docs/firestore/client/libraries). Resource-level checks are also described by [OWASP](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

### 2. Finalization can be bypassed and drafts complete appointments — critical

Mocked requests reproduced these behaviors:

- Creating a `Draft` consultation returned 201 and marked its supplied appointment `completed`.
- Creating a consultation with `status: Finalized`, blank SOAP fields, and no diagnosis returned 201. The record lacked `finalizedBy`.

`backend-api/routes/consultations.py:156` accepts caller-supplied status. Appointment completion at line 180 runs during creation regardless of draft status. General updates can also set status without going through the finalize endpoint. The dedicated endpoint has validations, but other entry points bypass them.

`frontend-web/src/pages/workspace/WorkspaceFollowUp.jsx:137` sets `Finalized` before calling finalize, catches its failure at line 153, and can still announce successful finalization. Multiple sequential writes then create appointments, medications, and lab orders; failure midway can leave a partially completed session.

**Improve:** implement a server-owned transition sequence: `Draft -> Ready for review -> Finalized -> Addendum`. Only the finalize operation may set final status and signing metadata. Complete the linked appointment after successful finalization, with validated patient/doctor/encounter relationships. Add atomic writes where possible, idempotency for retries, and explicit recovery for external file generation.

### 3. Appointment permissions and concurrency are unsafe — high

Mocked requests confirmed that a patient could create an `approved` appointment for another patient (201), and approve their own existing appointment (200).

`backend-api/routes/appointments.py:57` accepts patient ID and status from any authenticated caller. The update whitelist at line 171 lets patients modify workflow status and doctor assignment. Collision checking queries first and writes later, so it does not reserve the slot atomically.

**Improve:** derive patient identity from authenticated access; separate patient booking/cancellation from staff approval. Normalize time and status. Reserve a deterministic doctor/date/slot document in a transaction, accounting for duration, blocked dates, and clinic timezone. Test simultaneous requests. See [Firestore transactions](https://firebase.google.com/docs/firestore/manage-data/transactions).

### 4. Registration and patient updates silently lose information — high

`frontend-web/src/components/patients/NewPatientModal.jsx:24` sends email, address, insurance provider, and policy number, but `backend-api/routes/patients.py:114` omits them from the stored record. DOB is collected but the frontend sends only a calculated age. A mocked create request also confirmed that DOB and allergies supplied to the API are discarded.

The frontend sends `activeProblems` and `contactNumber` during updates, while the API whitelist at line 227 permits different field names. A mocked update containing only those fields returned 400. If sent with other permitted fields, they can be silently omitted.

**Improve:** define one patient schema across web, Android, API, and Firestore. Store DOB and derive age accurately at the time of the encounter. Persist all intentionally collected fields, reject unsupported fields explicitly, and return a complete canonical record. Add registration/edit/reload round-trip tests.

### 5. Laboratory upload does not reliably attach results — high

`frontend-web/src/services/api.js:443` uploads a file, then submits `resultUrl`, `resultFilename`, and `resultNotes` to the order update endpoint. `backend-api/routes/orders.py:281` persists only status and update time.

The mocked doctor request returned 200 while dropping all attachment metadata. The same update as a patient returned 403. This conflicts with the patient-facing result-upload flow and can leave an uploaded file unattached.

The laboratory create route at `backend-api/routes/laboratory.py:88` omits patient ID and biomarkers. Its read route reconstructs biomarkers without preserving units. Some paths also use `laboratory`, others `laboratories`.

**Improve:** create one result-submission operation that verifies order ownership, links the stored file, creates a structured lab result, records uploader and review state, and marks the order appropriately. Keep units, specimen and collection timestamps, lab reference ranges, and OCR provenance. Distinguish “uploaded,” “extracted,” and “clinician verified.” Use record ownership to authorize downloads of order attachments as well as lab files.

### 6. Clinical calculators and drug checks can give false reassurance — critical

Both AI implementations share the same risk-score and safety code. The NEWS2 function at `Ai-System/services/risk_scores.py:7` scores five physiological measurements but omits consciousness/new confusion, supplemental oxygen, and the alternate oxygen scale. A probe with otherwise normal vitals, confusion, and supplemental oxygen still returned score 0. Empty input returns `Stable`.

The official score includes consciousness and adds points for supplemental oxygen: [Royal College of Physicians NEWS2](https://rcp.ac.uk/resources/national-early-warning-score-news-2/).

The medication checker returned no conflicts for two newly prescribed medications, warfarin and ibuprofen, when the current medication list was empty. It compares new medications against existing ones but misses interactions between the new medications themselves. API responses equate no detected conflict with `is_safe: true`, although the rule set covers a limited list. The prescription creation route does not enforce the checker.

**Improve:** require complete, validated inputs for named clinical scores and return `Incomplete` when inputs are missing. Obtain clinician review and reference-case tests. Check the entire proposed medication regimen, use structured ingredients and allergy details, enforce checks at the prescription endpoint, and record justified overrides. Present “No interactions detected within available coverage” rather than a general safety guarantee.

ASCVD input handling also needs review: the correlator defaults cholesterol, HDL, and systolic pressure; infers smoking from text; and can derive diabetes status from the candidate diagnosis. Show missing inputs instead of silently treating defaults as patient measurements. This review did not validate the full ASCVD equation against a reference implementation.

### 7. AI confidence and explanation labels overstate what is measured — high

The README describes training on synthetic records. `Ai-System/retrain_models.py` uses a random stratified train/test split. I found no evidence establishing external clinical validation of the deployed hybrid engine.

`Ai-System/services/correlator.py:249` blends heuristic scores and Random Forest outputs; line 260 renormalizes top candidates. These transformations are labeled as calibrated probabilities, but the reviewed code does not establish calibration on held-out clinical outcomes. Line 305 uses global feature importance for a patient explanation; line 318 can fabricate fixed `+25% weight` labels.

The UI at `frontend-web/src/pages/workspace/DiagnosticEngine.jsx:76` gives a manually selected diagnosis a 100% probability. Its feedback toast says feedback was recorded to an active-learning model, while the endpoint saves logs; a deployed learning loop was not demonstrated.

**Improve:** label current outputs as ranked clinical correlations. Separate clinician-selected diagnoses from model estimates. Remove fabricated weights. Validate the complete deployed pipeline, report per-condition sensitivity and precision, evaluate calibration, and test age/sex/site subgroups. Maintain a versioned model card with dataset provenance, exclusions, model hash, feature schema, known limits, and intended use. Store prediction/model/rule versions with each result. Feedback should enter a reviewed evaluation and release process. See [scikit-learn probability calibration](https://scikit-learn.org/stable/modules/calibration.html).

### 8. Patient drafts persist on shared computers, and save messages are inconsistent — high

`frontend-web/src/pages/workspace/WorkspaceConsultation.jsx:108` keys local drafts only by patient ID. SOAP text persists in localStorage without user scoping or expiry. Sign-out does not clear those drafts. This can expose notes to another user of the same browser.

`WorkspaceAssessment.jsx:30` displays “Draft auto-saved locally” after a timeout without performing a persistence operation in that effect. Consultation and assessment therefore promise different kinds of saving.

**Improve:** use authenticated server draft persistence tied to user, patient, and encounter. Show distinct `Saving`, `Saved to server`, `Offline draft`, and `Save failed` states. Add recovery and navigation protection. Any deliberate offline mode needs an explicit storage, expiry, logout, and device policy.

### 9. Dashboard numbers do not represent their labels — medium/high

`backend-api/routes/dashboard.py:81` builds simulated weekday values from total patient count. Trend values are hardcoded at line 136. “Today's Appointments” is not filtered to today; “Active Patients” counts all patient documents; “Recent Patients” takes an unordered limit.

**Improve:** calculate metrics from dated encounters and appointments, filter active/archive states, order recent activity explicitly, and display the period used. Keep sample data clearly identified in demo mode.

### 10. AI service security, fallback, and data context need hardening — high

`Ai-System/main.py:41` disables internal-secret enforcement when the secret is unset. Compose publishes the service port and does not configure this secret. `backend-api/services/ai/ai_client.py:43` does not send the internal-secret header, so configuring the service secret causes rejected requests followed by silent local fallback.

The microservice correlator reads Firestore directly, but the reviewed standalone service startup does not initialize Firebase. Its lab fetch catches errors and continues, allowing different input completeness between remote and local execution. Six clinical modules are copied between service and fallback directories; they currently match byte-for-byte, but must be updated twice.

**Improve:** require internal authentication in production, keep the service on the private network, and send the credential from the gateway. Assemble authorized, complete clinical inputs at one boundary and pass them explicitly to the engine. Share one installable clinical library. Report engine version, execution path, missing inputs, and fallback reason; add a circuit breaker and metrics.

### 11. Database integrity and operational controls are incomplete — high

The code shows incompatible patient ID conventions, email-based record resolution, collection aliases, mixed timestamp formats, and mismatched index names: indexes target `audit_logs`, while writes and reads use `auditLogs`. Several history/list routes scan whole collections and enrich each record with additional reads.

Audit writes occur separately from business changes and swallow failures. Background jobs use an in-process thread pool; stored status alone does not ensure execution survives a restart.

**Improve:** introduce canonical `patientId` and an explicit authorized mapping from auth identity, plus encounter, organization/clinic, and clinician identifiers. Use UTC timestamps with an explicit display timezone, shared enums, numeric measurements with units, schema versions, and migration tooling. Add stable pagination, matching indexes, batched reads, and monitored audit delivery. Use a durable queue when reliable background processing is required. Verify backup and restore in staging; these settings cannot be inferred from local source.

Firestore can remain suitable for a small clinic after these corrections. Consider PostgreSQL if relational constraints, reporting joins, or multi-clinic transactions become a central requirement; replacing the database now would not automatically fix inconsistent schemas or authorization.

### 12. Android and deployment settings remain development-oriented — high

Android enables cleartext traffic and backup, uses an HTTP emulator URL, stores the token in ordinary SharedPreferences, and enables full HTTP body logging for both API and authentication traffic. This risks logging credentials, tokens, and clinical content. Token refresh handling was not demonstrated in the inspected session path.

Compose uses Node 18, while installed Vite declares Node `^20.19.0 || >=22.12.0`. The README also recommends Node 18. There is no project `.dockerignore` in the inspected tree; broad Docker COPY operations can include local `.env`, service credentials, virtual environments, uploads, or data files. Service-account files exist locally, but the matching names were not tracked in the current Git index; this review did not establish a credential leak.

**Improve:** separate debug/release settings, require HTTPS in release builds, remove sensitive logging, use platform-backed token protection and refresh handling, and exclude sensitive session data from backup. Align Node and Python environments, lock dependencies, build images from explicit files, and mount credentials at runtime. Add readiness checks, structured logs, monitoring, and a production frontend server. Verify deployed token revocation/account-disable behavior.

## UI/UX direction

Retain the patient-centered workspace, but organize it around fast clinical decisions:

1. A persistent patient banner containing name, DOB, record identifier, allergy status, and encounter state.
2. A worklist focused on patients waiting, consultations in progress, results awaiting review, and overdue follow-up.
3. One encounter workspace with clinical notes, relevant history/labs, orders, and a compact optional decision-support panel. Let the clinician move between these without losing context.
4. A review-and-sign step showing missing fields, proposed medications, unresolved warnings, document recipients, and the exact actions to commit.

Distinguish `Unknown allergy status` from `No known allergies`; the current fallback inserts “None Known.” Also distinguish patient-reported conditions, clinician-verified conditions, suggested diagnoses, and finalized diagnoses.

The fixed 288-pixel workspace sidebar needs a narrow-screen alternative. Add keyboard navigation, properly associated input labels, accessible icon-button names, dialog focus trapping/restoration, and screen-reader status announcements. The shared Modal handles Escape but lacks dialog semantics and focus management. Follow the [W3C modal dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).

Replace silent API failures that become empty arrays with visible errors and retry actions. “No results” should mean a successful empty query. Complete or remove nonfunctional controls, including the forgot-password link, remember-me behavior, prescription-PIN button, preference switches, and administrator settings placeholder.

Use local clinical units, configurable timezone, and appropriate address/phone examples. The current form mixes Fahrenheit, pounds, feet/inches, and US insurance/address examples. User testing should cover doctors, secretaries, patients, keyboard-only users, and narrow screens; measure booking completion, note-signing time, error recovery, and wrong-patient prevention.

## Missing capabilities to prioritize

- Canonical encounter lifecycle, server drafts, conflict detection, and verifiable signing/addenda.
- Medication reconciliation, structured allergy reactions/severity, regimen-wide safety checks, and reviewed overrides.
- Structured observations and verified lab results with units, dates, ranges, source files, and reviewer identity.
- Patient-account linking, duplicate detection, and a reviewed merge process.
- Clinic-level access scope, tested authorization rules, and reliable audit coverage.
- Result acknowledgement and closed follow-up worklists, rather than notifications alone.
- A documented downtime/recovery process with tested backup restoration.
- Model provenance, clinical validation, monitoring, and controlled releases.
- Standards-based export and integration when needed. FHIR-aligned Patient, Encounter, Observation, DiagnosticReport, and MedicationRequest representations are a useful starting point; existing ICD-10 labels and CDS routes alone do not establish interoperability. See [HL7 Observation](https://hl7.org/fhir/R5/observation.html) and [Encounter](https://fhir.hl7.org/fhir/encounter.html).

Billing, inventory, insurer integration, and a general AI chatbot are secondary until the current clinical record and workflow are reliable.

## Suggested delivery order and acceptance criteria

| Stage | Work | Completion evidence |
| --- | --- | --- |
| 1. Protect records | Resource authorization, restricted Firestore reads/writes, task ownership, service authentication, shared-device draft handling | Cross-patient and unauthorized-role requests fail in API and rules tests; correct users retain access. |
| 2. Make workflows accurate | Canonical patient fields, result attachments, booking reservation, server drafts, enforced finalization, idempotent completion | Registration/edit/reload preserves fields; uploaded results remain accessible to authorized users; simultaneous bookings yield one reservation; drafts do not complete appointments; repeated completion creates no duplicates. |
| 3. Make clinical output accountable | Complete risk-score inputs, medication-pair checks, reviewed rules, honest scores/explanations, model/version provenance | Reference cases pass; missing data is explicitly incomplete; new/new drug conflicts are detected; clinician selection is separated from model confidence. |
| 4. Improve usability | Worklists, compact encounter flow, accessible controls, narrow-screen layout, truthful errors and save states | Representative users complete booking, documenting, signing, and result review; keyboard and mobile checks pass. |
| 5. Prepare operations | Clean lint/CI, emulator integration tests, durable jobs, production images, monitoring, backup restoration, clinical evaluation | Required checks gate releases; restart and restore drills pass; the full engine is evaluated on an appropriate independent dataset. |

My recommendation is to spend the next development cycle on stages 1 and 2. The largest gain will come from making existing functionality trustworthy before expanding the feature list.

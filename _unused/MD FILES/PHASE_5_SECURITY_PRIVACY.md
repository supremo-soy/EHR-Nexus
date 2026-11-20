# Phase 5 security and privacy

Phase 5 adds local safeguards and reproducible security checks for Doctor, Secretary, Patient and Administrator accounts. Deployment acceptance remains open: the rules must be deployed and tested in staging, the release needs independent review, and the clinic must approve its access and retention policies.

## Access and sign in

The API verifies Firebase tokens with revocation checks and rereads account status and role on every request. Changed roles and disabled accounts do not retain old JWT permissions. Browser sign-out revokes the sign-in's `auth_time`; both the API and the revised Firestore rules reject that timestamp even if a caller omits the browser-session header. Deploying the rules is necessary to enforce this for direct subscriptions. Reauthentication within the same second can share an `auth_time`; a refused new sign-in should be retried after that second.

Sensitive operations require a sign-in within five minutes: administrator account creation/access changes and account recovery, audit export, checkout reconciliation, staff refund submission/retry, manual provider-refund binding and destructive unattached-upload cleanup. A stale sign-in receives `428 RECENT_AUTH_REQUIRED` before the handler performs IO. The web app requests the current password, retains the original form, refreshes the token and retries that specific precondition failure once. Cancellation, account changes, timeouts and uncertain payment outcomes are not replayed. API/Android callers must reauthenticate with Firebase and resubmit the original idempotent command on this code.

Password confirmation is not MFA. Firebase project capability, privileged-user enrollment, lost-factor recovery and a clinic-approved recovery owner must be verified before enforcing MFA. No unsupported enrollment or project setting has been enabled. Shared-browser sign-in defaults to session persistence; persistent sign-in requires the existing explicit remember-device choice. Password-reset delivery still requires staging inbox/spam and email-template verification.

The current deployment supports one clinic security boundary. Staff have clinic-wide access; doctor affiliations are scheduling labels, not tenant isolation. Production startup rejects a `TENANCY_MODE` other than `single-clinic`. Independent clinics must not share this deployment until a tenant-scoped data migration, all endpoint/rule scopes and cross-clinic negative tests are implemented.

## Documents and exports

New uploads undergo bounded parsing, not just extension/header checks. PDFs must be readable, unencrypted and bounded in pages/objects; detected JavaScript, launch/form-submit actions, embedded files and XFA are rejected. Images must decode to the matching format, have one frame and remain within 16 megapixels. DOCX containers must contain the required document files and pass entry-count, expanded-size, compression-ratio, path, XML and embedded/macro checks. Legacy binary DOC uploads are refused; convert them to PDF or DOCX. Existing historical files are retained.

These checks are structural validation, not antivirus clearance. New metadata explicitly records `malwareScan: not-performed`. A production malware scanner/quarantine process and malicious-file acceptance corpus remain deployment gates. Download paths reject symlinks and unsafe names; authenticated downloads use attachment disposition and a sandbox content policy. Patients still need an ownership relationship and cannot retrieve clinic request documents before release.

Audit CSV export now rereads selected records on the server, exports only metadata, neutralizes formula-leading values and appends an audit event before returning the CSV. Client-provided audit content is never used. Audit transaction wrappers reject updates, replacement and deletion of audit entries. Firestore client rules deny audit writes; IAM can still bypass application rules, so restricted service identities and separately retained immutable audit copies require operator verification.

HTML sanitization failure now escapes the entire value instead of using a partial regular-expression cleanup. Sanitizer failures do not log source content. Denied API access, stale privileged sign-ins and rate-limit failures emit structured security metadata without tokens, patient IDs, queries or submitted payloads.

## Dependencies and deployment

Compatible frontend packages were updated, unused `html2pdf.js`/jsPDF dependencies removed, DOMPurify declared directly, gRPC patched without downgrading Firebase and Cypress upgraded to 16.2.0. Python pins update Flask, Flask-Cors, PyJWT, Marshmallow, PyMuPDF and python-dotenv. Final advisory reports live under `.cache/quality/phase5-*audit.json`; they are time-specific database results, not a guarantee that dependencies remain vulnerability-free.

The browser runtime dependency audit and both Python lockfile audits report zero known vulnerabilities. The complete frontend graph retains five high and two moderate findings in Tailwind 3's build-only glob/parser dependency chain, including braces stack exhaustion. No upstream patched braces 3 version was published at review time. Mitigation: run trusted reviewed source/configuration only in an isolated CI builder with bounded memory/time, do not accept user-supplied patterns, install locked dependencies and publish only `dist`. Engineering owns migration to Tailwind 4 or a tested upstream patch before unrestricted build inputs are supported. These findings remain open; no risk acceptance is invented.

CI blocks high browser-runtime findings and known Python lockfile findings, retains the complete tooling advisory report and scans public artifacts for known secret signatures and synthetic fixtures. The scanner reports rule names and file paths, never matched values. It is not a comprehensive secret/PHI or container-image scanner.

Production CORS requires exact HTTPS origins without paths, credentials, query strings or wildcards; both Firebase emulators are refused. AI/Redis use an internal Compose network with no host ports; workers use a separate outbound network for Firebase. Nginx adds transport, capability and content-policy headers. The content policy permits the existing Firebase, font and OCR asset hosts; browser OCR assets still come from public providers and should be self-hosted for offline/supply-chain acceptance. An external login texture request was removed. Container contexts exclude local caches, credentials and internal documentation. Verify deployed headers, PDF/blob viewing, OCR workers, fonts, Firebase auth frames, ingress routing and network egress before rollout.

## Required release evidence

| Owner | Acceptance required |
| --- | --- |
| Release operator | Deploy reviewed rules/configuration; run negative API/rules/storage/task/billing/release tests against staging, including guessed IDs, unsupported roles, disabled accounts, role changes, sign-out and refreshed/revoked tokens. Record request and denial timestamps; local tests establish the next-request boundary, not a deployed latency guarantee. |
| Identity administrator | Verify email reset delivery, authorized domains, privileged MFA capability/enrollment/recovery, least-privilege service identities and separate environments. No live settings were changed here. |
| Security operations | Route `security` warnings to the deployment's log sink; alert on repeated privileged denials and rate-limit events, test delivery and assign an on-call owner. Initial proposed threshold: ten denials in five minutes per service/endpoint; calibrate with staging traffic. Application emission alone is not alert-delivery evidence. |
| Clinic owner and privacy lead | Approve retention periods, export authority, document release, access reviews, deletion holds, backup/audit access and breach-response ownership. Existing seven-day unattached-upload expiry is not a clinical-record retention policy. |
| Independent reviewer | Review the exact release candidate and advisory exceptions, verify remediation and retest all critical/high findings. Local implementation and automated tests do not constitute this independent review. |

No live provider action, real-money test, production account mutation, IAM change, rule deployment or model approval is included. Preserve audit, payment and clinical history during rollback. Revert client/server recent-auth handling together; do not silently bypass a failed challenge. Keep the signed-record, revocation and download-denial regressions passing. Dependency rollback must account for the known vulnerabilities it would restore.

## Local verification

On 16 October 2026, the modified Windows worktree passed 485 backend tests, 614 frontend tests across 59 files, 18 Firestore-rule cases, eight connected actual API/Auth/Firestore browser journeys, ten AI contracts and the draft-privacy/isolation checks. Lint has zero errors and 38 reviewed warnings; production build and existing size budgets pass. Public artifacts have zero matches in the bounded secret/synthetic scanner. The installed backend environment passes `pip check`. These are overlapping suites, not additive coverage totals. Current run paths, advisory counts and outstanding acceptance are recorded in [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md).

Recent-auth coverage includes a stale administrator token, wrong password followed by corrected submission, preservation of entered account fields, exactly one created account, sign-out revocation, cancelled confirmation, repeated refusal, and account changes during confirmation or final token refresh. Passwords are cleared from the dialog after submission and never persisted by this flow. Full Phase 5 acceptance remains open because high build-tool findings and the external gates above have not been cleared.

The final UI rerun passed all nine browser cases without retries: 69 accessibility audits recorded zero findings, with both themes, responsive layouts and keyboard checks. This does not replace human screen-reader, device or deployed content-policy acceptance. Only dedicated synthetic test services were stopped after verification; the user's backend and worker were not restarted.

# Security phases 2 and 3: permissions and secretary invitations

Implemented locally on 17 October 2026. This records implementation and local evidence; it is not a claim of deployed acceptance. No live invitation email, payment, account creation or Firestore deployment was performed for verification.

## Permissions

| Function | Doctor | Administrator | Secretary | Patient |
| --- | --- | --- | --- | --- |
| Clinical workspace and private drafts | Own workspace/drafts | Denied | Denied | Denied |
| Prescribe, cancel clinical orders, reconcile medication, verify findings, review clinical outcomes | Allowed under existing encounter ownership checks | Denied | Denied | Denied |
| Read consultation history, signed records, clinical results | Existing clinical scope | Audited read-only oversight | Existing administrative projections only | Own linked records where already supported |
| Original document intake, contact details and scheduling | Existing scope | Existing administrative scope | Existing administrative scope | Own supported submissions |
| Change recorded allergies, vitals, problems and clinical history on an existing patient | Doctor | Denied | Denied | Existing self-report channels only |
| Invite secretary | Retained, within existing clinic affiliation | Retained, within existing clinic affiliation | Denied | Denied |
| Account management, audit and operations | Existing limited features | Retained | Existing limited features | Own account settings |

Clinical route checks and service checks agree. Durable clinical transactions reread the doctor's current role and active flag before writing, preventing a concurrent demotion from retaining clinical write access. Administrator oversight is audited; an audit failure prevents successful protected oversight responses. Frozen document/PDF generation and permitted original upload intake remain administrative operations.

Web actions follow these permissions. The entire clinical workspace is Doctor-only. Administrators see consultation history without private draft/start controls, and cannot review findings through the feedback or laboratory screens. Initial registration can still collect patient-reported history; this does not grant staff clinical verification powers.

Scope remains the existing single-clinic application. Human-readable affiliation names are not tenant isolation. Existing doctor-to-patient/encounter ownership contracts are retained.

## Secretary flow

1. Doctor opens Staff management, enters the secretary's name, email and existing clinic, and selects **Send invitation**. There is no creator-entered password. Administrator's existing create-account form uses the same invitation operation for Secretary only; other account roles retain their existing flow.
2. Backend transaction reserves the command, email and deterministic Firebase UID before creating anything externally. A newly reserved Firebase account has no creator-supplied password or elevated custom claims; its application profile is inactive with a pending-invitation marker.
3. A private email goes only to the invited address. It contains a Firebase password-setup link and a separate EHR Nexus activation link. The secretary first sets a password on Firebase's page, then opens activation and confirms their invited email/new password.
4. Activation signs into an isolated, in-memory Firebase Auth instance. It does not replace or sign out a doctor already using the browser. Only a fresh Firebase ID token and the invitation proof reach the application API; the password goes to Firebase Authentication.
5. A Firestore transaction verifies the reserved UID, both email identities, recent password sign-in, invitation token hash, current revision/state/expiry, pending Secretary profile, active inviter and current clinic affiliation. It activates exactly that Secretary profile. The secretary then signs in through the regular login page.

The activation proof starts in the URL fragment and is immediately removed from the address bar. It is not persisted in browser storage. Refreshing the activation page requires reopening the private email link. Provider errors on password sign-in are shown as a generic setup error. This flow proves possession of the private invitation and password credential; it does not set or claim Firebase's `email_verified` flag.

The bootstrap activation route is narrowly scoped: pending profiles are blocked from regular API and direct Firestore access even if `isActive` was accidentally set true. Ordinary account management cannot manually activate or change a pending invitation profile.

## Resend, cancellation and uncertainty

- Application invitation expiry: 48 hours from issuance. Firebase password links have their own provider-controlled validity and may expire sooner.
- Resend requires the displayed revision, a one-minute cooldown, and no unexpired delivery lease. It rotates the application activation proof, immediately invalidating earlier activation proofs. At most five delivery claims per invitation and ten new invitations per inviter/hour are allowed. Idempotent retries do not consume a new-account budget.
- Cancellation uses a revision check and clears the activation proof. A concurrent mail completion cannot restore a revoked invitation. Revocation before activation keeps access blocked; active accounts use normal access management.
- SMTP acknowledgement can be lost after acceptance. Such a delivery is **unconfirmed**, not automatically retried and not represented as definitely failed. Refresh first; use explicit resend after its lease/cooldown when appropriate. Mail accepted by SMTP is not proof of inbox delivery.
- A lost Firebase create acknowledgement is recovered by the reserved UID. Repeated commands do not create a second account. A duplicate existing email is never adopted, deleted or granted Secretary privileges. It is blocked for administrator review.
- Email reservations are retained after revocation. Re-inviting an already-reserved email or reconciling an established account requires a reviewed administrative recovery procedure; there is no automatic reassignment or deletion.
- Application proof invalidation is enforced independently of Firebase password links. No claim is made that cancellation/resend invalidates an already-issued provider password-reset link. Such a link alone cannot activate a revoked or superseded application invitation.
- Audit events record creation, delivery claim/result, revocation and activation with references/outcome only. Neither raw proofs, setup links, passwords, message bodies nor recipient emails are included in invitation audit metadata. Only hashes of application proofs enter durable storage.

## Configure delivery before use

Invitation sending defaults to disabled. Existing secretaries continue using their existing accounts. Automated verification captures mail and uses synthetic accounts; no SMTP connection to a real provider is needed for tests.

Add these settings to the **external protected backend environment file** selected by `NEXUS_ENV_FILE`, following Phase 1 credential storage. Do not put mail passwords into source control or public `VITE_*` variables.

```dotenv
STAFF_INVITATIONS_ENABLED=true
STAFF_INVITATION_ORIGIN=http://localhost:5173
INVITATION_SMTP_HOST=smtp.example.invalid
INVITATION_SMTP_PORT=465
INVITATION_SMTP_USER=your-mail-provider-user
INVITATION_MAIL_FROM=clinic@example.invalid
INVITATION_SMTP_PASSWORD_FILE=C:/private-location/smtp-password.txt
```

These are illustrative values, not working credentials. Use the clinic's actual mail provider, verified sender and protected password file. SMTP 465 uses certificate-verified TLS; 587 uses certificate-verified STARTTLS. Cleartext SMTP is rejected. An authenticated provider requires its configured password; a deliberately trusted TLS relay can omit the username.

`STAFF_INVITATION_ORIGIN` must be an exact frontend origin, without credentials, path, query, fragment or wildcard. Production requires HTTPS. Development additionally permits HTTP localhost/127.0.0.1. Use the frontend address, not the backend ngrok webhook address. Confirm the frontend domain is authorized in Firebase Authentication for the password-setup continue URL. Enable Email/Password sign-in if not already enabled.

Restart the backend after configuration. First use a controlled clinic test recipient, verify the real email arrives, complete Firebase password setup and EHR activation, and verify the resulting account has Secretary access only. Test resend and cancellation with this mail provider before relying on delivery. Do not enable production email or treat it as verified until this operator acceptance is complete.

Provider references: [Firebase Admin action links](https://firebase.google.com/docs/auth/admin/email-action-links), [Firebase password action handling](https://firebase.google.com/docs/auth/custom-email-handler). The server generates a password-reset action link and delivers it through the configured private mail service; generating the link does not itself send an email.

## Local verification

Evidence is kept under `.cache/security-phase23-*` and is deliberately excluded from source control. Backend regressions cover role bypass, pending access, wrong identity/provider, proof tampering, expiry/replay, superseding resend, cancellation, existing-email preservation, lost Auth acknowledgements, uncertain SMTP, budget/cooldown/revision checks, TLS configuration and audit privacy. The complete web suite passed 630 tests; follow-up isolated Auth and administrator-history checks added three passing cases. All 20 Firestore rules tests and 39 real Firestore integration tests passed, including concurrent invitation creation and single activation. Android debug compilation and all 18 JVM tests passed; its 38 endpoint contracts match the backend. Web production build, local credential placement, local secret-signature scan and public-bundle scan passed.

Web tests cover form contents, idempotent retries, account switches, disabled configuration, resend/cancel revisions, proof removal, password clearing and isolated Auth cleanup. Rules tests deny direct invitation reads/writes and pending-account access. Android uses the supported web handoff for invitations, with the old creator-password form removed. No physical-device or live-email acceptance is claimed.

The final complete backend suite passed 595 tests. Frontend lint retains the pre-existing 38 warnings with zero errors. These results do not replace real email/Firebase acceptance, cloud credential revocation from Phase 1, or later security roadmap phases.

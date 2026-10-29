# Phase 6: high-impact action confirmation

Implemented locally on 17 October 2026. Cloud identity settings and hosting were not changed.

## Protected actions

The existing five-minute recent-sign-in policy now covers administrator patient archival, patient account linking, patient identity merging, and doctor/administrator secretary invitation cancellation and resend. Resend is included because it can recover unfinished account preparation and replaces activation credentials. Initial invitation creation remains in the doctor's existing staff workflow. Existing administrator and financial confirmation boundaries remain enforced.

The server checks verified `auth_time` before entering the handler. Missing, boolean, string, floating-point, stale and excessively future timestamps cannot start these actions. The existing ten-second clock-skew allowance remains. Only roles already authorized for the action receive a confirmation challenge; confirming a password does not grant a new role. The refusal is `428 RECENT_AUTH_REQUIRED`, with the Phase 5 safe error envelope and support reference.

Sensitive transactions re-read the actor's authoritative profile before writes. A changed role, disabled or pending account, access revision change or revoked sign-in aborts the operation. Firestore observes that profile read in the transaction, so its concurrency/retry behavior protects the commit. Invitation services also reject a role change between privileged roles and retain their ownership/revision checks. External identity/mail operations retain their existing durable recovery states; a late access change never justifies automatically replaying an uncertain operation.

## Web and Android behavior

The web client preserves the original form and exact serialized command, asks for the same account's password, refreshes its token and retries the refused precondition once. Generated authentication headers are associated with their originating account in memory, and the client captures the sending account before transmission. This blocks both a switch after headers resolve and a delayed refusal under a replacement account, including a new sign-in with the same UID. A role refusal, repeated 428, timeout, connection loss or uncertain write is not an automatic retry condition.

Cancellation sends nothing further. Confirmation timeout clears the password and closes the expired challenge while preserving the underlying form. Pending confirmations are bound to the actual Firebase user object rather than only its UID.

Native staff invitation management already hands off to the configured secure web portal with a separate sign-in; it does not transfer bearer tokens in the URL. Native 428 errors direct the user to web confirmation. Administrator identity/archival actions are not exposed as native mutation endpoints. No native bypass or silent mutation retry was added.

## MFA operator review

Recent password confirmation is not MFA. Before requiring MFA for privileged staff, the identity operator must:

1. Check the actual Firebase project's supported identity features and approved factor options; do not enable an unsupported feature or assume enrollment from application code.
2. Identify the doctor and administrator accounts covered by the policy, assign an enrollment owner, and verify enrollment/sign-in using authorized test accounts before rollout.
3. Document identity verification for factor recovery/removal, who can authorize it, how it is audited, and how emergency access is protected. Test a lost-factor scenario without weakening ordinary access.
4. Retain operator acceptance evidence for enrollment, recovery and loss of a factor. No live account enrollment, factor removal or cloud policy change was performed in this implementation.

## Verification and operation

All 627 backend tests, 654 browser tests across 64 files, 41 real local Firestore emulator integration tests and 21 Android JVM tests passed. Android compilation, web production build and lint passed; lint retains the existing 38 warnings with no errors. Public-artifact and local known-credential-signature scans found no matches. Android route contracts, source-inventory freshness and whitespace checks passed. No Firestore rules or indexes were changed; no clinic data or live payment/identity services were used for testing.

Synthetic tests cover refusal before provider or database mutation, unchanged records on refusal, preserved Doctor invitation access, role/revision/revocation changes before transaction writes, the exact one-retry web flow, cancellation, timeout and account switching. A dedicated real-emulator transaction test verifies that authoritative profile changes prevent patient mutation. Native verification is compilation and JVM coverage, not device acceptance. Source changes invalidate previous frozen candidate evidence; Phase 10 still requires a new candidate and integrated acceptance.

Restart the backend and rebuild the web client. Rebuild Android when distributing the tested native version. Users may be asked to confirm their password after five minutes before these actions. If confirmation is cancelled or expires, keep the form open and deliberately retry the action when ready. Refresh records before repeating an action with an uncertain outcome.

Hosting remains deferred. MFA cloud configuration and independent acceptance remain operator responsibilities. These checks do not certify deployment or replace the integrated Phase 10 security review.

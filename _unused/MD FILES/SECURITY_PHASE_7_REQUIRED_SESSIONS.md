# Phase 7: required application sessions

Implemented locally on 17 October 2026. This changes the client/API contract. Hosting and cloud rule deployment were not performed.

## Server policy

Protected Flask endpoints require both a verified Firebase ID token and `X-Web-Session`. Header omission, an empty/malformed key, another account's key, missing/revoked records, expired leases, changed sign-in timestamps, changed roles/access revisions and sign-ins before the account's access-change floor fail closed. The API reads both the authoritative session record and current account permissions; a profile expiry entry alone is insufficient.

Session registration (`POST /api/v1/account/sessions`) is the sole exception among routes using ordinary API authentication. It still verifies the Firebase identity, live role, account activation, revocation and timestamp before its transactional registration. Profile reads and writes require an established session. Public health checks, signed payment webhooks and the private secretary activation proof retain their separate existing boundaries; they do not become unrestricted protected API access.

| Limit | Policy |
| --- | --- |
| Lease | 15 minutes after successful registration or renewal |
| Absolute sign-in lifetime | Eight hours from verified `auth_time`; renewal cannot extend it |
| New/recovered session | Verified sign-in within five minutes |
| Existing lease renewal | Same account, sign-in generation, role and access revision; lease must still be valid unless fresh authentication permits recovery |
| Active sessions | At most 20 per account |
| Clock skew | Existing ten-second future allowance |

New keys cannot turn an old sign-in into fresh authentication. An expired lease with an old token requires password confirmation. Ordinary ID-token refresh does not reset `auth_time`. A refreshed sign-in may upgrade a session generation but cannot downgrade it. Exact revoked sign-in timestamps remain blocked, including same-second attempts to replace a revoked session. A later verified sign-in is required. Administrator access changes also require a sign-in after the recorded change floor. Firebase's revoked-refresh-token checks remain enabled.

Only SHA-256 digests of canonical random UUID session keys are stored by the server. Raw session keys must never enter URLs, support reports or logs. Registration responses expose lease deadlines, not another credential.

## Client ordering and recovery

Web and Android now register before protected profile reads. The web stores the key in tab-scoped session storage and memory; it never places it in local storage or a URL. Headers remain bound to the originating account. Renewal runs while the web tab is visible and recent deliberate input has occurred. The browser's inactivity warning remains, but expiry opens a confirmation overlay instead of discarding the mounted workspace. Password confirmation creates a fresh session and preserves open inputs. The failed business action is not replayed; users refresh and deliberately continue. Responses from a replaced session cannot block the newly recovered session.

Phase 6 sensitive-action confirmation first renews the bound session generation after password confirmation, then performs its single permitted retry of the refused precondition. Timeouts, uncertain writes and arbitrary authentication failures do not enter that retry path. Web sign-out awaits a bounded server revocation attempt before clearing local credentials. An unconfirmed revocation is identified on the sign-in screen; local sign-out alone is not proof of remote revocation. A delayed sign-out response cannot clear a replacement account. Review active sessions from an authorized sign-in if remote revocation could not be confirmed.

Android encrypts its application session key using the same Android Keystore/AES-GCM boundary as its identity credentials. It renews a valid lease before an active API request when renewal is due. A refused renewal prevents the business request. Session failures do not trigger automatic token-refresh/replay or clear the open workspace. The native recovery banner offers a secure web handoff with separate sign-in while unsaved native inputs remain on screen. A new native sign-in or server change creates a new local generation. Retrofit services are fenced to the account/server generation and atomically captured origin that created them; old services cannot adopt replacement credentials.

The lease is an application credential lifetime, not proof of physical user presence. The absolute limit is enforced by the server regardless of client activity or clock settings. Native JVM verification does not replace device acceptance of Keystore, process recreation and UI handoff behavior.

## Direct Firestore boundary

The remaining patient appointment subscription now uses authenticated API reads, refresh-on-focus and bounded visible polling. Status-change notices are retained. The local Firestore rules deny all direct browser/native reads and writes, including own profiles and appointments, because rules cannot inspect the API's session header. Server Admin SDK operations continue through backend authorization. No broad token-only client exception remains in the local rules.

**The local rules file must be deployed to the intended Firebase project before this closes direct access in that project.** Existing deployed rules are not changed by editing the repository. Deployment is an explicit operator/release action and was not performed here. Until then, claims of mandatory sessions apply to the updated API and emulator-tested rules, not to unchanged cloud client rules.

## Coordinated upgrade and rollback

Update the backend, web and native clients together. Restart the backend, rebuild/refresh the web client and distribute the rebuilt Android client. Existing clients that omit the header cannot continue using protected APIs.

The first fresh registration atomically installs session policy version 1 and replaces obsolete profile lease entries. Legacy session records remain unavailable rather than being silently trusted; a full list of 20 obsolete slots cannot strand the account. Existing browser sessions may need a fresh sign-in. Native plaintext legacy session-key preferences are cleared and require sign-in again. No clinic records or cloud sessions were rewritten during implementation.

Keep the ordinary invitation and account recovery journals intact. Backups/restores must be accompanied by an operator-reviewed session invalidation procedure before traffic resumes, so restoring older revocation metadata cannot resurrect signed-out access. Rollback requires compatible clients and must retain revocation and permission checks; removing mandatory validation or reopening direct Firestore reads is not an acceptable availability workaround.

## Verification

Verification passed 637 backend tests, 664 browser tests across 65 files, 42 real local Firestore integration tests, 20 direct Firestore rules tests and 25 Android JVM tests. Native compilation and web lint/build passed; lint retains the existing 38 warnings with no errors. Public-artifact and local known-credential-signature scans found no matches. Android route contracts, inventory freshness and whitespace checks passed.

Coverage includes missing/empty/guessed/cross-account/revoked/expired headers, authoritative record checks, malformed and old authentication timestamps, bounded renewal and absolute expiry, same-second revocation, legacy-slot cutover, sensitive confirmation/session generation interaction, bootstrap ordering, retained forms, cancellation, late responses, unconfirmed logout, native renewal ordering and account/server fencing. Real emulator tests exercise transactional workflows and deny direct client access with current, changed and revoked identities.

Use the existing local backend, Vitest, lint/build and cached Android commands. `security-tests/run-phase7.mjs` runs the real Firestore workflow suite and direct rules tests serially against the explicitly configured allowlisted demo emulator. The normal configuration uses port 48089; this verification also supports the isolated allowlisted 38089 test port when that normal test port is occupied. Never aim synthetic-reset tests at clinic data.

External identity acceptance, cloud rule deployment, physical Android device acceptance and a new frozen integrated release candidate remain explicit operational/Phase 10 work. No live payment, hosting or secret configuration was changed.

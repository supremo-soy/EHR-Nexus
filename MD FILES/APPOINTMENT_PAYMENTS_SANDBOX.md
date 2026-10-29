# Appointment payments - sandbox phases 1-6

> Historical implementation evidence. For the current four-role scope, contracts, engine/payment limits, and release acceptance, see [QUALITY_CONTRACTS_AND_PERMISSIONS.md](QUALITY_CONTRACTS_AND_PERMISSIONS.md) and [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Historical test counts and pending items below are not current release status.

The supplied plan is preserved in [APPOINTMENT_PAYMENTS_SOURCE.md](APPOINTMENT_PAYMENTS_SOURCE.md). Phases 1-5 and phase 6's local validation tools are implemented for the web patient portal. Phase 6 provider-connected acceptance remains pending. No live payments, merchant account creation, real credentials, or external provider charges were performed. See [phase 6 checks, demo script and provider matrix](APPOINTMENT_PAYMENTS_DEMO.md).

## Current flow

Request with accepted fee quote ? clinic approval ? awaiting sandbox payment ? signed callback plus provider verification ? confirmed visit.

- `backend-api/config/payments.demo.json` defines the fixed per-service demo price, currency, wallet-first method order, payment window and draft cancellation/refund rules. Amounts are integer centavos. Existing price is PHP 500.00; it is not hardcoded in the request form.
- The authenticated estimate remains `GET /api/v1/payments/preview`. The review step creates a private, immutable 15-minute quote with `POST /api/v1/payments/quotes`. It is scoped to the authenticated owner, linked patient, doctor, canonical clinic-name hash and service.
- Patient booking requires `quoteId` and `acceptedPolicyVersion`. The quote is consumed once, atomically with the booking and scheduling locks. The accepted amount and policy snapshot survive later configuration changes. Missing, expired, reused, cross-account or mismatched quotes fail closed. Older clients must adopt this quote contract; they cannot create new unquoted patient requests.
- New quoted bookings have `paymentVersion=1`, separate `bookingStatus` and `paymentStatus`, and an initial review hold of at most 24 hours (also capped by visit start). Approval changes `status` to `awaiting_payment`, not `confirmed`, and starts the configured payment window, capped by visit start.
- Existing appointments without `paymentVersion=1` retain their behavior and receive no retroactive fee. Staff-created unquoted bookings and clinical follow-ups remain outside this patient-request payment flow.
- A patient can open **View payment**, see the accepted price and deadline, and continue to PayMongo hosted sandbox checkout. GCash and Maya are highlighted; test cards are secondary. No card or wallet credentials are collected by EHR Nexus.
- New quoted appointments cannot be used to start/sign a consultation while unpaid. Manual approval, client success redirects and secretary actions cannot declare payment paid.

## Configuration (backend only)

```dotenv
PAYMENTS_MODE=sandbox
PAYMENTS_SANDBOX_ENABLED=false
PAYMONGO_SECRET_KEY=
PAYMONGO_PUBLIC_KEY=
PAYMONGO_WEBHOOK_SECRET=
PAYMENTS_RETURN_ORIGIN=http://localhost:5173
```

The default is disabled and empty keys are expected. Put real **test** credentials into your backend environment, never source control or `VITE_*` variables. Set `PAYMENTS_SANDBOX_ENABLED=true` only after configuring the test webhook and return origin. The public key is optional for hosted checkout. `PAYMENTS_RETURN_ORIGIN` must be a plain HTTPS origin, or HTTP localhost/127.0.0.1 for local development. Live mode and live API keys are rejected at startup and before provider operations.

Register the provider webhook for `checkout_session.payment.paid` and `refund.succeeded` at:

`https://YOUR-TEST-TUNNEL/api/v1/payments/webhook`

For local development, configure your own HTTPS tunnel to the backend, then register its URL in the provider's **test-mode** dashboard and copy that endpoint's signing secret into `PAYMONGO_WEBHOOK_SECRET`. No tunnel was opened and no external webhook was registered by this implementation. Account access and payment-method availability depend on the provider's onboarding requirements.

Use simulated GCash/Maya authorization and provider-documented test cards only. **QR Ph remains excluded** because the provider warns that scanning a test QR code can still cause a real payment. Do not use a real wallet or banking app to test.

The standalone `backend-api/scripts/create_sandbox_checkout.py` is still available for a separate synthetic smoke test. It defaults to `--dry-run`; actual creation needs a shell test secret, `PAYMENTS_SANDBOX_SMOKE_ENABLED=true` and `--create`. It reads shell variables, not `.env` files, and does not create an appointment or ledger entry.

## Checkout and callback contracts

- `POST /api/v1/payments/checkout`: authenticated patient sends `{appointmentId, quoteId, idempotencyKey}` only. The server obtains amount/currency from the accepted quote, checks ownership, approval and deadline, and persists one attempt before external IO. It creates a v2 hosted session using a generic description and opaque reference. No patient name, clinical note, email or reason is sent. GCash (`gcash`), Maya (`paymaya`) and cards are the only requested methods; fee pass-through and provider email receipts are disabled.
- Repeated clicks, concurrent requests and new idempotency keys reuse the one saved session. Provider POSTs are never automatically repeated. An ambiguous response remains `unconfirmed`, preventing a duplicate payable session.
- `GET /api/v1/payments/appointments/{id}`: authenticated owner reads payment/booking state, accepted quote and readiness. The UI polls while the payment dialog is open. Browser return query parameters have no authority to confirm a visit.
- `POST /api/v1/payments/webhook`: verifies HMAC-SHA256 over the timestamp plus the exact raw body, uses the test signature, rejects stale timestamps and live events, and re-fetches the session with this merchant's test secret. It matches the attempt/session, test mode, source method, integer amount, currency and accepted quote before atomically writing the ledger and booking. No raw provider billing body is stored or logged.
- Event and payment IDs are deduplicated transactionally. A paid event arriving before checkout creation returns cannot be overwritten by the creation response. A delayed callback can confirm only a still-held booking whose provider payment time was within its deadline; late/closed reservations record paid funds as `payment_review`, never silently rebook a released time.
- `POST /api/v1/payments/reconcile`: administrator-only recovery for an ambiguous attempt. Supply `{appointmentId, sessionId}` after locating the opaque attempt reference in the provider dashboard. The server retrieves and matches the provider session before binding it. This endpoint does **not** mark money paid; a verified callback is still required. Use provider event redelivery if needed. There is no production activation switch in this release.

The request schema is also documented in `backend-api/config/payment-contract.schema.json`.

## Reservation expiry job

For a deployment restricted to the two payment worker indexes, use the repository root:

```powershell
.\firebase-login.cmd
$env:XDG_CONFIG_HOME = Join-Path (Get-Location) '.cache/firebase-auth'
$env:NO_UPDATE_NOTIFIER = 'true'
node security-tests/node_modules/firebase-tools/lib/bin/firebase.js deploy --only firestore:indexes --project ehr-nexus-14c3b --config firebase.payment-indexes.json --non-interactive
```

Use an account authorized to create Firestore indexes. The backend service credential does not have this permission in the current project. This partial configuration contains only `appointments(status,expiryCheckAt)` and `appointment_refunds(state,nextPollAt)`, and no rules changes. Keep `--non-interactive` and do not add `--force`: existing indexes omitted from this partial file must be retained. Wait until both indexes are Enabled in the Firebase console. A running worker retries automatically; restart it once to load updated stage-specific diagnostic messages after a code change. The backend credential was denied index creation. After the authorized workspace-local CLI login, the two indexes were deployed to `ehr-nexus-14c3b` on October 16, 2026. Both indexes reached READY, and all five expiry/refund query variants passed read-only verification with the backend credential. No other indexes or rules were changed. Verification output is in `.cache/payment-worker-query-verification.log`.

Deploy the new `appointments(status, expiryCheckAt)` composite index from `firestore.indexes.json`, and run the existing `backend-api/worker.py` with the same sandbox configuration as the API. Its bounded expiry job runs approximately every 30 seconds between queue jobs; a long document/calculation job can delay that scan.

An overdue reservation with no checkout is expired and its scheduling lock released. With a hosted session, the worker checks and explicitly expires that session before releasing the slot. A processing/paid provider attempt, network ambiguity or unknown session ID keeps the slot held for reconciliation. Retry timestamps prevent these exceptions from starving other overdue reservations. Already-paid and legacy bookings are not expired by this job. Deadlines are enforced at checkout even if the worker is temporarily unavailable.

If a checkout creation response was lost, an administrator can bind the provider-found session through the reconciliation endpoint. If no session can be identified, resolve the provider ambiguity before releasing the hold; never assume that no funds exist. Paid financial changes now use the separate phase 5 secretary endpoints described below; ordinary booking updates still cannot bypass those controls.

## Phase 5: patient history and secretary operations

Patients can reopen **View payment** on current or historical quoted bookings to see verified payment references, provider refund references and pending/sent/failed states. A still-payable saved checkout has **Resume sandbox checkout**; closing the page never creates a second session. A reschedule with extra payment requires the patient to accept the saved updated policy before checkout. A provider refund marked succeeded is labelled **Refund sent**, not received: wallet/card posting time varies.

The secretary portal now includes **Payments & Refunds**, with 25-record cursor pages, page-scoped search/status filters, explicit loading/error recovery and individual payment records. Doctor screens do not gain a finance worklist. All financial operations require Secretary or Administrator authorization; patient payment history requires ownership.

- `GET /payments/worklist?cursor=...` returns a bounded page, `hasMore` and `nextCursor`; displayed counts and filters apply to that page. Rows include verified net paid, amount due and pending refund totals.
- `GET /payments/appointments/{id}/refund-preview?kind=patient_cancellation|clinic_cancellation` calculates the exact refund against remaining verified funds and the saved policy. Patient cancellation requires the saved notice period (demo: three days) and refunds the saved percentage (demo: 50%); clinic cancellation returns 100% of remaining verified credit. Completed and already-cancelled visits are ineligible for another cancellation. A reason and a second review confirmation are required in the UI.
- `POST /payments/refunds` accepts `{appointmentId, kind, expectedRevision, expectedRefundMinor, reason, idempotencyKey}`. The server checks the exact amount/revision, closes an unpaid surcharge checkout at the provider first, and atomically cancels/releases the visit with ledger reservations and a durable refund command. A cancellation has one deterministic operation even if different keys are submitted. The provider POST runs after commit with an opaque stable idempotency key. An in-progress/unknown checkout blocks cancellation until reconciled.
- Refunds move through queued/creating/unconfirmed/pending/processing/succeeded/failed. Only a matched authenticated provider response, retrieval, or signed event plus retrieval can settle the ledger. The amount/currency/payment ID/test mode/opaque command note must match. Refund amounts are reserved until terminal confirmation, and total refunds cannot exceed verified payments. Same-day Maya partial refunds queue until the following Manila midnight; PHP 1 is the provider minimum refund. Tiny split balances requiring a sub-minimum refund fail closed for administrator review.
- `POST /payments/refunds/{id}/refresh` optionally accepts `{providerRefundId}`. Use this for an ambiguous creation after locating the matching refund in the provider test dashboard; the app never blindly submits another POST. A crashed creating request also stays visible for this recovery. `POST /payments/refunds/{id}/retry` creates a new reserved command only after fresh provider proof that the prior refund failed, and a separate UI confirmation. Failed refunds block other financial changes until resolved.
- `POST /payments/appointments/{id}/reschedule-quote` accepts `{date,time}` for the same doctor/service, returning a saved 15-minute quote. It shows the new fee, existing verified credit, extra charge and refund. `POST /payments/reschedules` accepts `{quoteId,idempotencyKey,reason,patientConsentConfirmed:true}`. The secretary attests that the patient agreed to the new date and financial change. The transaction rechecks availability, notice, expiry, revision and balance, consumes the quote once, moves scheduling locks and saves immutable before/after financial history.
- An equal-fee change requires no charge. A lower fee creates a difference refund. A higher fee creates a new awaiting-payment reservation charging only the difference, with patient policy acceptance before checkout. If the difference is below the PHP 20 checkout minimum, both review screens explicitly disclose a replacement full-fee payment followed by refund of the old credit only after the new payment is verified. The worker submits that refund. These replacement amounts are never hidden or silently waived.
- If a surcharge reservation expires, its slot is released only after safe checkout expiry; the old verified credit remains in the ledger for secretary review/cancellation. Paid changes are secretary-managed; patients contact the clinic to arrange them.

Private collections: `appointment_refunds`, `appointment_financial_changes`, `appointment_change_quotes`, alongside the existing payment ledger/attempts. Browser Firestore rules deny direct access; backend role checks apply. Billing reasons and internal provider URLs are excluded from patient status. No clinical details are sent in refund requests.

Deploy the new `appointment_refunds(state,nextPollAt)` composite index. The existing worker polls due queued/pending/processing refunds approximately every 30 seconds between other jobs, alongside reservation expiry. A delayed document job can delay polling; unknown creation outcomes need manual reconciliation rather than blind retries. The two payment worker indexes were deployed during the October 16, 2026 worker fix; the worker process and other remote configuration were not changed.

## Validation and remaining deployment work

Tests cover immutable quote acceptance, expiry/reuse rejection, ownership, approval gating, legacy preservation, session reuse, uncertain creation, signature tampering/staleness, provider mismatches, duplicate/early/late callbacks, cancellation/rescheduling guards, expiry behavior and frontend states. Firestore emulator tests exercise actual concurrent quote consumption and duplicate callbacks. UI previews use synthetic data and mocked provider calls.

Phase 5 validation included focused backend/frontend checks, actual Firestore emulator concurrency checks, and desktop/mobile previews with synthetic records. Phase 6 adds the repeatable `backend-api/scripts/run_payment_checks.py` runner, failure/abandonment/delayed-event and refund-callback acceptance checks, plus a report that cannot confuse local mocks with provider validation. Current results are recorded in `.cache/payment-phase6/report.json`; the [demo guide](APPOINTMENT_PAYMENTS_DEMO.md) explains the four-stage local gate and remaining provider matrix. No real provider session, simulated wallet authorization or provider refund was run because test credentials were not supplied. Before demoing against PayMongo, configure its test credentials and signed webhook, deploy the indexes, run the worker, and record the provider's success/failure simulations. The subsequent worker fix deployed only the two payment worker indexes; no application or payment provider configuration was deployed.

Production collection still requires a separate implementation/review, clinic merchant agreement and activation, finalized fees/refund policy, business/bank onboarding, and an explicitly authorized live test. Adding live keys alone cannot activate it.

## Official provider references

- [Hosted checkout v2](https://docs.paymongo.com/docs/payment-channels-hosted-checkout)
- [Webhook signature setup](https://docs.paymongo.com/docs/developer-tools-webhook-setup-management)
- [Session lifecycle and safe expiry](https://docs.paymongo.com/docs/payment-channels-key-concepts)
- [Retrieve session](https://docs.paymongo.com/reference/retrieve-a-checkout) and [expire session](https://docs.paymongo.com/reference/expire-a-checkout-session)
- [Test-mode payment instructions and QR Ph warning](https://docs.paymongo.com/docs/payment-acceptance-testing)

- [Refund creation and Maya timing rules](https://docs.paymongo.com/docs/payment-acceptance-refunds)
- [Refund resource and terminal status meanings](https://docs.paymongo.com/reference/refund-resource)
- [Provider idempotency keys](https://docs.paymongo.com/reference/idempotent-requests)

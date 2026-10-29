# Phase 6: payment testing and demo readiness

Implemented: lifecycle acceptance tests, an isolated local test runner, a readiness report, and the demo/provider test procedures below. No external provider transaction or webhook configuration was performed by this implementation. Live collection stays disabled.

## Repeatable local checks

From the repository root in PowerShell, with backend dependencies, frontend/security-test Node dependencies and Java installed:

```powershell
& .\backend-api\venv\Scripts\python.exe .\backend-api\scripts\run_payment_checks.py --with-emulator --build
```

On Linux/macOS use the backend virtualenv's Python instead. Run `npm ci` in `frontend-web` and `security-tests` and install the backend locked requirements before running the gate in a new checkout. The runner executes stages serially with bounded Node memory. It uses the same fixed synthetic payment suites on each run, not the application's live API or merchant credentials.

- **Backend:** accepted quotes, authorization, approval gating, successful GCash/Maya/card records, failed/abandoned/duplicate/delayed payments, expiry, late funds, full/partial refunds, reconciliation, paid rescheduling, signature rejection, and callbacks before browser return or provider response.
- **Frontend:** patient request/checkout/history, wallet emphasis, fee acceptance, secretary refunds/rescheduling, uncertain-response recovery, and authenticated API commands.
- **Firestore:** five actual emulator cases for concurrent quote consumption, reservation expiry, checkout/callback deduplication, refund reservations/settlement, and paid reschedule deduplication. Only the isolated `demo-ehr-nexus` project is reset. The runner selects an available dedicated port (28089, 38089 or 48089); it fails rather than stopping another service if all are occupied. Payment appointment fixtures use future dates so the gate does not age out.
- **Build:** frontend production compilation. It uses a synthetic environment and is not a deployment artifact for the clinic.

Results and synthetic logs are written to `.cache/payment-phase6/`. `report.json` records each stage, exit code and test count. A stage that exits without executing tests cannot pass. Omitted stages remain `not_run`; `automatedChecksPassed` requires all four stages. The default command without flags runs backend/UI only. Every run starts a fresh partial report, so a previous successful run cannot masquerade as the current run.

The runner removes inherited payment/provider/frontend and Firebase credential configuration from child processes. The test fixtures supply synthetic test values and mocked provider resources. It never creates a checkout/refund at PayMongo. Do not upload logs from a different, real-data environment as synthetic evidence.

**A passing local report is not proof of provider integration.** `providerValidation` stays `not_run`, `demoReady` stays false and `livePaymentsEnabled` stays false. Complete the external matrix and record its evidence separately before claiming a provider-connected demo is ready. This is a manual acceptance decision, not an activation switch.

## Configuration check after test keys are available

An optional check reads the current shell environment only, without opening `.env` files, printing secrets, calling the API or contacting PayMongo:

```powershell
& .\backend-api\venv\Scripts\python.exe .\backend-api\scripts\run_payment_checks.py --preflight
```

Exit 0 means configuration flags are syntactically complete, not that the merchant account, webhook, worker or payment methods work. Exit 2 means incomplete/unsafe configuration. The backend may use its own `.env`; the shell check intentionally does not load it. Configure test credentials privately using the existing backend setup in [APPOINTMENT_PAYMENTS_SANDBOX.md](APPOINTMENT_PAYMENTS_SANDBOX.md).

Before external testing:

1. Use an isolated development/sandbox application, synthetic patient linked to a test patient account, a secretary account and a doctor with available clinic slots. Keep genuine patient documents and clinical information out of this exercise.
2. Configure only test keys, sandbox mode, enabled sandbox checkout, the test endpoint's webhook secret, and the frontend return origin. No `VITE_*` secret. The server rejects live mode/live keys.
3. Register `checkout_session.payment.paid` and `refund.succeeded` for the existing HTTPS `/api/v1/payments/webhook` endpoint. Verify delivery in the provider's test dashboard, without exposing payloads or credentials in screenshots.
4. Deploy the documented Firestore indexes in the isolated environment and run the API, web app and worker with matching sandbox configuration. Check worker health; queued refunds/expiry cannot be demonstrated reliably with a stopped worker.
5. Use simulated wallet authorization and official test card values only. QR Ph is excluded from the app and must not be used in this demo. Follow [PayMongo testing instructions](https://docs.paymongo.com/docs/payment-acceptance-testing), including the warning that test QR Ph can still move real funds. Never open a real wallet to authorize this exercise.

## Short presenter script

1. **Patient:** request an appointment at least seven days ahead. Choose clinic, doctor and an available time; review the demo price and policy, accept and submit. Show the pending clinic review state; payment is not yet available.
2. **Secretary:** approve the request. Show `Awaiting payment`, not confirmed. Open **Payments & Refunds** to show the unpaid record.
3. **Patient:** open **View payment**. Show accepted fee, deadline and prominent GCash/Maya choices. Continue to hosted test checkout and select the provider's simulated success action. A presenter/operator completes provider interaction; do not use a real wallet or card.
4. **Confirmation:** return to the portal or reopen it. Wait for the signed callback and provider verification. Show a confirmed appointment and one verified payment reference. Returning before the callback must remain unpaid/unconfirmed; browser query parameters are not evidence.
5. **Recovery:** close/reopen a separate unpaid checkout and use **Resume sandbox checkout**. It must reuse the existing session. After successful payment, duplicate event delivery must still leave one ledger payment.
6. **Secretary refund:** on the paid appointment choose **Cancel & refund**, enter a short synthetic billing reason, review the saved demo percentage and exact amount, then explicitly confirm. Show queued/pending/refund-sent progression and the matching patient refund history. A clinic cancellation is a separate full-credit case on a different booking.
7. **Paid change:** on another paid booking, choose **Reschedule paid visit**. Show available times and reviewed credit/charge/refund. Equal fees retain credit; higher fees collect the difference; lower fees request a refund. If a small difference requires replacement payment, disclose the full new charge and old-credit refund before agreeing. Do not alter actual ledger data to manufacture a demonstration.

For a same-day Maya partial refund, demonstrate its queued state, then verify dispatch after the next Manila midnight. Do not promise instant refunds or silently change the selected method to make the demo look successful. See [PayMongo refund restrictions](https://docs.paymongo.com/docs/payment-acceptance-refunds).

## Provider acceptance matrix (all external results initially NOT RUN)

Use fresh synthetic bookings per independent financial case. Compare appointment state, provider test dashboard and ledger references; do not mark a case passed from the checkout return page alone.

| Case | Action | Required result |
| --- | --- | --- |
| GCash success | Simulated wallet success | One paid provider reference; one app ledger payment; booking confirmed |
| Maya success | Simulated wallet success | Same checks; actual supported method recorded |
| Card success | Official test card success | Same checks; no card details stored by the app |
| Decline/failure | Test failure action or documented decline card | No verified money/confirmation; safe existing-checkout recovery |
| Abandonment | Close hosted checkout before completion | No money; resume same session while payable; expire it before releasing the slot |
| Expiry | Let an isolated quoted reservation reach its deadline with worker running | Payment becomes unavailable; slot releases only after provider expiry is certain |
| Duplicate delivery | Redeliver an authentic test event through the dashboard if supported | No second ledger entry, refund settlement or booking change |
| Callback before return | Complete simulation, remain on provider page until delivery | Reopening the portal already shows verified state |
| Return before callback | Delay delivery in the isolated test setup, then restore/redeliver | Unconfirmed until signed event plus provider proof; then correct final state |
| Delayed on-time payment | Deliver the authentic event late while the reservation remains held | Verify original provider payment time and safe confirmation |
| Funds after released reservation | Exercise only in an isolated test fixture | Funds recorded for review; an occupied/released slot is never reclaimed |
| Invalid signature | Send a synthetic unsigned/incorrectly signed event, never a real captured body | HTTP 401; no provider lookup or ledger change; no secret/body in logs |
| Partial refund | Eligible patient cancellation under saved demo policy | Correct reserved percentage, then provider-confirmed refund; no repeat POST |
| Full refund | Clinic cancellation on another booking | Remaining verified amount reserved and refunded once |
| Maya partial deferral | Same-day partial refund | Queued until next Manila midnight, then provider result verified |
| Lost refund response | Controlled failure in isolated sandbox | Needs reconciliation; matching provider ID safely binds; no blind new refund |
| Paid reschedule | Equal, higher and lower demo fees in isolated fixtures | Correct credit, extra payment/refund, policy acceptance and scheduling locks |

For time-sensitive or fault-injection cases that the provider cannot reproduce, keep the external result **blocked/not reproducible** with a reason and retain the corresponding automated test evidence. Do not fabricate provider events, edit production data or disable signature verification to obtain a pass. The local fixture suite covers these controlled cases; provider-specific gaps remain explicitly recorded.

## Evidence record and demo decision

For each matrix row record: case name, test date/time (Asia/Manila), tester, synthetic appointment ID, opaque session/payment/refund/event references as applicable, starting and final state, expected and actual amounts in centavos, observed result (`not_run`, `passed`, `failed`, `blocked`), and a short redacted evidence location. Keep credentials, signature headers, personal information, wallet/card details and complete provider payloads out of the evidence. Refund submission is not evidence that a wallet/bank received money.

Record the local report path and revision under review, worker/index readiness, unresolved cases and the reviewer/date of the acceptance decision. Any failure must be fixed and the affected checks rerun. If a wallet is unavailable for the test merchant, document it as blocked rather than implying it was verified. The connected demo remains pending until this review is complete.

This release never enables live money. Merchant agreements, activation, finalized policies and an explicitly authorized live test remain a separate project. Provider testing guidance was checked on October 16, 2026: [lifecycle and webhook testing](https://docs.paymongo.com/docs/developer-tools-testing).

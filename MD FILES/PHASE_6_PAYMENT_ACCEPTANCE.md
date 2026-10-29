# Phase 6 payment recovery and release acceptance

Phase 6 adds recovery and accounting visibility to the existing PayMongo sandbox flow. Patients request a visit, the clinic approves it for payment, and the patient uses hosted checkout with GCash, Maya or cards. Only a signed notification plus merchant retrieval, or authenticated merchant-resource reconciliation, can create a verified payment. Returning from checkout does not confirm payment. Live collection remains disabled.

## Delivered safeguards

Saved checkout sessions are polled by the payment worker. A verified payment whose notification was missed is applied through the same quote, amount, currency, mode, session and booking checks used by callbacks. Repeated polling and delayed callbacks share the payment ledger's deduplication boundary. Unknown session creation remains held for administrator recovery; it never triggers a second checkout POST. Existing attempts without the new `nextCheckAt` field are included by the daily scan; no destructive backfill is required.

Administrator navigation now includes Payments. Open a payment record and choose **Verify with PayMongo** to retrieve its saved checkout. If its ID was lost, supply the matching `cs_` reference from PayMongo; the server checks the reservation reference before binding it. The administrator must have signed in or confirmed their password within five minutes. Secretaries can view the reconciliation report and manage their existing refund responsibilities; they cannot invoke administrator checkout recovery.

Refund creation now saves the provider refund ID before applying its ledger outcome. If the ledger step fails, subsequent checks retrieve that refund instead of submitting another one. Polling includes creating/unconfirmed commands with saved IDs. Classic refund notifications and `refund.succeeded` are supported; notification fields alone never establish the outcome. Unknown IDs remain visibly unresolved. Existing Maya partial-refund deferral and accepted cancellation/reschedule policy checks remain enforced.

## Daily reconciliation and assigned exceptions

The payment worker scans payment-version bookings in small pages once per Asia/Manila calendar day. The cursor, counts and completion state live in `operations/payment_reconciliation`; a five-minute lease prevents replicas from advancing the same checkpoint. An interrupted scan resumes after lease expiry. Completed daily summaries are retained in `payment_reconciliation_runs` rather than overwritten by tomorrow's checkpoint. Each stage has its own error handling, so a reconciliation failure does not suppress refund processing or reservation expiry. New checkout polling continues separately after the day's scan finishes. Provider calls have bounded timeouts; budgets are checked before further resources, not by cancelling an in-flight HTTP request.

Both payment screens show scan progress and up to 50 open exceptions. A completed scan can still have errors and open exceptions. The display never treats scan completion as settlement approval.

| Exception | Responsible role | Required action |
| --- | --- | --- |
| Unknown checkout / unmatched payment | Administrator | Find the merchant session and verify its saved reservation reference; never create a replacement to hide uncertainty. |
| Provider check failed or differs | Administrator | Check provider availability, mode, IDs and accepted amount. Retry verified retrieval after investigating. |
| Paid visit needs review | Secretary, administrator escalation | Review late/closed/expired visit context with the doctor; do not automatically reconfirm an unavailable slot. |
| Stuck or failed refund | Secretary | Retrieve the saved refund; retry only a provider-confirmed failed command. Escalate unknown IDs. |
| Merchant fee review / fee difference | Secretary, accounting owner | Compare provider-reported fee/net fields with the approved merchant contract. An absent approved fee expectation stays unresolved. |
| Refund created outside the system | Secretary, administrator escalation | Match dashboard activity to the ledger; no automatic adoption of an unrecognized external refund. |

Provider fee/net fields and payout references are stored separately from gross patient payment. Missing values are unknown, not zero. No merchant fee schedule, accounting approval or bank receipt is invented: `bankSettlementVerified` remains false. Payout/bank statement ingestion and governed fee-expectation approval remain separate acceptance work before real collection.

## Hosted sandbox configuration

Use the existing backend variables for local development. Hosted sandbox startup requires exact HTTPS `PAYMENTS_RETURN_ORIGIN` and `PAYMENTS_WEBHOOK_ORIGIN`. The webhook endpoint is the API origin followed by `/api/v1/payments/webhook`. Test and live endpoints/secrets are separate in PayMongo's [webhook environment contract](https://docs.paymongo.com/docs/developer-tools-webhooks-key-concepts).

Secrets can be mounted through `PAYMONGO_SECRET_KEY_FILE` and `PAYMONGO_WEBHOOK_SECRET_FILE`; configure either a file or its matching inline value. Prefix/mode validation also applies to file contents. The optional `compose.payments-sandbox.yml` overlay mounts separate sandbox secrets for the API and payment worker, while base Compose keeps payment collection off. Keep secret files outside the checkout. Production images now include the required payment configuration folder.

Webhook rotation supports an optional previous test webhook secret through `PAYMONGO_WEBHOOK_SECRET_PREVIOUS` or its `_FILE` variant. `PAYMONGO_WEBHOOK_SECRET_PREVIOUS_UNTIL` must be an explicit future instant no more than 24 hours away. Expired or longer overlaps do not authorize the old secret. Rotate in a staged window, test the new signature, then remove the old file/configuration. This follows PayMongo's [raw-body HMAC contract](https://docs.paymongo.com/docs/developer-tools-webhook-setup-management); it does not register or rotate a provider webhook for you.

Deploy the additive `appointment_payment_attempts state+nextCheckAt` index in the reviewed target before enabling the new worker stage. The definition is in `firestore.indexes.json` and the index-only `backend-api/config/payment-worker.indexes.json`. Existing indexes must be preserved. No index deployment, user-service restart or live configuration change was performed in this implementation.

## Provider acceptance and live release

`backend-api/config/payments.release.json` starts with every approval and provider scenario unverified. Record an actual provider-sandbox result for each enabled method: success, decline, abandonment, authentication, delayed/duplicate/out-of-order callback, invalid signature, expired reservation, return before callback, restart/resume, lost response, full/partial refund, refund failure/retry, changed-price reschedule, late payment, clinic cancellation and settlement. If a scenario cannot be exercised by the provider, record the limitation and an independently reviewed alternative; do not label a local mock as provider acceptance.

PayMongo documents Maya's same-day full-refund limitation and next-day partial-refund availability in its [refund guide](https://docs.paymongo.com/docs/payment-acceptance-refunds). Record the merchant-specific enabled methods and refund behavior rather than assuming every dashboard simulation proves those methods. E-wallets remain presented first; payment notification speed does not establish bank payout speed.

Each acceptance/approval entry needs `status: passed`, `reviewer`, `checkedAt`, `environment: provider_sandbox` for method scenarios, and an `evidenceFile` relative to the manifest folder with its exact SHA-256. Keep evidence redacted, under `backend-api/config/payment-evidence/` and under 1 MiB per file. That evidence folder is excluded from the Docker build context; the runtime image copies only the demo policy JSON. An unsupported scenario needs evidence of its reviewed alternative. The offline checker validates evidence presence/hashes and reports missing gates without loading credentials:

```powershell
backend-api/venv/Scripts/python.exe backend-api/scripts/check_payment_release.py
```

The initial nonzero result is expected: acceptance is incomplete. Passing this evidence check still cannot enable collection. The sandbox runtime rejects `PAYMENTS_MODE=live` and live keys. A separate reviewed live adapter/policy, isolated live resources, HTTPS/provider scope checks and secret rotation/rollback acceptance remain required. After explicit clinic-owner authorization, a controlled live transaction/refund and bank settlement check must precede final rollout approval. No real-money operation is part of automated verification.

## Verification and rollback

Current local results are recorded in [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Unit/endpoint tests cover missed callbacks, late payment, wrong mode/reference/amount, duplicate delivery, unknown sessions, role denial, webhook rotation, secret files and release gating. Real Firestore tests cover checkpoint/resume/lease exclusion and the indexed checkout poll; browser acceptance covers administrator recovery with a deliberately undelivered simulated callback. All provider transport in these automated suites is simulated.

Final local checks passed 498 backend tests, 617 frontend tests across 59 files, 36 real Firestore workflows, 18 authorization-rule cases and nine connected browser journeys. Two focused Firestore cases rechecked the final daily-summary persistence change; the 18 rule cases also passed again. Lint passed its existing ceiling with zero errors and 38 warnings; production size budgets passed. The UI rerun passed nine cases without retries and recorded 71 accessibility audits with zero findings. These suites overlap and must not be summed as coverage. Hosted CI, deployed security/content-policy behavior, physical devices and real provider acceptance remain separate.

Rollback stops the new worker stages and returns the admin UI/API together to the reviewed previous release. Preserve saved session/refund IDs, payment/event/refund history, exception evidence and scan checkpoints. Revert schema consumers without deleting these records. Keep ambiguous attempts held; never manually mark payment paid or create a duplicate payable attempt as a rollback shortcut.

Full Phase 6 exit acceptance remains open for the provider-connected matrix, merchant/policy/refund/receipt/accounting approvals, actual payout/statement matching, separate live implementation and the explicitly authorized controlled live test. The new local safeguards do not establish live readiness or a 9/10 rating.

# EHR Nexus: Appointment Payments Implementation Plan (Stage 1: Sandbox Only)

**Scope:** Build and test the full payment flow using provider test mode. No real money moves, no merchant contract, no live keys. Going live is a separate Stage 2 (see the end).

**Recommended flow**

Request -> Clinic approval -> Patient pays -> Payment verified -> Appointment confirmed

Requiring approval before payment reduces refunds for requests the clinic cannot accommodate.

**Sandbox rules (apply to every phase)**

- Use test API keys only. Keep them in environment variables, never in the repo.
- Add a `PAYMENTS_MODE=sandbox` setting. The backend must refuse to start if it detects a live key while in sandbox mode.
- Show a visible "Test mode: no real charges" banner on checkout screens.
- Use only provider-supplied test cards and simulated GCash/Maya payments. Never enter real card or wallet details.

---

## Phase 1: Payment rules and provider (sandbox setup)

- Choose one hosted checkout provider and create a developer/test account (Xendit, PayMongo, or Maya; all offer test mode without activation). Compare docs and test tools, then commit to one.
  - [Xendit documentation](https://docs.xendit.co/docs/available-payment-methods)
  - [Maya documentation](https://developers.maya.ph/reference/about-maya-checkout)
- Define draft rules in a config file, labeled as demo policy: consultation price, whether it varies by doctor/service, payment deadline, cancellation/refund rules.
- Merchant account, bank settlement, and business documents are not needed in this stage.
- Deliverable: test keys working, one test checkout created from a script.

## Phase 2: Upgrade the request UI

- Clearer sections for visit details and review, selectable time buttons, inline validation, pinned actions.
- Show a server-provided fee (not a hard-coded value) and explain when payment becomes due.
- Add clear states: Under review, Awaiting payment, Confirmed.
- Add the test-mode banner on payment screens.

## Phase 3: Pricing and reservation backend

- Replace the hard-coded P500 fee with configurable pricing.
- Store amounts as integer centavos and preserve the accepted price quote on each request.
- Separate booking status from payment status.
- Add reservation deadlines so unpaid requests cannot block slots indefinitely (expiry job).
- Existing appointments must not receive retroactive charges.

## Phase 4: Sandbox card and e-wallet checkout

- Create checkout sessions on the backend using test keys.
- Patients pay on the provider's hosted page using test cards and simulated GCash/Maya.
- Verify payment only through authenticated provider callbacks (webhooks). Returning to a success page must never mark an appointment paid.
- Handle retries and duplicate callbacks idempotently (no duplicate state changes).
- To receive webhooks on your dev machine, use a tunnel (for example ngrok or cloudflared) or the provider's dashboard tools to send test events.

## Phase 5: Patient and secretary payment tools

- Patients: payment status, payment reference, and safe checkout recovery if they close the page.
- Secretary: a payment/refund worklist. Keep the doctor's clinical screens focused on clinical work.
- Implement refunds and paid rescheduling in sandbox using the draft rules, including any price difference.
- The existing three-day cancellation and 50% refund wording stays as demo policy only and is reviewed before any real-money use.

## Phase 6: Testing and demo readiness

Test in sandbox:

- Successful, failed, abandoned, duplicated, and delayed payments
- Expired reservations
- Full and partial refunds
- Webhook with invalid signature (must be rejected)
- Webhook arriving before the user returns to the app, and after

Deliverables: automated tests for the above, plus a short demo script showing request -> approval -> payment -> confirmation -> refund.

---

## Stage 2 (not in scope now): Going live

Do these only if a real clinic will collect real payments:

- The clinic, not you personally, is the merchant: their business registration (DTI/SEC), BIR registration, valid ID of the signatory, and a bank account in the business's name.
- Complete the provider's merchant activation and accept their standard terms (fees and settlement timing).
- Review the Data Privacy Act (RA 10173) obligations for health and payment data before real patient data is used.
- Finalize the real cancellation/refund policy with the clinic.
- Run an explicitly authorized live payment and refund test before enabling collections broadly.

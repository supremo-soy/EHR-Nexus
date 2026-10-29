# Appointment request UI and consultation payments — implementation plan

Status: original proposal retained for reference. The supplied six-phase plan is preserved in `APPOINTMENT_PAYMENTS_SOURCE.md`; sandbox phases 1-5 and phase 6's local tests/readiness tools are now implemented. Provider-connected phase 6 acceptance is still pending. See `APPOINTMENT_PAYMENTS_SANDBOX.md` and `APPOINTMENT_PAYMENTS_DEMO.md` for current behavior, validation and remaining provider setup. The inventory below describes the application before this implementation.

## Current implementation

- `frontend-web/src/pages/patient/PatientAppointments.jsx` contains the request, rescheduling, cancellation, and terms dialogs. The consultation fee is a hard-coded ₱500.00 display. Submission creates a pending appointment, with no checkout session or payment record.
- Clinic selection filters doctors by affiliation/name; the appointment write does not persist a canonical clinic/service selection. Production pricing needs stable clinic/service references rather than a display name.
- Appointment approval currently changes the booking directly to confirmed. Pending appointments also occupy slots without a payment deadline.
- Existing terms show a three-day cancellation restriction, a 50% refund, and forfeiture for no-shows. These are existing UI text, not an implemented refund system or a newly approved policy.
- No payment gateway adapter, fee configuration, payment ledger, webhook processor, or refund workflow was found in the inspected web/backend code.
- Existing transactional doctor/day scheduling locks, authentication, notifications, and revisions provide useful foundations. The existing AI calculation queue explicitly permits side-effect-free jobs; payment side effects need their own outbox/recovery design.

## Proposed patient journey

Recommended baseline: request first, clinic approval next, payment before final booking confirmation. This avoids charging patients while the clinic is still deciding whether it can accommodate the request.

```mermaid
flowchart TD
  A[Choose clinic, doctor and preferred time] --> B[Review fee estimate and submit request]
  B --> C{Clinic approves and reserves the slot?}
  C -->|No| D[Request declined or alternate time offered]
  C -->|Yes| E[Patient receives a payment deadline]
  E --> F[Review final quote and open hosted checkout]
  F --> G{Provider confirms payment?}
  G -->|Yes, reservation still valid| H[Appointment confirmed and payment recorded]
  G -->|Failed or abandoned| I[Retry safely before the deadline]
  I --> F
  G -->|Reservation expired or booking cancelled| J[Record payment and resolve refund; do not double-book]
```

The approval deadline, payment deadline, and checkout expiry are separate concepts. Their durations must be clinic-configurable and appropriate for how quickly patients can respond. A payment retry must not indefinitely extend a reservation.

## Phase 1 — Confirm policies, gateway and ownership

Deliverables:

- Confirm that PHP is the transaction currency, whether the amount is fixed or varies by clinic/doctor/service, and whether ₱500 is the actual intended fee.
- Decide who legally receives the funds: one clinic-owned merchant account initially, or separate doctor/clinic merchants. Prefer one merchant account for the first release if that matches the actual business; splitting payouts is a separate scope.
- Select one gateway with hosted checkout, enabled card acceptance, and the required wallets, initially GCash and Maya if those are the intended wallets. Verify merchant eligibility, channel activation, refunds, settlement reporting, costs, and test coverage before choosing.
- Approve cancellation, rescheduling, clinic-cancelled appointments, no-show, refund, and unpaid-expiry policies. Do not treat the existing 50%/three-day copy as automatically approved for real-money use.
- Assign responsibilities: doctor/owner manages prices and policy; secretary reviews requests, tracks payment exceptions, and handles permitted refund requests; patient completes payment. Online payment success cannot be manually invented by staff.

Exit condition: a reviewed payment policy and selected provider, with explicit required payment methods and merchant account ownership. Sandbox implementation can proceed before production activation; live collections require merchant onboarding and explicit go-live approval.

## Phase 2 — Redesign the appointment request UI

Deliverables:

- Extract a focused request form from the large patient appointments page. Keep the dialog compact and mobile friendly, with pinned primary actions.
- Organize the flow into **Visit details → Review request**. Show the clinic, clinician/specialty, date, selectable available-time buttons, and optional reason. All scheduling labels remain Asia/Manila.
- Add loading, error/retry, unavailable-day, empty-slot, stale-selection, and fee-unavailable states. Changing clinic, doctor, date, service, or duration invalidates the affected slot and fee quote.
- Display a server-provided fee estimate and a clear statement that payment is requested after clinic approval. No enabled Pay button or unsupported payment-method logo before checkout is configured.
- Show a final review summary, an accessible versioned policy acceptance, and a precise Submit appointment request action. Do not label the request confirmed or paid.
- Add patient appointment states/actions for Under review, Awaiting payment, Confirmed, Expired, and Declined; payment outcomes remain separately visible.
- Clarify the existing `Online` visit type: a request made through the portal must not automatically mean a teleconsultation. Use a configured visit/service type rather than inferring visit mode from the request channel.

Exit condition: desktop/mobile forms and all read/error states are usable with a backend quote contract; production payment controls remain off until subsequent phases are complete.

## Phase 3 — Server pricing, reservations and billing records

Deliverables:

- Add stable clinic/service identifiers and a versioned fee schedule. Migrate references deliberately; do not infer a clinic identity solely from an affiliation's display name.
- Generate fee quotes on the backend from the authenticated patient, selected clinic/doctor/service, and current pricing. Store integer centavos internally: ₱500.00 = 50,000 centavos. Convert amounts using the selected provider's documented units at the adapter boundary.
- Snapshot the accepted quote, currency, fee breakdown, policy version, acceptance time, quote expiry, and approving actor. Existing paid bookings do not change price when the fee schedule changes.
- Keep three concepts separate: appointment/approval state, reservation validity, and payment/refund state. No client can directly set an amount, paid status, provider reference, or refund outcome.
- Add private `fee_schedules`, `billing_quotes`, `payment_attempts`, `payment_events`, and `refunds` records, or equivalent reviewed schemas, linked through opaque appointment references.
- Rework slot occupancy consistently across availability, approval, booking, and expiry handling. Recheck and reserve atomically on approval; submitted requests and unpaid reservations must not block slots indefinitely. Preserve the existing doctor/day locking guarantees.
- Update doctor and secretary booking actions to respect the same server payment policy. A staff request for `confirmed` must not bypass payment requirements once online billing applies.
- Preserve historical appointments as legacy/not tracked for online payment. Do not backfill them as paid or generate retroactive charges. Roll out through clinic/service feature flags.

Suggested contracts:

- Authenticated quote retrieval for a selected service and booking context.
- Idempotent request creation using the accepted quote/policy version.
- Versioned approval that establishes the payment deadline and reservation.
- Authorized appointment payment summary and checkout creation.

Exit condition: amounts are server-authoritative, money is represented without floating-point rounding, and concurrent approvals/expiries cannot double-book a slot.

## Phase 4 — Cards and e-wallet checkout

Deliverables:

- Implement one payment-provider adapter and server-created hosted checkout. Offer only methods enabled for the clinic's actual merchant account.
- Keep gateway secrets on the backend. Card numbers, CVVs, wallet PINs and OTPs are entered only on the provider's payment interface; do not store or log them in EHR Nexus.
- Use stable attempt references and provider-supported idempotency. Repeated clicks, connection timeouts, or returning from a wallet must not produce duplicate payable attempts or charges.
- Persist checkout/session creation and recovery boundaries. Do not call an external payment API inside a retried Firestore transaction. Use an outbox/attempt lifecycle with status reconciliation for interrupted operations.
- Implement provider-specific authenticated webhooks, duplicate-event protection, replay protection where supported, amount/currency/reference checks, test/live checks, and safe handling of out-of-order events.
- Treat the return page as a status display, never as proof of payment. Only a verified provider event or authenticated provider-status reconciliation can establish paid status.
- Confirm the booking atomically only when clinic approval, accepted pricing, payment and reservation requirements are satisfied. A late payment is a real financial event even if the booking expired; record it and queue an explicit refund/review instead of reoccupying a taken slot.

Exit condition: sandbox card/wallet flows, authentication challenges, failures, abandoned checkout, duplicate webhooks and delayed callbacks all resolve correctly.

## Phase 5 — Secretary operations, refunds and rescheduling

Deliverables:

- Add a compact patient payment panel: amount, payment status, deadline, Pay/Resume checkout, payment reference, and payment confirmation/receipt. Do not claim a payment confirmation substitutes for any separately required clinic accounting document.
- Give the secretary a payment worklist for Awaiting payment, Paid, Failed, Expired, Refund pending, Refunded and exceptions. Provide reference search and a protected detail/audit view.
- Keep the doctor's appointment/consultation screens focused: show the relevant booking/payment badge and link to details rather than adding a finance dashboard to the clinical workflow.
- Implement server-enforced full/partial refunds according to approved policy and actual gateway support. Record the request, approving actor, provider reference and final provider outcome. A requested refund is not a completed refund.
- Handle paid rescheduling deliberately: reserve the new slot before releasing the old one, retain payment history, and quote any price difference. Collect a top-up or refund an eligible difference through explicit operations; do not silently charge a second full consultation fee.
- Add role-appropriate in-app notifications and deadline reminders without exposing clinical reasons or diagnoses to the payment provider or in financial notifications.
- Reconcile payments, processing fees, refunds and settlement totals. Track disputes/chargebacks as exceptions rather than silently changing signed clinical records.

Exit condition: staff can explain every charge/refund and resolve exceptions using actual provider records, with no manual paid-state shortcut.

## Phase 6 — Validation and controlled production launch

Required checks:

- Changed prices/expired quotes; tampered amount, currency, patient, doctor or booking; cross-patient access; unauthorized fee/refund changes.
- Two patients competing for one slot; approval during cancellation; reservation expiry during checkout; payment arriving after expiry/cancellation; rescheduling with a different fee.
- Double clicks, client reconnects, ambiguous provider timeouts, worker crashes, duplicate/out-of-order webhooks, invalid webhook authentication, and forged success-return URLs.
- Successful/declined card payments, required card authentication, wallet redirects, abandoned sessions, webhook-delayed payments, partial/full refunds and provider outages.
- Desktop/mobile accessibility, closing/reopening and browser back behavior, safe retries, retained input, exact money formatting, and existing patient/doctor/secretary appointment regressions.
- Verify the chosen provider's actual sandbox coverage. Mock unsupported wallet scenarios and perform controlled real-money tests only with explicit authorization; sandbox support for one wallet does not prove every wallet is tested.
- Configure separate sandbox/live secrets and webhook endpoints, HTTPS, restricted access, event retention, audit logs, reconciliation alerts and operational ownership.
- Review merchant activation and settlement-bank setup. Launch for a limited clinic/service cohort first, after approved end-to-end charge/refund verification.
- Define rollback: disable new checkout creation while continuing to receive verified callbacks, reconcile existing attempts and process required refunds. Never discard in-flight payments by turning the feature off.

Exit condition: all failure-path checks pass, the clinic has approved its policies, required methods are enabled, and a small authorized live payment/refund has reconciled successfully.

## Proposed implementation order

Implement **Phases 1–2** first, then **Phase 3**, then **Phase 4**, then **Phase 5**, and finish with **Phase 6**. The UI can be reviewed before any live-money capability is enabled. Implementation should not automatically activate production credentials or charge a real payment method.

## Provider documentation reviewed

- [Xendit hosted payment session creation](https://docs.xendit.co/apidocs/create-session): server-created sessions and asynchronous outcome reporting.
- [Xendit payment method capabilities](https://docs.xendit.co/docs/available-payment-methods): supported methods, country/currency, refunds and payment-link capabilities vary by channel.
- [Xendit Payments API reference](https://developers.xendit.co/api-reference/payments-api/): Philippine e-wallet integrations include GCash and Maya.
- [Maya Checkout overview](https://developers.maya.ph/reference/about-maya-checkout): hosted checkout, supported methods depend on merchant setup, and final payment status comes from webhook events.
- [Maya GCash acceptance](https://developers.maya.ph/docs/gcash): an active merchant account with GCash acceptance enabled is required.
- [Maya Checkout testing guidance](https://developers.maya.ph/reference/testing-and-validating-your-maya-checkout-integration): wallet sandbox limitations must be accounted for during validation.

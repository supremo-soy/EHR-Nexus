# Record requests: phases 3, 4 and 5

## Phase 3 — in-app notifications

Request submission and workflow changes create recipient-scoped notifications in the same Firestore transaction as the request change. Recipients are resolved from server-managed patient identity links, active front-desk/administrator accounts, and the assigned doctor. Email address matching is not used. Submission replay and stale/failed actions do not enqueue duplicate events.

The existing notification bell polls every 30 seconds. Clicking a request notification marks it read and opens the appropriate request portal. Navigation is limited to the current role's request page. Late responses from a previous account are discarded, and unread counts are derived from the displayed messages. Mark-all-read uses bounded transactions within the SDK write limit. The bell displays the newest 200 notifications from the bounded recipient history; full request status history remains available in the request portal.

Delivery is inside the app. This phase does not configure email, SMS or push providers, or a scheduled overdue-reminder service.

## Phase 4 — target dates and tracking

New requests receive a target three weekdays after submission, using Asia/Manila dates and excluding weekends. Clinic holidays require a manual adjustment. The secretary/administrator can change an open request's target date with a mandatory reason and current revision. The change is recorded in its history and notified to relevant recipients.

Queues show target dates, overdue badges, an overdue-only filter, open/released totals and average release turnaround. Reports are scoped to the requests accessible to the current account. Tracking CSV exports contain patient names, document types, dates, statuses, turnaround and staff names; database IDs and source clinical findings are omitted. Spreadsheet formula prefixes are escaped.

Completion timestamps are recorded by the server. Legacy records without reliable submission/completion times are excluded from turnaround averages instead of receiving invented values. Existing requests without a target date remain unset until staff chooses one.

## Phase 5 — source-based drafts and clinician signing

After starting processing, the front desk can select **Generate from records**. Source choices are limited to the requested patient:

- Medical certificates/referral letters use finalized consultations with signing metadata and a recorded assessment. The active source consultation doctor reviews the generated draft.
- Medical-record copies reproduce a finalized consultation's recorded notes and addenda.
- Lab-report copies reproduce verified observations with recorded review metadata, units and source reference ranges.

Source selectors show up to 100 recent eligible records, with a bounded source-history read. Larger/legacy or unsupported histories can use the existing manually prepared document path. Drafts do not infer fitness, incapacity, certification dates, referral instructions or new diagnoses.

Clinical drafts go to **Awaiting Doctor Approval**. The doctor can open the draft, enter their clinically confirmed statement and use **Sign generated draft** to authorize their saved profile signature and license on the final PDF. The service checks source fingerprints, patient identity, request revision and signing-profile fingerprint before committing approval of the exact generated file. Final medical certificates use the doctor's confirmed statement rather than automatically including source assessment/plan details. Referral letters retain the recorded supporting findings for review.

The manual signed-final-PDF upload path remains available. Automatically generated files have filenames independent of Firebase IDs and no database identifiers in their headers. Pending drafts cannot be downloaded through the patient's request relationship. Release still checks the final file digest and clinical approval from phases 1 and 2.

Generated signing embeds the saved signature image and records authenticated approval; it is not a PKI certificate signature. Generated PDFs and source/profile snapshots remain immutable after approval. If the source or profile changes before approval, the operation is rejected. Failed/stale document transitions leave protected unattached uploads for the existing expiry cleanup process; rendering/metadata failures do not change the request's state.

Document viewing reserves a browser tab during the user's click to avoid losing the activation while authentication/download runs. If popups are blocked, it falls back to a file download.

## Verification

187 backend tests passed. 40 targeted frontend/UI/API tests passed. The production web build passed; targeted lint has zero errors and three React effect warnings. Tests include recipient isolation, duplicate prevention, mark-all-read, deadlines, turnaround, source eligibility, wrong-patient rejection, source-change conflicts, signature generation, failure recovery, tracking exports, account switches and document opening.

No live patient request, document, signature or notification was created or modified by the verification runs.

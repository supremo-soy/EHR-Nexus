# Record request workflow

The feature tracks requests for medical records, lab-report copies, medical certificates, and referral letters. Patients can submit through their portal; the front desk can record a request for a selected registered patient. Staff attach a completed, approved document for release, and the linked patient can download it.

A read-only Firestore check found zero saved request records during this investigation. The secretary page previously showed only a table header in that situation, concealed loading/failure state, and had an unconnected search field and no front-desk submission action.

## Changes

- Secretary queue: New request, Refresh, search, status filter, readable dates, explicit empty/loading/error/retry states, and a table that scrolls on narrower screens.
- Shared submission form: patient portal and front desk use the same document types, required reason, inline submission errors, and submission lock. Patient selection searches the registered directory by name and displays names/demographic hints or a genuine MRN, never Firebase IDs.
- Patient identity: submissions resolve server-managed profile or stored UID links. An account without a confirmed record link receives an actionable conflict instead of a generic failure. Submitted names and patient-account IDs cannot override the authoritative identity.
- Duplicate protection: a scoped submission key allows the same submission to be retried after an unconfirmed result without creating another request. Reusing that key with different content is rejected.
- Release: a completed document is required, upload ownership is checked, its patient relationship is linked atomically, the release timestamp is set by the server, and a released document cannot be replaced through this operation. Failed release attempts retain the uploaded attachment within the open form for retry.
- Patient history: failed reads are distinguished from successful empty results. Released documents keep the existing patient access checks.

No real patient request or document was created or modified during testing.

## Verification

174 backend tests passed, including 8 new request workflow/access/retry tests. 14 targeted UI tests passed, including queue recovery, filtering, front-desk and patient submission, repeat submission, release retry, and existing identifier-display checks. Web production build passed. Targeted ESLint has zero errors and two existing effect warnings.

## Suggested next upgrades

1. Explicit processing and doctor approval steps for documents requiring a clinician's signature.
2. Patient notifications when a document is ready or a request is declined.
3. Due dates, turnaround reporting, and reasons for decline.
4. Draft document generation from finalized encounter data, followed by clinician review/signature and release.

These approval, notification, and draft-generation upgrades are recommendations; this change does not implement them.

# Record requests: phases 1 and 2

## Phase 1 — request management

The secretary and administrator can start processing and decline open requests with a required reason. Each transition appends an actor name, role, timestamp, status and reason to the request's history in the same transaction as its state change. Patients see the status history and decline reason without internal identifiers in the displayed text.

Requests use revisions. A stale action fails with a conflict and requires a reload instead of overwriting newer decisions. Released and declined requests are closed. Files uploaded during preparation remain private to staff until release.

Record and lab-report copies follow:

Pending review → In progress → Prepare document → Ready for release → Released.

## Phase 2 — doctor review and signature

Certificates and referral letters follow:

Pending review → In progress → Send document to an active assigned doctor → Awaiting doctor approval → Doctor uploads and approves the signed final PDF → Ready for release → Front desk releases.

The doctor can instead return the request for changes with a required reason, or decline it with a reason. Returned documents go back to processing and must be submitted again for review.

The doctor portal includes **Document Approvals**. Only the assigned doctor can approve, and their authenticated profile must have a name, license number and saved signature. Approval captures those values and binds them to a SHA-256 digest of the exact final PDF. The doctor confirms that the uploaded final PDF was reviewed and signed. The app does not stamp the signature onto the PDF, produce PKI signatures, or generate the clinical document; signed-document preparation/upload remains a clinician task.

The front desk cannot approve clinical documents or swap out an approved final file. Release verifies the approved document's digest again. Patients cannot download preparation/review documents through the request relationship; access becomes available only after release.

Administrators can manage requests from **Record Requests** in their own sidebar but cannot substitute for the assigned doctor's approval. Existing unverified Approved requests can be reopened for preparation/review rather than bypassing the new controls. Already released historical records are retained.

## Verification

- Full backend suite: 181 tests passed.
- Request and identifier UI regression tests: 17 passed.
- Web production build passed.
- Targeted lint: zero errors, two existing React effect warnings.
- Tests cover processing, reason-required decline, doctor assignment, return for changes, signature/profile requirements, stale revisions, permission changes during transactions, exact-document release, legacy recovery and patient draft privacy.

No live patient requests, approvals or documents were created or changed during testing. Notifications, due dates and automatic document drafts remain outside these two phases.

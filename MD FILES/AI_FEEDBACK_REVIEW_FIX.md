# AI Feedback Review loading fix

## Confirmed cause

The live `ehr-nexus-14c3b` query for a doctor's feedback ordered by timestamp returned Firestore `FailedPrecondition: The query requires an index`. The required composite index already exists in `firestore.indexes.json`, but is not deployed:

- Collection: `ai_feedback_logs`
- Query scope: Collection
- `doctorId`: Ascending
- `timestamp`: Descending
- Firestore document ID tie breaker: Descending

Creating only this index through the configured backend service account returned Firebase `403 PermissionDenied`. No deployed index was created. The Firebase console could not finish loading in the available browser session. No account permissions were changed.

An administrator with index-management permission can create this one index using the [preconfigured Firebase console form](https://console.firebase.google.com/project/ehr-nexus-14c3b/firestore/databases/-default-/indexes?create_composite=Clhwcm9qZWN0cy9laHItbmV4dXMtMTRjM2IvZGF0YWJhc2VzLyhkZWZhdWx0KS9jb2xsZWN0aW9uR3JvdXBzL2FpX2ZlZWRiYWNrX2xvZ3MvaW5kZXhlcy9fEAEaDAoIZG9jdG9ySWQQARoNCgl0aW1lc3RhbXAQAhoMCghfX25hbWVfXxAC).

## Implemented recovery

The backend first tries the existing indexed query. If Firestore specifically reports a missing index, it reads only feedback in the same authorized scope, within `LEGACY_QUERY_LIMIT` (default 1,000), sorts newest first with a document-ID tie breaker, and returns the requested maximum (up to 100). It retains Firestore's exclusion of documents without the timestamp sort field. Doctors' and other clinicians' reads remain filtered by their UID; administrator reads retain their existing clinic-wide scope.

Above the bounded fallback limit it returns an explicit 503 explaining that the feedback index is required. Other database errors remain failures; they never become invented empty results. Once the index is available, the indexed query resumes automatically.

The frontend handles errors locally, retaining its heading, Refresh and Retry. A successful outcome submission closes the review form before reloading the list. A subsequent load failure is displayed as a read error, so retry cannot repeat an already successful outcome write. Existing independent clinician review behavior and offline-only outcome recording are preserved.

## Verification

- 163 backend tests passed, including five new tests for missing-index recovery, sorting, scope, limits, genuine database failures and existing outcome-review roles.
- 14 targeted frontend/API tests passed, covering failure vs empty scope, retry recovery and successful outcome submission followed by reload failure.
- Targeted ESLint: no errors; one state-in-effect warning.
- Production frontend build passed.
- The fallback succeeded against live Firestore using a synthetic doctor UID matching zero feedback records. No live patient or feedback content was printed or changed.
- Browser verification used synthetic data with the actual FeedbackReview component. Initial failure retained the heading; Retry displayed linked and legacy feedback. Screenshot: `.cache/feedback-review-preview.png`.
- Temporary preview files/server and browser tabs were cleaned up. The currently signed-in account was not tested; local backend/frontend services were stopped during verification.

Start/restart `START_NEXUS.bat`, refresh the browser, and open AI Feedback Review. The missing-index fallback is usable within its limit while an administrator completes the permanent index configuration.

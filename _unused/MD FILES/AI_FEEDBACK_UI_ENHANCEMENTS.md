# AI feedback review UI

The feedback page now uses a clear heading, summary cards, readable status badges and a compact card list. It separates the clinician's original action (accepted, modified or rejected) from the outcome-review status. Summary counts describe only the latest loaded records; they are not clinical accuracy measures or totals for the entire database.

Changes:

- All feedback, Awaiting review, Reviewed and Legacy records filters.
- Search across patient names, findings, feedback notes and outcomes; an action filter can be combined with these tabs.
- Six cards per page, clear result counts and a reset when filters/search change.
- Patient names and patient-chart links replace the visible Firebase patient IDs. Missing names and missing chart links are explicitly labeled.
- Recorded outcomes remain visible; feedback notes, review rationale and source information expand through Details. Raw database and prediction IDs are not shown as page text.
- A focused review dialog shows finding, patient, date and feedback context, with labeled fields, rationale guidance, Cancel and Save. Incomplete outcomes/rationale cannot be saved.
- Loading/error/empty/search-empty states remain distinct. Refresh/retry preserves filters, and successful outcome writes are not repeated if the subsequent list reload fails.
- Responsive layouts and existing dark-theme styles are included.

The backend adds `patientName` to authorized feedback rows by batching distinct patient IDs and requesting only the patient `name` field. It does not perform a separate request for each row or trust a stored client-supplied patient name. Existing access rules, outcome review, offline-only evaluation and the missing-index fallback remain unchanged.

Verification:

- 164 backend tests passed, including name enrichment, scope, deduplication and the name-only field mask.
- Seven feedback UI tests passed, covering retry/empty/error states, names and hidden IDs, filters, pagination, details and form validation/save behavior.
- Targeted ESLint had no errors (one existing state-in-effect pattern warning).
- Production build passed.
- Browser verification used the real page/card/dialog components with synthetic data. Checked desktop layout and a 390px mobile viewport; mobile page content width matched its viewport (no horizontal overflow). A completed demo review updated the status and summary counts. No live chart or feedback records were changed.
- Preview captures: `.cache/feedback-redesign-desktop.png`, `.cache/feedback-redesign-outcome-form.png`, `.cache/feedback-redesign-mobile-form.png`.

Temporary preview files/server were removed, browser tabs closed and the viewport override reset. Restart the backend to pick up patient-name enrichment, then refresh AI Feedback Review. The screen still uses the most recent 100 records in the user's authorized scope, and retains the previous missing-index fallback limit.

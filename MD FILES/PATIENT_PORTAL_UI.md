# Patient overview refresh

The patient dashboard emphasizes the next appointment, current care orders, and links to diagnoses, medications, documents, and visit history.

Upcoming appointment counts include confirmed future/today bookings, with pending future requests counted separately. The next confirmed appointment is preferred; if only a request exists, its time is clearly marked as awaiting clinic approval. Care-order counts use the same closed-status exclusions as the displayed list. Visit records count returned consultation records, without calling drafts completed visits.

Appointments, orders, and visit records load independently. Failed reads display Unavailable/retry rather than false zero counts. The authenticated identity owns the page state, so late responses from a previous account cannot populate the next account's dashboard. Existing backend patient-link authorization remains authoritative.

The large dashboard vital-sign chart has been removed. Visit history provides an expandable Recorded measurements section when a finalized consultation contains signed structured measurements. The existing unit-aware extraction helper is reused; no new measurements are inferred or saved, and historical data is not deleted.

Validation: patient overview/booking/clinical display tests, production build, and synthetic desktop/mobile light/dark browser checks, including the visit-history measurement disclosure.

## Patient appointments

The appointments page separates confirmed/pending bookings dated today or later from past and closed bookings. History retains the recorded status: a past confirmed booking is not automatically called completed. Legacy Approved, Pending Approval, text month dates, and 12/24-hour time formats are normalized for display.

Summary cards filter the list; Upcoming, History, and All appointments views include clinician/type/reason search, status filters, and six rows per page. Undated open records remain available through All appointments. Pagination limits displayed rows, not database reads.

Missing clinician/date/time values have explicit labels, and database keys are not used as clinician names. The existing three-day online modification rule uses Manila calendar dates; past/closed bookings have no edit controls or locked notices. Cancellation now requires confirmation. Existing request/reschedule payloads, revision checks, terms, fees, and server approval rules are preserved.

Read failures offer retry instead of an empty-list message. State is keyed to the signed-in account; stale subscription and refresh responses are ignored after account changes. Real-time subscription updates remain enabled with the REST fallback.

## Clinical diagnoses

The patient diagnoses page reads the existing authorized consultation endpoint and displays only finalized records with a nonempty finalDiagnosis. Draft notes, AI output, and a SOAP assessment without a final diagnosis are not promoted into diagnoses. Counts refer to finalized visits, since one visit can contain multiple diagnoses.

The page includes a clear publication empty state, separate loading/error/retry states, searchable records, visit-year filtering, and five records per page. Diagnosis text, clinician name when recorded, visit date, assessment, care instructions, and signed addenda are displayed. Notes are converted to sanitized plain text with paragraph breaks; database keys are not used as clinician labels. Explicit timestamps and HTTP dates are shown using Asia/Manila dates.

Refresh records and a throttled refresh when the visible page regains focus pick up newly finalized visits. A failed refresh labels the previously loaded records rather than silently replacing them with a false empty list. State is owned by the signed-in account. Pagination limits rendered records, not the existing bounded backend consultation reads.

New encounter completions preserve the clinician name alongside the finalized diagnosis. Historical records without a recorded clinician name use an explicit unavailable label. The synthetic backend workflow test verifies that completing an encounter publishes its final diagnosis and clinician name through the patient's consultation read.

## Medications

The patient medication page reads the authorized medication ledger. Cards include the recorded medicine/generic name, dosage, frequency, duration, instructions, prescriber, and prescription date. Quantity, ingredient details, refill date, and reconciliation reason appear only when recorded. Missing values are labelled; refill timelines, stop dates, doses, or status changes are never inferred.

Search, recorded-status filters, and six-record pagination support larger lists. Active and previous prescription counts use the stored status; unknown legacy statuses stay visible in All prescriptions. The page links to Doctor's Orders for the original prescription documents. No patient medication-edit or dose-tracking actions are introduced.

Loading/error/retry and empty states are distinct. Refresh and throttled focus/visibility refresh pick up new signed prescriptions and clinic reconciliation changes. Failed refreshes retain clearly labelled previously loaded records, and account changes discard late responses.

New signed encounter medication rows preserve prescriber name, doctor identity, and order linkage alongside the existing signed instructions. Backend tests cover publication through the patient's UID, rejection of cross-patient reads and patient reconciliation writes, and preservation of the signed prescription after clinic status reconciliation.
## Doctor's orders

The orders page has a summary of prescription orders, lab requests, and requests awaiting a file. Search and type filters select visits while retaining all documents linked to each matching visit. Five groups are displayed per page. Unlinked orders remain separate instead of merging records by doctor and date.

Clinical notes, diagnoses, and addenda are read in Visit History. Groups without an issued order are omitted from the orders page. Every returned issued prescription is displayed, including recorded dosage, frequency, duration, and directions. Each original PDF opens from its own order; the page no longer creates a prescription-shaped screenshot or opens one unrelated prescription from a generic records download button.

Lab uploads use the shared patient document submission workflow described below. A submitted file is labeled pending clinic review, and completed orders are labeled reviewed. Submitted, completed, and cancelled orders do not offer duplicate uploads. Order and visit reads fail independently; available records are retained with a partial-data notice. Account changes ignore late responses, return-to-page refreshes are throttled, and a stale read cannot erase a just-submitted file.


Resolved order groups have a View visit details action. Navigation selects the exact consultation in Visit History using internal router state rather than a database key in the URL. Unresolved groups do not invent a matching visit. Empty orders link to Visit History so notes-only visits stay accessible.

## Visit history

Visit History uses the existing patient-scoped consultation endpoint and shows five records per page with text search, year/status filters, manual refresh, and throttled return-to-page refresh. Summary cards count all returned visit entries separately from finalized visits. Clinic dates are normalized and unknown dates stay explicitly unknown.

Finalized notes, addenda, and structured measurements remain available in expandable visit records. Assessment and Care Plan have independent expandable cards with two-line previews and keyboard-accessible scroll regions for the complete text. Draft/in-progress entries expose metadata only; historical completed entries retain their status and are not mislabeled as draft or promoted to signed findings. Failures show retry controls, previously loaded records survive refresh errors, and account changes ignore late responses.

A visit selected from an order opens on its matching five-record page, receives keyboard focus, and is highlighted. The selection is checked against the current account and its returned history. Missing links show a clear notice; Show all visits, searching, filters, and pagination return to ordinary browsing.

## Patient document intake: phases 1 and 2

Records & Certificates now contains My uploaded documents separately from clinic document requests. Patients submit PDF or supported image files (15 MB maximum), a laboratory/imaging/other category, optional report date and note, and an optional own laboratory order. The existing order upload modal uses the same component and POST /laboratory/submissions contract. Server-managed account identity determines the patient; arbitrary patient IDs and clinical extraction fields are rejected. Accounts without a linked patient record receive an actionable error rather than email-based matching or automatic record creation.

Processing, document review and observation verification have separate server-controlled states. Originals remain available while lab reports are queued for background reading; imaging and other documents use not-applicable. A doctor's document-review action does not change the clinical state to verified, verify observations, or complete an order. Secretaries may submit administrative documents or request replacements but cannot mark documents clinically reviewed, submit biomarkers, or verify results. Patient reads omit draft biomarkers and OCR provenance. Existing verified records are not migrated or promoted.

Replacement requests require a reason and expected revision. Replacement submissions must match the original patient, category and order, retain the original, and atomically link the replacement and update an existing order result reference. Filename-based submission idempotency makes a lost-response retry return the same report. Reviewed observations remain immutable. All changes use the existing transaction audit wrapper.

Patient lists include originals, human-facing review/processing labels, replacement reasons and actions, filename/category search, review filters and five rows per page of returned records. Refresh failures retain previously loaded records. Account changes discard late reads and prevent the next submission step after an in-flight upload. Original uploads are reused on save retry. Server cursor pagination remains a separate scaling improvement.

## Automatic document reading: phase 3

New original laboratory uploads create a durable lab-read task atomically with the report. This includes standalone submissions, staff uploads without existing extracted rows, and the legacy patient order upload endpoint. The existing worker reads native PDF text or performs local OCR on scanned PDFs and images. Extracted rows retain page/line source references, parser provenance and unresolved fields. They remain drafts pending clinical verification; extraction never verifies a result or completes an order. Originals stay available throughout processing.

Jobs use the existing tasks and task_payloads collections, leases, bounded execution, three attempts and stale-lease recovery. Generation and observation-revision checks prevent a late job from overwriting human edits, a replacement request, a newer retry or verified observations. Intake checks can proceed while reading runs. Authorized staff can retry failed or partially extracted reports. Patient pages refresh processing states while active jobs exist; secretaries never receive draft values or OCR provenance.

Restart the backend and the existing worker after updating dependencies. Run `python worker.py` from backend-api using its configured environment and virtual environment. Python dependencies include PyMuPDF and pytesseract. Production images install native English Tesseract; the production worker mounts the originals volume read-only. Rebuild the image before deploying these changes. Windows development can use installed Tesseract, or the local Node/tesseract.js fallback with frontend dependencies installed. That fallback may download the English language model once; document contents are processed locally. Existing task indexes are reused.

Validation includes transactional queue and lease tests, retry/conflict/access regressions, native and scanned PDF fixtures, and a real child-worker OCR smoke check with a synthetic image report. Production Docker deployment and live patient processing are not exercised by these tests.

## Secretary document intake: phase 4

Uploaded Documents in the secretary navigation opens an administrative queue with patient/file metadata, upload source, processing labels, search, intake filters and ten documents per page. Counts describe loaded documents. Queue refresh failures preserve existing records; account changes discard late responses. Active processing polls pause while a dialog is open.

Upload for patient requires an explicit directory selection before uploading through the shared document form. Open intake provides the original file, patient/readability confirmations, a revision-checked intake action, replacement requests with a reason, and eligible reading retries. A changed record requires reload and reconfirmation. Secretary responses omit all extracted values and clinical review notes. Intake does not interpret results, verify observations, or block doctor access. Requested replacements retain and link the original through the existing workflow.

## Doctor document review: phase 5

The doctor's Diagnostics page now opens Documents & results with Awaiting doctor selected. Separate worklists cover reviewed documents, requested replacements, all documents and optional result verification. Document-review counts use documentReviewState rather than treating every unverified observation as unfinished document review. Replaced originals stay in All documents but leave active worklists. Result verification excludes replaced, replacement-requested, still-processing, imaging and older collection records. Counts cover the existing loaded read; this phase does not introduce server cursor pagination.

Routine queue rows show patient, source filename, category, upload source, intake status and processing status. Extracted values appear in the Result verification worklist. Reader tools and advanced filters are collapsed for doctors. Search, date formatting, patient chart links, pagination and recovery remain available. Active reading refreshes at 15-second intervals while visible, pausing when a report or the reader is open; return-to-page refreshes are throttled.

The clinical overview's Documents Awaiting Review count and document worklist use the same original-review distinction. Reviewed, replaced and replacement-requested originals leave that pending count even if their extracted observations remain unverified. Care-cohort and clinic scoping remain enforced by the existing dashboard reads.

Original documents open with a compact patient/source header, Open original report, submitted notes, source reading status and the existing doctor review/replacement actions. Structured results are a separate optional disclosure. Opening from Result verification starts that disclosure expanded. Mark document reviewed does not verify observations or complete an order. Imaging and other documents can be reviewed without a clinical observation editor. Pending intake and automatic reading do not block original document review; queued/reading results cannot be verified from a stale editor.

Explicit reload loads newly extracted rows when the doctor has no local edits. Local edits survive a reload or revision conflict and require source reconfirmation. Source confirmation, revision-checked writes, verified-record immutability and the existing verification endpoint remain authoritative.

Validation uses synthetic component regressions and desktop/mobile browser previews, including document review without clinical verification, independent worklist membership, late extraction reload, processing refresh and mobile overflow checks. No live patient records are modified by the browser preview.

## Document notifications and workflow acceptance: phase 6

Uploads create in-app receipts for the linked patient and intake updates for active secretaries/administrators, excluding a staff uploader's own receipt. A responsible doctor receives an upload update only through an active, trusted doctor account linked by the patient's assigned doctor fields, the selected order, or the linked consultation. Unrelated doctors are not notified. Where no trusted doctor link exists, intake remains responsible for routing the document; the system does not guess a doctor or broadcast to all doctors.

Doctor document review, explicit observation verification and replacement requests notify the linked patient. Notifications contain generic status text and an internal document reference; source filenames, patient names, extracted values, review notes and replacement reasons are not copied into messages. Patients read replacement reasons only after opening their authorized document. A terminal reading failure alerts intake once per failed processing generation. Automatic retry attempts and successful machine extraction do not announce clinically verified results.

Recipient resolution uses server-managed account/patient links, active roles and bounded recipient queries. Notifications are created in the same transaction as the report update and use deterministic event/revision/recipient keys. Filename-idempotent submission retries return the existing report without duplicate notifications. Rejected writes and stale worker completions produce no new updates. This uses the existing notifications collection and notification polling; no email or SMS service is introduced.

The notification panel recognizes uploaded-document updates and honors the existing document notification preference. Opening an update uses an allowed route for the signed-in role and private router state, then reads the exact report again through the authorized laboratory endpoint. Doctor updates open original-first review, secretary updates open intake, and patient updates select and focus the document in My uploaded documents, including a record outside the currently loaded page. Old-account state, late responses, mismatched result IDs and unsafe paths cannot select another document. Unavailable updates offer retry without hiding existing records. The read badge tracks seen updates independently of document review or clinical verification.

Local acceptance covers the full upload/intake/extraction/document-review/verification journey, replacement retention and idempotency, transaction rollback, reads-before-writes, recipient privacy, ownership checks, wrong-role navigation, stale links, account changes and mobile notification overflow. Tests and browser fixtures use synthetic records. Deployment and live patient acceptance are separate: restart the backend and worker to activate the updated event handlers, rebuild the frontend for production, and rebuild the backend/worker image when deploying. Existing automatic reading dependencies and the read-only worker upload volume remain required as described in phase 3. Historical documents do not receive a notification backfill.

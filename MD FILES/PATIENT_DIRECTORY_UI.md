# Front-desk patient directory

The Secretary portal requests server pages through the existing `getPatients` pagination contract. It uses 20 records by default, with 50/100 options, opaque Next/Previous cursors, status filtering, and a debounced full-directory name-prefix search. It does not download the complete directory for client-side filtering or infer a total from one page.

The desktop table has a bounded scroll area and sticky column headings. Smaller screens use patient cards. Dates are formatted consistently; explicit timestamp offsets are interpreted in Asia/Manila, while historical timestamps without offsets retain their recorded day. DOB appears only in its own field. Firebase keys remain internal.

View fetches a fresh registration/contact profile instead of showing a placeholder toast. Edit and registration continue to use the existing authenticated patient endpoints. The backend derives age from DOB; the form does not guess missing ages.

Scaling boundary: this UI supports the existing indexed directory API, but `DIRECTORY_INDEXED=false` still invokes the compatibility scan, which has a 1,000-record default safety limit. Enabling indexed reads requires the existing reviewed version-3 backfill and Firestore indexes. This UI change does not enable that flag, change deployed indexes, or migrate live patient records.

Verification covers cursor paging, filter resets, server search, late-response isolation, profile actions, date formatting, identifier privacy, production compilation, and synthetic desktop/mobile light/dark browser previews.

## Doctor directory

The doctor directory uses the same server pagination contract with 20/50/100 page sizes and Previous/Next navigation. Results replace the current page instead of accumulating indefinitely. Search is explicitly by name prefix; status and gender filters are visible and reset the cursor. Alphabetical ordering comes from the server, avoiding misleading sorts of only previously loaded rows.

Neutral desktop rows become patient cards on smaller screens. Dates use the shared date formatter, missing demographics stay explicit, problem labels remain recorded text, and Open record opens the existing medical-record drawer. Internal patient keys are never display labels. Current directory includes visible active/critical records; Inactive is a separate filter.

Status controls are disabled while saving. The displayed status changes only after the authenticated update succeeds, then the page is reloaded. Failed writes retain the recorded value. Registration reloads canonical server rows rather than inserting an invented fallback ID. Loading, failed reads, and genuinely empty pages have separate states; late reads and account changes cannot replace a newer directory.

The indexed-read scaling boundary above applies to the doctor directory too. No backend configuration, patient data, or indexes are migrated by this UI change.

## Medical record drawer

Open record shows a compact patient summary, recorded measurements, active problems, and allergy information. Measurement suffixes are normalized so units appear once. Temperature and weight units are displayed only when known from recorded metadata or an explicit suffix; unknown/conflicting units remain explicit. An empty allergy list does not imply no known allergies unless `allergyStatus=none-known` was recorded.

Encounter history replaces the alternating timeline with chronological expandable rows and five entries per page. Search covers the loaded encounter notes and metadata. Rich-text clinical notes are converted to readable plain text with preserved paragraph breaks. Each full SOAP section can be expanded into a bounded, keyboard-accessible reader; recorded addenda remain available. Draft labels remain distinct from finalized records. Dates use the shared Manila-aware formatter.

Encounter reads have separate loading, empty, error, retry, and failed-refresh states. Late responses cannot cross patients/accounts, and closing discards the previous record's drawer state. The existing authorized consultation API is unchanged; this drawer does not save clinical data.

## Shared patient registration

Doctor and Secretary directories now open the same registration form. First and last name are required. Middle name, suffix, date of birth, gender, phone, and email are available together; address/guardian, emergency contact, and insurance are expandable optional sections. Actions remain pinned while the form scrolls, with a preview of the name on the record. Inputs have associated labels, required markers, inline errors, and focus on the first field requiring correction.

Unknown DOB and gender remain unknown rather than being guessed. DOB validation rejects invalid/future dates and ages beyond the backend's supported 130-year range. Age is derived by the backend, not entered manually. Optional telephone inputs accept local/international formats and short extensions while preserving leading zeroes. Adding an emergency contact requires both their name and phone; relationship stays optional. Registration does not assert any clinical history, absence of allergies, or account identity link.

Name parts are sent through the existing canonical patient fields. Backend name formatting includes a recorded suffix and omits empty name segments. Updating a suffix on a record with structured names updates the canonical name; legacy full-name-only records retain their existing name without guessing name parts.

Each form submission uses one UUID-based patient reference through the existing authenticated create API. A timeout retains the submitted entries and freezes editing until the result is checked or retried. Retrying reuses the exact same reference and payload; an already-created reference is resolved by fetching and checking the saved record. This prevents duplicate records from retrying that submission. It does not identify or merge the same person across separate registration forms. After closing an uncertain submission, staff should check the directory before starting another registration.

Successful registration requires a confirmed server patient; no fabricated fallback row or page reload is used. The directory reloads canonical records. Double submissions and dismissal during saving are blocked, and closing/reopening or changing accounts discards form state. No patient records are migrated or backfilled. Restart the backend if automatic reload is disabled to activate suffix/name formatting.

Validation: 33 frontend registration/directory tests and 55 backend registration/patient-workflow tests passed. Production build passed; targeted lint has no errors and one existing directory loader-effect advisory. Browser checks use synthetic data only and cover desktop registration, saved directory results, optional emergency-contact inputs, mobile validation, and pinned action/overflow containment.

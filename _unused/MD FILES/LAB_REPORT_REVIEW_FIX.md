# Laboratory report review fix

Implemented on 12 October 2026.

The repeated `Result changed; reload before reviewing` error came from older
canonical reports having no revision field. The browser omitted `expectedRevision`,
while the backend treated the missing stored revision as zero. Reads now expose
revision zero for missing/null versions, and review requests send it explicitly.
Real revision conflicts are still rejected; verified results remain immutable.

The review dialog now uses fields for names, values, units, source intervals and
source flags, with add/remove controls, review notes and an original-report link.
It preserves source excerpts and existing structured reference intervals. Empty
reports show useful guidance rather than a raw JSON array. Report names and human
status labels replace Firebase identifiers and internal state names in the queue.

An unassigned report must be explicitly assigned to an existing patient before
verification. The server checks the patient, existing assignment and linked order
inside the transaction. Assigned reports cannot be moved to another patient through
review. Cancelled orders are not completed by reviewing an attached result.
Empty observation values are rejected. Reports with an original file can still be
reviewed as documents without structured observations.

`GET /api/v1/laboratory/<id>` returns an authorized current snapshot for reload.
Patient accounts cannot fetch another patient's or an unassigned report. Clinical
roles alone can verify reports. The separate `laboratories` legacy collection stays
read-only in this dialog and offers Smart OCR import guidance; no bulk migration or
live patient reassignment was performed.

On a genuine conflict, draft edits remain visible and verification pauses. Reload
fetches the current snapshot and version without discarding the draft. The reviewer
must compare it with the current saved observations and confirm again. If the report
was already verified, it becomes read-only and the draft remains available for
comparison. Failed reloads preserve both edits and the conflict block.

Verification: 153 backend tests, 17 related web tests, targeted lint and the production
build passed. A real Firestore emulator test confirmed that concurrent revision-zero
reviews produce one success and one conflict, with explicit patient assignment and
patient access controls. A browser preview checked the actual review component with
synthetic data. Temporary preview files and the preview server were removed.

Restart the backend through `START_NEXUS.bat`, refresh the web client and reopen the
report. Choose the correct patient for unassigned reports, review the original and
observations, then confirm verification. Use Reload latest report only for a genuine
concurrent change; it preserves the draft for comparison.

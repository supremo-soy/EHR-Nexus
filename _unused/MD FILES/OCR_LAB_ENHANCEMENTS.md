# Smart lab document reader enhancement

Implemented on 12 October 2026. Shared lab parser version 2.1.0.

## Document reading

The web reader preserves PDF rows and columns. Pages with little usable embedded
text are rendered and processed by browser-local Tesseract OCR. Invalid PDFs now
show a reading error; PDF binary data is never decoded as lab text. PDF.js and
Tesseract worker scripts are bundled with the web build; OCR runtime/language
assets can still be downloaded by Tesseract on first use.

Images are decoded with browser orientation handling, given a white canvas and
resized within a 3000-pixel maximum dimension. OCR tries another segmentation
layout when the first reading is poor. Users can rotate by 90 degrees and reread.
Confidence is text-recognition confidence, not clinical accuracy. Clear-looking
high-confidence readings can still contain incorrect digits or decimals.

Limits: 15 MB per file, 20 pages per PDF and 200,000 extracted characters. Reading
can be cancelled. Closed/cancelled/replaced operations cannot populate a later
review session. Workers, PDF loading tasks and preview URLs are cleaned up.

## Lab extraction

- More source labels: RBC, hematocrit, MCV, MCH, MCHC, RDW, differentials,
  triglycerides, ALT/AST, urea, uric acid, chloride, calcium, TSH and eGFR.
- Table cells, quoted/unquoted CSV, unit-first values, parenthetical aliases,
  simple wrapped rows and multiple observations on one line.
- Units, reference intervals, observed source flags, source page and line.
- Comparators and qualitative values retained as text. Comma-formatted values
  remain unchanged with an ambiguity warning rather than guessing the separator.
- Duplicate observations retained and flagged for review rather than silently
  discarding a repeat from another date/specimen.
- Missing units/ranges, unresolved labels and zero observations clearly reported.
  No default clinical ranges or calculated abnormal flags are inserted. Generic
  glucose is not labeled fasting unless the document states it.

Unsupported report structures, complex multi-column page layouts, handwritten
text, OCR spelling errors and unfamiliar tests can still require transcription.
The parser recognizes source text patterns; it does not validate measurements.

The API gateway preserves parser warnings/version and falls back to the shared
local parser when the remote service still has an older parser version. Both
HTTP boundaries constrain text length. BMP/WebP uploads check file signatures.

## Review and save

The reader uses an original/text source view beside editable observation cards.
Patient options show names and an MRN when available, without Firebase IDs.
Users may edit values/units/ranges/source flags, remove an observation, or add a
manual row. Every observation requires comparison with its source, followed by
patient/source confirmation. Editing extracted text requires extraction again;
adding a row cannot bypass that protection.

Original image/PDF files are attached through the existing authenticated upload
workflow when saving. A failed lab save reuses the successful source upload.
TXT/CSV input saves transcribed observations/source excerpts, without a binary
attachment. Unattached uploads retain the existing expiration/cleanup behavior.

Client editor review does not mark a report clinically verified. Saved records
remain `extracted` and the existing authorized clinical verification workflow is
required before their findings enter diagnostic context. No live patient reports
were created or changed during implementation/testing.

## Verification and use

Synthetic parser tests cover table/CSV fields, source-only flags, no fasting
inference, inequalities, duplicates, unreadable inputs, source locations, size
limits, authorization, old-service fallback and image signatures. Browser tests
cover save/review gates, original attachment retries, stale text, failed saves,
cancelled readings, scanned PDF rendering, broken PDFs and worker cleanup.

A real browser OCR run on a generated synthetic image recognized all three result
rows at 93% confidence, but lost a decimal in one reference interval. This was
software verification, not validation on real lab reports. The reader was checked
at desktop and 390-pixel mobile widths; the mobile dialog had no horizontal overflow.

Restart the backend and AI service using `START_NEXUS.bat`, then refresh the web
client. Open Laboratory → Smart OCR, choose a patient, read the source, correct
any misread fields and save for clinical verification. The old garbled screenshot
is not the original lab document; its extraction accuracy cannot be validated
without rereading the source document.

Final checks: 142 backend tests, 10 AI-service tests and 13 focused OCR/review web
tests passed. Targeted lint, the production web build and Git whitespace checks
passed. The temporary synthetic preview files were removed after verification.

## Photo follow-up

JFIF images now use JPEG recognition and signature-checked uploads. The reader
also distinguishes reference-before-result tables from result-before-reference
tables, recognizes count units with 10^12/L and mL/min, and retains unclear unit
fields for manual review. Multiple dated result columns are unresolved rather
than arbitrarily selecting a value. Original OCR text is not silently repaired.

The page OCR score is supplemented by low-confidence numeric-token counts.
Scores below 65 or unreadable text trigger an unclear warning; numeric word scores
below 70, unresolved test rows or unclear source fields trigger partial readability.
These are provisional software reading heuristics, not clinical validation or a
guarantee that every OCR error is detected. All observations still require source
comparison and clinical verification.

The supplied photo was read locally and yielded 15 candidate observations, four
unresolved recognized rows and 14 numeric tokens with low OCR confidence. Some
units and decimal points were misread despite an overall score of 83. The reader
displayed **Document partially readable** for the resulting source text. Candidates
are not confirmed measurements. No chart was saved; temporary private OCR text
and test fixtures were removed. The source photo was left unchanged.

Follow-up checks passed: 146 backend tests, 10 AI-service tests, 15 focused web
tests, targeted lint and the production web build.

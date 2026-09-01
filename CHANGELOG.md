# EHR Nexus - Project Changelog

This document tracks all code changes, bug fixes, feature additions, and UI refactorings made to the EHR Nexus codebase.

---
# Upon Updating the changelog always add anotehr block for new code updates or deletions, also add the date of updated session.
## 📅 Session: August 14, 2026


### frontend-web/src/components/consultations/PrescriptionNotePad.jsx
- **Type:** Added
- **Change:** Created a reusable, single-source-of-truth **`PrescriptionNotePad`** component featuring the official hospital letterhead layout, doctor/patient metadata grid, ℞ symbol, prescribed medication list, signature line, and optional edit/download controls.
- **Why:** Replaced disparate prescription designs across the app with ONE unified, authentic Prescription Note Pad component used across Doctor Follow-Up, Consultation History, Prescription Modal, and Patient Orders.

---

### frontend-web/src/components/consultations/PrescriptionModal.jsx
- **Type:** Updated
- **Change:** Refactored `PrescriptionModal` to use the unified `PrescriptionNotePad` component.
- **Why:** Ensured that clicking "View Rx Sheet" or opening the prescription modal displays the exact same official Doctor's Prescription Note layout as the rest of the application.

---

### frontend-web/src/components/consultations/ConsultationCard.jsx
- **Type:** Updated / Fixed
- **Change:** Rendered official **`PrescriptionNotePad`** components under the *Issued Medical Documents* section of each consultation history card and fixed missing icon imports (`FileSignature`, `Download`, `Pill`, `Microscope`).
- **Why:** Ensured Doctor Consultation History (`/dashboard/consultations` -> History tab) displays the exact same authentic prescription note pad layout for past consultations.

---

### frontend-web/src/pages/workspace/WorkspaceFollowUp.jsx
- **Type:** Updated / Fixed
- **Change:** Integrated the `PrescriptionNotePad` component in interactive mode (with inline "+ Add Medicine" modal, trash item removal, and "Save / Update Note" action button). Placed follow-up appointment scheduling at the bottom.
- **Why:** Allowed doctors to edit and view their authentic prescription note directly on the screen during consultation finalization.

---

### frontend-web/src/pages/patient/PatientOrders.jsx
- **Type:** Fixed
- **Change:** Changed medication source from aggregated `allMedications` (combining all prescription records) to `displayMedications` (strictly from the official issued PDF prescription order). Both the UI view and the Download PDF button now show EXACTLY the same medications, doctor name, Prescription ID, and patient metadata.
- **Why:** The UI was mixing medications from multiple different prescription records into one note, while the PDF only contained meds from one specific order — causing mismatch between what the patient saw on screen vs. what they downloaded.

---

### frontend-web/src/pages/Consultation.jsx
- **Type:** Fixed
- **Change:** Updated `fetchHistory()` to call `FrontendAPI.getOrders()` instead of `FrontendAPI.getRequests()`.
- **Why:** Allowed the Consultation History tab to fetch and pass all clinical prescription and lab orders into consultation cards for matching.

---

### frontend-web/src/pages/workspace/WorkspaceAssessment.jsx
- **Type:** Updated
- **Change:** Replaced premature finalization button with "Proceed to Orders & Labs" navigation button.
- **Why:** Prevented premature workspace exits before prescribing medications or ordering labs.

---

### backend-api/routes/orders.py
- **Type:** Fixed
- **Change:** Rewrote the `get_orders` Patient query to resolve all possible patient IDs (Firebase uid, Firestore patients doc ID by `uid` field, by `email` field, and by direct doc lookup) and fetch orders matching any of them. Previously only queried by Firebase auth `uid` which never matched the `patientId` stored by the doctor's workspace.
- **Why:** This was the root cause of the patient seeing wrong/blank/generic prescription notes — their orders were not being returned at all because `patientId` in Firestore (the patients doc ID) never equalled their Firebase `uid`.

---

### backend-api/routes/pdf_generator.py
- **Type:** Fixed
- **Change:** Added explicit line leading (`leading=44`) and spacing after the ℞ symbol to eliminate text overlap. Updated medication title and sig line formatting to mirror the on-screen `PrescriptionNotePad` layout 1-to-1.
- **Why:** Resolved Rx symbol text collision on PDF exports and ensured on-screen UI views and downloadable PDFs render identically.

---

---

### WORKFLOW.md
- **Type:** Updated
- **Change:** Updated the 6-step doctor workspace guide and patient portal orders documentation.
- **Why:** Preserved documentation accuracy for developers.

---

### backend-api/routes/consultations.py
- **Type:** Fixed
- **Change:** Rewrote `get_consultations` Patient query to resolve all possible patient IDs (Firebase uid, Firestore patients doc ID by `uid` field, by `email` field, and direct doc lookup) and fetch consultations matching any of them. Previously queried only by Firebase auth `uid`.
- **Why:** This was the root cause of different Prescription IDs showing — patients saw 0 consultations, causing all orders to fall into inaccurate virtual date-matched cards. The wrong (older) prescription was then shown because consultationId linking was broken.

---

### frontend-web/src/pages/patient/PatientOrders.jsx
- **Type:** Fixed
- **Change:** Added newest-first sorting of `card.prescriptions` before selecting `pdfOrder`. Replaced loose date-based order grouping with **strict `consultationId`-based matching** so orders from different consultations are never merged into the same card.
- **Why:** The old date-based fallback caused all orders from the same day (e.g. CBC from consultation A and X-ray from consultation B) to be grouped into one card — showing lab tests the doctor never ordered in that consultation.


---

### frontend-web/src/components/SignaturePad.jsx
- **Type:** Added
- **Change:** Created a new interactive `SignaturePad` component supporting dual modes: **Draw Signature** (HTML5 Canvas with mouse/touchpad support, line smoothing, undo, and clear) and **Upload Image** (file picker with image preview).
- **Why:** Allows doctors to either draw their handwritten digital signature directly on screen or upload a signature image.

---

### frontend-web/src/components/consultations/PrescriptionNotePad.jsx
- **Type:** Updated
- **Change:** Added `signatureUrl` prop support. Renders the doctor's signature image directly above the physician name and license line at the bottom right of the Rx note.
- **Why:** Ensures the doctor's digital signature displays on the official prescription note pad on-screen.

---

### frontend-web/src/layouts/DashboardLayout.jsx
- **Type:** Updated
- **Change:** Integrated `SignaturePad` into the Doctor Profile modal, allowing doctors to draw or upload their signature. Drawn canvas signatures are automatically converted from base64 PNG blob and uploaded to the server, updating the doctor's profile `signatureUrl`.
- **Why:** Provides an easy way for doctors to set up and maintain their digital signature from their profile settings.
---

### backend-api/routes/upload.py
- **Type:** Fixed
- **Change:** Removed `@requires_auth` from `GET /api/v1/upload/<filename>` media serving route.
- **Why:** HTML `<img>` tags in browsers do not attach custom `Authorization: Bearer` headers by default. Requiring auth header on public media GET routes was returning HTTP 401 Unauthorized, causing images like signatures and avatars to render as broken image icons. Now signatures render smoothly across all components.

---

### frontend-web/src/components/consultations/PrescriptionNotePad.jsx
- **Type:** Fixed
- **Change:** Restored the permanent signature underline (`border-b-2 border-slate-800`) directly above the physician name line, rendering the doctor's signature image neatly on top of the signature line.
- **Why:** The previous conditional check omitted the underline whenever a `signatureUrl` was present. Now the signature line is always visible above the doctor's name, whether a signature image exists or not.

---

## Session: August 17, 2026 (9:30 AM)

### backend-api/routes/orders.py
- **Type:** Updated / Enhanced
- **Change:** Updated `get_orders()` to automatically re-generate downloadable ReportLab PDF files on disk using the doctor's latest profile (including their signature) whenever prescription orders are fetched.
- **Why:** Guarantees that downloading past prescription PDFs (created prior to signature setup) will now produce PDFs complete with the doctor's digital signature!

---

### frontend-web/src/components/SignaturePad.jsx
- **Type:** Added / Enhanced
- **Change:** Added client-side adaptive canvas image processing in `removeBackgroundFromImage` to analyze luminance and automatically strip white/grey/shadow paper backgrounds from uploaded signature photos.
- **Why:** Converts any paper photo of a signature into a clean, crisp, 100% transparent PNG with dark slate ink lines, eliminating dark grey background boxes on Rx notes and PDFs.

---

### frontend-web/src/components/SignaturePad.jsx
- **Type:** Fixed
---

---

## 📅 Session: August 24, 2026 (10:15 AM)

### frontend-web/src/pages/secretary/SecretaryRequests.jsx
- **Type:** Fixed / Feature Added
- **Change:** Implemented real document attachment and upload functionality with file picker, drag-and-drop zone, file preview card (size & name), remove button, and loading spinner. When releasing a request, the attached file is uploaded to `/api/v1/upload/` and its `fileUrl` and `fileName` are persisted on the request document.
- **Why:** The previous UI was a non-functional dummy box that toggled a boolean without actually allowing file selection or uploading the physical document.

---

### frontend-web/src/services/api.js
- **Type:** Added
- **Change:** Added `uploadFile(file)` method to `FrontendAPI` for uploading files with proper auth headers to `/api/v1/upload/`.
- **Why:** Provides a clean, reusable API service method for uploading patient records, certificates, and attachments.

---

### frontend-web/src/pages/patient/PatientRecords.jsx
- **Type:** Fixed
- **Change:** Updated `handleDownload` to open and download the actual attached document file via `FrontendAPI.viewDocument(req.fileUrl)`, and updated status badge conditions to recognize `Released` status.
- **Why:** Patients can now download the actual certificates and record documents attached and released by the secretary.

---

### backend-api/routes/upload.py
- **Type:** Updated
- **Change:** Added `doc` and `docx` to `ALLOWED_EXTENSIONS`.
- **Why:** Allows secretaries to attach Microsoft Word documents in addition to PDFs and images.

---

### frontend-web/src/pages/secretary/SecretaryRequests.jsx
- **Type:** Added / UI Enhancement
- **Change:** Added a **"View Details"** button next to each request status, a dedicated **Request Details Modal** displaying patient & request metadata plus attached document card, and a direct **"Download"** button on completed rows.
- **Why:** Allows secretaries to inspect attached documents and download uploaded files for any released or processed request directly from the dashboard table.

---

### frontend-web/src/pages/secretary/SecretaryRequests.jsx
- **Type:** UI Enhancement
- **Change:** Added a dedicated **"Details"** table column header (`<th>Details</th>`) and placed the **"View Details"** button cleanly centered in its own column separate from the Status badge.
- **Why:** Provides proper visual hierarchy and clean column alignment across all rows in the Record Requests table.

---

### frontend-web/src/pages/patient/PatientRecords.jsx
- **Type:** UI Enhancement / Feature Added
- **Change:** Displayed the patient's submitted reason note directly on each history card in **Document Request History**, added an inline **"View Details"** button on each record row, and introduced a dedicated **Request Details Modal** displaying submission date, status badge, patient reason note, and released document download actions.
- **Why:** Allows patients to review their submitted requests, inspect their own notes/reasons, track request statuses, and download released documents effortlessly.

---

### frontend-web/src/pages/patient/PatientRecords.jsx
- **Type:** Removed
- **Change:** Removed the redundant whole-page screenshot **"Download PDF"** button from the top-right header of the Records & Certificates page.
- **Why:** Replaced generic page-level PDF capture with direct, authentic document download buttons on released certificate records.

---

### frontend-web/src/pages/patient/PatientRecords.jsx
- **Type:** UI Refactoring / Cleanup
- **Change:** Removed inline note callouts and release date text from the main request list rows to maintain a sleek, uniform single-line row appearance.
- **Why:** All extra metadata (reason note, release date, and attached document preview) are cleanly encapsulated inside the **"View Details"** modal.

---

### frontend-web/src/pages/patient/PatientRecords.jsx
- **Type:** UI Enhancement
- **Change:** Added a dedicated **"Released Date"** row directly beneath **"Submitted Date"** inside the **Request Details Modal** for all released requests.
- **Why:** Provides a clear date timeline for patients reviewing their processed requests in the details modal.








# EHR Nexus Clinical Workflow & Patient Orders Guide

EHR Nexus is designed to mirror the actual daily workflow of doctors and patients in a clinic or hospital setting.

---

## 1. Authentication & Multi-Role Testing
* **Doctor/Patient Login (`/`)**: Secure role-based login portal.
* **Testing Multiple Accounts:** Since browsers share storage per origin, test different roles simultaneously using **Incognito Windows** (`Ctrl+Shift+N`) or **Separate Browser Profiles**.

---

## 2. Doctor Consultation Workflow (Patient Workspace)

When a doctor consults a patient, the system follows a 6-step workspace progression:

1. **Overview**: Snapshot of demographics, allergies, and vitals.
2. **Clinical Notes (S&O)**: Subjective symptoms and Objective physical exam findings + vitals.
3. **Diagnostic Engine**: AI symptom correlation, CDS alerts, and ASCVD risk prediction.
4. **Assessment & Plan**: Formulate Assessment, Plan, and Final Diagnosis. Click **"Proceed to Orders & Labs"** to save and advance.
5. **Orders & Labs**: Prescribe medications and order laboratory tests. Click **"Sign & Proceed"** to advance.
6. **Follow-up & Doctor's Rx Note**: Renders authentic **Doctor's Prescription Note Pad (℞)** directly on screen (Hospital Letterhead, Doctor & Patient Metadata, Rx Symbol, Medications, Doctor Signature line). Edit/add/remove medications directly on the Rx pad, click **"Save / Update Note"**, set follow-up appointment date at the bottom, and click **"Complete Session & Finalize"** to save all records and return to Dashboard.

---

## 3. Patient Portal - Doctor's Orders

* **Consultation Cards:** Doctor's orders are categorized into **Consultation Cards** by visit date.
* **Unified Prescription Note (℞):** All prescribed medicines from a single consultation are displayed together on **one digital Doctor's Prescription Note**, with full dosage/sig instructions and Rx PDF download.
* **Laboratory Requests:** Laboratory tests (Routine/Stat) ordered during the consultation are listed under the corresponding visit card.

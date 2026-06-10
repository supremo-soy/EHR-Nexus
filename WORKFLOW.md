# EHR Nexus Clinical Workflow

EHR Nexus is designed to mirror the actual daily workflow of doctors in a clinic or hospital setting. The entire system is divided into two main environments: Global Clinic Management and the Isolated Patient Workspace.

Here is the step-by-step workflow from login to completing a patient consultation.

---

## 1. Authentication & Overview

* **Login (`/`)**: Doctors enter their credentials on the secure login portal.
* **Doctor Dashboard (`/dashboard`)**: The landing page provides a daily overview. Doctors can immediately see high-level statistics: today's appointments, pending consultations, new lab results, and any critical AI Diagnostic alerts that need immediate attention.

## 2. Managing the Clinic (Global Modules)

From the dashboard's left sidebar, doctors can manage global clinic operations before seeing a specific patient:

* **Appointments**: Review the daily schedule. If patients have requested bookings, doctors can approve or reschedule them here.
* **Patients Directory**: Search the entire patient database. Doctors can register new patients via the **New Patient Modal**, or slide open the **Complete Medical Record Drawer** to review a patient's vitals and history without leaving the page.
* **Diagnostics (Labs)**: Upload physical lab results. The system runs OCR (Optical Character Recognition) to extract data. Clicking on a result opens the **Lab Details Modal** to view the document side-by-side with AI clinical impressions.
* **Clinical Orders**: A global queue where doctors can review, filter, and digitally sign off on pending treatments or prescriptions across all their patients.

---

## 3. The Patient Consultation Workflow (Workspace)

When it's time to see a patient, the doctor clicks **"Consult"** (from the Dashboard or Patient Directory). This takes them into the isolated **Patient Workspace**, which follows a strict, step-by-step clinical flow:

1. **Overview**: A quick snapshot of the patient sitting in front of the doctor (demographics, active problems, recent vitals).
2. **Consultation**: The doctor takes the patient's history and performs the physical exam, logging Subjective and Objective findings here.
3. **Diagnostic Engine**: The core of EHR Nexus. The system analyzes the consultation notes, historical data, and lab results to suggest correlations and potential differential diagnoses.
4. **Orders**: Based on the diagnosis, the doctor formulates a treatment plan. They can order new lab tests, prescribe medications, or recommend procedures.
5. **Follow-up**: The visit is concluded by scheduling the next appointment and generating a visit summary.

By clicking the **"Exit Workspace"** button, the doctor is returned to the main Dashboard, ready to see the next patient.

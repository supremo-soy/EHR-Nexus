# EHR Nexus Clinical Workflow

EHR Nexus is designed to mirror the actual daily workflow of doctors in a clinic or hospital setting. The entire system is divided into two main environments: Global Clinic Management and the Isolated Patient Workspace.

Here is the step-by-step workflow from login to completing a patient consultation.

---

## 1. Authentication & Overview

- Login (`/`): Doctors enter their credentials on the secure login portal.
- Doctor Dashboard (`/dashboard`): The landing page provides a daily overview. Doctors can immediately see high-level statistics: today's appointments, pending consultations, new lab results, and any critical AI Diagnostic alerts that need immediate attention.

## 2. Managing the Clinic (Global Modules)

From the dashboard's left sidebar, doctors can manage global clinic operations before seeing a specific patient:

- Appointments: Review the daily schedule. If patients have requested bookings, doctors can approve or reschedule them here.
- Patients Directory: Search the entire patient database. Doctors can register new patients via the New Patient Modal, or slide open the Complete Medical Record Drawer to review a patient's vitals and history without leaving the page.
- Diagnostics (Labs): Upload physical lab results. The system runs OCR (Optical Character Recognition) to extract data. Clicking on a result opens the Lab Details Modal to view the document side-by-side with AI clinical impressions.
- Clinical Orders: A global queue where doctors can review, filter, and digitally sign off on pending treatments or prescriptions across all their patients.

---

## 3. The Patient Consultation Workflow (Workspace)

When it's time to see a patient, the doctor clicks "Consult" (from the Dashboard or Patient Directory). This takes them into the isolated Patient Workspace, which follows a strict, step-by-step clinical flow:

1. Overview: A quick snapshot of the patient sitting in front of the doctor (demographics, active problems, recent vitals).
2. Consultation: The doctor takes the patient's history and performs the physical exam, logging Subjective and Objective findings here.
3. Diagnostic Engine: The core of EHR Nexus. The system analyzes the consultation notes, historical data, and lab results to suggest correlations and potential differential diagnoses.
4. Orders: Based on the diagnosis, the doctor formulates a treatment plan. They can order new lab tests, prescribe medications, or recommend procedures.
5. Follow-up: The visit is concluded by scheduling the next appointment and generating a visit summary.

By clicking the "Exit Workspace" button, the doctor is returned to the main Dashboard, ready to see the next patient.

---

## 4. Patient Module Workflow

The Patient Portal (`/patient`) is a self-service environment designed to engage patients in their own care while reducing administrative overhead.

1. Login/Onboarding: Patient logs in using their credentials and lands on the Patient Dashboard.
2. Reviewing Status: At a glance, the patient sees their "Upcoming Appointments", "Recent Diagnoses", and "Active Doctor's Orders".
3. Taking Action: 
   - If they need to see a doctor, they navigate to Appointments -> Request New Appointment.
   - If they need records (e.g., for work or insurance), they navigate to Records & Certificates and submit a request.
4. Post-Consultation: Following a doctor's visit, the patient receives a notification (bell icon). They can view the new clinical diagnosis and their specific treatment plan (Orders) published directly from the Doctor Workspace.

---

## 5. Secretary Module Workflow

The Secretary Portal (`/admin`) is an administrative command center responsible for coordinating patient appointments and processing documentation requests.

1. Triage & Oversight: The secretary lands on the Secretary Dashboard, prioritizing Pending Appointment Requests and Today's Appointments.
2. Appointment Handling:
   - The secretary reviews a new patient appointment request in the Appointments tab.
   - Using the Calendar View, they find an open slot and assign the appropriate Doctor.
   - Clicking Approve & Schedule confirms the slot, which automatically notifies the Patient and updates the Doctor's schedule.
3. Record Processing: 
   - The secretary sees a pending "Medical Certificate Request" in the Record Requests tab.
   - They review the request, click Process & Release, and attach the required finalized document.
   - Releasing the document changes its status and makes it available for download in the Patient Portal.
4. Patient Registration: The secretary can seamlessly register walk-in patients or update existing contact info using the Patient Management CRM (`/admin/patients`).

---

## 6. Laboratory Staff Workflow

The Laboratory Staff Portal is dedicated to processing and managing patient lab results, ensuring they are digitized and available for doctors to review.

1. Document Upload: Staff can select a specific patient and manually upload a single laboratory document, classifying the document by its type (e.g., Blood Test, Urinalysis, Imaging).
2. Bulk Upload: For high-volume days, staff can use the bulk upload feature to drag and drop multiple lab results at once. The system processes the batch and queues them for patient assignment.
3. OCR Integration: Once uploaded, the documents are processed through Optical Character Recognition (OCR) to extract key metrics, converting physical paper results into structured digital data for the Diagnostic Engine.

---

## End-to-End Integrated Pipeline

The three modules connect to form a cohesive clinical pipeline:

1. Patient Requests Appointment (Patient Portal)
2. Secretary Reviews & Schedules (Secretary Portal)
3. Doctor Conducts Consultation & Enters Notes (Doctor Workspace)
4. Doctor Generates Diagnosis & Doctor's Orders
5. Laboratory Staff Uploads Lab Results (Laboratory Portal)
6. Patient Views Diagnosis & Orders on Dashboard
7. Patient Requests Records/Certificates
8. Secretary Processes & Releases Request

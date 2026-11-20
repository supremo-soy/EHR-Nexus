# Android supported-feature and acceptance matrix

29 October 2026, Asia/Manila. This is a current source/navigation inventory, not a device pass report. The historical parity audit remains the baseline; its old Missing/Partial labels are not silently overwritten.

Android roles: **Doctor and Patient**. Every row needs current signed-artifact/device evidence before acceptance. See [release handover](ANDROID_COMPLETION_RELEASE_HANDOVER.md) for commands, human checks and recovery instructions.

| ID | Area | Role | Native entry point | Current evidence status |
| --- | --- | --- | --- | --- |
| C01 | Doctor/Patient authentication, password recovery and session management | Doctor, Patient | `login`, `account` | Source implemented; native acceptance pending |
| C02 | Account profile, add/replace/remove photo, Doctor professional/signature details and Patient details | Doctor, Patient | `account` | Source implemented; native acceptance pending |
| C03 | Appearance, text size/density and notification preferences | Doctor, Patient | `account` | Source implemented; native acceptance pending |
| C04 | Notification list, unread state, mark read/all and open related work | Doctor, Patient | `notifications` | Source implemented; native acceptance pending |
| D01 | Doctor dashboard worklist, activity and reliable patient/booking navigation | Doctor | `doctor_dashboard` | Source implemented; native acceptance pending |
| D02 | Patient directory with server filtering/pagination, full chart and versioned clinical/demographic updates | Doctor | `patient_list`, `patient_chart/{patientId}` | Source implemented; native acceptance pending |
| D03 | Operational consultation queue and owned draft list | Doctor | `consultations` | Source implemented; native acceptance pending |
| D04 | Save/restore/discard normal consultation drafts across web/mobile | Doctor | `consultation/{patientId}/{patientName}` | Source implemented; native acceptance pending |
| D05 | Full clinical context inputs and medication metadata | Doctor | `consultation/{patientId}/{patientName}` | Source implemented; native acceptance pending |
| D06 | AI evidence review, finding corrections and feedback review | Doctor | `diagnostics`, `consultation/{patientId}/{patientName}` | Source implemented; native acceptance pending |
| D07 | Read full original signed SOAP and amendments, preserving original content | Doctor | `patient_chart/{patientId}` | Source implemented; native acceptance pending |
| D08 | Scheduling availability, creation/reschedule/cancel and payment-aware policy | Doctor | `scheduling` | Source implemented; native acceptance pending |
| D09 | Clinical order creation/status and prescription PDF viewing/recovery | Doctor | `orders` | Source implemented; native acceptance pending |
| D10 | Laboratory original preview, extraction progress, corrections and clinical verification | Doctor | `diagnostics` | Source implemented; native acceptance pending |
| D11 | Doctor document/certificate request approvals | Doctor | `document_approvals` | Source implemented; native acceptance pending |
| D12 | Doctor own-clinic staff/invitation management | Doctor | `staff` | Source implemented; native acceptance pending |
| P01 | Patient dashboard with meaningful diagnoses/orders/appointments | Patient | `patient_dashboard` | Source implemented; native acceptance pending |
| P02 | Patient request appointment, availability and approved fee/consent | Patient | `patient_appointments` | Source implemented; native acceptance pending |
| P03 | Patient payment status/history, hosted checkout and allowed changes | Patient | `patient_appointments` | Source implemented; native acceptance pending |
| P04 | Patient prescriptions/orders, PDF instructions and linked result uploads | Patient | `patient_orders` | Source implemented; native acceptance pending |
| P05 | Patient Records: request medical records/certificates, track status and download released versions | Patient | `patient_records` | Source implemented; native acceptance pending |
| P06 | Patient original medical-document upload, quarantine/read status and replacement | Patient | `patient_documents` | Source implemented; native acceptance pending |
| P07 | Separate diagnosis list and fuller visit history | Patient | `patient_diagnoses`, `patient_history` | Source implemented; native acceptance pending |
| P08 | Medications with complete instructions, grouping/status/search and refresh | Patient | `patient_medications` | Source implemented; native acceptance pending |
| C05 | Large datasets, loading/error states and cross-device consistency | Doctor, Patient | `Doctor and Patient paginated modules` | Source implemented; native acceptance pending |
| C06 | Release/device behavior | Doctor, Patient | `Release artifact/device acceptance` | Release/device acceptance blocking |
| A01 | POST /orders fails or returns an unconfirmed body: NewOrderDialog enters the else branch, fabricates ORD-... and invokes onOrderCreated. The user sees an order that may never exist. | Doctor | `orders` | Source implemented; native acceptance pending |
| A02 | Select Imaging / Radiology: native sends that label unchanged; API accepts imaging/radiology/imaging request, not imaging / radiology. A01 then masks the rejection. | Doctor | `orders` | Source implemented; native acceptance pending |
| A03 | Doctor drawer logout clears session before onLogout. Root handleLogout then tries an authenticated session query/revoke with already-cleared credentials. Local sign-out can happen without confirming intended server revocation. | Doctor | `Doctor/Patient logout` | Source implemented; native acceptance pending |
| A04 | Patient Diagnoses equals number of consultations; Active Orders includes cancelled/other terminal states and the preview uses the unfiltered list. | Patient | `patient_dashboard` | Source implemented; native acceptance pending |
| A05 | A saved prescription requires review, but native generate-document failure always suggests retry. Server already returns 409 for malformed frozen data requiring clinician correction/reissue. | Doctor | `orders` | Source implemented; native acceptance pending |

## External surfaces

| Area | Deliberate external surface | Status |
| --- | --- | --- |
| Password setup/activation links | Firebase/browser email action; return to the app and deliberately sign in | Runtime acceptance pending |
| Payment authorization | Provider-hosted sandbox checkout in a browser; app return refreshes authoritative state | Runtime acceptance pending |
| Original file selection/export/share/print | Android system picker/explicit OS destination | Runtime acceptance pending |

## Remaining gates

- C05 Doctor Orders scale repair is source-implemented: it requests 50-row server pages into a bounded current-page window, keeps only the latest 32 backward cursor positions, and can continue forward beyond 10,000 rows/200 pages. Patient selection uses indexed name-prefix search and independent 50-row windows; retained-order recovery reads its exact deterministic ID. The server requires the existing reviewed version-3 directory index instead of silently falling back to the legacy selector. Native/device acceptance of the repair remains pending; no source-only inventory certifies it.
- Native compile/JVM and 36 authored instrumentation cases are unexecuted at the owner's request. Counts are inventories, not passing results.
- Six Compose screen/HTTP cases cover the real staff/request/approval forms plus Doctor order paging and indexed patient selection with synthetic loopback responses. Activity recreation/process death, rendering, complete navigation and accessibility still need device evidence.
- No signed release artifact, operator signing target, agreed physical-device matrix or actual clinician acceptance has been recorded.
- Email activation and sandbox checkout return journeys remain unaccepted on devices. Hosting and publication remain outside this task.
- Original app SDK/distribution requirements must be reviewed for the selected delivery channel. Fixed color tokens in older screens require actual dark-mode/large-text/TalkBack testing.
- Real Firestore concurrency, worker/scanner infrastructure and production operations are separate from mocked synthetic regression evidence.

Source paths for every row are recorded in [the JSON inventory](../android-app/acceptance/feature-matrix.json). No Secretary/Admin native portal, arbitrary deep link, app auto-payment confirmation or automatic clinical-command replay is included.

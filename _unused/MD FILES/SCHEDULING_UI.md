# Doctor scheduling

The doctor Appointments page now provides a daily agenda, weekly calendar, monthly calendar, and a separate pending-request inbox. All dates and times use Asia/Manila. Previous/next moves by the selected period; the date picker and Today button navigate directly. Calendar dates open the daily agenda. The real clinic day is highlighted separately from the selected date.

## Appointment workflow

- Book appointment opens the existing booking form with registered patients, active clinicians, and server-provided availability.
- Appointment details show recorded patient, clinician, visit type, duration, date, and time. Long request reasons, notes, and symptoms expand individually as sanitized text.
- Review & approve opens a compact confirmation form. Unassigned requests can be assigned to the signed-in doctor during approval. Existing past requests require selecting today or a future date.
- Reschedule changes the date, available start time, or duration. A pending request remains pending unless approval was explicitly selected. Patient identity and request notes are preserved.
- Decline and cancel require confirmation. Both update the recorded status using PUT, retaining appointment history. Doctors do not use the staff-only DELETE endpoint.
- Start consultation is offered only for today's confirmed bookings assigned to the signed-in doctor. Navigation retains both patient ID and original appointment ID. Completion still happens through signing the consultation.

## Calendar and recovery

Search and status filters apply to the selected calendar period. Summary cards count all loaded appointments in that period before filters; the request inbox covers all loaded dates and has independent search. Daily agenda and requests use six-row pagination. Unknown times stay visible; undated records have a Date not recorded review view. The agenda includes times outside the old fixed 8 AM–4 PM grid. Confirmed status does not imply telehealth; visit type comes from the record.

Initial read errors provide Retry and never render a false empty schedule. Refresh failures retain previous records. Reads are fenced by account and request generation. Focus refresh is throttled and periodic refresh runs only while visible without an open form or detail dialog. Availability and mutation responses are validated; uncertain saves and revision conflicts require refreshing before retrying.

## Backend changes

`GET /api/v1/doctors/availability/:doctorId` accepts optional `excludeAppointmentId` and `durationMinutes`. Exclusion requires access to the original open appointment; it does not exclude other bookings. Availability checks the entire requested duration. A valid original off-grid time remains available if it still fits working hours and has no other overlaps. Existing callers without these options remain supported.

Doctor edits accept legacy unassigned clinician values, use canonical clinician names, and send `expectedRevision`. Supplied revisions must be non-negative integers. Mixed-case legacy statuses normalize consistently, and pending-approval records reserve their slots. Manual completion remains rejected. Status-only cancellation/decline can close malformed historical records without inventing a replacement date or time. Existing doctor/day transaction locks still enforce overlap checks; closed records remain immutable.

The existing appointment read endpoint is bounded by the backend's query limits; these views describe loaded records rather than promising a complete cross-clinic census. No database migration or patient-data backfill is performed. Restart the backend if automatic reload is disabled; the optional availability parameters require the updated backend.

## Validation

- 40 synthetic backend checks: scheduling, booking/encounter workflows, and consultation queue.
- 64 frontend checks: doctor scheduling, rescheduling modal, existing patient/secretary booking flows, and API contracts.
- Production frontend build and targeted lint completed; only two loader-effect advisory warnings remain.
- Browser verification uses synthetic records only: desktop agenda, weekly navigation, request assignment/approval, mobile details, and calendar overflow containment.

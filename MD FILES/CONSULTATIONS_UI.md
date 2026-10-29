# Consultation worklist

The consultation page has separate Active Queue, Saved drafts, and History views. Neutral panels use colored status badges and distinct Start, Resume, and Scheduling actions. Small screens stack patient identity above the action buttons.

## Queue and private drafts

`GET /consultations/queue` is restricted to the existing clinical roles. Doctors receive their assigned and unassigned appointments for the current Manila day; other clinical roles retain their existing appointment visibility. Counts describe bookings rather than patient arrivals. Closed bookings are excluded from the open list and completed appointments are counted separately.

Confirmed appointments assigned to the doctor can open clinical notes with their exact patient and appointment IDs. Pending requests and bookings needing assignment link to Scheduling. Unscheduled visits can be opened through Find patient.

Only the caller's unexpired private drafts are listed. Queue responses contain patient labels, saved timestamps, and booking links; they exclude SOAP notes, draft form data, and other doctors' drafts. Resume uses the original saved booking context. Closed, mismatched, missing, or reassigned booking links open the patient overview for review. A draft for another visit is identified separately from today's booking. Existing draft restoration, conflict checks, and expiry behavior remain in the workspace.

Queue search, booking-state filters, time/name sorting, and ten-row pagination operate on the returned worklist. Visible queues refresh periodically and on focus with a throttle. Failed refreshes retain loaded records and show an error; initial failures are separate from empty results. Account changes reset the worklist and ignore late responses.

## History

History search and status filters apply on the server before pagination, alongside inclusive date filters. Searches cover patient names and recorded diagnoses. Draft notes, finalized notes, and other recorded states remain distinguishable. Unknown dates and statuses stay explicit.

History entries load their full encounter, addenda, and related orders only when opened. Responses must match the selected consultation ID. Existing signed-note and addendum behavior is retained. Focus refresh is limited to queue/draft views so history detail work is not interrupted.

## Validation and activation

Synthetic server tests cover role scope, Manila date boundaries, private draft metadata, expiry, invalid booking links, and history filtering. UI/API tests cover actions, pagination, refresh recovery, account changes, draft context, lazy detail reads, and encoded filter requests. Desktop and mobile previews use synthetic records only.

Restart the backend when automatic source reload is disabled to activate the new queue endpoint and history filters. No data migration is required.

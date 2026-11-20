# Clinical orders

The doctor order queue uses neutral cards, colored icons, separate workflow views, type and priority filters, search, chronological sorting, and pagination over loaded records. Unknown historical states remain accessible in All orders. Counts describe loaded records rather than a clinic-wide total.

Details show complete, sanitized instructions and issued medication fields, with a patient-chart link. Long notes have their own scroll area. Mobile layouts use cards. New-order actions remain visible while the form scrolls.

## Commands

- New laboratory, imaging, and referral requests use explicit patient selection from the paginated active directory. The server resolves merged patient IDs, supplies the registered name and Manila date, and creates a pending request at revision 1.
- The form keeps an idempotency key across unchanged retries. The server returns the original request for that key and rejects conflicting content. Prescriptions continue to be issued through signed consultation completion.
- Status changes require `expectedRevision` (0 for historical records without a version). An assigned doctor can mark an open non-prescription request in progress or cancel it after confirmation. Attached, submitted, closed, and issued prescription records cannot be changed through this command. Concurrent changes return a conflict and can be reloaded in the detail view.
- PDF actions use existing signed document jobs and authenticated viewing. Historical prescriptions without a signed PDF job show that no PDF is available; the UI does not manufacture a signing snapshot.
- Staff result uploads pass the order's patient ID to the shared document submission flow. Patient uploads continue to use server-linked identity. Known historical laboratory type aliases are accepted. Attachment submits for review; clinical verification remains a separate action. After verification the queue reloads the server's authoritative order state.

## Validation

Synthetic backend tests cover canonical identity, retry conflicts, allowed types, roles, version checks, immutable prescriptions, closed orders, and legacy result attachment. Browser component tests cover filtering, sorting, pagination, long notes, refresh failures, account changes, duplicate clicks, unconfirmed responses, patient search, result review, PDF actions, and staff/patient upload identity. The production frontend build and desktop/mobile synthetic previews are also checked.

Restart the backend when running without automatic source reload so the updated command contracts are active. Existing orders and patient data require no migration.

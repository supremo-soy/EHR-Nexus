# Consultation history loading fix

The history route previously scanned consultations twice, then fetched addenda and patient records separately for every encounter. The frontend waited for the entire order collection too. A timeout replaced the whole page through ResourceBoundary, so the selected tab and filters disappeared.

History now loads ten summaries per page (newest first), reads only summary fields from consultations, and batches distinct patient lookups for the displayed page. Date filtering handles legacy ISO dates, Firestore timestamps and HTTP dates consistently in Asia/Manila. Both endpoints retain the existing clinician visibility rule: the authenticated clinician's records plus unassigned clinic records.

Opening a history entry loads its SOAP note, revision, signed addenda and related orders through an authenticated detail endpoint. Orders linked to another encounter, another patient or another doctor are excluded. Legacy orders without an encounter link require the same patient and encounter day. Detail failures remain inside that entry; retries reload the record. Closing before a response arrives prevents stale data from rendering.

The queue and history tabs remain available during loading or failure. History no longer depends on `getOrders`. Filters apply together, and retry preserves the active tab, applied dates and page. Read timeouts now say to retry loading; write timeouts retain the warning that a change's outcome is unconfirmed.

## API and operating limits

- `GET /api/v1/consultations/history?startDate=YYYY-MM-DD&endDate=YYYY-MM-DD&page=1&pageSize=10` returns `{consultations, total, page, pageSize, hasMore}`. The web client was updated with this envelope. Page size is limited to 50.
- `GET /api/v1/consultations/record/<id>` returns `{consultation, orders}` and checks clinician access before reading addenda/orders.
- Existing patient consultation endpoints remain unchanged.
- The list retains `LEGACY_QUERY_LIMIT` (default 1,000 consultation documents). Paging limits enrichment and rendering; the bounded summary scan remains necessary for records with missing doctor IDs and mixed date formats. Above that limit it explicitly returns 503 rather than silently dropping encounters. Larger datasets need an indexed history schema/backfill before this compatibility scan can be replaced.
- No deployed indexes, patient records or clinical decisions were changed.

## Verification

- 158 backend tests passed, including five new history/access/read-cost tests.
- 17 targeted frontend/API tests passed, including queue failure, stale responses, detail retry, filters, paging and different read/write timeout messages.
- The final query passed against the isolated Firestore emulator with synthetic records, mixed dates, pagination, addenda, legacy orders and denied access to another doctor's encounter.
- Production build passed; targeted ESLint had no errors (state-in-effect warnings remain).
- Browser verification used synthetic data and the actual history/page/card components. Opened the full note and addendum, changed pages and applied inclusive date filters. Screenshot: `.cache/consultation-history-preview.png`. Temporary preview files/server and demo emulator were cleaned up.

Local backend and frontend services were stopped during verification, so the current signed-in account was not tested against live records. Start/restart the system with `START_NEXUS.bat`, refresh the browser, and open Consultations → History → View consultation.

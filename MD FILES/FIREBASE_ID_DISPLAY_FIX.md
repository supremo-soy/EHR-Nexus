# Internal identifier display cleanup

Removed visible Firebase/database identifiers from the secretary patient directory, patient portal header, clinical order table, document request table/dialogs/toasts, prescription previews, signed-note metadata, audit log table/tooltips/CSV, and Android patient/order/laboratory cards and dialogs. Mobile appointment cards no longer fall back to doctor IDs when names are unavailable.

Patient names and recorded demographic information identify patients on screen. A separately recorded MRN may display; a missing MRN never falls back to a database key. MRNs equal to known internal keys or resembling Firebase auto-generated keys are withheld.

Prescription references were derived from encounter keys. Those references are omitted from previews and newly generated PDF content. Newly generated filenames use an independent random identifier. Existing signed documents are not rewritten.

Audit screens resolve actor names from the authorized user directory. They show resource types and typed summary counts/revisions, rather than arbitrary metadata or full document paths. Original audit records remain intact.

Internal database relationships, request payloads, dropdown values, and chart routing continue to use their original keys. Browser chart URLs still contain internal keys; this change removes identifiers from rendered interface text and exports, not from routing or network data. A stable public chart-reference scheme would be a separate routing/data migration.

Validation: 166 backend tests passed, including generation of real PDFs and assertions against their printable content/filenames. 21 targeted frontend tests passed, including patient updates retaining the exact internal key and audit CSV exports excluding identifiers. Frontend production build passed. Targeted ESLint has zero errors and six existing React effect warnings.

Android offline compilation, unit tests, and debug APK packaging also passed. The updated APK is at `android-app/app/build/outputs/apk/debug/app-debug.apk`.

# Shared account settings

Available to Doctor, Administrator, Secretary, Healthcare Worker, and Patient accounts:

- Appearance: light, dark, or follow-device theme; standard, large, or extra-large text; comfortable or compact tables/navigation. Changes preview immediately and persist only with Save preferences. Closing rolls back unsaved previews.
- Profile: account display name, contact number, and profile photo. Photos are validated and resized on the server, with image metadata removed. Patient phone changes also update the linked clinical contact number; changing the account display name does not rename the clinical patient record.
- Notifications: in-app document, appointment, system, and reminder categories. Critical notices and notices requiring action remain visible. Preferences do not schedule new reminders or send email/SMS.
- Security: current-password verification before changing a password, password-reset link, and registered browser sessions with individual sign-out. Two-factor authentication is excluded.
- Help: role-specific quick guide, application version, and problem report submission. Administrators can view and resolve submitted reports. Reports should not contain patient or clinical details.

Existing role-exclusive workspace tools remain available only to the appropriate roles. Shared settings do not grant administrative access.

The Secretary header profile button opens Settings directly on Profile. The sidebar Settings button starts on Appearance. Both use the same revision-checked account editor and update the shared header name/photo after a confirmed save. The old email/extension popup and its success-only button have been removed. Secretaries can enter a phone number or clinic extension in Contact number; sign-in email is read-only.

The Patient header now uses the same Settings > Profile entry for photo, display name, and phone. The separate three-tab patient-profile popup has been removed. The same Profile view includes patient details: date of birth, recorded sex at birth, optional address, and an optional emergency contact (name, phone, relationship). There is no separate Patient details tab. Unsaved patient details survive switching Settings sections. Registered name is shown separately from the account display name; name corrections go through the clinic.

The patient form no longer asks for split name parts, civil status, occupation, blood type, pregnancy status, or free-text clinical conditions. Existing values are preserved. An expandable health summary reads allergies, chronic conditions, blood type, and pregnancy status from the linked clinic record; these are not editable through this Settings form.

Patient detail reads and updates resolve the authenticated patient's canonical record on the server. Only the small demographic/contact patch is accepted, with a version check to reject stale saves. Future birthdates and incomplete emergency contacts are rejected. No record is fabricated when a clinical link is missing, and no client-supplied patient ID is accepted. Account display-name/photo changes still use the existing account revision flow; patient phone updates retain the existing clinical contact synchronization.

Account writes use revision checks. All endpoints derive the account owner from verified authentication, rather than an editable user ID. Browser session registration requires a valid Firebase auth_time; session sign-out also blocks the corresponding authentication session from registering another browser key. This list covers web sessions registered by this application, not every Firebase client or native app.

Validation: backend regression suite, shared-settings/session/theme/notification UI tests, production build, and synthetic desktop/mobile browser checks. No real account passwords, photos, clinical records, or reports were changed during testing.

## Unified doctor profile

The doctor header opens Settings > Profile. The same view contains account photo/name/contact and the doctor-only professional section: specialty, registration/license, clinic extension, PRC/PTR, staged document signature, and optional clinic/hospital affiliations with optional hours. Missing values stay empty; old placeholder license and extension values are not inserted. Professional drafts survive Settings tab changes.

Professional changes use authenticated Doctor-only GET/PUT /profile/doctor-details, strictly allowed fields, bounded text, version conflict checks, and validated/reencoded signature images. They update only the caller's user row and preserve account name/photo/phone/preferences, other doctors, and already-issued documents. Account profile saves do not invalidate a separate professional draft. Signature edits apply only after Save professional details.

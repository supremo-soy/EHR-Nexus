# Android phone testing with the real Firebase project

## Current connection design

The phone test build is configured by default to use
`https://gulf-galleria-frown.ngrok-free.dev/api/v1/`. No server settings screen,
network scan, or local IP selection is needed. Build operators can override this
with `-PEHR_API_BASE_URL=https://your-domain/api/v1/`; the address must be a
trusted HTTPS origin. A signed release requires the separate release process.

Start the backend, AI, worker, and ngrok on the laptop and keep them running.
Verify the forwarding address and test `/api/v1/health` before a phone session.
If the tunnel address changes, rebuild the APK with the new address. On the
first launch after this update, an old saved server override is removed. If it
was different from the configured address, the local session is cleared to
prevent credentials from being reused against another server; sign in again.
The API remains bound to loopback by default; the tunnel supplies remote HTTPS.

The build and test notes below are historical and do not establish that the
current source has been built, installed on a phone, or verified end to end.

**Current APK: 1.3.1-clean-labels (code 7), `.cache/clean-labels/EHR-Nexus-Clean-Labels.apk`; raw database IDs are hidden in Doctor/Patient UI. Previous delivery notes below are historical.**


**Current APK: 1.3.0-clinic-preview (code 6), `.cache/clinic-preview/EHR-Nexus-Clinic-Preview.apk`, includes matching Doctor and Patient designs. Earlier deliveries below are historical.**


Latest interface: use `.cache/native-preview/EHR-Nexus-Native-Preview.apk`, version `1.1.0-native-preview`. It replaces the earlier website-style native layout. See [Native interface update](ANDROID_NATIVE_UI.md) for scope and verified test evidence. Save any unsaved work before uninstalling an older debug build if Android reports a signing conflict. Re-enter the clinic API address after a fresh installation.


The phone debug APK uses the same real Firebase project as the running web/backend system: `ehr-nexus-14c3b`. Firebase Android registration: `1:860697345271:android:6fe1b27b9428a2e8c7e7f2`, package `com.example.ehrnexus`. Its checked-in `google-services.json` contains public client configuration, not a service-account private key. Existing users, authentication policy and Firestore rules were not replaced.

## Install and connect

1. Copy `EHR-Nexus-Phone-Test.apk` to an Android 8.0 or newer phone, then open it and allow installation from that file source if Android asks. This is a debug test build, not a production release. If a previously installed build is signed by a different debug certificate, Android may require uninstalling that old test build first; that clears its local saved state.
2. Start `START_NEXUS.bat` on the PC. Keep the API, AI, worker and ngrok terminals open. If ngrok is not running, use `START_NEXUS.bat --ngrok` after its existing account setup.
3. Copy the **HTTPS forwarding URL** from ngrok, for example `https://your-domain.ngrok-free.app`. Open `https://your-domain.ngrok-free.app/api/v1/health` on the phone to verify that the API responds. The API must be running on port 5000. Do not use the web frontend URL on port 5173 as the API URL.
4. In the app login screen, tap **Server Settings (Host IP)**. Enter `https://your-domain.ngrok-free.app/api/v1/`, including `/api/v1/`, then tap **Save Server URL**.
5. Sign in with the same existing Doctor or Patient account used on the web. Secretary/Administrator Android portals are not included. A new Firebase login with no approved application profile does not acquire a clinic role.
6. If ngrok changes its URL, save the new API URL in the app. Changing server settings clears the old session; sign in again.

The backend is deliberately bound to loopback on the PC. A phone's `localhost` or emulator-only `10.0.2.2` cannot reach it over Wi-Fi; use the established HTTPS tunnel above. Merely putting phone/PC on the same Wi-Fi does not expose that loopback server. This APK does not start backend services or host the system independently.

## Confirm web and phone use the same system

Use an existing designated test patient, sign in as the same authorized account on both clients, and compare that patient's profile/appointment/order details. Make one nonclinical, reversible test update through a supported screen, then refresh the corresponding web page. Repeat in the other direction. Independent screens do not necessarily refresh automatically. Do not use the synthetic automated-test APK to test real sign-in; that APK intentionally uses `demo-ehr-nexus` and a fake public key.

Signing a visit, sending email, submitting orders and starting payment are real application actions when connected to this backend. Use designated test records and the already configured sandbox payment mode when testing those workflows. The public Firebase client config supplies login routing only; API authorization and private-record access still depend on the backend session, assigned role and clinic permissions.

## Build and evidence

`.github/workflows/android-phone-test.yml` keeps the real public Firebase config, builds the debug APK in GitHub Actions, runs all JVM tests, verifies APK signing and records its SHA-256, commit and project. `.github/workflows/android-native.yml` continues to use synthetic settings for isolated automated emulator tests. Download the phone artifact from the **Android phone-test APK** run; artifacts expire after seven days. A debug phone APK is not evidence of physical-device or clinician acceptance until the journeys above are actually exercised.


## Delivered phone-test artifact (29 October 2026)

[Phone build 40804920155](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40804920155) passed on commit `cf8ec1fa26245adba73db62ae11ced9635cc082c`, including all 137 JVM tests. [Download artifact](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40804920155/artifacts/12868141537). The verified local APK is `.cache/phone-test/EHR-Nexus-Phone-Test.apk` (25.4 MiB), alongside its receipt/setup guide. SHA-256: `34522eba2cc9c8835de25e93d46533b3705b3259f022bd3ff624766500790372`. APK signature verification passed locally and in CI; package/minimum SDK are `com.example.ehrnexus` / Android 8.0 (API 26). The APK resource table independently confirms the real `ehr-nexus-14c3b` project and registered Android app ID. This phone APK differs intentionally from the synthetic automated-test APK.

The backend and web configuration project identifiers were also checked to match. No backend/ngrok process was listening at delivery time; start the launcher and set the reachable HTTPS API address before signing in on the phone. No physical phone installation, real-account sign-in or clinical synchronization action has yet been performed by this task.


## Native-preview delivery

The latest phone build is [40822722955](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40822722955), based on `deba3ccf76d281d646beef82380922211048d213`, with all 142 JVM tests passed and signature verification completed. The matching isolated native suite [40822722949](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40822722949) passed all 43 instrumentation cases. The physical phone still needs a running backend/ngrok and Server Settings with the reachable HTTPS `/api/v1/` URL. No physical phone sign-in or clinical synchronization was claimed by these synthetic tests.


## Android login and read-feedback fix - 29 October 2026

Latest phone APK: `.cache/native-preview/EHR-Nexus-Native-Preview.apk`, version **1.1.1-ui-fix** (code 3), Android 8.0+, real Firebase project `ehr-nexus-14c3b`. Sign-in is consistently light regardless of device/previous account theme; signed-in appearance preferences still apply. Removed the logo white backing and explicit login-card outline/shadow. Removed the persistent global red read-failure banner; authenticated screens instead receive brief dismissible bottom feedback, while screen-specific errors/retry and session authorization remain intact. Login does not inherit record-read feedback.

Candidate `b50e29e75dc3bfe57acaadd555036f96c307e736`: **142 JVM / 46 API 36 emulator tests passed**, zero failures/errors/skips. [Native validation](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40827677913), native artifact `12877322844`; [real-Firebase APK build](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40827677894), phone artifact `12877945051`. XML totals, APK hashes, source binding, phone signature/version/minimum SDK independently checked. The exported `login-light-on-dark-device.png` was visually inspected: light background, transparent logo, no outlined card or red top banner. This supersedes the previous version-2 delivery above; physical-device and production-release acceptance remain separate.

APK SHA-256: `4acb626261bbd8bd47cc006df825d4bea6403333c2a8c9799524fcd9e5124492`. Backend/ngrok must remain running; configure the reachable HTTPS `/api/v1/` address in Server Settings. Save unsaved work before uninstalling an older preview if Android reports a signing conflict; re-enter the API address after a fresh installation. No web UI, backend permissions, real records, emails or payments changed.


## Patient Android visual redesign - 29 October 2026

Latest delivery: **1.2.1-care-preview**, version code 5, `.cache/care-preview/EHR-Nexus-Care-Preview.apk`, Android 8.0+, real public Firebase project `ehr-nexus-14c3b`. This supersedes the earlier 1.1.1 UI-fix APK. The native Patient Home now uses a blue-to-teal care card, a welcoming name header, and two-column record tiles. Appointments use clearer date, doctor, booking and payment sections. Medications/documents/other record lists have page introductions, grouped search/filter controls, tonal guidance, icon-led cards and useful empty states. Document metadata expands on demand; medication dose/frequency/duration/instructions remain visible. Review and observation-verification states remain distinct. Shared app-bar headings and light/dark teal/warm accent tokens were refined. The light login and brief read-error feedback are retained.

UI UX Pro Max was consulted: its healthcare product match supported calm blue/green and accessible soft surfaces; its generic marketing layout and unmatched Compose search were not applied. Implementation uses existing native Material 3 typography, ripple/touch feedback and vector icons, with no new heavy images, web fonts or animation dependency. New palette text pairs were measured at >=4.5:1, including white hero text at a minimum 4.78:1.

Final candidate `9a92a43723de568f44c5e5807bb1e95211c6f0ab`: **142 JVM / 50 API 36 emulator tests passed**, zero failures/errors/skips. [Native validation](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40831863980); [real-Firebase phone APK](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40831863894). Test XML counts, source binding, APK checksums, phone signature/version/minimum SDK were independently verified. Four additional tests cover exact hero/tile navigation, unchanged appointment booking/payment status plus touch target, dark large-text empty state, and actual synthetic document preview/disclosure with distinct review/verification and no writes. Reports live under `.cache/care-preview/`.

Exported `patient-care-home.png`, `patient-care-appointment.png`, `patient-care-dark-empty.png` and `patient-care-documents.png` were visually reviewed. Home, appointment and empty-state images are isolated synthetic component previews; the document image comes from the actual native screen with a loopback synthetic server. Screenshot review corrected the date separator and made preview backgrounds follow the selected Material theme. These checks do not certify every phone/tablet/orientation, TalkBack, production release or clinician/provider acceptance.

All existing request recovery, payment confirmation, upload quarantine, record permissions, API destinations and saved record identities remain in place. No live clinical records, external emails or payments were changed by this work. Save unsaved work before removing an old preview if Android reports a signing conflict; configure the reachable clinic HTTPS `/api/v1/` URL after a fresh install. Backend/ngrok must remain running.

APK SHA-256: `ec4cb2a86008f217d39bfcc1c23f69e797def132e8b6f9833261eb69fb21bf78`.


## Unified doctor/patient Android design - 29 October 2026

Current APK: **1.3.0-clinic-preview** (version code 6), `.cache/clinic-preview/EHR-Nexus-Clinic-Preview.apk`, Android 8.0+, package `com.example.ehrnexus`, real public Firebase project `ehr-nexus-14c3b`. Both roles use the existing `android-app` project. This build includes the prior Patient redesign plus the Doctor design; no separate app/project or WebView was created.

Doctor Today now shares the Patient welcome/blue-to-teal feature card and icon-led two-column metric tiles; unavailable metrics stay `--`. Active Doctor patient directory, queue/history, schedule, chart, diagnostic directory, approvals and clinic staff screens receive the same section hierarchy, 20dp gutters, rounded soft cards and themed icons. Directory and queue cards preserve full patient identity, age provenance and server-enabled actions. The consultation editor groups Overview, Notes, AI support, Assessment, Rx/labs, Summary and Follow-up in titled cards without changing its inputs or signing/recovery guards. Orders use compact section chrome, rounder cards and theme-aware type/status/urgent badge colors. Existing clinical warnings and distinct review/verification facts stay explicit. Shared read-only field typography is clearer in both roles; patient navigation, light login and read-error feedback remain intact.

UI UX Pro Max was consulted; the verified Compose guidance supported centralized Material 3 tokens. The implementation reuses the Patient design rather than applying a separate web dashboard layout. Existing native icons, font, ripples, lazy lists and role navigation remain; no new heavy images, font downloads or animation dependencies were added.

Candidate `dbe0a4fb39402ac5732c373a71094d622c486517`: **142 JVM / 54 API 36 emulator tests passed**, zero failures/errors/skips. [Native build and runtime validation](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40841564234); [real-Firebase APK build](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40841564232). XML counts, exact-source binding and artifact checksums were independently verified; phone APK signature, package/version and minimum SDK checked locally. All prior Patient/workflow/security tests remain enabled. Four new cases check Doctor hero/metric navigation with unavailable values, dark large-text patient identity/unknown age, blocked queue action versus eligible draft resume, and actual synthetic directory opening the exact patient without record writes.

Exported `doctor-care-home.png`, `doctor-care-patient-dark-large.png`, `doctor-care-queue.png` and `doctor-care-directory.png` were visually reviewed. Home/patient/queue images are isolated synthetic component previews; the directory image uses the actual screen with loopback data. Existing Patient previews were checked for shared-component regressions. These checks do not certify every physical phone/tablet/orientation, TalkBack, clinician/provider acceptance or a signed production release.

APK SHA-256: `d3831f203d6710af94cd1fd2fc6314d415f1a9e7d1b57d4c54ea4ae87334192e`. Save unfinished work before uninstalling an older preview if Android reports a signing conflict. Backend/ngrok must remain running; after a fresh install set the clinic's current reachable HTTPS `/api/v1/` URL in Server Settings. The existing Doctor and Patient accounts use the same Firebase/backend identity. No backend state/model/permission code, live clinical record, external email or payment operation was changed by this UI work.


## Android user-facing record labels - 29 October 2026

Current APK: **1.3.1-clean-labels** (code 7), `.cache/clean-labels/EHR-Nexus-Clean-Labels.apk`, Android 8.0+, same `com.example.ehrnexus` package and real `ehr-nexus-14c3b` public Firebase client configuration. Doctor and Patient interfaces remain in the existing `android-app` project.

Raw Firebase/database IDs were removed from visible chart/booking/task labels, linked-order actions, upload notices, selection fallbacks and expanded record details. A presentation-only recursive copy hides identity keys and internal actor/storage references from nested JSON rendering; source records, command bodies, record keys, API calls, authorization and signing digests remain unchanged. Medical record numbers, readable RX numbers, clinical values, units, notes, dates and review/payment states remain visible. This is display filtering, not a change to data storage or record linkage. Original protected/signed document files are still rendered as issued.

The diagnostic list filter, unassigned-source patient selection and standalone analysis dialog now use an authorized patient directory picker showing name, medical record number and recorded demographics. It retains the selected database ID internally. Existing explicit Load patient / Check patient identity / source comparison and verification gates remain in place; selecting a row does not itself assign or save a clinical record. No automatic replacement, save or analysis submission was added.

Candidate `45e864f58dee8dd4a1c7d0ce43c1681314a8f19f`: **146 JVM / 56 API 36 emulator tests passed**, zero failures/errors/skips. [Native validation](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40846008458); [real-Firebase phone build](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40846008498). Four new JVM cases check nested filtering, source immutability, medical-value/human-reference preservation and camel/snake-case identities. Two new UI cases check expanded records never show raw IDs and selecting a named patient returns the exact internal identity without a record write. All previous workflow/security/UI tests remain enabled. XML totals, source binding, hashes and APK signature/version/minimum SDK independently verified. The synthetic patient-picker screenshot was visually reviewed.

APK SHA-256: `d9bc007bff400fbc95a2ce557c7263192a870a38d45f9cb62e25106422f8ce73`. Save unfinished work before removing an old debug preview if Android reports a signing conflict. Backend/ngrok and the current reachable HTTPS `/api/v1/` address in Server Settings remain required. Synthetic cloud checks do not establish physical-device, clinician or production-release acceptance.

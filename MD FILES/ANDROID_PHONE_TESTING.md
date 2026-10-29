# Android phone testing with the real Firebase project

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

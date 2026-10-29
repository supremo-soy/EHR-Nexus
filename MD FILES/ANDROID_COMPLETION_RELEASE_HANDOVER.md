# Android completion: acceptance and release handover

29 October 2026, Asia/Manila. Applies to the Android completion roadmap, not the older backend release phases.

Phase 10 prepares the candidate, verification tools and operator handover. **It does not certify a released application.** Android compilation/JVM execution, emulator/device acceptance and signed artifact production remain deferred by the owner. No hosting, real invitation, payment, installation or publication is part of the commands already executed for this phase.

## Supported scope and evidence

Android includes Doctor and Patient roles. Secretary preparation/release and Administrator operations remain web duties. The machine-readable inventory is [feature-matrix.json](../android-app/acceptance/feature-matrix.json). It covers every C01–C06, D01–D12, P01–P08 and A01–A05 row in the original parity audit: 31 rows. Each names real implementation source and native destinations. Rows remain `source_implemented_unaccepted`; C06 remains `blocking_release_acceptance` until authentic device/artifact/reviewer evidence exists. No source inventory automatically marks a feature accepted.

Email password setup/activation uses Firebase/browser actions followed by deliberate sign-in in the app. Payment authorization uses the provider-hosted sandbox page and app-side authoritative refresh after returning; a browser return does not prove payment. Android file picking, export, share and print use explicit OS surfaces. These are deliberate external surfaces whose runtime acceptance remains pending, not native portal sign-in substitutes. No unverified App Links or automatic replay were added.

The release inspector generates private evidence templates under `.cache`. A report can pass source inventory while keeping `releaseReady: false`. Previous phase reports describe their own source snapshots. Any Kotlin, backend, frontend, dependency lock, Firebase configuration, release script or feature-matrix change changes the candidate digest and requires rebinding checks. The digest contains file hashes, not token values or key material. Local evidence is not a remote attestation system: an independent reviewer must inspect the original records and actual run outcomes rather than trusting a handwritten `passed` field.

## Commands safe to run while native checks are deferred

Run from `D:\EHR NEXUS`. Use fresh output directories; evidence tools refuse to overwrite an existing run.

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/check_android_shared.py `
  --output .cache/android-shared-new-run --node .cache/phase8-node/node.exe

.\backend-api\venv\Scripts\python.exe backend-api/scripts/android_release_acceptance.py `
  --output .cache/android-release-review-new-run `
  --shared-report .cache/android-shared-new-run/report.json
```

The first command runs the complete synthetic backend suite, web tests, web production build and static native endpoint contracts. It **does not run Gradle, native JVM tests, an emulator or a device**. The second only inspects evidence and creates blank acceptance/release-input templates. Exit code 2 means acceptance is incomplete and the report lists the pending gates; it does not mean the source inventory necessarily failed. Neither command contacts a real provider or sends email.

## Resume native checks only after the owner removes the deferral

The existing bounded native runner uses its own synthetic emulator, never a connected user's phone. It now records the broader release source digest and requires the expanded native test inventory. The new Compose cases use real native staff, request and approval forms with a loopback synthetic HTTP fixture. They test missing mail configuration, an unconfirmed invitation outcome and retained Patient/Doctor commands after failed writes. They do not replace backend authorization tests or real-device/provider acceptance.

```powershell
# Later: build/JVM/debug APK checks; emulator still explicitly deferred.
.\backend-api\venv\Scripts\python.exe backend-api/scripts/check_android_completion.py `
  --build-only --output .cache/android-native-build-new-run

# Later, with explicit permission to run the isolated Android emulator:
.\backend-api\venv\Scripts\python.exe backend-api/scripts/check_android_completion.py `
  --output .cache/android-native-runtime-new-run
```

Do not substitute older XML/APKs for failed or interrupted runs. Debug build acceptance is not signed-release or physical-device acceptance. After any repair, rerun affected tests and the shared candidate checks against the unchanged final source. If an SDK/Gradle dependency is unavailable offline, record that limitation; do not silently mark it passed.

## Configure and build a signed candidate later

The reviewed release configuration template has `apiOrigin`, `webOrigin`, `versionCode`, `versionName`, `firebaseProjectId`, `certificateSha256` and `deviceMatrix`. Fill these with the clinic's actual approved targets. Do not use sample domains or invent the device matrix/certificate. API origin must be HTTPS ending in `/api/v1/`; web origin must be an HTTPS origin. Set a version code greater than the installed/distributed candidate's code and a three-part version name. The current minimum SDK is 26 and target/compile SDK is 34; review the distribution channel's current requirements before publication. No store compliance is asserted by this prototype configuration.

The Firebase project's public Android configuration must match `android-app/app/google-services.json` and package `com.example.ehrnexus`. Native sign-in/refresh/reauthentication now read the packaged `google_api_key` resource rather than a separate hardcoded project key. Public Firebase configuration is not an Admin credential. Keep service-account keys, SMTP/app passwords, merchant secrets and private signing material outside source and APK assets.

Signing variables are `EHR_ANDROID_KEYSTORE`, `EHR_ANDROID_STORE_PASSWORD`, `EHR_ANDROID_KEY_ALIAS` and `EHR_ANDROID_KEY_PASSWORD`. Load them privately in the operator's terminal/secret manager. The keystore must be outside this workspace. No key is generated or selected automatically, and no password belongs in a Gradle property, command example, chat or committed file. Retain an independently protected backup and named key custodian. A different signing key may prevent updating an existing installation; never uninstall a user's app merely to bypass an upgrade mismatch.

After native checks are authorized and the configuration/key are ready, the explicit release runner builds an APK, embeds reviewed non-secret inputs and the source digest, then inspects its signature, package, version, debug flag and receipt. Choose an installed SDK Build Tools version and local Java 17 location; placeholders below must be replaced.

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/build_android_release.py `
  --config .cache/reviewed-release-config.json `
  --output .cache/android-signed-candidate-new-run `
  --java-home "<installed-java-17-folder>" `
  --sdk "<installed-android-sdk-folder>" --build-tools "<installed-version>"
```

This command is **not executed while builds are deferred**. It does not install or publish. Gradle refuses a release with missing signing credentials, missing explicit version/origins, mismatched Firebase project or an unbound input receipt. Debug builds retain their separate development configuration. A release-input receipt is meaningful only after signature verification against the reviewed certificate. Changing any APK bytes after signing invalidates signature acceptance; see [Android app signing](https://developer.android.com/studio/publish/app-signing) and [apksigner verification](https://developer.android.com/tools/apksigner).

## Physical-device and reviewer acceptance

Use synthetic patients and authorized test accounts. The clinic agrees the actual device/Android-version matrix before recording it. Include a small phone and larger display, at least one physical device, and a network separate from the development host. For each feature row, record the tested role, setup, steps, actual outcome, reviewer/date and private evidence hash. Missing rows remain unaccepted. Evidence must bind the exact source digest and signed APK hash, not merely a screenshot from an earlier build.

1. Install/update the signed candidate deliberately on the agreed devices. Confirm package, version, certificate, origins and Firebase project. Exercise upgrade from the prior candidate without losing unresolved draft/upload/request recovery. Keep the previous authorized APK for operator rollback planning; do not assume Android permits a lower-version downgrade.
2. Doctor: sign-in and sessions; account/signature settings; directory/chart edits; operational queue; web/native draft conflict; clinical values including unknown/false/units; reviewed prescribing; signing; exact PDF; addenda; order status; diagnostic original/provenance/correction/verification; AI limitations/currentness/feedback; scheduling; staff invitation and exact document approval/return/decline.
3. Patient: invitation/activation and sign-in; account settings; booking quote/consent; approval/payment separation; single sandbox checkout and manual app return; permitted changes; complete orders/instructions; diagnoses from clinician records; signed visits/amendments; medication states; record requests; clean/unclean original uploads and versioned replacement; exact released-document download.
4. Recover deliberately from slow/offline/timeout, HTTP rejection, an accepted write with a lost response, interrupted multipart, app background/recreation/process loss, expired sign-in, role change and account/server switch. Confirm that unresolved commands remain exact and that another account cannot see forms, local artifacts or guessed server IDs. State checks must not repost a payment, invitation or clinical command.
5. Staff invitation email: use a clinic-authorized recipient, confirm private password selection, expiry, cancellation and resend races. Check mailbox delivery independently of SMTP acceptance. A cancelled invitation's credential setup page must not imply active application access.
6. Front desk prepares a document; assigned Doctor previews the exact source/draft, signs/approves; front desk releases; Patient retrieves that exact final. Change draft/source/profile/revision during review and confirm rejection. A Patient cannot see a draft, another patient's report, a stale released version or an unclean source. Doctor approval must not perform Secretary release.
7. Clinical reviewer checks original signed SOAP, measurements/age source, prescription regimens/signature/license, lab source and verification distinction, and separately attributed amendments. AI evidence must not silently become a diagnosis or treatment. Record clinical acceptance by the real reviewer; tooling cannot supply it.
8. Test light, dark and follow-device; portrait/landscape/small and large screens; keyboard visibility; largest supported font; touch controls; TalkBack reading/focus/errors; empty/loading/failure states. Many older modules retain fixed color tokens: source-level theme preference tests do not prove whole-app dark-mode contrast. Record failures as blocking until repaired or explicitly excluded by the owner.
9. Confirm screenshot protection, disabled backup, private/expiring document cache, non-exported content provider, explicit export/share/print consent and logout/account-switch cache removal. Inspect a content URI after expiry/logout and from another account; it must not become a path traversal or long-lived credential.
10. The historical C05 Doctor Orders reader/selector limit was repaired in source on 29 October 2026. Validate forward navigation beyond 10,000 records/200 pages, previous/retry/current-page refresh, empty filtered pages with continuations, status-tab cursor reset and current-page search/count labels. Verify the indexed active-patient name-prefix selector beyond the old legacy budget, independent selected identity while paging, and direct retained-ID recovery. The selector requires the existing reviewed directory version-3 backfill/index; if unavailable it must show a setup error rather than a capped list. No live index migration is performed by the app. See the operations runbook for the reviewed setup process. Native test execution remains deferred, so do not treat synthetic backend coverage as device acceptance.

## Consolidate evidence, then review distribution separately

The acceptance template includes all 31 feature rows plus physical-device matrix, separate network, accessibility, clinician, email, sandbox return and release-configuration checks. Keep evidence under a private workspace `.cache` directory and avoid patient identifiers, secrets or signature images. Complete each entry with authentic evidence, SHA-256, source/APK linkage and an offset-aware review timestamp. Do not edit statuses to make a report green without doing the work.

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/android_release_acceptance.py `
  --output .cache/android-release-final-review `
  --shared-report .cache/android-shared-new-run/report.json `
  --native-report .cache/android-native-runtime-new-run/report.json `
  --release-config .cache/reviewed-release-config.json `
  --attestations .cache/completed-authentic-acceptance.json `
  --apk android-app/app/build/outputs/apk/release/app-release.apk `
  --apksigner "<sdk>/build-tools/<version>/apksigner.bat" `
  --aapt "<sdk>/build-tools/<version>/aapt.exe"
```

A completed evidence inspection still requires independent human review of evidence authenticity. Hosting, live merchant activation, store distribution/privacy disclosures and production operations remain governed by the general deployment plan and explicit authorization. No app is published by this inspector. Keep the release candidate frozen after final checks; any source/input/artifact change requires another evidence run.

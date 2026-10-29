# Android cloud testing

The `Android cloud build and emulator tests` workflow runs on GitHub-hosted Ubuntu rather than the developer's PC. Its definition is `.github/workflows/android-native.yml`.

## Start a run

1. Sync the current Android source, new source/test files, shared `security-tests/fixtures/android-*-contract.json` fixtures and workflow to the intended GitHub branch. An older remote checkout will not test the current local implementation. Review the commit for private data and credentials; do not upload `.env`, service accounts, signing keys, local caches or clinical records.
2. A push that changes Android source or its fixtures/workflow automatically starts the job. After the workflow exists on the repository's default branch, it can also be started from **Actions > Android cloud build and emulator tests > Run workflow**, selecting the intended branch.
3. Open the run to inspect the build and emulator steps. Download `android-native-<run ID>` for the JSON summary, test reports and debug APKs. Failed and incomplete runs remain failed; the JSON checks require at least 137 JVM tests and 36 instrumentation tests, with no failures or skips.

The job uses JDK 17, the project's Gradle wrapper, a fresh API 36 Google APIs x86_64 emulator and synthetic Firebase configuration. The native journey tests use an isolated loopback HTTP fixture. There are no production secrets or release-signing inputs in this workflow. Build dependencies and the emulator image are downloaded on the cloud runner. Artifacts expire after seven days. GitHub runner availability, Actions permissions and account billing/minute allowances apply.

This workflow builds debug/test APKs and runs automated native tests. Passing it does not establish signed-release, physical-device, real email/payment-provider or clinician acceptance. The debug APKs contain synthetic configuration and are test artifacts, not clinic deployment builds. Its commit-bound `android-native-results.json` is cloud test evidence, not an automatic substitute for the separate release acceptance packet.

## Current status (29 October 2026)

The local native test attempt exposed and repaired Kotlin compilation errors in the protected document provider, ViewModel factory helpers and diagnostic notes updater. A subsequent attempt assembled the debug app APK, then exposed an older Gson selection in the instrumentation classpath. Gson 2.10.1 is now explicitly declared to align the app and tests; that fix still requires a completed build.

At the owner's request, the fourth local attempt was stopped to release CPU and memory. JVM and emulator acceptance did not complete and must not be reported as passing. The cloud workflow has been prepared and statically checked locally. It has not yet been uploaded or executed; authenticated repository/Actions access and a synced current branch are needed before a cloud result exists. Existing `.cache/android-native-acceptance-20261029-attempt*` logs are local diagnostic history, not passing evidence.

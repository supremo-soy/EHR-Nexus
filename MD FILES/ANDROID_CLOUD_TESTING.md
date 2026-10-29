# Android cloud testing

The `Android cloud build and emulator tests` workflow runs on GitHub-hosted Ubuntu rather than the developer's PC. Its definition is `.github/workflows/android-native.yml`.

## Start a run

1. Sync the current Android source, new source/test files, shared `security-tests/fixtures/android-*-contract.json` fixtures and workflow to the intended GitHub branch. An older remote checkout will not test the current local implementation. Review the commit for private data and credentials; do not upload `.env`, service accounts, signing keys, local caches or clinical records.
2. A push that changes Android source or its fixtures/workflow automatically starts the job. After the workflow exists on the repository's default branch, it can also be started from **Actions > Android cloud build and emulator tests > Run workflow**, selecting the intended branch.
3. Open the run to inspect the build and emulator steps. Download `android-native-<run ID>` for the JSON summary, test reports and debug APKs. Failed and incomplete runs remain failed; the JSON checks require at least 137 JVM tests and 36 instrumentation tests, with no failures or skips.

The job uses JDK 17, the project's Gradle wrapper, a fresh API 36 Google APIs x86_64 emulator and synthetic Firebase configuration. The native journey tests use an isolated loopback HTTP fixture. There are no production secrets or release-signing inputs in this workflow. Build dependencies and the emulator image are downloaded on the cloud runner. Artifacts expire after seven days. GitHub runner availability, Actions permissions and account billing/minute allowances apply.

This workflow builds debug/test APKs and runs automated native tests. Passing it does not establish signed-release, physical-device, real email/payment-provider or clinician acceptance. The debug APKs contain synthetic configuration and are test artifacts, not clinic deployment builds. Its commit-bound `android-native-results.json` is cloud test evidence, not an automatic substitute for the separate release acceptance packet.

## Current status (29 October 2026)

The current source, fixtures, fixes and workflow are pushed to the private repository on `codex/android-cloud-validation`. Existing Git Credential Manager authentication was used without printing or storing credentials. [Cloud run 40802530505](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40802530505) passed on native code/test commit `5c5971d2d3f73340597e478250286715306a9a35`:

- Both debug app and instrumentation APKs built successfully.
- All **137 JVM tests passed**, with zero failures, errors or skips.
- All **36 instrumentation tests passed** on the fresh API 36 emulator, with zero failures, errors or skips.
- The cloud emulator was shut down after testing.

The downloaded artifact's XML counts, APK SHA-256 values and local native-source match were independently checked. Evidence: `.cache/android-cloud-final/report.json`, `.cache/android-cloud-artifact-12867171728.zip` and the [GitHub artifact](https://github.com/PaulBrad-Leigh/EHR-Nexus/actions/runs/40802530505/artifacts/12867171728). These are synthetic debug test artifacts, not deployment APKs. They contain synthetic Firebase configuration. Documentation-only commits after the tested commit do not change native source or fixtures.

The runs found and repaired a nullable FileProvider return, non-reified ViewModel factory helpers, a diagnostic notes setter JVM-signature clash, mismatched transitive Gson selection and cancellation propagation from invalidated Doctor Orders reads. An obsolete web-only reauthentication assertion was aligned with native confirmation. Emulator harness fixes preserve the real test activity registry under the synthetic context wrapper and scroll fields only when required, while keeping visibility assertions and the full test suite.

Cloud infrastructure repairs explicitly select `platform-tools` instead of Google's retired `tools` package, enable branch-local Gradle/build caching and reclaim unused preinstalled .NET/NDK toolchains on the disposable Linux runner. A 15 GB preflight prevents repeating the observed emulator userdata disk-space failure. No tests were excluded to make the run pass.

## Guarded local emulator attempt

At the owner's request, one local emulator was tried without a local Gradle build. It used checksum-verified matching cloud APKs, a dedicated fresh AVD/port, below-normal process priority and one virtual CPU. A watchdog required at least 768 MB physical/2 GB commit headroom and stopped the owned emulator after free physical RAM fell to 642 MB. Android did not finish booting, so no local instrumentation pass was recorded. The emulator stopped, physical RAM recovered to about 3 GB and its disposable AVD disk files were removed. The report remains in `.cache/android-guarded-20261029-094051/report.json`. More local emulator attempts need additional memory headroom; the completed cloud run supplies the automated runtime result.

These results supersede earlier native-test deferrals. Physical-device, full feature-by-feature/provider/clinician acceptance and signed-release verification remain separate requirements. The existing historical Firebase credential finding remains documented in `SECURITY_PHASE_1_CREDENTIAL_PROTECTION.md`; the current staged source credential scan passed, but history was not rewritten and cloud key revocation was not certified by this task.

# Phase 8: dependency and build security

Implemented locally on 17 October 2026. The web/build dependency fixes, test-tool updates, immutable pins and fail-closed CI gates are delivered. **Container release acceptance remains blocked by known high-severity Linux base-image findings.** This document does not clear those findings or certify a deployable release.

## Dependency and CSS changes

The frontend now uses Tailwind CSS 4.3.3 and the official matching Vite plugin. The old Tailwind 3 PostCSS configuration, Autoprefixer dependency and obsolete JavaScript theme configuration were removed. Both the application and isolated quality-browser Vite configurations use the same compiler integration.

Tailwind 4 targets Chrome 111+, Safari 16.4+ and Firefox 128+; older browsers require a separate reviewed compatibility approach.

The established sRGB colors and brand/font tokens live in `frontend-web/src/styles/theme.css`. Class-based dark mode, border/placeholder defaults and keyboard focus styles remain explicit. Deprecated opacity classes and renamed shadow/radius/outline/gradient utilities were migrated using the upstream upgrade guidance. The EmptyState illustration's JavaScript `ring` property remains a property, not a renamed utility.

Firebase CLI tooling is pinned to 15.34.0. The test graph uses patched gRPC 1.14.6, basic-ftp 6.2.3 and Chokidar 4.0.3. The installed graph has only Firebase CLI as a Chokidar consumer. Its inspected watcher call sites use concrete rule files or directories, which retain the required API in Chokidar 4; the vulnerable glob parser is absent. Two real filesystem-event tests verify file/directory changes and watcher teardown. Real emulator workflows and direct-denial tests also pass. This is not blanket acceptance of unrelated Firebase Hosting/Functions deployment workflows.

Node 24.22.0 is the recommended runtime in `.nvmrc`, CI and the README. The package engine minimum remains 24.15.0 for existing installations. An official checksum-verified Node 24.22 executable was used from the ignored test cache; the user's global Node installation was not replaced.

## Audit gate and moderate tooling review

`security-tests/quality/dependency_security.py` checks:

- Complete frontend lockfile, including build dependencies.
- Frontend runtime-only lockfile scope.
- Complete security-test tooling lockfile.
- Backend and AI Python lockfiles.
- The audit tool's own pinned Python lockfile.
- Immutable CI action and release base-image pins.

Unknown/unavailable/malformed audits, contradictory counts, timeouts and skipped Python dependencies fail closed. Every npm high/critical finding blocks; Python findings of any severity block because pip-audit does not supply a reliable severity classification. Output retains only allowlisted package/advisory/count metadata, not raw tool stderr, registry configuration, paths or exception messages.

The frontend full and runtime graphs have zero reported advisories. Backend, AI and audit-tool Python locks have zero reported known vulnerabilities at this check. Security-test tooling has **five moderate findings and zero high/critical**: `@google-cloud/pubsub`, `@opentelemetry/core`, `firebase-tools`, `gaxios` and `uuid` in the CLI's Google Cloud/HTTP/telemetry chain.

Those moderate findings are tracked in `security-tests/quality/dependency-tooling-review.json`, owned by the EHR Nexus engineering maintainer, with exposure, mitigation, resolution and an expiry of **31 October 2026, 00:00 UTC**. The review matches the exact lockfile hash and package list. Changed locks, additional findings, higher severity, unavailable evidence or expiry block the review gate. It cannot waive high/critical findings. The mitigation confines test runs to loopback/demo fixtures and excludes the CLI from shipped application images; it does not authorize cloud operations or declare the CLI universally safe. Recheck compatible upstream updates before expiry rather than forcing incompatible Google HTTP/auth/telemetry major versions.

## CI and image security

All referenced GitHub actions are pinned to immutable 40-character revisions resolved from their official repositories. Existing read-only workflow permissions remain in place. The dependency job no longer treats an unsuccessful full build-tool audit as a successful result. It uploads the redacted dependency report even when the gate fails.

Release Python, Node, nginx and Redis images are pinned to official registry digests. The web runtime was moved to the current stable Alpine nginx image. The Node 24.22 build base reduces the earlier Node 24.15 base's high findings from 17 to four. The Python version remains 3.12; the supported Bookworm alternative was investigated but had more high findings, so that distribution change was not adopted.

CI builds and scans the gateway, AI, final web image **and the web build stage**, plus the pinned Redis infrastructure image. Pinned Trivy 0.76.0 scans OS and library vulnerabilities, fails on high/critical, includes unfixed findings and retains image reports. No ignore-unfixed setting or vulnerability exception hides the results.

Local public-image scans used a checksum-verified official Trivy binary and an isolated empty Docker credential directory. Exact pinned Linux/amd64 base-image results:

| Image scope | High | Critical | Current result |
| --- | ---: | ---: | --- |
| Python 3.12 slim, used by API/AI | 44 | 0 | Blocked; scanner lists no fixes for these entries |
| Node 24.22 Alpine web build base | 4 | 0 | Blocked; three have listed fixes, one has no listed fix |
| Stable Alpine nginx web runtime | 0 | 0 | Base scan passes |
| Redis 7.4 Alpine infrastructure | 2 | 0 | Blocked; OpenSSL fixes are listed but not present in the pinned image |

The Redis findings affect `libcrypto3` and `libssl3` (CVE-2026-84782, with 3.3.7-r2 listed as the fix). A rebuilt compatible Redis 7.4 image or a reviewed patched derived image must be scanned before release; no untested Redis major upgrade was forced.

The remaining Node findings are bundled npm dependency advisories, not the frontend application lock graph. The Python findings are Linux OS packages. Neither count is a finding against the running Windows prototype's package set. They still matter to an eventual container release and remain blockers.

The four Node entries are two `brace-expansion` advisories, one `undici` advisory and one `http-cache-semantics` advisory. The Python entries include util-linux-related packages, ncurses, libacl, systemd/udev libraries and perl-base. See [the retained redacted base-image findings](SECURITY_PHASE_8_IMAGE_FINDINGS.json) for exact image digests, package versions and CVEs. Do not remove essential OS packages, force untested library majors or suppress unfixed advisories merely to make a scan green.

**Full locally built release-image scans were not possible:** this computer has no functioning Docker CLI/daemon (the discovered `docker` file was empty). Public base-image scans are not substitutes for built-image/OS acceptance. The CI gates are implemented but were not executed on GitHub by this local work. Hosting, cloud IAM/rules, merchant configuration and credential rotation were not changed.

## Verification

Local results:

- 644 backend tests passed, including seven new audit-gate regressions. The focused gate tests also cover malformed/empty evidence and exact-lock review expiry.
- 665 browser tests across 65 files passed on both the existing Node 24.15 runtime and isolated Node 24.22 runtime.
- Web lint passed with the existing 38 warnings and zero errors. Production builds and existing initial/chunk JavaScript budgets passed on both runtimes. The migrated CSS is 145.47 kB raw / 21.85 kB gzip; the earlier Phase 7 build recorded 104.49 kB / 17.72 kB. This compiler-related stylesheet increase is recorded rather than described as a size reduction.
- Four-role real API/Auth/Firestore browser checks passed before and after migration: doctor orders, secretary patient directory/registration dialog, patient appointments and administrator users. Both themes and 1280/390-pixel widths are covered, including focus, overflow and automated WCAG contrast checks.
- Each capture produced 17 screenshots. All 16 audited role/theme/width states have zero recorded accessibility violations. Screenshot dimensions match; the largest measured changed-pixel proportion is 1.4316% at an eight-level channel tolerance. Representative desktop and mobile-dialog screenshots were visually inspected; this does not replace human screen-reader or physical-device acceptance.
- 42 real local Firestore workflow integration tests and 20 direct Firestore denial tests passed with the upgraded CLI. Two concrete-path watcher compatibility tests passed.
- The Phase 7 verification runner now anchors subprocess working directories to its own directory, so root invocation does not incorrectly look for `run-phase2.mjs` in the repository root.

Artifacts are under ignored `.cache/security-phase8-*` and `.cache/quality/phase8`, with redacted lockfile audit results at `.cache/quality/dependency-security.json`. CI retains its own exact-run artifacts. Historical frozen candidates are stale after these source changes; create a new integrated candidate during Phase 10.

## Run the checks

From the repository root, using the recommended Node runtime:

```powershell
npm --prefix frontend-web ci
npm --prefix security-tests ci
py -3.12 -m venv .cache/dependency-audit-venv
.\.cache\dependency-audit-venv\Scripts\python.exe -m pip install -r security-tests/quality/requirements-audit.lock.txt
.\.cache\dependency-audit-venv\Scripts\python.exe security-tests/quality/dependency_security.py
.\backend-api\venv\Scripts\python.exe -m unittest discover -s backend-api/tests -p test_security_hardening_phase8.py -v
npm --prefix frontend-web run lint
npm --prefix frontend-web run build
Set-Location security-tests
node --test quality/watcher.test.mjs
npm run test:drafts -- --maxWorkers=2
Set-Location ..
```

The browser migration runner uses only the dedicated `demo-ehr-nexus` Auth/Firestore emulators. Never redirect it or reset-style tests to a clinic project. From the root, after installing Java 21 and the emulator tools:

```powershell
$env:EHR_TEST_PYTHON=(Resolve-Path backend-api/venv/Scripts/python.exe).Path
$env:NO_UPDATE_NOTIFIER='true'
node security-tests/node_modules/firebase-tools/lib/bin/firebase.js emulators:exec --only auth,firestore --project demo-ehr-nexus --config firebase.quality-tests.json "node security-tests/quality/run.mjs --phase8-ui"
```

Windows installations can use a dedicated ignored `XDG_CONFIG_HOME` and existing `FIREBASE_EMULATORS_PATH` cache when needed; do not change service credentials to run emulator tests. Stop only owned test services after a run. Restart existing Vite processes after installing the updated dependencies; do not launch a duplicate clinic stack.

## Remaining release work

The implementation can be reviewed locally, but **Phase 8 release acceptance is not complete**. Resolve or independently review the remaining base-image advisories with a named operator, exposure analysis, mitigation and bounded expiry; build the exact candidate and pass the required image gates. This implementation adds no high/critical waiver. Recheck the moderate CLI review before its expiry. Independent visual/device acceptance and the integrated security release packet remain separate Phase 10 work.

Official references: [Tailwind Vite integration](https://tailwindcss.com/docs/installation/using-vite), [Tailwind upgrade and browser requirements](https://tailwindcss.com/docs/upgrade-guide), [braces advisory](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm), [Trivy image scanning](https://trivy.dev/latest/docs/target/container_image/).

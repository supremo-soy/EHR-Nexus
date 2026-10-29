# Current quality acceptance register

Updated 17 October 2026. Scope: roadmap engineering Phases 1?10; hosting is deferred by the user. Doctor, Secretary, Patient, and Administrator roles only. This register separates local source/synthetic verification from hosted CI, deployed staging, provider acceptance, devices, and clinical approval. It does not raise the system score by itself. Delivery and acceptance instructions are in [PHASE_3_BACKEND_QUALITY.md](PHASE_3_BACKEND_QUALITY.md), [PHASE_4_FRONTEND_QUALITY.md](PHASE_4_FRONTEND_QUALITY.md), [PHASE_5_SECURITY_PRIVACY.md](PHASE_5_SECURITY_PRIVACY.md) and [PHASE_6_PAYMENT_ACCEPTANCE.md](PHASE_6_PAYMENT_ACCEPTANCE.md).

## Baseline and repeatability

The reproducible inventory is [QUALITY_FEATURE_INVENTORY.json](QUALITY_FEATURE_INVENTORY.json); permissions and data/command conventions are in [QUALITY_CONTRACTS_AND_PERMISSIONS.md](QUALITY_CONTRACTS_AND_PERMISSIONS.md). Initial inventory identified 37 explicit web routes, 105 API endpoints, 98 frontend API methods, and 35 literal collection names. Dynamic/conditional controls are source candidates and require rendered acceptance; this is not a claim that every state of every button has been manually inspected.

`security-tests/quality/baseline.py` saves timestamp, runtime, source revision, dirty-worktree flag, exit codes, and logs under `.cache/quality/baseline`. Run suites serially on constrained hosts. Set temporary directories inside the workspace for Windows tests. `npm run test:quality` starts the dedicated demo Auth/Firestore emulators plus the actual web app and API; no production authentication shortcut is present. Test-only helpers are confined to the separate guarded server and are never imported by production.

## Findings and disposition

| ID | Type / severity | Reproduction and affected flow | Action / owner | Verification and rollback |
| --- | --- | --- | --- | --- |
| Q31 | Confirmed payment recovery gap / high | Provider payment succeeds but its callback is missed; saved checkout has no automatic provider polling and administrator UI cannot reconcile it | Engineering: bounded saved-session polling and administrator recent-auth recovery screen; share authoritative settlement transaction; no checkout POST on recovery | Missed-callback browser journey, real Firestore indexed poll and duplicate/late/mismatched-resource regressions. Roll back worker/UI/API together, retaining session IDs and held attempts. |
| Q32 | Confirmed refund recovery gap / high | Provider returns a refund ID, but applying the outcome fails; the ID could be discarded and its command remain unconfirmed | Engineering: save the validated provider ID before ledger application, retrieve uncertain commands with IDs, handle classic refund events | Lost-ledger-step regression and retrieved-status/event replay tests settle funds once; no replacement refund on uncertainty. Preserve refund IDs/history in rollback. |
| Q33 | Confirmed deployment gap / high | Backend image omitted the JSON policy required to price appointments | Engineering: copy the exact runtime demo policy; exclude release evidence from build contexts; optional isolated sandbox secret mounts | Source/config checks and production guards; actual image/hosted ingress verification remains pending. |
| Q34 | Missing provider/live accounting acceptance / release gate | Synthetic callbacks do not establish merchant method activation, wallet/card challenges, actual refunds, payouts or bank settlement; live adapter and clinic approvals remain absent | Merchant owner, accounting owner and release operator: execute Phase 6 matrix and separate reviewed live implementation | Evidence checker starts blocked; sandbox/live keys and endpoints are separate, runtime rejects live mode. No real-money test or waived approval. |
| Q26 | Missing sensitive-action protection / high | A still-valid older sign-in could change account access, reconcile payments or export audit data without renewed identity confirmation | Engineering: five-minute server gate before handler IO; password confirmation retains inputs and replays only the explicit precondition once | Endpoint, identity-switch, refresh, cancellation and actual browser wrong/correct password regressions. Roll back client/server together with equivalent protection. |
| Q27 | Confirmed document-validation gap / high | File signature alone accepted a malformed or active document; unsafe download paths and inline execution needed explicit defenses | Engineering: bounded format parsing, reject active/container payloads, symlinks and unsafe names; attachment sandbox headers | Spoofed/active PDF, DOCX expansion/macro/XML and release/ownership regressions. Malware scanning/quarantine remains a deployment gate; historical files retained. |
| Q28 | Confirmed sanitizer/export gap / high | Sanitizer fallback used incomplete pattern stripping; audit CSV trusted client-selected row contents and lacked a server export event | Engineering: escape entire value on sanitizer failure; reread bounded audit IDs server-side, neutralize formulas, export metadata and append audit event | Sanitizer failure, server reread, formula, stale-sign-in and append-only tests; retain audit and clinical history during rollback. |
| Q29 | Dependency advisories / high, open build-tool scope | Full frontend audit retains five high and two moderate findings in Tailwind 3's build-only glob/parser chain | Engineering: isolated trusted bounded builds; migrate to Tailwind 4 or a tested upstream patch. No accepted exception is claimed | Runtime and both Python locks have zero known findings at review time; complete tooling report retained. Phase 5 no-high exit criterion remains unmet. |
| Q30 | Missing deployed/independent security evidence / release gate | Local checks cannot establish IAM, MFA recovery, reset-email delivery, malware clearance, alert delivery, privacy policy or deployed rule/ingress enforcement | Identity/release/security operators, clinic privacy lead and independent reviewer: execute Phase 5 evidence matrix | Pending; single-clinic deployment only, no live settings or records changed. No compliance or 9/10 claim. |
| Q21 | Confirmed accessibility/navigation defect / medium | Workspace Home breadcrumb had no accessible name and Patient Workspace linked to an unmounted route | Engineering: name Home and route workspace to the current patient's overview while preserving encounter context | Breadcrumb navigation regression and browser axe audit. Revert with equivalent accessible, patient-scoped navigation. |
| Q22 | Confirmed contrast defect / medium | Primary text on pale blue, white text on teal buttons and muted admin sidebar links fell below AA contrast in supported themes | Engineering: deepen light primary/teal tones, preserve dark sidebar text, remove transient body text-color interpolation | Both-theme axe audit and target-size layout suite. Revert with equivalent measured contrast. |
| Q23 | Confirmed notification accessibility defect / medium | Failure toast disappeared automatically and global announcements were hidden by dialog background isolation | Engineering: retain errors, pause focused/hovered success notifications and keep a separate live region outside inert background | Shared component tests, dialog keyboard browser check; rollback must retain accessible recovery text. |
| Q24 | Enhancement / medium | Initial JavaScript eagerly included all portal layouts and Firestore client code; API bridge mixed 100 public operations | Engineering: defer route-specific libraries, enforce size budgets, extract seven API domains behind unchanged facade | Measured before/after module graphs, full frontend and connected browser suites. No database migration; rollback facade/transport/domains as one reviewed patch. |
| Q25 | Missing human/performance acceptance / release gate | Automated accessibility and bundle checks do not prove actual screen-reader usability, 200% browser zoom, representative user success or mobile field vitals | Release/UX operator: execute the Phase 4 manual acceptance matrix and profiled production/pilot measurements | Pending; thresholds and required roles remain unchanged. No 9/10 score inferred. |
| Q01 | Confirmed defect / high | Actual browser rapid typing produced missing characters in rich-text SOAP content that was then signed | Engineering: distinguish acknowledgements of emitted editor content from external replacements | Exact typed text and stored signed SOAP asserted in connected browser test. Roll back editor change only with equivalent data-loss protection. |
| Q02 | Confirmed defect / high | Browser reload/restore followed by lazy workspace navigation offered the already-restored server draft again and blocked continuation | Engineering: preserve loaded scope/revision across effect reconnection; invalidate obsolete reads | Preserved Activity lifecycle and out-of-order reload regressions plus full browser save/restore/navigation/signing. Roll back only with an alternative preserved-state contract. |
| Q03 | Tooling defect / low | Full lint included ignored `.cache` preview files, yielding 13 errors unrelated to production source | Engineering: exclude generated cache, retain all application lint rules | Full lint baseline; cache can be deleted without altering release source. |
| Q04 | Stale test / low | AI contract expected parser 2.1.0 while the shared parser is 2.2.0 | Engineering: assert the shared parser version at the service boundary | Full AI service contract suite; no parser logic changed. |
| Q05 | Misleading UI text / medium | Appointment policy said refund tools would be connected later and implied unconditional deadline release | Engineering: explain clinic-managed changes and safe checkout closure | Request modal regression/build and source contract review. Policy math/accepted versions unchanged. |
| Q11 | Confirmed contract defect / medium | Signing a paid appointment updated status but left bookingStatus confirmed | Engineering: update both booking state fields atomically, preserve paid status | Backend completion/replay regression and connected browser terminal-state assertion. |
| Q12 | Test isolation defect / medium | Older concurrency fixture mocked checkout creation but not the newer session lookup, and could inherit local provider configuration | Engineering: simulate lookup, reject unexpected payment transport, isolate uploads/configuration, use future fixture dates and dedicated allowlisted ports | Full emulator suite and local guard tests; production payment code unchanged by this fixture repair. |
| Q06 | Missing evidence / high | Authentication browser smoke did not exercise complete signed/paid/document workflows | Engineering: isolated actual-API/Auth/Firestore browser acceptance, retained in CI | Journey evidence below; provider transport is explicitly simulated, not provider acceptance. |
| Q07 | Missing external acceptance / release gate | Local modified worktree is not hosted clean-checkout CI or deployed staging | Release operator: run the configured workflow on the exact reviewed source and exercise staging | Pending hosted execution; no deployment or commit/push is implied by local tests. |
| Q08 | Missing clinical evidence / release gate | Current model card remains not-approved; no independent clinical calibration/validation recorded | Clinical reviewer plus data/engineering owner: roadmap Phase 8 | ML remains disabled; synthetic predictions/feedback do not constitute clinical evidence. |
| Q09 | Missing provider acceptance / release gate | Local callback checks simulate provider transport; live collection remains unsupported | Merchant owner/operator: roadmap Phase 6 | Keep sandbox-only gate; actual method/refund/settlement acceptance recorded separately. |
| Q10 | Remaining usability/operations scope / release gate | Whole-app screen-reader, physical-device, production-volume, restore and monitored pilot acceptance not established | Relevant operator/reviewer: roadmap Phases 4-5 and 7-10 | Record exact environment, reviewer and evidence before claiming production readiness. |
| Q13 | Confirmed integrity defect / high | Account-creation commit acknowledgement lost: previous cleanup could delete Auth even after profile/patient committed | Engineering: reserve UID and durable journal, create disabled, read authoritative outcome, serialize access changes, fence primary writes and recovery | Lost-ack, revocation/compensation failure, collision and stale-operation regressions; real per-account lock race. Operator must stop the original execution before manual reconciliation. |
| Q14 | Confirmed integrity defect / high | Concurrent staff patient updates could overwrite a newer field without a source revision | Engineering: opaque patient version and required expectedVersion; update both web callers | Real two-client race has one 200 and one 409; missing/stale versions preserve the saved patient. |
| Q15 | Confirmed integrity defect / high | Upload metadata commit could succeed before a lost response, then cleanup deleted the source file | Engineering: retain committed/uncertain sources; remove only after confirmed metadata absence | Lost-commit-ack endpoint regression retains the source and metadata. Untracked files require operator review. |
| Q16 | Confirmed contract/connection defects / medium | Draft creation validated appointment outside its transaction; profile silently ignored unsupported fields; malformed IDs/aliases/deep merges could fail ambiguously | Engineering: transactional linkage checks, explicit input contracts, bounded identity traversal | Full backend suite and specific malformed-contract/merge tests; signed snapshot/addendum concurrency remains intact. |
| Q17 | Confirmed pagination defects / medium | Deleted cursor anchor invalidated paging; includeArchived default differed in indexed mode; compatibility overflows could be remapped to 500 | Engineering: frozen filter-bound cursor, explicit all-status query, preserve 503 budget failures and filter dates before the cap | Real duplicate-name/deleted-anchor/archive/filter tests; 2,000-row page uses 51 reads. Live cursors are not historical snapshots. |
| Q18 | Confirmed worker scheduling defects / medium | Pending jobs always preceded abandoned jobs; long OCR blocked payment maintenance in the same loop | Engineering: alternate task classes; independent payment lane, separate heartbeat, bounded per-state work and isolated stage errors | Real fairness/recovery tests and payment-stage failure regression. Hosted payment-latency capacity remains unverified. |
| Q19 | Missing recovery tooling / medium | Historical cross-patient/identity/attachment anomalies lacked a current dry-run register and guarded derived-field rollback rehearsal | Engineering: offline issue-code report; no clinical changes; CAS checkpoint/preimage, audited apply/rollback | Synthetic report: one deliberately wrong-patient link, three derived proposals, zero clinical writes. Real Firestore restores exact preimages and refuses later edited rows. |
| Q20 | Capacity acceptance / release gate | Legacy lists remain intentionally capped; no forecast, hosted load profile or approved staging export supplied | Release operator: reviewed backfill/index activation, partitioning where required, production-shaped p95 and staging rehearsal | Explicit 503 above compatibility/report budgets; no silent truncation. Local 0.406s directory sample is not a p95/SLA claim. New account-recovery index is declared, not deployed by this task. |

No unresolved confirmed critical/high issue discovered during these phases is silently waived. Newly discovered defects must be added here and either fixed with regression evidence or explicitly block the affected release scope.

## Connected journey evidence categories

| Journey | What is exercised | Evidence category / limitation |
| --- | --- | --- |
| Patient appointment through signing | Real browser request/quote -> secretary approval -> real checkout attempt with simulated provider -> signed callback and duplicate delivery -> doctor typed summary -> server save/reload/restore -> lab order and synthetic prescription with prescribing review -> lost signing acknowledgement -> unchanged retry -> signed patient history | Local browser + real Auth/Firestore emulators + actual API transactions. Provider authentication/settlement and deployed clinic acceptance remain separate. |
| Document upload and verification | Patient selects PDF and owned order -> server upload/link -> actual saved-PDF extraction through task claim/finish -> secretary verification denied -> doctor corrects value and verifies -> patient record display -> other-patient denial | Local browser/API/emulator plus real PDF text extraction. Scanned-image OCR benchmark/clinical accuracy is not established. |
| Accounts, session invalidation and audit | Admin creates Auth/profile account, deactivates it, old token loses access, audit shows the mutation | Actual emulator Auth verification and API/Firestore; deployed IAM/token configuration still needs staging acceptance. |
| Feedback review | Authorized stored synthetic prediction -> feedback POST -> admin outcome review -> trainingEligible remains false -> patient denied | Local actual API/browser persistence; not a clinical prediction/evaluation result. |
| Request and release | Patient submits -> secretary processes/prepares source -> release -> owner download and other-patient denial | Local browser/API/emulator; official clinical certificate signing is separately covered by existing request tests, not automatically approved by record-copy release. |
| Denial and outages | Cross-role route/API denial and failed reads visibly recover rather than displaying empty success | Browser and API checks with actual identities; failed-read transport injected deliberately. |
| Concurrency and private drafts | Two clients racing booking/signing/payment/refund/revisions; clear/recovery cannot restore stale state | Real Firestore emulator transaction suite and component tests. This is not a claim of manual multi-device usability acceptance. |

## Phase 1-2 evidence recorded during implementation

Initial backend baseline: **457 unit/endpoint tests passed** with a writable workspace temporary directory. Initial frontend baseline: **596 component/contract tests passed across 56 files**. These totals overlap existing targeted suites and must not be added to them.

Final local checks completed on 16 October 2026, using Windows 11, Python 3.12.10 and Node 24.15.0. The worktree is modified on base revision `6c5b8eb728d04bdad931c9bfe41ccef1a5055e7f`; generated source hashes identify the reviewed source separately from that base revision. Logs/reports below are local generated evidence, not tracked release artifacts.

The following table records the earlier Phase 1-2 run. Generated baseline log/report filenames are reused by subsequent runs; current Phase 3 results below supersede them. Do not use an earlier count as the current contents of a reused artifact.

| Check | Final result | Local evidence |
| --- | --- | --- |
| Backend unit/endpoint suite | 458 passed | `.cache/quality/baseline/backend-report.json`, `backend-1.log` |
| Frontend component/contract suite | 598 passed across 56 files | `.cache/quality/baseline/web-report.json`, `web-2.log` |
| Actual browser/Auth/Firestore journeys | 7 passed, no failures/skips/pending; final run 08:15 UTC | `.cache/quality/journeys-report.json`, `security-tests/.quality-journeys.log` |
| Firestore authorization rules | 16 passed | `security-tests/.quality-emulator-baseline.log` |
| Real Firestore transaction/workflow suite | 27 passed | `security-tests/.quality-emulator-baseline.log` |
| Test-server isolation guards | 3 passed | `node --test security-tests/quality/guards.test.mjs` |
| AI service contracts | 10 passed | `.cache/quality/baseline/ai-report.json`, `ai-1.log` |
| Draft privacy checks | 2 passed | `.cache/quality/baseline/privacy-report.json`, `privacy-1.log` |
| Synthetic diagnostic regression gate | Passed; no clinical accuracy conclusion | `.cache/quality/baseline/regressions-report.json`, `synthetic-regressions.json` |
| Frontend lint / production build | Passed; 0 lint errors, 41 existing warnings; bundle-size warning remains | `.cache/quality/baseline/web-1.log`, `web-3.log` |
| Generated source inventory | Regeneration/check passed | `node security-tests/quality/inventory.mjs --check` |

The final browser run includes the completion-state contract fix and a synthetic medication order with doctor review. The browser suite passed twice during implementation; this remains local repeatability evidence. Dedicated test services were shut down after the run. Production build output was checked for the test-only helper routes and fixture credentials; those fixtures are absent. No live provider, real-money collection, production accounts, or patient records were used.

Hosted clean-checkout CI and deployed staging are **pending**, regardless of local success. The new `quality-journeys` CI job is configured to install locked dependencies, use a demo project, run actual browser journeys, and retain synthetic evidence. It must pass remotely on the reviewed source before satisfying that release criterion.

## Phase 3 local evidence

Current generated inventory: **37 web routes, 107 API endpoints, 100 frontend API methods, 39 literal collection names**. Test-only routes remain confined to the guarded harness. The inventory now hashes migration scripts and worker entry points as well as application/test sources; it normalizes text line endings for cross-platform checks.

| Check | Result / evidence |
| --- | --- |
| Backend suite | 472 passed, `.cache/quality/baseline/backend-report.json` and `backend-1.log` |
| Frontend suite | 601 passed across 56 files, `.cache/quality/baseline/web-report.json` and `web-2.log` |
| Frontend lint / build | Passed, 0 lint errors and 41 existing warnings; large-bundle warning remains (`web-1.log`, `web-3.log`) |
| Focused admin/patient components | 45 passed; overlaps the full suite, `security-tests/.quality-phase3-web-focused.log` |
| Firestore workflows | 34 passed; includes seven added concurrency/recovery checks, `security-tests/.quality-phase3-emulator.log` |
| Final recovery/rollback verification | 2 focused real-Firestore cases passed after the final primary-write fence and timestamp normalization changes; overlaps the 34-case suite, `security-tests/.quality-phase3-final-recovery.log` |
| Guarded test server | 3 isolation checks passed |
| Offline integrity example | One deliberately wrong-patient reference, three directory/expiry proposals, zero clinical writes; `.cache/quality/phase3-integrity-report.json` |
| Browser acceptance | 7 passed, no failed/skipped/pending, final run 09:22 UTC; `.cache/quality/journeys-report.json`, `security-tests/.quality-phase3-journeys.log`. Earlier attempt failed during emulator reset before application assertions; setup now has a 45-second backend timeout and 90-second fixture request timeout. |

The local emulator migration rehearsal uses synthetic records and exact preimage comparison. No live records were exported or migrated, no clinic Auth identities were changed, no production indexes were deployed, and no user backend/worker was restarted. Phases 1-2 AI/privacy/rules results are historical evidence for those unchanged subsystems, not new Phase 3 reruns. New default-deny collections remain inaccessible through direct client Firestore rules.

## Phase completion status

Phases 1-2 are implemented and verified locally: source inventory, contracts, a prioritized register, repeatable baseline tooling, connected browser fixtures, CI configuration, and regressions for discovered defects are present. Full roadmap exit acceptance remains open for hosted clean-checkout execution and staged/provider scenarios identified above. Their original 41 lint warnings and bundle warning are addressed in Phase 4 below. No later-phase security, AI, deployment, payment, device, or usability acceptance is inferred, and no 9/10 score is claimed from these local results.

Phase 3 source implementation and local integrity/recovery/browser checks are delivered. Full exit acceptance remains open for a reviewed staging-data audit/rehearsal, index/backfill activation, forecast-based capacity and hosted CI. Compatibility list limits are explicitly retained until that migration acceptance; later phases are not automatically implemented.

## Phase 4 local evidence

Current frontend results below supersede the earlier reused web baseline logs. Backend/AI/rules results above remain historical checks of those unchanged subsystems; Phase 4 does not claim to rerun them.

| Check | Final local result / evidence |
| --- | --- |
| Full frontend suite | 606 passed across 57 files, `.cache/quality/baseline/web-report.json`, `web-2.log` |
| Final focused request/accessibility regression | 24 passed, overlapping the full suite, `security-tests/.quality-phase4-final-focused.log` |
| Lint | 0 errors, 38 reviewed warnings; ceiling enforced by `npm run lint`, `frontend-web/.quality-phase4-lint.log`; individual dispositions in `PHASE_4_LINT_REVIEW.json` |
| Production build and emitted-file budgets | Passed; final check captured the real child exit code, `frontend-web/.quality-phase4-build.log` |
| Initial JavaScript | Comparable build graph 871,241 → 488,466 bytes (43.9% reduction); final emitted graph including Vite preload code 494,740 bytes / 152,414 gzip. Largest emitted chunk 480,892 bytes. `.cache/quality/phase4/bundle-before.json`, `bundle-after.json` |
| Browser accessibility/layout | 9 passed, 0 failed/skipped/pending, no retries used; 69 axe audits with 0 findings; final 10:18 UTC, `.cache/quality/phase4-ui-run.json`, `phase4-accessibility.json`, `security-tests/.quality-phase4-ui.log` |
| Connected actual API/Auth/Firestore browser workflows | 7 passed, 0 failed/skipped/pending; final 10:22 UTC, `.cache/quality/journeys-report.json`, `security-tests/.quality-phase4-journeys.log`. Provider transport remains simulated. |
| Draft privacy | 2 passed after shared transport/UI changes; account transitions clear drafts while retaining preferences |

The UI audit covers 34 role routes in light/dark themes and the registration dialog, five viewport widths, larger text, long synthetic names, keyboard modal validation/focus/restore, and equivalent viewport reflow at 200%. Actual browser zoom, physical devices, screen readers, representative user observations, profiled production LCP/INP/CLS and pilot field measurements remain **pending**. See [PHASE_4_FRONTEND_QUALITY.md](PHASE_4_FRONTEND_QUALITY.md). No 9/10 score or full Phase 4 exit acceptance is inferred.

Phase 4 source implementation and local automated verification are delivered. Hosted clean-checkout CI, deployed staging, and Q25 human/performance acceptance remain open. The UI CI job retains retry details and runs serially after connected journeys; the final local UI run needed no retries. No real patient records, live payment collections, production account changes, deployments or user-service restarts were performed.

## Phase 5 local evidence

Current source inventory: **37 web routes, 108 API endpoints, 101 frontend API methods and 39 literal collection names**; regenerated and checked after the security changes. The new endpoint is the authenticated server audit export. Source hashes now include lockfiles and deployment boundaries. Earlier reused baseline/build/browser artifact paths hold the latest run below, not their historical counts.

| Check | Final local result / evidence |
| --- | --- |
| Backend unit/endpoint suite | 485 passed, `.cache/quality/baseline/backend-report.json`, `backend-1.log` |
| Focused final security boundaries | 13 passed after removing a duplicate startup guard; overlaps full backend suite, `.cache/quality/phase5-boundaries-final.log` |
| Frontend component/contract suite | 614 passed across 59 files, `.cache/quality/baseline/web-report.json`, `web-2.log` |
| Lint and production build | Passed, 0 errors and 38 reviewed warnings; emitted bundle budgets unchanged, `web-1.log`, `web-3.log` |
| Firestore authorization rules | 18 unique cases passed, `.cache/quality/phase5-connected.log`; includes revoked sign-in timestamps on direct client access |
| Connected actual API/Auth/Firestore browser journeys | 8 passed, 0 failed/skipped/pending; 12:52 UTC, `.cache/quality/journeys-report.json`, `phase5-connected-final.log`. Includes wrong/correct password reauthentication, exactly one account creation, sign-out and stale-token rejection. Provider transport remains simulated. |
| AI service contracts | 10 passed, `.cache/quality/baseline/ai-report.json`, `ai-1.log`; ML remains disabled, no clinical accuracy acceptance |
| Browser accessibility/layout rerun | 9 passed, no failures/skips/pending/retries; 12:56 UTC, `.cache/quality/phase4-ui-run.json`, `phase4-accessibility.json`, `phase5-ui.log`. These generated Phase 4 filenames now contain the Phase 5 rerun. Human/device/deployed-CSP acceptance remains separate. |
| Draft privacy and test isolation | 2 privacy and 3 harness guard cases passed; no real environment or patient data used |
| Dependency advisories | Zero known browser-runtime and Python lockfile findings; five high/two moderate build-tool findings remain Q29. `.cache/quality/phase5-npm-runtime-audit.json`, `phase5-npm-final-audit.json`, `phase5-python-backend-audit.json`, `phase5-python-ai-audit.json`; installed backend `pip check` passed |
| Public artifact scan | 0 known secret-signature/synthetic-fixture matches, `.cache/quality/phase5-public-artifacts.json`; bounded scanner, not comprehensive PHI/container attestation |

The first combined browser attempt passed seven cases and failed to find the appointment review button. A frozen-source rerun passed all eight, including the full appointment path, without changing the workflow or weakening assertions. The earlier failed run remains in `phase5-connected.log`; do not present it as a clean pass.

Phase 5 safeguards and local automated checks are delivered. **Full Phase 5 exit acceptance is still open**: Q29 high build-tool advisories, deployed negative API/rules checks and measured revocation timing, container/network/header verification, least-privilege IAM, privileged MFA enrollment/recovery, reset-email delivery, malware scanning/quarantine, security alert delivery, clinic-approved policies and independent review. Owner matrix and rollback instructions are in [PHASE_5_SECURITY_PRIVACY.md](PHASE_5_SECURITY_PRIVACY.md). No production rule/configuration/account/payment changes, user-service restarts, compliance certification or 9/10 score are implied.

## Phase 6 local evidence

Current inventory: **38 web routes, 110 API endpoints, 104 frontend API methods and 41 literal collections**. New scope includes administrator Payments navigation, two reconciliation endpoints, `payment_exceptions`, retained `payment_reconciliation_runs`, worker recovery/checkpoints, secret-file configuration, additive polling indexes and the offline live-release contract. Generated baseline/report filenames below supersede earlier contents at those paths.

| Check | Final local result / evidence |
| --- | --- |
| Full backend suite | 498 passed, `.cache/quality/baseline/backend-report.json`, `backend-1.log` |
| Final focused payment/release checks | 36 passed, overlapping the full suite; includes stale administrator denial before provider IO, `.cache/quality/phase6-final-focused-backend.log` |
| Full frontend suite | 617 passed across 59 files, `.cache/quality/baseline/web-report.json`, `web-2.log` |
| Final payment component checks | 11 passed after final loading/lifetime handling, overlapping the full suite; `.cache/quality/phase6-final-focused-web.log` |
| Lint | Final explicit ceiling check passed: 0 errors, 38 warnings; `frontend-web/.quality-phase6-lint.log`. The earlier web baseline lint ran before new warnings were removed. |
| Production build and public artifact scan | Passed existing size budgets; 0 known secret/synthetic matches in the bounded scanner, `web-3.log`, `.cache/quality/phase5-public-artifacts.json` (reused scanner filename) |
| Real Firestore workflows | 36 passed, including persisted page/checkpoint restart, lease exclusion and the indexed saved-session poll; `.cache/quality/phase6-connected.log` |
| Final persisted-summary / rules check | 2 focused real Firestore cases passed after retaining completed daily summaries, overlapping the 36-case suite; 18 rules cases passed again, including direct read/write denial for exceptions and daily summaries; `.cache/quality/phase6-final-reconciliation.log` |
| Connected browser journeys | 9 passed, 0 failed/skipped/pending; 13:28 UTC, `.cache/quality/journeys-report.json`, `phase6-connected-final.log`. Actual local API/Auth/Firestore, simulated provider transport. |
| Browser accessibility/layout | 9 passed without retries; 71 axe audits, zero findings; 13:32 UTC, `.cache/quality/phase4-ui-run.json`, `phase4-accessibility.json`, `phase6-ui.log`. Reused Phase 4 filenames now hold this rerun, including administrator Payments. |
| Live evidence preflight | Intentionally blocked with missing approvals/method evidence and `livePaymentsEnabled: false`; `.cache/quality/phase6-release-check.json` |

The first emulator launch failed because Windows cmd could not execute a slash-form Python path; the existing cross-platform Node runner corrected invocation. The first full transaction run exposed a stale fixture without nested payment `livemode`; the fixture now explicitly declares test mode and the server's strict mode check remains. An initial connected run passed eight cases and failed while an upload order selector was disabled for loading. The test now waits for the enabled control and expected option without forcing interaction; the final run passed all nine. Initial failure logs remain retained, not represented as clean passes.

Phase 6 recovery, exception visibility, configuration safeguards and local acceptance tooling are delivered. **Full Phase 6 exit acceptance remains open** for provider-connected GCash/Maya/card results, merchant fees/policies/refund/receipt/accounting approvals, deployed indexes/worker/HTTPS checks, payout/statement matching and a separately reviewed live adapter/policy. The sandbox runtime still rejects live collection. A controlled live transaction/refund requires explicit clinic-owner authorization followed by bank settlement and rollout evidence. No actual provider transaction, real patient change, production index deployment or user-service restart was performed.


## Phase 7 local operations evidence

Hosting is excluded at the user's request. The delivered local scope is described in [PHASE_7_LOCAL_OPERATIONS.md](PHASE_7_LOCAL_OPERATIONS.md). Inventory regenerated and checked: **38 web routes, 112 API endpoints, 106 frontend API methods and 43 literal collections**.

| Check | Local result / evidence |
| --- | --- |
| Full backend suite | 516 passed through the isolated runner; `.cache/quality/baseline/backend-report.json`, `backend-1.log` |
| New local operations/recovery cases | 18 passed, overlapping full backend coverage; backup corruption/expansion, interrupted writes, retention, expired maintenance tickets, alert recurrence/staleness, AI identity and child-pipe cleanup |
| Full frontend suite | 622 passed across 60 files; `.cache/quality/baseline/web-report.json`, `web-2.log` |
| Lint/build/public artifact scan | 0 lint errors, 38 reviewed warnings; production build passed budgets; bounded artifact scan found 0 known matches; baseline `web-1.log`, `web-3.log`, `.cache/quality/phase5-public-artifacts.json` |
| Real Firestore workflows / authorization rules | 38 workflows and 18 rules cases passed; `.cache/quality/phase7-connected-final.log`. Includes durable acknowledgement/resolution, future-heartbeat rejection and restored signed records/attachments with cross-patient download denial. |
| Connected browser workflows | 10 passed, no failed/skipped/pending cases; `.cache/quality/phase7-connected-final.log`. Includes active incident acknowledgement and secretary denial. Payment transport remains simulated. |
| Windows backup schedule plan | Disabled UTF-16 XML accepted by the local Task Scheduler COM parser; no task registered or enabled. Synthetic plan `.cache/quality/phase7-backup-task-v2.xml`. |

A first restore integration run passed its assertions but failed Windows cleanup because its download response retained an open PDF handle. The test now consumes and closes both responses; the final 38-case run passed. A later direct backend run inherited local payment settings and failed four assertions; the isolated baseline runner explicitly disables sandbox checkout and passed all 516. Both earlier logs remain available. Intermittent Windows child-pipe errors prompted explicit process/pipe cleanup and a regression; failed runs are not represented as clean evidence.

| Finding | Disposition / remaining evidence |
| --- | --- |
| Q35: absent/stale operations telemetry could look healthy | Explicit collector freshness, safe local failure state, durable incidents and audited revision-bound acknowledgement delivered. Unknown metrics cannot resolve known incidents; no external notification delivery claimed. |
| Q36: backup creation alone did not establish recoverability | Atomic encrypted readback, bounded archives, minimum-two retention preview/review, one-use stopped-writer windows and isolated restore comparisons delivered. Actual Auth recovery, restricted Windows ACLs, separate-device/key storage and production-sized rehearsal remain unverified. |
| Q37: future heartbeats and Windows child handle failures | Future timestamps cannot establish readiness. Child IPC failure returns a failed result and releases owned process/pipe handles; full suite passes. |

Local source implementation is delivered. Monitor launch and backup schedule activation have not occurred; no real records were exported, no clinic services restarted, no backups deleted, and no live payments enabled. Administrator/clinic owners must choose restricted paths, prove stopped writers and key recovery, approve retention and recovery targets, and rehearse actual identity recovery. The configured 24-hour RPO/four-hour RTO remain unapproved planning targets. Hosting remains deferred; no full disaster-recovery certification or 9/10 score is inferred. Final accessibility/layout rerun: 9 passed, no failures/skips/pending/retries; 71 axe audits with 0 findings. Evidence: `.cache/quality/phase7-ui-final.log`, `phase4-ui-run.json` and `phase4-accessibility.json` (reused audit filenames now contain Phase 7). The earlier interrupted `phase7-ui.log` is not a completed result. Synthetic local preflight also passed in `phase7-preflight.json`; actual operator configuration remains unverified.


## Phase 8 local evidence

Implementation and review instructions: [PHASE_8_CLINICAL_VALIDATION.md](PHASE_8_CLINICAL_VALIDATION.md). Engine 3.3.0 retains contract 3. Current inventory remains 38 web routes, 112 API endpoints, 106 frontend API methods and 43 literal collections; source hashing now explicitly includes evaluation/release scripts and regression/policy artifacts.

| Check | Local result / evidence |
| --- | --- |
| Full backend suite | 529 passed; `.cache/quality/baseline/backend-report.json`, `backend-1.log` |
| Full AI service suite | 12 passed; `ai-report.json`, `ai-1.log`; actual FastAPI serialization/shared-core parity includes synthetic excluded populations, negation/missingness, unverified lab context, NEWS2 and medication cases |
| Synthetic regression suite | 16/16 passed; `regressions-report.json`, `synthetic-regressions.json`; no diagnostic accuracy acceptance |
| New Phase 8 mechanics | 13 cases within the backend suite: training/tuning leakage and cutoff, abstention requirements/unsafe rankings, parity mismatch, invalid probabilities/scores, stale source/reviewer/scope evidence, default kill switch, blocked packet, unknown allergy coverage, actual model-execution reporting and approved model input scope. Existing model loader tests additionally reject a changed reference report before deserialization. |
| Full frontend suite, lint and production build | 622 passed across 60 files; 0 lint errors and 38 reviewed warnings; emitted-file budgets passed; baseline `web-report.json`, `web-1.log`, `web-2.log`, `web-3.log` |
| Clinical release negative check | New unsigned packet produced with no approvals or default thresholds; checker returned expected blocked exit 1. `.cache/quality/phase8-code-freeze-packet.json`, `phase8-release-blocked-final.log`. No models activated or real datasets evaluated. |
| Public artifact scan | 0 known signature/fixture findings; `.cache/quality/phase5-public-artifacts.json` reused filename; bounded scan, not comprehensive PHI attestation |

An older partition-mechanics test initially failed because its fixture lacked the newly required tuning inventory/cutoff, case type and software identity. The fixture was migrated to schema 3 without weakening its overlap/abstention assertions; the final full run passed. Synthetic approved-looking manifests exist only in temporary mocked-loader tests, never as actual release approvals.

| Finding | Disposition / remaining acceptance |
| --- | --- |
| Q38: evaluation did not audit tuning overlap or exact executing source/runtime | Explicit training+tuning patient/site/time separation before prediction, normalized source hashes, installed runtime identity, report schema 3, full-output parity and package hash checks delivered. Actual lawful-use/deidentification and independent clinical outcomes require qualified external evidence. |
| Q39: an approved flag could omit scope/reference-case review or permit cached execution after disabling | Default-off administrative switch, cached model clearing, recorded age/sex/non-pregnancy scope enforcement, physician release roles, pharmacist/physician medication review and hash-pinned reference-case reports before deserialization delivered. Reviewer qualifications/signatures and adequacy of evidence are not mechanically certified. |
| Q40: calculator reference currency and medication coverage could be overstated | Current references checked; PCE explicitly historical under 2026 PREVENT-ASCVD guidance, no automatic substitution. NEWS2 rejects non-finite ages and preserves Scale 2 authorization. Unknown allergy coverage remains explicit; no dosing or blanket safety guarantee. Clinical reference cases and local escalation/formulary decisions remain pending. |

Phase 8 technical controls are delivered; **clinical acceptance remains blocked/unscored**. Missing independent datasets, clinically/statistically agreed sample sizes and harm/subgroup thresholds, actual same-dataset remote evaluation, physician/pharmacist review and a named exact-artifact release decision are not replaced by passing synthetic checks. Clinical ML defaults disabled; calibrated probabilities and automatic prescribing remain unavailable. Feedback remains non-training-eligible. Hosting is deferred; no 9/10 clinical score is assigned. Final connected evidence: **38 real Firestore workflows, 18 authorization-rule cases and 10 connected browser workflows passed**, with no failed/skipped/pending browser cases. Evidence: `.cache/quality/phase8-connected-final.log`, `journeys-report.json`. The earlier `phase8-connected.log` was interrupted after six browser cases and is not a completed pass.

Final accessibility/layout evidence: **9 tests passed, 0 final failures/skips/pending, 0 axe findings across 71 unique audits** (79 audit executions including a retry). The patient-theme test required two attempts; no claim of a retry-free run is made. Evidence: `.cache/quality/phase8-connected-final.log`, `phase4-ui-run.json`, `phase4-accessibility.json` (reused filenames now contain the Phase 8 rerun). These remain synthetic automated checks, not human screen-reader/device or clinical usability acceptance.

A parallel backend rerun encountered an OCR `MemoryError` while the browser audit was active. That log is preserved in `.cache/quality/phase8-backend-memory.log`. After the browser and dedicated emulators stopped, the full backend suite passed **529/529 serially** in 12.7 seconds. The final AI suite passed 12/12 and synthetic regressions 16/16. Model-execution reporting/approval rejection was verified by the final backend suite; browser workflows exercise the production paths with ML disabled. No clinic services were stopped or restarted.

Release inspection still returns the expected blocked exit 1 for the current-source unsigned packet. No independent clinical dataset was evaluated, no live payment/provider interaction occurred and no actual clinical approval or model activation was created.


## Phase 9 local evidence

Implementation and limitations: [PHASE_9_DOCUMENT_MOBILE_QUALITY.md](PHASE_9_DOCUMENT_MOBILE_QUALITY.md). Parser 2.3.0 adds server-owned source checksums, explicit header ambiguity/date candidates and doctor-only source comparison. No automatic assignment, clinical verification or ML activation occurs. Android session/account races, denied reads, lost draft commands, unsupported native features and the medication-support route mismatch are addressed.

| Check | Local result / evidence |
| --- | --- |
| Backend regressions | 536 passed; `.cache/quality/phase9-backend-complete.log`; seven new Phase 9 cases cover identity ambiguity, doctor-only verification, source mutation/confirmation, benchmark field errors/abstentions and original-byte preservation. |
| Frontend regressions | 624 passed across 60 files; `phase9-frontend-threads.log`; 16 report-review tests include multi-patient blocking and Administrator read-only clinical review. Earlier incomplete worker runs are not counted as completed passes. |
| Android compilation/JVM | Debug app and instrumentation APKs build; 18 JVM tests pass. `phase9-android-freeze.log`, `phase9-android-config-final.log`, `phase9-android-complete.log`, `phase9-android-evidence.json`. Final Gradle configuration recheck includes strict release HTTPS API URL validation. |
| Actual Android instrumentation | 9 passed on isolated Android 16/API 36 emulator, 720x1280 at density 320, WHPX. Actual Keystore/preferences, old-account refresh/logout protection, inaccessible handoffs at large text and login error semantics. `phase9-instrumentation-retry.log`. First cold launch had a startup ANR; package precompilation and a rerun passed. This is not a retry-free or physical-device result. |
| OCR benchmark | 11 synthetic sources, zero execution failures; original bytes preserved, no automatic patient assignment or silent verification. Names/values 11/12 exact, units 10/11 exact with one unsupported unit withheld, ranges 10/12 exact, source date text 3/3 exact. Missing fields are abstentions; no wrong extracted fields observed in this tiny sample. Per-field confidence intervals, per-case failures and exact runtime/language/source hashes remain in the final report. Synthetic evidence remains unapproved. |
| Mobile contract audit | Every declared route/method matches the backend or an explicitly fixed Firebase provider origin; release manifest/retry/origin policy checks pass. `phase9-mobile-contract.json`. This static audit does not certify payload semantics or real-account networking. |
| Web build/lint/public artifacts | Production build and emitted-file budgets passed; 0 lint errors, existing 38 warnings. `phase9-build.log`, `phase9-lint.log`; known-signature public scanner found 0 findings (`phase5-public-artifacts.json`, reused filename). |
| AI/regression continuity | AI service 12 passed; synthetic regressions 16/16. Baseline AI and regression reports/logs refreshed. Clinical ML remains disabled without independently reviewed release evidence. |

Source inventory retains 38 web routes, 112 API endpoints, 106 web API methods and 43 literal collections; hashes now include Android Kotlin/manifests/Gradle configuration and the JavaScript document OCR worker. The static Android contract audit is included in CI. No hosting configuration, real clinical dataset, provider call, live payment or clinic service restart was performed.

Remaining acceptance: authorized representative clinic documents, physician-predeclared per-field sample/coverage/error criteria and high-consequence review; actual patient identity/date comparison; physical-device and human TalkBack checks; real-account server revocation/refresh, provider-return and cross-device conflict acceptance. Automated tests do not certify clinical extraction, sustained service operation or a 9/10 score. Hosting remains deferred.


Phase 9 benchmark detail: the 90-degree rotated source abstained from the entire observation; the unsupported-unit source also withheld its reference interval. `.cache/quality/phase9-ocr-case-details.json` exposes per-case field counts and failures. Its acceptance checker returns expected blocked exit 1 in `phase9-ocr-acceptance-current.json`; the benchmark-mechanics rerun passed 535 tests before the final queued/reading guard added a seventh Phase 9 case. The initial connected run failed a weekend-dependent dashboard fixture because the production scheduler correctly refused a Saturday for a default weekday-only doctor. Only that synthetic fixture's availability was corrected; production scheduling restrictions were preserved.


Final Phase 9 connected checks passed: **38 real Firestore workflows, 18 authorization-rule tests, 10 browser journeys, and 9 accessibility/layout tests**; `.cache/quality/phase9-connected-final.log`. Browser journeys include Administrator clinical-verification denial with real Auth. The patient-theme UI test needed two attempts; no retry-free claim is made. Automated axe results contain 0 confirmed violations across 71 unique audits (81 executions including the retry); 28 executions contain incomplete checks requiring human review; the audit files retain those details. Reused `journeys-report.json`, `phase4-ui-run.json` and `phase4-accessibility.json` now contain the Phase 9 results. The dedicated Android and Firebase test emulators were shut down; clinic ports/services were not modified.

A final server-side queued/reading verification block closes an API bypass of the existing web disabled control. Final backend results are **536/536**, including that new negative-path regression; `phase9-backend-complete.log`. No clinical thresholds or approval were fabricated. Independent document clinical acceptance, physical-device/human accessibility acceptance and real-provider/account journeys remain pending. Phase 9 engineering scope is implemented; external acceptance remains open.

Final Android follow-up build passed in 3m 5s with 18/18 JVM tests (`phase9-android-complete.log`). The follow-up changes only HTTP 428 guidance to distinguish native fresh sign-in from separate web sign-in. Instrumentation binds the earlier saved APK hashes; final APK hashes/build results are recorded separately in `phase9-android-evidence.json`.


## Phase 10 release and pilot acceptance

Engineering implementation: [PHASE_10_RELEASE_ACCEPTANCE.md](PHASE_10_RELEASE_ACCEPTANCE.md). The offline release tool freezes exact source/configuration/document hashes and scope, requires hash-bound post-freeze independent reports, rejects self-review and unresolved critical/high findings, measures a reviewed 14-day pilot, and separates all five score categories. It never deploys, starts a pilot, contacts participants, collects payments or enables clinical ML.

The current decision is **not accepted for release**. No independent clinical/security/device/provider/recovery review or completed real pilot has been supplied. No category is assigned 9/10 by automation. The earlier numeric estimates in the roadmap are historical, not a current reassessment. Clinical diagnostic accuracy remains unscored, and hosting is excluded.

The generated unsigned local packet and assessment are `.cache/quality/phase10-final-rc.json` and `.cache/quality/phase10-final-assessment.json`. The packet is a review template, not approval. Existing Phase 9 local test reports are retained as earlier-candidate engineering evidence; they are not automatically rebound as post-freeze independent acceptance. The new CLI's unsigned-packet negative check is wired into CI without publishing an approval or changing application configuration.


| Phase 10 verification | Result and artifact |
| --- | --- |
| Full backend suite | **563 passed**, including 27 Phase 10 release/pilot cases; `.cache/quality/phase10-backend-complete.log` and `phase10-focused-complete.log`. |
| Acceptance failure paths | Rejects changed source/report hashes, changed scope, stale/future reviews, self-review, non-physician clinical acceptance, unsigned decisions, wrong rubric/reference timing, unresolved/untested high issues, synthetic/short pilots, missing roles/tasks/sample sizes, assisted completion, identity/state confusion, missing/unknown/duplicate uptime, underreported/unknown failure metrics, invalid schemas, unsafe report paths and non-finite ratings. |
| Actual local CLI | A fresh unsigned packet freezes the current source and reports expected blocked exit 1. All scores remain null, all participant/task counts remain 0 and unobserved availability remains null. Prior draft packets are preserved rather than overwritten. |
| Inventory and mobile contracts | Source inventory regenerates/checks successfully; 38 web routes, 112 API endpoints, 106 web API methods, 43 literal collections. Mobile static contract audit remains 38 endpoints with 0 failures; `phase10-mobile-contract.json`. |
| CI/configuration | Seven-job workflow parses successfully with duplicate-key checks; Python job pins Node 24.15.0 and runs the unsigned-packet negative gate. Workflow execution on a clean remote checkout remains unperformed. No commit/push/deployment is implied. |

Phase 10 changes only offline engineering tools, tests, CI and repository documentation. Frontend/Android runtime behavior remains as tested in Phase 9; those prior results are retained as references, not represented as new post-freeze independent acceptance. The release candidate includes static UI/mobile assets and Gradle wrapper configuration/artifacts as well as normalized source/configuration and guides. Actual reproducible build/artifact acceptance still requires the release-engineer report.

**Remaining owner actions:** name independent qualified reviewers, close/retest release-critical findings, approve the representative pilot/sample/service-window plan and recovery objectives, conduct the supervised pilot for at least 14 days, review each category against a written rubric, then record the clinic owner's exact-packet decision. Current release remains blocked. Hosting, real-money collection and approved clinical ML are outside this local scope.

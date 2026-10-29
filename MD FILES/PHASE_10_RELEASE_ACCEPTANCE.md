# Phase 10 Release acceptance and supervised pilot

Phase 10 provides an offline release packet, acceptance checks and pilot accounting for the current local system. Hosting remains deferred. The permitted scope keeps payments in sandbox, clinical ML disabled, and clinical verification and prescribing under the doctor. Completing the code does not complete independent review or the clinic pilot.

## Current decision

The unsigned packet is **not accepted**. It contains no invented reviewer, approval, pilot observation or 9/10 score. Existing automated results support local engineering checks; representative clinical documents, independent security review, physical-device and human accessibility checks, actual provider sandbox reconciliation, recovery acceptance and the supervised pilot still require evidence.

The acceptance checker never deploys, changes application flags, contacts Firebase/PayMongo, schedules a task or starts a pilot. Even a complete packet records an owner decision for the limited local scope; it cannot authorize live collection or activate clinical ML. Reviewer qualifications, independence and authentic observation records require human verification. Hashes detect changes; they are not digital signatures.

## Freeze the candidate

Finish changes and required checks first. From the repository root, create new output files:

```powershell
backend-api/venv/Scripts/python.exe security-tests/quality/release_acceptance.py freeze --label clinic-local-rc1 --prepared-by YOUR_PREPARER_NAME --output .cache/quality/clinic-local-rc1.json
backend-api/venv/Scripts/python.exe security-tests/quality/release_acceptance.py assess --packet .cache/quality/clinic-local-rc1.json --output .cache/quality/clinic-local-rc1-assessment.json
```

Exit 1 from `assess` means acceptance remains blocked. Exit 2 means the packet/output is invalid or unavailable; outputs are exclusive and existing files are never overwritten. Use another assessment filename after correcting a working packet. Do not run these commands against an actual patient document or service credential.

The freeze records Git revision/dirty state, exact normalized source/configuration/document hashes, scope and tool-runtime versions. It hashes the allowlisted inventory plus repository guides, static frontend/mobile assets and Gradle wrapper configuration/artifacts. It never reads `.env`, private keys, patient uploads or database records. A dirty worktree can produce a **draft packet**, but it is not a clean-checkout build. A release engineer must separately review a reproducible build and its hashes.

Changes to source, configuration or frozen guides invalidate the candidate. Freeze again, rerun affected checks and review/rebind all dependent evidence. A pilot for a previous candidate does not automatically approve a changed candidate. Keep detailed pilot observations and external reports in restricted evidence files outside frozen source/guides; adding acceptance results to a frozen guide itself changes the candidate.

## Collect independent evidence

The packet starts with an empty `evidence` array. Each record has these fields:

| Field | Meaning |
| --- | --- |
| `id`, `gate` | Unique deidentified evidence ID and one required acceptance gate |
| `candidateHash` | The exact frozen candidate, copied from `freeze.candidateHash` |
| `path`, `sha256` | Repository-relative restricted report and SHA-256 of its bytes |
| `observedAt`, `result` | Timezone-aware observation time and `passed` only after the actual check passed |
| `review` | `reviewedBy`, `role`, `independent:true`, `reviewedAt`; reviewer differs from the packet preparer |
| `details` | Explicit scenario attestations defined below |

Observations must follow the candidate freeze and precede their review. Reports must exist below `.cache/quality/` or `MD FILES/`, with `.json`, `.md`, `.log` or `.txt` extensions and at most 32 MiB. Parent traversal, symlink paths and credential/upload locations are refused. The packet stores report hashes and references, not their contents. Keep reports access-controlled; this CLI does not establish Windows ACLs or certify that a report was deidentified.

| Gate and reviewer role | Required details |
| --- | --- |
| `reproducible-build` / `release-engineer` | `cleanCheckout`, `requiredChecksPassed`, nonempty `buildHashes` mapping artifact labels to SHA-256 hashes |
| `independent-security` / `security-reviewer` | `authorizationRetested`, `privacyReviewed` |
| `clinical-workflows` / `physician` | `signingReviewed`, `calculatorLimitationsAccepted`, `manualPrescribingReviewed`, `mlDisabled` |
| `document-review` / `physician` | `representativeSourcesReviewed`, `fieldSeverityCriteriaMet`, `manualPatientComparison`, `noAutomaticVerification` |
| `cross-role` / `acceptance-reviewer` | `allFourRolesObserved`, `failedSaveAndConflictRetested` |
| `accessibility` / `accessibility-reviewer` | `humanScreenReaderReviewed`, `largeTextAndKeyboardReviewed`, `incompleteAutomatedChecksResolved` |
| `load-and-fault` / `operations-reviewer` | `approvedVolumeTested`, `workerAndDependencyFaultsRetested` |
| `sandbox-reconciliation` / `payment-reviewer` | `actualProviderSandboxReviewed`, `walletCardRefundAndLateCallbacksReviewed`, `noLiveCollection` |
| `restore` / `operations-reviewer` | `databaseAndAttachmentsRestored`, `identityRecoveryReviewed`, `recoveryObjectivesApprovedAndMet` |
| `android-devices` / `device-reviewer` | `physicalDevicesReviewed`, `sessionLifecycleReviewed`, `crossDeviceConflictReviewed` |
| `operator-training-rollback` / `clinic-owner` | `ownersAssigned`, `trainingCompleted`, `rollbackRehearsed` |

All listed detail flags must be boolean `true` and supported by the attached report. They are reviewer attestations, not measurements inferred by the CLI. Never set them from compilation or synthetic tests alone. The document gate requires the Phase 9 independent field benchmark and doctor review. The payment gate uses provider sandbox evidence; a simulated transport does not satisfy it. The clinical-workflow gate reviews limited tools with ML off and does not establish diagnostic model accuracy.

Use `findings` records with `id`, `severity`, `status`, `owner`, `firstObservedAt`, `resolvedAt`, `retestEvidenceId`. Severity is `critical`, `high`, `medium` or `low`; status is `open`, `resolved` or `accepted-risk`. Critical/high findings require `resolved` and an accepted retest evidence ID. Accepting the risk alone does not pass the gate. A resolution must follow its observation, and its accepted retest must follow the resolution.

## Run the supervised pilot

The `pilot` template contains the required fields; do not add names, patient IDs, clinical notes, payment details, URLs or credentials to observation rows. Use deidentified participant/task labels such as `participant-01` and `task-01`. Keep any identity lookup separately under the clinic's access controls.

Before starting, the clinic owner approves the sample plan, representative participant counts, minimum task attempts, rationale, service windows, training, rollback procedure and named owners for Doctor, Secretary, Patient and Administrator. The physician reviews clinical tasks; the secretary handles administrative tasks. Assign a follow-up owner/date. `startedAt`/`endedAt` must describe at least 14 elapsed days. Extend the pilot when coverage or sample adequacy is insufficient; elapsed time alone cannot pass acceptance.

| Participant role | Required observed tasks |
| --- | --- |
| Doctor | `review-document`, `save-and-sign`, `draft-conflict` |
| Secretary | `approve-appointment`, `payment-exception`, `document-intake` |
| Patient | `request-appointment`, `sandbox-payment`, `upload-document`, `view-signed-record` |
| Administrator | `account-access`, `audit-review`, `restore-check` |

Each task row records exactly `id`, `participant`, `role`, `task`, `at`, `completed`, `assisted`, `identityConfusion`, `stateMisunderstood`. Outcomes must be explicit booleans. Duplicate task IDs, omitted roles/tasks, outside-period observations or insufficient reviewed sample sizes fail. Unassisted completion must be at least 95%. Identity confusion or misunderstanding saved/paid/signed state requires corrective work and a new reviewed observation period; do not erase the failed observations to make a percentage pass.

The plan's ordered `scheduledServiceWindows` contain `id`, `start`, `end`. For each window, an external observer supplies `windowId`, `healthySeconds`, `unhealthySeconds`, `unknownSeconds`, `externalObserver`. Durations must cover the whole approved window; duplicates, overlaps and missing/unknown time cannot be counted as healthy. The checker divides healthy time by scheduled clinic-service time and requires at least 99.5% during that pilot. This is a proposed pilot objective, not an ongoing uptime guarantee or a hosting requirement. A short, selectively sampled window is not representative; the clinic reviewer must approve the calendar and sample design.

Measure all `counters`: `taskFailures`, `reconciliationExceptions`, `failedSaves`, `duplicateAttempts`, `supportIncidents`. Unknown counters remain null and block acceptance. Reconcile totals with raw observations. Record incidents as `id`, `severity`, `observedAt`, `resolvedAt`, `resolved`, `retestEvidenceId`; critical/high incidents need resolution and accepted retest reports. A named post-pilot review uses `decision:accepted-for-local-supervised-scope` and a timezone-aware review time.

## Reassess scores and approve the limited release

Keep every `scores` entry null until an independent reviewer can support it. Categories are frontend usability, backend integrity, security/privacy, AI/document safeguards and testing/operations. Each rating contains `score` (0–10), `reviewedBy`, `independent:true`, `reviewedAt`, `rubricPath`, `rubricSha256`, `evidenceIds`. The reviewed rubric must explain task/sample adequacy, severity, remaining limitations and why the evidence supports that score. The checker requires each category's relevant gates, a completed accepted pilot and a rating at least 9. A high UI score cannot cover an unresolved security or clinical-workflow gate. Diagnostic accuracy remains unscored while ML is disabled.

Review `packetHashForOwnerReview` from a fresh assessment. Only after reviewing the complete packet does the clinic owner set `releaseDecision` with `decision:approve-local-supervised-scope`, their `approvedBy` identity matching the pilot-plan approver, `approvedAt` after all reviews, and `packetHash`. Reassess with a new output filename. A changed evidence record, rubric, pilot or finding invalidates the prior decision. Retain prior versions rather than replacing history.

## Local implementation checks

The Phase 10 implementation passes the full 563-test backend suite, including 27 new release/pilot regressions. The CI YAML parses, the mobile contract audit remains clean and the feature inventory is current. The unsigned local packet deliberately remains blocked, with null scores and no fabricated participant, availability or outcome data. Frontend, device and connected-workflow results from Phase 9 remain reference evidence; they are not independent acceptance of this newly frozen candidate.

The current review templates are `.cache/quality/phase10-final-rc.json` and `.cache/quality/phase10-final-assessment.json`. Detailed results and limitations remain in [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md).

## Recovery and escalation

Pause the pilot for patient-identity confusion, lost or falsely acknowledged saves, unexpected signed-record changes, access breaches or unresolved payment reconciliation. Preserve restricted evidence, follow the existing incident/rollback and manual clinic-continuity procedures, assign the operator and doctor as appropriate, and retest the affected workflow. Never mark a payment paid or an observation verified merely to clear a blocker. Review recovery objectives with the clinic owner before acceptance.

The Phase 7 local operations guide, Phase 6 payment guide, Phase 8 clinical validation guide and Phase 9 document/mobile guide remain the detailed procedures. No service is restarted, real backup exported, payment collected or participant contacted by this implementation.

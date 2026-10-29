# Phase 8: clinical validation and release governance

Phase 8 delivers validation tools and release controls. It does **not** establish clinical accuracy or approve a model. No independent clinical dataset, named physician approval, pharmacist review or locally approved escalation policy has been supplied. Clinical ML stays disabled, probability claims remain unavailable, automated prescribing remains unavailable and clinical readiness remains unscored. Hosting remains excluded at the user's request.

## Delivered behavior

Engine 3.3.0 preserves the shared local/remote core and contract version 3. Diagnostic rankings remain unvalidated research aids. Known ages below 16, invalid recorded ages and recorded pregnancy now withhold rankings even when symptoms match. Unknown demographics do not establish eligibility or clinical validation; the limited keyword research workflow can still return findings/rankings for review. Missing, negated, historical and conflicting evidence retains the existing abstention rules. These safeguards are not a reviewed population specification.

NEWS2 now rejects non-finite ages as well as existing missing/unit/eligibility failures. Scale 2 still requires explicit hypercapnic respiratory failure and clinician authorization. Reference calculations remain separate from clinic approval of use and escalation. Synthetic boundary and service-parity checks do not constitute physician-reviewed reference validation.

Medication checks report unresolved allergy entry numbers and whether an allergy history was supplied, alongside existing unsupported ingredients and manual-review requirements. No listed conflict is never a safety guarantee. Dose, route, timing, pregnancy and renal/hepatic adjustment are not validated. The review packet inventories actual ingredient aliases, classes and screened rules; no new unreviewed clinical interaction claims or dosing rules were added.

The 2026 ACC/AHA dyslipidemia guideline recommends PREVENT-ASCVD instead of PCE for primary-prevention lipid decisions. Existing PCE numerical calculations remain historical references, with the limitation visible in the inputs and results. PREVENT is not implemented or silently substituted. Sources checked 16 October 2026: [ACC guideline announcement](https://www.acc.org/About-ACC/Press-Releases/2026/03/13/18/01/ACCAHA-Issue-UpDated-Guideline-for-Managing-Lipids-Cholesterol), [2026 guideline](https://www.ahajournals.org/doi/10.1161/CIR.0000000000001423), [RCP NEWS2 report](https://www.rcp.ac.uk/media/a4ibkkbf/news2-final-report_0_0.pdf). A physician must confirm current reference interpretation and clinic policy before clinical acceptance.

## Offline evidence workflow

From `D:\EHR NEXUS`, create a new review packet at a restricted output location:

```powershell
backend-api/venv/Scripts/python.exe Ai-System/prepare_clinical_review.py --output C:/EHR-Review/phase8-review.json
```

The destination parent must already exist. The command uses exclusive creation and refuses an existing file. The packet contains software identity, coverage and missing review fields; no accuracy thresholds, reviewers or approvals are invented. It contains no clinical notes or patient records. Keep actual datasets and review artifacts outside source control with restricted Windows ACLs.

The physician and statistical reviewer must define population, covered conditions, exclusions, unsupported inputs, escalation boundaries, acceptable false-positive/negative harms, independent sample sizes and subgroup plan **before** evaluation. The secretary and administrator cannot approve clinical use. A pharmacist may review medication coverage; physician approval remains necessary for the clinical release. Software checks role attestations, not professional credentials, lawful use or authentic signatures. Those require an accountable independent review process.

An explicit deidentified evaluation JSON contains `dataset` metadata and `cases`. Dataset metadata includes source, kind `independent-clinical`, independent/outcome/provenance review, lawful-use/deidentification reviewers, sample-size rationale, training and tuning patient/site inventories and both cutoffs, plus predeclared acceptance criteria. Use deidentified partition keys. Cases include unique patient/site keys, index date, reviewed outcome, diagnosis, patient/history/current inputs, one of `in-scope`, `missing-input`, `out-of-scope`, `negation`, `verified-laboratory`, and boolean `expectedAbstain`. All partitions are validated before prediction; overlap with training **or tuning**, duplicate patients, dates at/before either cutoff, unreviewed outcomes and unsupported case declarations fail the run.

Criteria contain named approver/role/time, intended use, target population, `clinicalScope` and explicit numeric metric paths/operators/thresholds. Each included condition needs support, precision and recall thresholds. Include appropriate subgroup, coverage, abstention and harm limits in the reviewed plan. There is no default threshold or arbitrary sample size that grants acceptance.

```powershell
backend-api/venv/Scripts/python.exe Ai-System/evaluate_pipeline.py C:/EHR-Review/deidentified-evaluation.json --output C:/EHR-Review/report.json
```

Report schema 3 records actual eligible/scored model-case counts; merely loading an artifact cannot establish model evaluation or pass the clinical ML release check. It also includes dataset/partition hashes, executing source/runtime identity, complete pipeline identity, per-condition support/precision/recall/FP/FN counts and Wilson intervals, subgroup counts/coverage intervals, case-type counts, required abstention violations and difficult-case ordinals. Ordinals refer to the restricted source dataset; patient keys and clinical text are not copied into failures. Report metadata such as condition/source/subgroup labels still needs privacy review. Abstentions remain in overall-case denominators; they are not silently dropped. Precision/recall excludes required-abstention labels as true diagnoses but counts inappropriate predicted conditions as false positives. Wilson intervals assume independent cases and do not correct multiple subgroup comparisons. Sample-size adequacy requires separate review.

Probability output, non-finite/bool ranking scores, pipeline exceptions and changing source/runtime identities fail evaluation rather than producing a passing partial report. A report generated from the default disabled ML pipeline cannot approve ML: its `mlStatus` is disabled. Candidate ML evaluation needs a separately reviewed isolated harness and exact artifacts; this change introduces no production approval bypass or automatic model training.

For an explicitly approved **deidentified** dataset, optional parity sends cases to a selected internal AI endpoint:

```powershell
backend-api/venv/Scripts/python.exe Ai-System/evaluate_pipeline.py C:/EHR-Review/deidentified-evaluation.json --output C:/EHR-Review/parity-report.json --remote-url http://127.0.0.1:5001 --internal-secret-file C:/EHR-Secrets/internal-ai
```

Only loopback HTTP or HTTPS origins are accepted; no credential-bearing URLs, redirects, retries or secret values in arguments/reports. The internal credential file requires at least 32 characters. Responses are bounded and version-checked. Full structured output and software identity must match; mismatches are recorded and block release. Omitting parity leaves parity incomplete. This transport is an operator tool, not a browser endpoint, and was not run against a live clinic service during implementation.

## Review, activation and rollback

Use `Ai-System/check_release_evidence.py REPORT --manifest MANIFEST` for offline inspection. It fails closed for old schema 2, missing provenance/use review, missing scope/thresholds, unsafe abstention cases, absent parity, stale software, unqualified recorded roles and absent calculator/medication reviews. A self-written JSON document is not independent clinical certification. The runtime separately verifies manifest approval, exact scikit-learn version, model/rules/evaluation hashes and named reference-case artifact hashes before any pickle deserialization.

Manifest `softwareIdentity` and `clinicalScope` must match evaluated evidence. Scope must declare integer adult `minimumAge`/`maximumAge` within the implementation range 16-120, nonempty supported `allowedSexAtBirth` and `pregnancyAllowed: false`. These implementation bounds do not constitute a clinically approved population. Runtime model scoring also requires reported/DOB-derived age provenance, explicitly recorded non-pregnancy, an age/sex inside the approved scope, and a condition included in that scope. Missing/outside facts cannot silently use a loaded model; provenance reports `mlInputStatus`. `referenceReports` maps `calculatorReview` and `medicationReview` to flat artifact filenames. Each packaged report must have `status: clinically-reviewed`, the same reviewer/role/software identity as its review, positive integer `cases`, zero `failed`, and non-empty `references`. The exact file SHA256 must match both manifest artifact hashes and `acceptanceReview.<kind>.referenceCaseReportHash`. Reference reports must contain actual authorized cases/results and clinical review, not the synthetic test fixture. Calculator review belongs to a physician; medication review may be by a physician or pharmacist.

`CLINICAL_ML_ENABLED` defaults to `false`. A true value alone never bypasses evidence requirements. On the next call, false also clears an already cached model. This process reads its environment; changing a file does not mutate an already running process. An operator should stop/restart both API fallback and AI service with the flag false for emergency rollback, preserve signed clinical/financial history, retain the prior reviewed artifacts and record the incident. Use immutable release directories and restart coordinated versions after an approved change. Cached approved artifacts are not continuously rehashed while serving requests.

Feedback remains `trainingEligible: false` after doctor review. No feedback automatically retrains, creates an independent evaluation set, approves evidence or promotes a model. Any separately curated dataset must repeat lawful-use review, separation, independent evaluation, named approval and monitoring/rollback acceptance. Existing feedback authorization and provenance tests remain part of acceptance.

## Evidence and remaining acceptance

See [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md) for final local test counts. Synthetic unit fixtures deliberately exercise mechanically complete and deliberately rejected manifests; their names/approvals are test-only and never shipped as clinical release evidence. FastAPI service tests exercise actual request validation/serialization against the same shared core, including excluded populations, missing/negated evidence, unverified lab exclusion, calculator inputs and limited medication screening. These are software parity checks, not clinical accuracy evidence.

Still required: independently authorized/deidentified data, clinically/statistically justified sample sizes and harm thresholds, representative condition/subgroup evaluation, qualified reference-case review, current medication knowledge-source decision, local escalation policy, actual same-dataset remote evaluation, verified reviewer credentials and named release decision for exact artifacts. ML and calibrated probabilities remain unavailable until those gates pass. No 9/10 clinical score is assigned.

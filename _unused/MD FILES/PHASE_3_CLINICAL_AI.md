# Phase 3: accountable clinical decision support

> Historical implementation evidence. For the current four-role scope, contracts, engine/payment limits, and release acceptance, see [QUALITY_CONTRACTS_AND_PERMISSIONS.md](QUALITY_CONTRACTS_AND_PERMISSIONS.md) and [QUALITY_ACCEPTANCE_REGISTER.md](QUALITY_ACCEPTANCE_REGISTER.md). Historical test counts and pending items below are not current release status.

Implemented locally on 8 October 2026. This document distinguishes software verification from clinical acceptance. No live patient data, deployed database, model release or production service was changed. The existing model artifacts are retained but ML inference is disabled unless an approved compatible release and reviewed independent evaluation are supplied.

## Implemented changes

| Issue | Implementation | Acceptance still required |
| --- | --- | --- |
| A01: incomplete NEWS2 | All seven scored parameters, explicit adult/pregnancy eligibility, ACVPU, supplemental oxygen, both SpO2 scales, documented scale-2 authorization, temperature units, single-parameter trigger and incomplete/invalid results. Current encounter measurements are used; prior vitals are not substituted. Web and Android collect the required current observations. | Qualified clinician review of reference cases, chart boundaries and the local escalation policy. |
| A02: unsupported ASCVD estimates | Corrected the four 2013 PCE coefficient sets. Recorded sex, supported reference cohort, primary-prevention history and smoking/diabetes/BP-treatment inputs are required. Eligibility is checked without clamping. mg/dL and mmol/L are supported; gateway inputs use one verified lipid report with both values and retain report/date provenance. | Clinician acceptance of the historical calculator and intended population. No local population calibration or current treatment threshold is claimed. |
| A03: prescribing checks | Structured generic ingredients and complete regimen; new/new, new/current and within-combination screening; recorded allergy reactions/severity; stored active-ledger reconciliation; explicit unsupported coverage. Signing rechecks a server fingerprint inside the transaction and requires coverage acknowledgment, unknown-allergy acknowledgment where applicable, every conflict override and a rationale. | Clinical review of the limited rules and override policy; an approved comprehensive formulary and patient-specific dosing checks remain outside the implemented coverage. |
| A04: false probabilities | Rankings carry `probability: null`, a score meaning, versions, context hash and prediction ID. Manual ICD selection has no AI probability. Android no longer fabricates diagnostic results when the service fails. | Independent outcome validation and calibration before any diagnostic-probability claim. |
| A05: fabricated attribution | Removed percentage contributions and global feature-importance displays. Explanations show matched documented symptoms, history and reviewed abnormal lab findings with report IDs. Patient-level attribution is explicitly unavailable. | Validation of any future attribution method before it is presented as an individual explanation. |
| A06: validation/release | Added a pending model card, complete-pipeline offline evaluation with patient/site/time partition checks, per-condition precision/recall, subgroup counts, abstention/coverage, and 95% Wilson intervals. Approved ML loading checks exact runtime, engine version and SHA256-pinned model/rule/evaluation artifacts. | Independent data, verified training provenance, clinically agreed thresholds, subgroup/harm review and a named clinical release reviewer. These external acceptance checks remain open. |
| A07: misleading feedback | Acceptance is shown only after the API acknowledges it. Feedback is linked to an authorized stored task prediction; provenance comes from the stored result. Outcome review is revision guarded and audited. No feedback request trains or promotes a model. Legacy unlinked feedback is retained for offline reconciliation. | Clinical outcome review and governed offline dataset curation. The review endpoint is available; a dedicated review-dashboard screen can be added in Phase 4. |
| A08/A09: differing execution paths | A single `clinical_core` package supplies both services. The gateway assembles canonical demographics, signed history and verified authorized labs, strips client-supplied lab/private draft context, normalizes timestamps once and sends the same facts to both paths. Contract 3 rejects old remote responses and reports execution path/context status. Docker packaging includes the shared package. | Coordinated staging deployment and parity checks in the deployed runtime. |

The separate CDS patient-view endpoint now uses the same medication ledger and limited screening core. It no longer generates preventive-care advice from an assumed age. Automatic medication/treatment recommendations and laboratory recommendations are unavailable; empty recommendations do not mean that no treatment or testing is needed.

Signed encounters now retain a clinical snapshot, review actor/time and prescribing-review reference alongside the existing immutable signing receipt. Later edits to the patient profile do not rewrite the recorded signing context.

## Prescribing API contract

1. Call authenticated `POST /api/v1/ai/medication-check` with `patientId`, `new_medications` and the same optional clinical `patientUpdate` that will be signed. Proposed medication entries support `name`, `genericName`, `ingredients`, `dosage`, `frequency` and `duration`.
2. Read `activeMedications`, `allergyStatus`, `conflicts`, `unsupportedIngredients`, `coverage` and `fingerprint`. `is_safe` is null even when no listed rule matches. Unknown brand ingredients are not guessed.
3. Submit `medicationReview` with the completion command: `fingerprint`, `coverageAcknowledged`, `unknownAllergiesAcknowledged`, `overrideConflictIds` and `reason` (at least ten characters). All conflict IDs require explicit clinician acknowledgment.
4. Signing recalculates the review within the completion transaction. Changed ledger/allergy/proposed-medication context returns 409 and requires refresh. Missing acknowledgments or rationale return 422. A failed review writes no prescriptions or completion records.
5. An ambiguous completion response retains the exact command and idempotency key. A successful replay returns its existing receipt even though the active ledger has since changed.

Direct medication creation and prescription/medication orders through the general order endpoint are blocked. Ledger PUT supports only `Completed` or `Discontinued` with a reason; it cannot change a signed regimen or reactivate it. Reconciliation increments the patient medication revision and creates an audit event.

Screening is deliberately limited. Renal/hepatic adjustment, route, timing, pregnancy dosing and the full interaction formulary are not validated. Acknowledgment records a clinician's review; it does not establish medication safety. Historical medicines absent from the active ledger require reconciliation before prescribing.

Web supports the PCE and structured allergy-history inputs. Android collects current NEWS2 observations and shows calculator completeness/provenance; its UI directs clinicians to the web consultation for PCE cohort/risk-factor and detailed allergy-record entry. No mobile demographic inference is used to fill those gaps.

## Feedback and offline evaluation

`POST /api/v1/ai/feedback` accepts the task ID and prediction ID in metadata. The server verifies task access, successful completion, canonical patient and condition before copying prediction provenance. User-submitted versions/context hashes are not trusted. `GET /api/v1/ai/feedback` retains the Phase 1 owner/admin scope.

A Doctor or Administrator can call `POST /api/v1/ai/feedback/{id}/review` with `expectedReviewStatus: "pending-clinician-review"`, a reviewed `outcome` and a specific `reason`. The transaction records reviewer, time, outcome and audit event. `trainingEligible` remains false. Reviewed feedback must be curated separately for offline use and cannot authorize a clinical model release by itself.

Run `Ai-System/evaluate_pipeline.py <independent-dataset.json> --output <new-report.json>` only with an explicitly prepared offline dataset. The expected document contains:

```json
{
  "dataset": {
    "source": "Verified provenance reference",
    "independent": true,
    "trainingEndDate": "YYYY-MM-DD",
    "trainingPatientIds": ["deidentified training inventory"],
    "trainingSiteIds": ["training-site"]
  },
  "cases": [{
    "patientKey": "deidentified independent patient",
    "siteKey": "independent-site",
    "indexDate": "YYYY-MM-DD",
    "outcomeReviewed": true,
    "confirmedDiagnosis": "reviewed condition",
    "patient": {}, "history": [], "current": {}
  }]
}
```

The evaluator executes the complete current pipeline, including its missing-input handling. It rejects overlapping/duplicate patients, training sites, cases at/before the training cutoff and unreviewed outcomes. It reports ranking performance; probability calibration is unavailable because the engine emits rankings. Counts below 20 are flagged as insufficient subgroup evidence, not as an approved clinical sample-size standard. Wilson intervals assume independent cases and do not correct subgroup multiplicity. Dataset declarations still require external verification.

The research retraining script requires explicit `--train-offline`, dataset and empty staging-output arguments. It does not overwrite deployed artifacts, does not execute training on import and labels its random-row split as research evidence. Keyword derivation uses training rows rather than held-out rows. No retraining or independent clinical dataset evaluation was performed during this implementation.

## Clinical ML release gate

The existing `Ai-System/models/MODEL_CARD.json` is `not-approved`. A future reviewed release needs `release_manifest.json` with `status: "approved"`, engine version `3.0.0`, exact installed `sklearnVersion`, `modelVersion`, reviewer/time, `evaluationScope: "complete-hybrid-pipeline"` and a named `independentEvaluation` artifact.

`artifactHashes` must contain SHA256 values for `disease_rf_model.pkl`, `encoder_disease.pkl`, `encoder_gender.pkl`, `disease_symptoms.json` and the evaluation artifact. The evaluation must contain matching engine/scope, nonempty case counts/per-condition/subgroup results and a separately documented `reviewDecision: "approved-for-intended-use"`, `reviewedBy` and `reviewRationale`. Pending script output alone does not pass the gate. Hashes/runtime are checked before model deserialization. Incompatible feature schemas or inference failure abstain from ML scoring.

These controls check release records and consistency; they cannot verify that a named reviewer or dataset declaration is truthful. Approval and artifacts must be managed by the trusted clinical release process. Even an approved model's raw ordering score remains uncalibrated in this implementation.

## Verification

Local checks use synthetic records and isolated demo-emulator data:

- Backend: 66 unit/endpoint tests, including chart boundaries, four published PCE vignettes, unit normalization, unknown-input abstention, medication pairs/combinations, stale reviews, bypass prevention, stored prediction linkage and clinical-context filtering.
- AI service: 7 authenticated contract/reference tests.
- Web: 20 draft/completion/review regressions and 2 privacy tests; changed Phase 3 core web files pass targeted lint. Production bundling verified; the existing large-chunk warning remains.
- Firestore: 8 real-emulator workflow tests, including concurrent prescriptions with one fresh review yielding one successful commit and one 409, atomic rollback and idempotent replay.
- Android: debug/release and instrumented-test sources compiled successfully; all 9 JVM tests passed, including ranking labels and preserved review approval on signing recovery. Device instrumentation was not executed and clinician usability acceptance requires a configured device/staging environment.

Repository-wide legacy lint debt remains separate. Docker source packaging was updated; production images and deployment acceptance were not exercised here.

## Staging rollout and open acceptance

Deploy gateway, AI service, shared package and clients together. Old direct-prescribing clients must be updated; contract 2 remote results are rejected. Review and reconcile the active ledger and allergy history in staging. Keep ML disabled until the independent evaluation and clinical release gate are satisfied. Confirm server-only access to `prescribing_reviews`, `medication_revisions` and feedback-review audit records under the deployed rules/IAM.

Exercise web/Android review, refresh, conflict override, signing timeout/retry and task-unavailability workflows on staging. Obtain qualified clinical sign-off for NEWS2, the historical PCE intended population and the limited medication rules. No production migration, deployment or clinical release is implied by the local test results.

## Primary reference material

- [Royal College of Physicians NEWS2 resources](https://www.rcp.ac.uk/resources/national-early-warning-score-news-2/), [scoring chart](https://www.rcp.ac.uk/media/alxev00t/news2-chart-1_the-news-scoring-system_0_0.pdf), [response chart](https://www.rcp.ac.uk/media/mrllczrj/news2-chart-4_clinical-response-to-news-trigger-thresholds_0.pdf) and [executive summary](https://www.rcp.ac.uk/media/ctulqqbn/news2-executive-summary_0.pdf).
- [2013 ACC/AHA cardiovascular risk guideline](https://www.ahajournals.org/doi/10.1161/01.cir.0000437741.48606.98), Appendix A coefficient table and published 55-year-old vignette; [official guideline report](https://www.stroke.org/-/media/Data-Import/downloadables/0/D/A/2013-AHA-ACC-Cardiovascular-Risk-Guidelines-UCM_464291.pdf).
- [Sepsis-3 consensus](https://jamanetwork.com/journals/jama/fullarticle/2492881): qSOFA prompts clinical assessment and does not independently diagnose or exclude sepsis.

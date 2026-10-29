# AI enhancement phase 5: evaluation and release evidence

The evaluation tooling is implemented. **Clinical validation remains pending.**
No patient records were exported, model installed, or release approved. The existing
finding rankings remain unvalidated. Phase 5 does not turn software test results
into diagnostic accuracy claims.

## What is included

- An offline suite of 13 synthetic full-pipeline regression cases, including
  negation, uncertain findings, family history, historical findings, contradictory
  statements, repeated symptoms, empty notes, HTML notes, Assessment exclusion,
  invalid vitals, and sufficient current finding groups.
- Nonzero command exit status on regression failures; GitHub CI runs the suite
  and saves its synthetic report. Reports omit source notes and exception text.
- Independent clinical evaluation reports with coverage, abstention, all-case
  top-1 accuracy and top-3 recall, per-condition precision/recall, subgroup counts
  and Wilson intervals. Errors fail the run rather than becoming abstentions.
- Dataset hashing and exact engine, NLP, policy, rule-library, model version and
  model-artifact identities. Changing identity during evaluation fails the run.
- Same-dataset baseline comparison. Deltas are descriptive, not significance tests.
- Clinician-defined acceptance criteria, recomputed from report metrics. Missing
  metrics cannot pass. There are no invented clinical acceptance thresholds.
- Stronger model release checks requiring independent evidence, predeclared criteria,
  correctly ordered timestamps, report-bound clinical review, and monitoring and
  rollback plans. Synthetic reports and reports from the ML-disabled fallback
  cannot approve an ML model. Existing manifest approval, artifact hashes and
  exact runtime checks still apply before pickle loading.

## Run software regression checks

From `D:\EHR NEXUS` in PowerShell:

```powershell
& .\backend-api\venv\Scripts\python.exe .\Ai-System\evaluate_regressions.py --output .\.cache\ai-phase5-regressions.json
```

These cases test expected software behavior against the local library. They are
not a representative clinical dataset, do not measure diagnostic sensitivity,
and do not establish red-flag detection or medication safety.

## Prepare independent evaluation

Copy `Ai-System/evaluation/independent_dataset.template.json` to an access-controlled
local location. It is intentionally empty and will fail validation until completed.
Use authorized, de-identified cases; never commit real notes or reports to Git.
`patientKey`, `siteKey`, and training inventories must use consistent pseudonyms
so overlap can be detected. Reports retain site subgroup labels and dataset source;
those labels must also avoid identifying details.

Each case must contain:

```json
{
  "patientKey": "pseudonymous-case-key",
  "siteKey": "pseudonymous-site-key",
  "indexDate": "2026-01-01",
  "outcomeReviewed": true,
  "confirmedDiagnosis": "Exact reviewed reference label",
  "patient": {},
  "history": [],
  "current": {"subjective": "", "objective": "", "vitals": {}}
}
```

Dates above illustrate the schema, not approved study dates. Record the actual
training/tuning cutoff and inventories. The evaluator requires one case per
patient, no patient/site overlap with training, later index dates and reviewed
outcomes. Its checks cannot establish that the supplied provenance is truthful;
an independent reviewer must verify it. Confirm labels against the engine's
condition names; arbitrary spelling differences count as misses.

Before evaluating, a qualified reviewer specifies intended use, target population,
sample size, covered conditions, clinically important subgroups, acceptable errors,
and numerical acceptance criteria. Set `approvedBy`, timezone-aware `approvedAt`,
and a nonempty `criteria` array. Each criterion has a metric path, `>=` or `<=`, and
a finite threshold. For example, the path `["perCondition", "<condition>", "recall"]`
selects that condition's measured recall; the threshold must come from the reviewer.
Include support/count criteria because a favorable rate on few cases is insufficient.

```powershell
& .\backend-api\venv\Scripts\python.exe .\Ai-System\evaluate_pipeline.py <local-dataset.json> --output <local-report.json>
# Optional: add --baseline <previous-report.json> for the identical dataset.
```

The default command evaluates the currently permitted shared pipeline. With ML
disabled it evaluates the finding-based pipeline only. It does not bypass the
release loader to run unapproved serialized models. Evaluating a future candidate
ML model requires a separately reviewed, isolated candidate harness; this phase
does not install such a model or fabricate evidence for one.

## Clinical review and release

A qualified reviewer must inspect actual errors, per-condition and subgroup
performance, scope limits and harm implications. Running a report is not approval.
An approved report records `reviewDecision`, `reviewedBy`, `reviewRationale` and an
`acceptanceReview` containing the original `reportHash`, timezone-aware `reviewedAt`,
`decision`, `monitoringPlan`, and `rollbackPlan`. Approved decisions use the exact
value `approved-for-intended-use`. Criteria approval must precede evaluation, and
review must follow it. Do not modify evaluated metrics or recalculate hashes to
make a failed report look approved.

```powershell
& .\backend-api\venv\Scripts\python.exe .\Ai-System\check_release_evidence.py <reviewed-report.json> --manifest <release_manifest.json>
```

The checker reads files only. A successful evidence check does not activate a
model. The release manifest must also pin the reviewed evidence file's hash and
all model artifacts, and satisfy existing runtime/approval requirements.
Hash checks detect mismatches; they are not digital signatures or proof of reviewer
identity. Release files require trusted operational access controls.

Monitoring plans should name an owner, review cadence, relevant error/abstention and
subgroup measures, incident triggers, and a known reviewed version to roll back to.
Existing operations logs remain in use; this change adds no patient-text telemetry.
No clinical reviewer, independent dataset or release authorization was supplied,
so clinical acceptance and deployment remain pending.

## Verification on 10 October 2026

- 132 backend tests passed, including ten phase 5 tests for metrics, partition
  validation, pipeline identity, criteria recomputation, report integrity, baseline
  compatibility, privacy of error output and deserialization gating.
- 9 AI-service tests passed. The service retains the ML-disabled state.
- 13/13 checked-in synthetic regression cases passed against the local rule library.
- Git whitespace checks passed. CI configuration was updated locally; no hosted
  CI run or deployment was triggered. No frontend changes were needed in this phase.

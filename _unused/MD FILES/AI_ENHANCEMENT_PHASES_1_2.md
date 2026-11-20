# Diagnostic support enhancement: phases 1 and 2

Implemented locally on 9 October 2026. Engine version 3.1.0, NLP version 2.0.0;
response contract remains 3 with additive source-evidence fields.

## Phase 1 — inputs and analysis

- Shared server validation returns named fields, permitted formats and units.
  These are input acceptance limits, not clinical normal ranges.
- Clinical Notes checks measurements before navigation to analysis. Diagnostic
  support also checks inputs before creating a job, including direct navigation.
- Blank optional measurements stay blank; validation does not coerce missing
  values to zero, supply demographics, or edit notes.
- Invalid inputs, service errors, pending jobs and successful no-match results
  remain separate. Existing task IDs are reused for polling retries; cancelled
  requests do not publish stale results.
- A request key survives browser retry after a lost submission response. An
  owner/patient-scoped transactional job ID prevents duplicate creation. Reusing
  a key with changed server context or expired data returns 409, prompting a new
  analysis. Keys live in the mounted diagnostic view, not persistent storage.
- The shared core validates inputs too, so remote and fallback execution use the
  same acceptance checks. The authenticated gateway remains authoritative.
- Removed a redundant gateway check that dropped the temperature unit and could
  incorrectly reject Fahrenheit inputs after the complete validation had passed.

## Phase 2 — finding extraction

- Uses boundary-aware aliases and sentence/clause-scoped English rules.
- Keeps each mention's assertion (affirmed, negated, uncertain), timing (current
  or historical), experiencer (patient or family), source field and source text.
- Current matching excludes historical, family, uncertain and negated mentions.
  Contradictory current patient mentions across Subjective and Objective are
  retained, flagged, and excluded until the clinician clarifies the source notes.
- Synonyms for one concept count once. Bare `temp` is no longer treated as fever.
- Historical encounter findings remain separately identified. Assessment stays
  excluded from diagnostic evidence; summaries label it as recorded assessment.
- Diagnostic support exposes the source mentions even when none qualifies for
  ranking. The summarizer uses the same extraction rather than raw substrings.

## Scope and limitations

This is a deterministic English parser, not an LLM or a clinically validated
language model. Complex grammar, implicit timing, pronouns, abbreviations,
misspellings and multilingual notes can still be misinterpreted. Clinicians must
review the source notes. No treatment recommendations, calibrated probabilities,
new clinical thresholds, automatic learning, or model approval were added.

Version 3.1.0 requires a compatible reviewed release before ML can load; an old
3.0.0 approval must not silently authorize the changed extraction behavior.
No model was downloaded or enabled, and no patient records were changed for tests.

## Verification and use

Synthetic regressions cover input formats, Celsius/Fahrenheit, missing values,
multiple field errors, negation lists and scope, family history, resolved findings,
uncertainty, contradictions, synonyms, source preservation, summary behavior,
pre-submission blocking, cancellation and existing-task polling retries.

Verification: 114 backend tests, 63 frontend tests, 9 internal AI-service tests,
and the real local Firestore concurrent-retry test passed. The production web
build passed. Targeted ESLint reported no errors and one existing consultation
effect warning. Synthetic tests establish software behavior, not clinical accuracy.

Restart the backend, AI service and worker after updating Python files, then
refresh the web client. Use a synthetic test encounter with `No fever. Cough
today.` in Subjective and a measured temperature such as `37` with Celsius.
Review the extracted findings. Changing temperature to `98.6` while retaining
Celsius should show a Temperature error before a diagnostic job is submitted;
selecting Fahrenheit should accept the measurement. A valid input does not
guarantee a diagnostic match.

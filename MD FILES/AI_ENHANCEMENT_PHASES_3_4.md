# Diagnostic support enhancement: phases 3 and 4

Implemented locally on 10 October 2026. Engine 3.2.0; ranking policy 1.0.0.
Contract 3 retains compatibility through additive evidence and review fields.

## Phase 3: configurable evidence ranking

The shared core loads `clinical_core/ranking_policy.json`. It reuses the existing
unvalidated condition-to-finding library; no new diagnostic associations were
introduced. Every condition maps to unique concepts and related finding groups.
Repeated mentions, synonyms and related cough descriptions cannot multiply support.

An affirmed, current patient group contributes `1 + ln((1 + condition count) /
(1 + conditions containing that group))`. This gives broadly shared findings less
ordering weight. These are information-retrieval weights, not clinical likelihoods.
Documented absence/conflict contributes a configurable penalty; unresolved related
groups cannot simultaneously add support. Historical evidence has a small capped
contribution and cannot satisfy the current-evidence threshold.

Defaults require two distinct current groups and a net score of at least 0.5.
Both thresholds are provisional software policy, not validated clinical cutoffs.
Missing or uncertain findings remain unknown rather than becoming negative evidence.
There are no diagnostic probabilities or automated treatment recommendations.

Results include supporting, conflicting, uncertain and historical source mentions;
missing mapped findings; score components; supported condition names; unmapped
recognized findings; and reasons for withheld candidates. Absence of a ranking
does not rule out disease. Unrecognized language cannot be reliably identified as
an unsupported condition, and the UI explicitly describes this coverage limit.
Verified general lab findings are context only, not evidence for every condition.

Engine version, policy version/hash and rule-library hash accompany each result.
Prediction IDs change with engine, rules, policy or context. A remote engine with
a different engine/policy is rejected in favor of the matching local shared core.
Approved model output, if later enabled, remains separate from the evidence score.
The model release gate now also requires a matching `rankingPolicyHash`.

## Phase 4: clinician review

- Suggestion cards separate supporting evidence, absent/conflicting evidence and
  findings not documented or still unresolved. Expand score details and source
  excerpts to inspect the basis for the ordering.
- The findings panel allows assertion, timing and experiencer corrections. A
  specific reason is required; concept and source text cannot be rewritten by
  this operation. Source notes can still be edited in Clinical Notes.
- `POST /api/v1/ai/tasks/<taskId>/finding-reviews` validates live role, task access,
  patient access, completed result, finding identity, context hash and engine.
- Immutable `ai_finding_reviews` records contain the original and corrected
  interpretation, original source, reason, actor, time and prior review sequence.
  Their creation and an audit event occur in one transaction. Generic audit
  entries contain references, not source notes or correction reasons.
- A stable request key makes lost-response/concurrent retries idempotent.
  The browser reruns only after a confirmed save. The gateway resolves review IDs
  from server storage; client-supplied trusted review objects are discarded.
- Review references must match account, patient, exact source-note hash, engine,
  policy and prior sequence. Changing source notes invalidates those corrections
  for subsequent analysis. Original text remains unchanged.
- Review selection is held in the current diagnostic view. Navigating away or
  reloading starts a fresh analysis; persisted task/review records retain the audit
  history. Corrections are not silently added to signed records or private drafts.
- Acceptance/dismissal retains the existing linked feedback workflow. Copying to
  Assessment requires a separate click; manual ICD coding remains independent.

Existing Firestore rules deny direct client access to the new collection. Access
is through authenticated backend endpoints. No rule deployment is required for
that existing deny-by-default behavior; no production database changes were made.

## Verification and use

Synthetic tests cover duplicate evidence, abstention, missing versus absent facts,
rule coverage, prediction identity, correction authorization, stale source notes,
forged review objects, idempotent retries, preserved notes, failed saves and explicit
Assessment copying. Local emulator tests exercise real concurrent transactions and
stored diagnostic results. These verify software behavior, not clinical accuracy.

Restart the backend, AI service and worker to load the new Python modules, then
refresh the web client. In a synthetic encounter, record `No fever. Cough today.`
and open Diagnostic support. Inspect source mentions and the abstention explanation.
Exercise the correction workflow only with a deliberately incorrect synthetic
interpretation; save a reason and inspect the rerun/history. Use actual clinician
judgment for real notes. A valid review never approves or retrains the ML model.

The review UI is implemented in the web workspace. Android retains its existing
ranking display and tolerates additive fields; detailed correction entry is web-only.
Independent clinician evaluation and release acceptance remain phase 5 work.

Verified on 2026-10-10: 122 backend tests, 9 AI-service tests and 2 real Firestore
emulator workflow tests passed. All 67 frontend tests passed across the full run
and a focused retry (one worker had initially timed out during startup); the 17
diagnostic UI tests also passed again after the final response guard. Targeted
frontend lint and the production web build passed. A synthetic component preview confirmed the evidence
columns and correction editor render correctly in the browser. This was not a
live patient encounter or an authenticated end-to-end clinical validation.

# Phase 9 Document extraction and Android safeguards

Scope: local engineering implementation; hosting remains deferred. No live provider calls, clinical approval or automatic verification is enabled. Independent document and device acceptance remain separate gates.

## Document review

Parser 2.3.0 records the original file SHA-256, page/line provenance, extraction engine/version and language-model hash where available. Reading checks the original before and after extraction. Verification checks its saved checksum again and refuses changed/missing originals. Images and PDF rasterization have bounded dimensions; the stored original is never rewritten.

Explicit patient-name/ID headers produce counts and ambiguity flags, never an automatic patient assignment. Detected multi-patient documents cannot be verified: request separate documents. Header detection is incomplete and may flag variants of one patient's name; an absent flag does not prove identity. Raw date candidates are source text, not interpreted clinical dates. Different dates and repeated analytes retain page attribution and require doctor comparison.

Only a Doctor can promote observations to verified context. The API also blocks verification while extraction is queued or reading, matching the disabled web control and preventing a source-check race. Administrator, Secretary, Patient and retired roles cannot. The doctor must explicitly compare identity, report date, values, units and reference intervals against the original. `sourceCompared:true` records that attestation; it is not machine proof of review quality. Server-owned identity/checksum evidence cannot be erased through observation corrections. Existing revision, immutable-history, authorized-download, replacement and upload ownership protections remain in force.

## Offline benchmark

Run with the backend virtual environment from the repository root:

```powershell
backend-api/venv/Scripts/python.exe security-tests/quality/ocr_benchmark.py --directory .cache/quality/new-synthetic-corpus --output .cache/quality/new-ocr-report.json
backend-api/venv/Scripts/python.exe security-tests/quality/ocr_benchmark.py --check .cache/quality/new-ocr-report.json
```

The directory/output must be new. The first command generates synthetic sources and evaluates the actual saved-document reader. The second deliberately returns blocked exit 1 for synthetic evidence. It does not activate any clinical capability.

Eleven synthetic cases cover text/scanned PDFs, photographs, low contrast, rotation, decimals, unclear digits, unsupported units, reference-before-result columns, multiple patients and repeated observations on multiple pages. Results distinguish exact fields, wrong fields, abstentions, invented fields, extra observations, source preservation, date text and identity flags. Recognition confidence is reported separately. Wilson intervals expose the tiny sample size. Patient identity matching coverage remains zero because assignment is manual.

Local report `.cache/quality/phase9-ocr-case-details.json`: 11 executions completed, all original checksums preserved, no automatic patient assignments or silent verifications. Of 12 expected observations, 11 names/values were extracted exactly and one abstained. Units: 10/11 exact, one abstention; the unsupported unit was not invented. Reference ranges: 10/12 exact, two abstentions. Date text: 3/3 exact, without date interpretation. The rotated 90-degree image produced no structured observation; the unsupported-unit example also withheld its reference interval. These require original-source/manual review rather than guessed corrections. These small synthetic results are neither a local-clinic accuracy estimate nor a clinical release decision. Do not hide abstentions by quoting correctness only among extracted fields.

For independent evidence, supply `--spec reviewed-spec.json --directory existing-authorized-sources --output new-report.json`. A spec has `cases` using unique deidentified `id`, flat existing `filename`, reviewed `expected` rows (`name`, `value`, `unit`, `referenceRange`, `page`), source `dates`, and `multiplePatients`, plus `dataset`. No source is generated or overwritten in this mode. `dataset.kind` must be `authorized-independent`; document authorization, deidentification, sample-size rationale and ground-truth review. A physician must approve field/severity thresholds before evaluation starts. Each `criteria` item uses `{metric:["fieldMetrics",field,metric],operator:">=" or "<=",value:physicianChosenNumber}`. For every field, criteria must cover expected sample support, coverage and wrongRateAmongExtracted. The physician supplies the numbers; the tool supplies none. Use the criteria schema from the Phase 8 evaluation tooling; do not invent a numerical target for a score. Review high-consequence decimals/units and all failures. A named physician review must bind the exact report hash and explicitly retain manual doctor comparison. The checker recomputes criteria/source/runtime identity and refuses absent/stale evidence. These integrity checks cannot establish reviewer credentials or lawful provenance by themselves.

## Android supported scope and handoffs

Native Doctor and Patient sign-in use current backend contracts. Other roles are rejected explicitly. Native payment checkout, patient document upload and full document verification are unavailable: dedicated cards open the corresponding web portal, with separate sign-in and no app tokens or patient identifiers in URLs. Configure an HTTPS origin using Gradle `-PEHR_WEB_BASE_URL=https://your-clinic-origin`; an unset origin leaves the control disabled with an explanation. No hosting address is provisioned here.

Login registers a server session. Credentials are encrypted through Android Keystore; session generations bind requests/refreshes to their originating account/server. Late refresh responses cannot resurrect signed-out sessions or replace a newer account. Transient refresh failures preserve credentials; invalid refresh credentials clear only the affected generation. Logout attempts server-session revocation and reports when only local sign-out is confirmed. Server changes clear credentials. Release traffic requires the compiled HTTPS origin; debug HTTP permits literal private/loopback hosts only. Implicit HTTP retry and redirects are disabled. The production activity blocks screenshots/recent-task snapshots.

Patient reads reject denied/incomplete responses and show persistent failure messages. A shared failed-read banner warns when Doctor screens retain previous information. Draft conflicts preserve entered data and block signing pending deliberate web recovery. A failed completion never silently deletes the retained command. Staff privileged-action failures explain that the user must sign in again natively or complete the action in the web portal; web reauthentication does not refresh the native token. Medication support now calls `cds-services/patient-view`, correcting the former nonexistent path. Risk information labels PCE historical; no PREVENT implementation is claimed.

## Verification and remaining acceptance

See the acceptance register for final run counts/artifacts. `mobile_contract.py` audits every declared route/method, fixed Firebase provider origins and release manifest/retry policy; it does not establish payload or device acceptance. JVM tests cover refresh/logout/account races, errors, URL scope and failed-read state. Instrumentation passed 9/9 checks on an isolated Android 16 (API 36) emulator, including actual Keystore/preferences and Compose error/handoff states, never a user's phone/session. The first cold process startup timed out; after package precompilation, the rerun passed. This is not a retry-free or physical-device acceptance claim. JVM tests passed 18/18.

Independent authorized clinic-format benchmarking, physician thresholds/review, physical-device matrix, human TalkBack traversal, actual network/session revocation, cross-device conflict recovery and provider return handoff remain required acceptance work. Automated Compose semantics and large-text checks do not substitute for human screen-reader testing. Clinical ML remains disabled; neither document clinical readiness nor a 9/10 score is inferred.

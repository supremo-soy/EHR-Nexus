# Implementation plan for the seven wide-audit findings

Prepared 25 October 2026. Status: Phases 1-6 source implementation and local acceptance completed on 26 October 2026. Service restart, physical-device/provider/clinician acceptance remain pending; see WIDE_AUDIT_ACCEPTANCE_2026_10_26.md. Source: [confirmed wide audit](WIDE_SYSTEM_AUDIT_2026_10_25.md).
This six-phase plan supersedes neither the historical quality/security roadmaps
nor their evidence; it addresses only W01-W07 from the current audit.

## Scope and delivery rules

- Repair confirmed behavior, preserving the accepted layout and existing roles.
  No redesign, unrelated features, hosting work or live-money activation.
- Turn each saved reproduction into a retained regression before its fix.
- Preserve signed notes/prescriptions, original attachment metadata, approval
  history, payment ledgers, reservations and current concurrency protections.
- Review existing affected records separately. Do not silently infer clinical
  facts from malformed data, edit issued prescriptions or replay uncertain work.
- Keep reads, retries and recipient delivery bounded. A page or failed read must
  never masquerade as complete clinical context.
- At each phase, record changed contracts, focused verification and remaining
  limitations. The final phase runs the complete acceptance gate against the
  resulting source, not evidence reused from an earlier implementation.

## Phase 1 — Correct clinical payloads and prescription validation

Findings: **W02, W07**. Address silent clinical persistence and malformed issued
prescription data before further workflow changes.

Implementation:

1. Define the explicit completion contract: vital fields inside `vitals`;
   `sexAtBirth`, `cardiovascularInputs`, `isPregnant` and other supported patient
   clinical facts at their authoritative patient-update level.
2. Replace Android's broad map concatenation with a typed mapper used consistently
   by analysis, review, signing and saved-command recovery. Distinguish unmeasured
   fields from explicit null/false values; preserve existing unmeasured facts.
3. Reject misplaced clinical objects/unknown vital keys at the API boundary,
   checking active web/Android callers first to avoid breaking valid payloads.
4. Validate optional prescription instructions as bounded text and quantity
   against an explicitly supported positive numeric/unit contract. Reject booleans,
   objects, nonfinite values and invalid ranges before transactional writes.
   Confirm whether fractional quantities are supported rather than inventing a
   prescribing rule. Share the same normalization between review and signing so
   fingerprints continue to describe the exact reviewed regimen.
5. Harden document rendering against malformed stored types. A legacy bad frozen
   instruction must produce an actionable recovery condition, not an endless
   retry suggestion. Corrections use the supported clinical reissue/amendment
   procedure; never edit a signed snapshot in place.

Acceptance:

- Serialize the actual Android request, sign, reload the patient and verify
  selected clinical fields and the signed snapshot at their intended locations.
- False/zero/unknown and unmeasured values retain their defined meaning.
- Valid web completion and prescribing-review fingerprints still work.
- Invalid quantity/instruction data produces a validation error with no encounter,
  medication, prescription, receipt or document-job writes.
- Valid metadata produces a readable PDF. Replaying a successful command remains
  idempotent; historical malformed commands are identified without automatic edits.

## Phase 2 — Remove remaining synchronous notification dependencies

Finding: **W01**. Cover all traced callers together, not just paid appointments.

Implementation:

1. Inventory the nine mutation call sites across ordinary bookings, follow-ups,
   record requests, document intake/review and reading-failure handling. Record
   which authoritative transaction each event belongs to.
2. Reuse or extend the existing durable outbox pattern: save minimal routing/event
   references atomically with the authoritative change; resolve recipients later.
   Do not persist unnecessary clinical content in notification jobs.
3. Deliver in bounded batches, exclude inactive/unauthorized accounts, respect
   clinic/assignment/identity scope and use stable event/recipient delivery IDs.
4. Persist cursor progress atomically with notices, preserve read flags on retry,
   and ensure failure/backoff cannot starve other notification/job kinds.
5. Integrate the existing worker without duplicate financial notices or a second
   competing delivery path. Keep completed jobs outside the hot retry query.
   Review any index additions before relying on them.

Acceptance:

- More than 100 inactive/unrelated staff profiles cannot block a valid booking,
  document request, follow-up signing or document submission.
- Recipient lookup/delivery failure leaves authoritative records committed once.
- Worker recovery delivers only currently authorized notices, without duplicate
  notices or reset read flags; failed page commits do not advance progress.
- Financial webhook, refund and existing document approval protections still pass.

## Phase 3 — Make merge permissions and queue identities consistent

Findings: **W04, W05**.

Implementation:

1. Make the clinical-write classification consistent for `sexAtBirth` through
   direct edits, reviewed merge payloads and signing. Keep intentionally
   administrative demographic fields distinct; do not grant broader admin or
   secretary clinical-write permissions.
2. Reject attempts to resolve a clinical merge conflict inside an administrator's
   `reviewedPatient`. Require a Doctor's separately reviewed versioned edit, then
   fresh source/target review and merge versions.
3. Canonicalize patient identities in consultation queue records, owned-draft
   summaries and appointment/draft comparisons. Preserve doctor assignment,
   owner privacy, archive handling and original historical references.
4. Handle missing targets, cycles and oversized identity chains explicitly. Do
   not create a resumable unscheduled encounter from an invalid booking link.

Acceptance:

- An admin cannot overwrite conflicting sex-at-birth values through a merge;
  an authorized Doctor reconciliation followed by fresh review can permit it.
- Allergy and other existing clinical restrictions and stale-version rejection
  remain enforced.
- After a real merge, the dashboard, today's consultation queue, retained booking,
  patient history and owned-draft linkage agree, without rewriting signed records.
- Other-doctor drafts remain private; archived/missing identities are not made
  active by the resolver.

## Phase 4 — Preserve signed amendments across AI and Android

Finding: **W03**.

Implementation:

1. Include authorized signed addenda, with note linkage and author/time provenance,
   in bounded AI context assembly. An addendum must change the context fingerprint
   so an earlier analysis cannot be silently reused as current context.
2. Define how amended historical facts enter rule-based evidence. Preserve the
   original signed note and distinguish original statements, corrections and
   unresolved contradictions. Do not automatically treat arbitrary amendment
   text as an adjudicated replacement diagnosis.
3. Add addenda to the Android consultation-detail model and display them in the
   clinical note reader. Inspect every native consumer of the shared model,
   including patient-facing history where authorized.
4. Verify that returned amendment fields match the actual API (`text`, `authorId`,
   `signedAt`), with safe fallbacks for older records lacking optional metadata.

Acceptance:

- Append through the signed-addendum endpoint; context and fingerprint change.
- Native Gson retains the amendment and the reading UI shows it with provenance.
- Original SOAP remains intact; unsigned/unrelated/private notes do not enter AI
  context. Local and remote AI paths receive equivalent authorized facts.
- Uncertainty/conflict behavior is explicit; no model is enabled or diagnostic
  accuracy claim made by this repair.

## Phase 5 — Bound the operational consultation queue correctly

Finding: **W06**, retaining Phase 3's identity behavior.

Implementation:

1. Scope the queue to relevant clinic-day appointments and doctor/oversight
   assignment before applying read limits. Separate today's work from closed
   historical activity.
2. Define a bounded compatibility path for legacy date/status/assignment formats;
   use a reviewed normalization/index strategy if required, not an unrestricted
   full-history fallback or an unreviewed cloud backfill.
3. Add continuation for any operational booking/draft subset that exceeds a page;
   inventory and update active callers. Counts must say whether they describe a
   page, loaded records or a separately verified aggregate.
4. Reset continuations on day, role, assignment and filter changes. Preserve
   explicit errors, account/session fences and empty-page continuation behavior.

Acceptance:

- Thousands of unrelated/closed historical appointments cannot disable today's
  own queue. All applicable current bookings and owned drafts remain reachable.
- Legacy date variants remain visible through the documented bounded strategy.
- Other-doctor access, admin oversight, completed-today counts, pagination resets
  and post-merge queue behavior are correct.
- Query budgets remain enforced; any required indexes and backfills have explicit
  readiness/rollout instructions rather than silently falling back to full scans.

## Phase 6 — Integrated verification, reconciliation and rollout

Findings: **all seven**.

Implementation and verification:

1. Extend `check_reliability_rollout.py` with the current audit reproductions and
   connected cases, retaining the earlier financial/document/backup regressions.
2. Exercise combined journeys: mobile facts -> prescribing review -> signing ->
   PDF -> reload; signed correction -> AI/new fingerprint -> native detail;
   Doctor reconciliation -> merge -> queue/draft/dashboard; notification outage
   during booking, follow-up, document intake and recovery.
3. Run the full backend and web suites, production web build, affected lint, and
   Android compilation/JVM tests. Use isolated Firestore tests for changed query
   or contention behavior where available; distinguish emulator results from
   deployed index and concurrency acceptance.
4. Review existing affected records through a read-only inventory: clinical facts
   misplaced in vitals, failed frozen prescription payloads and conflicting
   identity facts. Record counts/review references privately. A zero-results
   inventory must not be assumed from synthetic tests.
5. Prepare any correction/backfill as a separate reviewed dry run. Do not infer
   clinical truth, alter issued documents or replay failed user commands in bulk.
6. Update README, system memory and acceptance/runbook evidence. Start or restart
   identified affected services in the local rollout window; verify role journeys,
   worker progress and required projector/index readiness. Record startup/device/
   provider/clinician checks as pending if they were not actually performed.

Completion criteria:

- Every confirmed W01-W07 reproduction is retained as a regression and passes.
- Related permissions, exact-document approval, idempotency, signed-history,
  incomplete-backup and duplicate-payment/refund protections remain intact.
- Clients and API use matching contracts; fresh evidence belongs to unchanged
  checked source. Missing/skipped checks cannot approve rollout.
- Historical reconciliation and external acceptance remain explicit, with no
  blanket claim that the entire system is bug-free or a new numerical score.

## Delivery sequence

Implement Phase 1, then Phase 2, then Phase 3, then Phase 4, then Phase 5, and
finish with Phase 6. Keep changes focused on these findings. If implementation
reveals another concern, require a concrete reproduction or direct contract
violation before expanding the backlog.

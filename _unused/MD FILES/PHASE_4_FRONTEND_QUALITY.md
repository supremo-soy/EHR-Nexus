# Phase 4 — frontend quality

Implemented locally on 16 October 2026. This document covers web UI engineering; manual acceptance and deployed performance remain open.

## Delivered behavior

- Retained compact layouts. Shared dialogs fit the available viewport, contain scrolling, retain their focus trap, restore focus to the trigger, and fall back to main content if the trigger disappears.
- Added a keyboard skip link, page titles, route announcements and heading focus after navigation. Same-page form edits do not move focus. Workspace breadcrumbs return to the same patient's overview and retain the encounter query.
- Error notifications persist until dismissed. Success notifications pause dismissal when hovered or focused. Announcements remain available while a dialog makes the background inert. Error recovery remains visible in both themes.
- Audited doctor, secretary, patient and administrator surfaces using synthetic records. Secretary workflows remain administrative; uploaded results are not automatically marked clinically verified. Existing draft, sign, review and patient identity boundaries remain authoritative.
- Corrected unnecessary effect-driven copies in consultation orders and staff clinic selection, and an unnecessary patient-profile reset. All 41 original warnings have individual dispositions in `PHASE_4_LINT_REVIEW.json`; 38 justified warnings remain visible. CI allows at most 38 warnings and the lint rule stays enabled.

## Performance and API contracts

The comparable build-stage initial JavaScript graph fell from 871,241 bytes (262,992 gzip) to about 488,000 bytes, a 44% reduction, by deferring portal layouts and client Firestore initialization to routes that use them. PDF, chart and rich-text code remain separate route chunks. `.cache/quality/phase4/bundle-after.json` records every chunk's module membership and final emitted-file sizes; `bundle-before.json` records the initial build-stage baseline. Vite adds preload code after the graph snapshot, so final emitted sizes are recorded separately and used for budget enforcement: 550,000 initial bytes or 500,000 bytes per chunk. These are size budgets, not a claim about LCP or responsiveness.

The existing 100-method `FrontendAPI` facade now delegates to seven domain modules: accounts, administration, clinical, documents, patients, payments and scheduling. Shared authentication, errors, response handling and request serialization live in `services/transport.js`. Public names, bodies and subscriptions are preserved; callers need no migration.

## Reproducible local checks

Run from the repository root, using Node 24.15.0 and the project's Python environment:

1. `npm --prefix frontend-web run lint` and `npm --prefix frontend-web run build`.
2. `npm --prefix security-tests run test:drafts -- --maxWorkers=1`.
3. `npm --prefix security-tests run test:quality` for connected Auth/Firestore journeys.
4. `npm --prefix security-tests run test:quality:ui` for automated accessibility and responsive checks.
5. `python security-tests/quality/inventory.py --check` after reviewing/regenerating the inventory.

The browser harness refuses non-demo projects and non-local emulators. It uses dedicated Firestore 48089/Auth 19098/API 5509/Vite 5189 ports and synthetic long names, never clinic records. The CI quality job runs both browser suites and retains evidence. On Windows, use the workspace emulator cache and shut down only the test-owned emulator if the CLI leaves its Java process running.

The UI suite audits 34 role routes in both themes and the registration dialog with axe's WCAG A/AA rules. Themes settle before contrast measurements. It checks contained layouts at 360/390/768/1280/1920 pixels, larger text, a 640-pixel CSS viewport representing a 1280-pixel viewport at 200%, and keyboard dialog validation/focus/escape/restore. Equivalent viewport testing does not replace actual browser zoom or physical-device testing. Evidence is written to `.cache/quality/phase4-accessibility.json` and `phase4-ui-run.json`.

Final local UI run at 10:18 UTC: **9 tests passed, 69 audits, zero axe findings, no retries used**. One bounded retry is configured for local emulator connection failures; any used retries are explicitly recorded. Earlier attempts identified the fixed contrast findings, a lost temporary test server and a transient emulator sign-in connection failure. The harness now records service exits in `test-processes.jsonl`; run browser checks serially with builds on constrained hosts.

The full frontend suite passed **606 tests across 57 files**. The final focused request/accessibility run passed 24 overlapping tests after the request-filter style change. Lint finished with zero errors and 38 reviewed warnings. Final production output passed both budgets: 494,740 initial bytes (152,414 gzip), with the largest emitted chunk below 481,000 bytes. See the acceptance register for connected-workflow evidence and the exact local report paths.

## Required acceptance before closing Phase 4

- Run actual browser 200% zoom, physical-device and screen-reader checks (NVDA/VoiceOver), including editor controls, nested dialogs, validation and asynchronous status announcements. Automated axe results cannot establish screen-reader usability.
- Observe representative doctor, secretary and patient users completing appointment/payment, patient selection, upload/review, clinical inputs, source summary, signing and follow-up without assistance. Record identity/status comprehension and retest defects.
- Measure a production build on a documented mobile CPU/network profile. Collect route LCP, interaction INP and CLS with profile/build identifiers; preliminary targets are LCP ≤2.5 seconds, INP ≤200 ms and CLS ≤0.1. Verify sustained field performance in the pilot.
- Run clean-checkout hosted CI and staging acceptance on the reviewed source. No deployment, real payment, clinical model approval or 9/10 rating is inferred from this local implementation.

Rollback: revert Phase 4 source changes as a reviewed patch, rebuild and rerun connected journeys. The API extraction and UI changes introduce no database migration. Restore the facade together with its domain/transport files and the corresponding test imports; retain prior clinical, payment and audit records.

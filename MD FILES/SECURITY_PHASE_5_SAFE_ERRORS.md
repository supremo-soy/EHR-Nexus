# Phase 5: safe error handling

Implemented locally on 17 October 2026. Hosting, cloud credentials, live payment configuration and AI authentication test-harness diagnosis remain separate work.

## Behavior

The Flask API normalizes failures on the original response object. It preserves HTTP status, existing CORS and retry headers, and returns a validated support reference in `X-Request-ID` and `requestId`. Unexpected failures use fixed messages; reviewed domain validation remains actionable. Arbitrary error extras, provider bodies and tracebacks are removed. Unknown JSON field names are not echoed back. Account recovery retains its validated recovery identifier.

The private FastAPI boundary returns safe validation errors without Pydantic input, context or body echoes. Unexpected exceptions produce fixed errors and class-only operational diagnostics. Correlation IDs cross the authenticated gateway boundary. CORS wraps the safe boundary so failure responses remain readable by allowed clients. Remote AI failure retains the explicit local-fallback provenance; failure of the local engine remains a failure rather than an empty successful response.

Task polling replaces historical stored errors with fixed recovery guidance and removes partial results for failed tasks. OCR child failures transfer only a failure flag; document-generation failures retain their failed state and frozen signing records. Support descriptions stay in their intended restricted support record and are not included in ordinary error logs or responses. Support report reads remain administrator-only.

Application-owned browser console diagnostics contain only a reviewed operation name, numeric status and validated reference. Unexpected exceptions, payloads, stack traces and URLs are not logged. Transport failures preserve status/reference, reject malformed responses, and do not automatically repeat uncertain writes. The reusable request-error panel shows a support reference when present. Native Android screens use controlled messages; the shared response helper accepts only status and a validated reference, never an error body or raw exception message.

HTTP access logging stays enabled at its existing levels. A targeted filter removes request targets and malformed request text while retaining status and other access metadata. Operational request logs retain endpoint names, timings, status and references. No blanket suppression of request or error logging was introduced.

## Verification

The backend suite passed 620 tests, including ten dedicated safe-error tests. Synthetic disclosure probes cover response bodies and headers, expected validation, historical task polling, dependency failure, support submission, OCR worker failure, gateway/local failure, access-log redaction, and a real ASGI execution of the private AI error boundary. Export failure coverage also asserts that exception sentinels do not appear in responses or captured logs. Fixtures use synthetic data and mocked provider failures; they do not contact payment or identity providers.

All 644 browser tests passed across 64 files, including four dedicated safe-error tests. Frontend lint and production build passed; lint retains the existing 38 warnings and no errors. Public-artifact scanning and the local known-credential-signature scan found no matches. Android compilation and all 20 JVM tests passed; Android route contracts have no mismatches. The source inventory was regenerated and its freshness check passed. Whitespace checks passed. No Firestore rules or indexes were changed in this phase.

The bounded ASGI probe verifies the error middleware with synthetic validation and failing routes; it does not resolve the previously recorded TestClient authentication hang. That diagnosis remains Phase 9. Secret scanning recognizes known signatures and is not a general clinical-data classifier. Native verification is compilation and JVM coverage, not device acceptance. Existing frozen release evidence is historical after these source changes; integrated acceptance and a new candidate remain Phase 10.

## Operating instructions

Restart the backend, private AI service and worker after applying the changes. Rebuild web/native clients before acceptance testing. When a request fails, record the support reference and check operational logs for that reference. Refresh authoritative records before repeating an uncertain mutation; a failed response does not establish that no write occurred. Keep user-entered clinical content and payment credentials out of support descriptions.

Repeat local checks from the repository root:

```powershell
.\backend-api\venv\Scripts\python.exe -m unittest discover -s backend-api/tests -q
.\backend-api\venv\Scripts\python.exe security-tests/quality/security_artifacts.py
.\backend-api\venv\Scripts\python.exe security-tests/quality/secret_scan.py --local
```

Run the registered Vitest suite in `security-tests`, web lint/build in `frontend-web`, and Android compile/JVM checks using the repository's cached JDK 17 and Android SDK. These commands do not deploy anything or mutate clinic records.

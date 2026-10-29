# Phase 9: reliable AI authentication verification

Implemented locally on 17 October 2026. The supported test runner is bounded and isolated, all eight private clinical AI routes are covered, and two authentication edge cases are fixed: gateway credential forwarding on redirects and malformed non-ASCII headers producing server errors. Hosted Linux/Windows CI confirmation is configured but was not executed by this local work. Phase 8's container-release blockers remain open.

## Reproduction and compatibility findings

The original hang did **not** reproduce in ordinary local execution with the current installed dependency set. A minimal FastAPI/TestClient child and the actual AI application completed a request and closed their clients under a 25-second parent deadline. The original 12-test AI suite also completed successfully under a separate 45-second deadline. These are observations, not proof that the historical hang never occurred.

The sandbox comparison failed before Python could start: Windows denied process creation with access error 5. That is an execution-environment restriction, not evidence of a FastAPI/Starlette/httpx/AnyIO request deadlock. No authentication dependency was removed and no framework warning was treated as a root-cause diagnosis.

The following set was verified both in the existing combined backend environment and in a clean AI-only virtual environment installed from `Ai-System/requirements.lock.txt`:

| Component | Local version |
| --- | --- |
| Python | 3.12.10 |
| FastAPI | 0.142.4 |
| Starlette | 1.7.0 |
| httpx | 0.28.1 |
| AnyIO | 4.15.1 |
| Pydantic | 2.13.5 |
| Uvicorn | 0.34.0 |

Both environments pass `pip check`. No dependency incompatibility was established, so these runtime dependencies were not changed. The Linux/Windows GitHub matrix now tests a clean AI-only installation; the existing Linux combined-environment job also runs the bounded suite. Those hosted results remain pending until CI actually executes.

## Bounded test runner

`security-tests/quality/ai_auth_runner.py` starts one owned Python child with a default 90-second deadline (configurable from one to 180 seconds). A hung run fails, terminates its own child, waits for cleanup and escalates to killing that same child only if necessary. It never stops the clinic API, AI service, workers, browsers or unrelated test processes. CI adds a three-minute step limit and an outer job limit.

The child receives an allowlisted operating-system environment and a fixed synthetic internal credential. It does not inherit Firebase/PayMongo credentials, operator environment-file pointers, proxy settings or an actual internal-secret file. The test import helper bypasses operator dotenv loading only; the real FastAPI app, internal-auth guard, validation, middleware and clinical handlers run. Clinical ML is explicitly disabled and its model state is checked. Network connections are restricted to numeric loopback addresses; no live Firebase, model or provider operation is part of the suite.

TestClient fixtures now enter/exit the application lifespan deliberately, with ML disabled, and close their portal threads. The suite also starts an actual Uvicorn server on an OS-assigned loopback port, sends HTTP requests, then stops and joins that owned server thread. It does not use the running service on port 5001.

On slow/hung runs a watchdog emits stack frames containing only module basenames, function names and line numbers. It omits source lines, local variables, arguments, absolute paths, request bodies and credential values. Raw child stdout/stderr are discarded rather than uploaded as diagnostics. The retained JSON records dependency/platform versions, test identifiers, exception classes, outcome, deadline state and child cleanup. Skips, expected failures, empty discovery, missing results, import failure and process-start failure cannot produce a successful result.

The existing baseline runner and README now point to this bounded entry point. Running raw unittest remains useful for local debugging with synthetic fixtures, but it is not the supported CI timeout boundary.

## Authentication and validation coverage

The route matrix must match the application's complete `/api/v1/ai/` route set, so adding an untested clinical endpoint fails the inventory assertion. All eight routes are tested with valid synthetic bodies for:

| Condition | Required response |
| --- | --- |
| Internal credential not configured | 503 |
| Missing or wrong internal header | 401 |
| Correct internal credential and valid synthetic input | 200, contract version 3 |
| Authenticated input with invalid field types | 422 |
| Wrong field types without authentication | 401 |

A separate regression reproduced non-ASCII wrong credentials returning 500 because `compare_digest` rejects non-ASCII Python strings. The guard now compares UTF-8 bytes in constant time, retaining exact credential matching and returning 401 for malformed/wrong headers on every route. This passed in both dependency environments.

Error assertions also check `no-store`, request IDs and absence of synthetic input/credential echoes. Actual loopback HTTP repeats missing/wrong/valid credential and invalid-input checks for every route. Existing calculator, medication, source-evidence and shared-core serialization parity tests remain active.

## Gateway and fallback security

A new regression reproduced a real gateway issue: the internal credential was placed in ordinary urllib request headers, allowing Python's default redirect handler to copy it to a redirected request, including another origin.

The gateway now uses `Request.add_unredirected_header` for `X-Internal-Secret`. The intended AI request still receives its credential, while redirected requests do not inherit it. This change does not authorize redirect targets, bypass service authentication or change the API's Firebase/session/role requirements.

Tests verify that a missing gateway credential never sends an unauthenticated HTTP request; authenticated compatible success uses the remote contract; a denied remote request is not retried without credentials; explicitly labelled local fallback retains input validation; errors/logs disclose neither the synthetic secret nor upstream error text; and redirect construction cannot carry the internal credential onward. Local fallback remains server-internal work behind the existing protected API boundary, not an unauthenticated AI endpoint.

Restart the API, AI service and calculation worker when ready to load the gateway change. No account password, cloud credential, merchant setting, hosting configuration or clinical ML approval was changed.

## Verification

- **655 backend tests passed**, including 11 new runner/gateway security regressions. The full suite's process exit code was captured explicitly as zero.
- **21 AI tests passed** under the bounded runner in the existing combined environment and the clean AI-only environment. Both runs report eight clinical routes, no timeout and confirmed child termination.
- The existing baseline command now invokes the bounded suite and passed with exit code zero.
- A deliberately hung child was stopped while a separate owned control process stayed alive. A deliberately hung synthetic suite produced safe watchdog frames before the deadline and could not report success. These tests take roughly eight seconds together and do not manufacture a production TestClient hang.
- A synthetic redirected request reproduced credential forwarding before the fix and passed after it. Non-ASCII wrong headers also failed the new regression before correction and now return 401 across all eight routes.
- No frontend, Firestore schema, payment or clinical-model behavior was changed by Phase 9. Their broader integrated verification remains Phase 10 work.

Local reports: `.cache/quality/security-phase9-ai-auth-local.json`, `.cache/quality/security-phase9-ai-auth-clean.json`, `.cache/quality/baseline/security-phase9-ai-auth-baseline.json`, plus focused/full backend evidence under `.cache/security-phase9-*`. CI retains sanitized JSON per platform and for the combined dependency environment. These reports are local evidence, not an independently approved release packet.

## Supported commands

From the repository root, with AI dependencies installed in the selected Python environment:

```powershell
.\backend-api\venv\Scripts\python.exe security-tests/quality/ai_auth_runner.py
.\backend-api\venv\Scripts\python.exe -m unittest discover -s backend-api/tests -p test_security_hardening_phase9.py -v
.\backend-api\venv\Scripts\python.exe security-tests/quality/baseline.py --suite ai
```

For a separate AI virtual environment, substitute `Ai-System/venv/Scripts/python.exe`. A fresh isolated check can use:

```powershell
py -3.12 -m venv .cache/ai-auth-check
.\.cache\ai-auth-check\Scripts\python.exe -m pip install -r Ai-System/requirements.lock.txt
.\.cache\ai-auth-check\Scripts\python.exe -m pip check
.\.cache\ai-auth-check\Scripts\python.exe security-tests/quality/ai_auth_runner.py --output .cache/quality/security-phase9-ai-auth-clean.json
```

Exit zero means the bounded suite completed and passed. Nonzero means failure, timeout or unavailable execution; inspect the safe JSON test identifiers/exception classes and version metadata. An access-denied process launch needs a supported execution environment, not a weaker authentication guard. Hosted matrix confirmation, independent acceptance, a new exact-candidate release packet and Phase 8 container remediation remain pending.

References: [FastAPI lifespan test fixtures](https://fastapi.tiangolo.com/advanced/testing-events/), [Starlette TestClient](https://starlette.dev/testclient/), [Python 3.12 non-forwarded request headers](https://docs.python.org/3.12/library/urllib.request.html#urllib.request.Request.add_unredirected_header).

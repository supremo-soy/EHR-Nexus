# EHR Nexus

Electronic health records with a React web client, Android client, Flask API, Firebase Authentication/Firestore and a private FastAPI clinical decision-support service. A separate worker handles durable calculation jobs. Clinical signing, prescribing review, results, uploads and role access are enforced by the API.

All five remediation phases have source implementations and local regression evidence. Deployment, reviewed migrations, real-device/usability checks, independent clinical acceptance and production recovery acceptance remain open. ML inference is disabled until an approved compatible release meets Phase 3 requirements; synthetic accuracy is not clinical validation.

## Local development

Use **Node 24.15** (`.nvmrc`) and **Python 3.12**. Java 21 is required for isolated Firestore emulator checks; Android builds use Java 17 and the Android SDK. Keep the repository layout intact because both Python services import `clinical_core`.

1. Copy root `.env.example` to an ignored `.env`. Set `APP_ENV=development`, explicit local origins, an external Firebase staging credential path (or configured Application Default Credentials) and a random shared internal AI secret. Point `RATELIMIT_STORAGE_URI` at local Redis, or explicitly use `memory://` for a single-process development session. Production requires shared Redis.
2. Copy `frontend-web/.env.example` to `frontend-web/.env` and supply your staging project's public Firebase client configuration and API URL. Enable Firebase Email/Password Authentication and Firestore in that project. Keep service-account JSON outside the repository.
3. Install dependencies and start each process in a separate terminal, from the repository root:

```powershell
python -m venv backend-api/venv
backend-api/venv/Scripts/python.exe -m pip install -r backend-api/requirements.lock.txt
backend-api/venv/Scripts/python.exe backend-api/app.py
```

```powershell
python -m venv Ai-System/venv
Ai-System/venv/Scripts/python.exe -m pip install -r Ai-System/requirements.lock.txt
Ai-System/venv/Scripts/python.exe Ai-System/start_ai_service.py
```

```powershell
backend-api/venv/Scripts/python.exe backend-api/worker.py
```

```powershell
cd frontend-web
npm ci
npm run dev
```

Web listens on localhost:5173, API on 127.0.0.1:5000 and AI on 127.0.0.1:5001. Windows `START_NEXUS.bat` starts web/API/AI/worker after checking AI startup. It prefers the AI virtual environment when present, otherwise the backend environment must also have the AI dependencies installed. In development, AI startup can reuse only the existing shared secret from `backend-api/.env` when no service/root/environment secret is supplied; production requires explicit AI configuration. To restart only AI from its existing terminal, run `..\START_NEXUS.bat --ai` from `Ai-System`. An AI outage can produce an explicitly identified in-process fallback; this is not a promise of equivalent availability or clinical validity. Durable jobs require the worker even when fallback calculations are available.

`DIRECTORY_INDEXED` and `DASHBOARD_MATERIALIZED` default to false. Reviewed backfill/index activation is required before indexed reads. Optional materialized dashboards require `backend-api/report_worker.py` and label snapshot freshness. See [the runbook](OPERATIONS_RUNBOOK.md) for limits and rollout.

## Verification

```powershell
backend-api/venv/Scripts/python.exe -m unittest discover -s backend-api/tests -v
Ai-System/venv/Scripts/python.exe -m unittest discover -s Ai-System/tests -v
```

Run `npm run lint` and `npm run build` from `frontend-web`. From `security-tests`, run `npm ci`, `npm run test:drafts`, `npm run test:privacy`, `npm run test:rules` and `npm run test:workflows`. Emulator workflows are restricted to the isolated `demo-ehr-nexus` project on loopback port 8089; never point them at live projects. Browser smoke uses `npm run cy:run` from the frontend against a synthetic-config web server. CI also configures Docker image and Android JVM/compilation checks.

## Deployment and recovery

`docker-compose.yml` is development configuration. `compose.production.yml` provides production API/AI/worker/optional reports/Redis/static-web proxy services with runtime secrets and persistent uploads. It requires external HTTPS ingress, credentials outside the checkout and operational verification; it is not an automatically deployed environment.

Read [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) before deployment, migration or recovery. Encrypted bundles cover Firestore and local uploads; Auth, IAM, deployed configuration and external storage need separate recovery arrangements.

## Remediation records

- [System evaluation](SYSTEM_EVALUATION.md) and [issue checklist](SYSTEM_REMEDIATION_PLAN.md)
- [Phase 1: security/privacy](PHASE_1_SECURITY.md)
- [Phase 2: data contracts/workflows](PHASE_2_DATA_WORKFLOWS.md)
- [Phase 3: clinical AI/open acceptance](PHASE_3_CLINICAL_AI.md)
- [Phase 4: UI/UX](PHASE_4_UI_UX.md)
- [Phase 5: operations/release checks](PHASE_5_OPERATIONS.md)

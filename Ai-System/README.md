# EHR NEXUS - AI Microservice (Port 5001)

This directory contains the independent, container-ready **FastAPI Clinical AI Microservice** for EHR NEXUS.

---

## ⚡ Quick Start

```cmd
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start the service on Port 5001
python start_ai_service.py
```

* **Service URL:** `http://127.0.0.1:5001`
* **Swagger Interactive Docs:** `http://127.0.0.1:5001/docs`
* **Health Check:** `http://127.0.0.1:5001/health`

---

## 📂 Directory Layout

```
Ai-System/
├── main.py                          # FastAPI ASGI application & route handlers
├── schemas.py                       # Pydantic request and response models
├── start_ai_service.py              # Uvicorn runner script
├── requirements.txt                 # Dependencies (FastAPI, Uvicorn, Pydantic, Scikit-learn, etc.)
├── Dockerfile                       # Standalone container definition
├── services/                        # Decoupled AI domain logic
│   ├── model_loader.py              # Thread-safe lazy-loader for .pkl weights
│   ├── correlator.py                # Multi-modal diagnostic engine & XAI
│   ├── risk_scores.py               # NEWS2, qSOFA, ACC/AHA ASCVD calculators
│   ├── safety.py                    # Drug-drug interaction & allergy checker
│   ├── nlp.py                       # Clinical negation & symptom extraction
│   ├── ocr.py                       # OCR document lab parser
│   └── constants.py                 # SNOMED-CT, ICD-10 & clinical guidelines
└── models/                          # Pre-trained ML model binaries
    ├── disease_rf_model.pkl         # Trained Random Forest classifier (~25 MB)
    ├── encoder_disease.pkl          # LabelEncoder for disease targets
    ├── encoder_gender.pkl           # LabelEncoder for biological sex
    ├── encoder_blood_pressure.pkl   # LabelEncoder for blood pressure categories
    ├── encoder_cholesterol_level.pkl# LabelEncoder for cholesterol categories
    └── disease_symptoms.json        # Symptom-disease clinical knowledge rules
```

---

## 🐳 Docker Deployment

To build and run the AI microservice independently in a container:

```bash
docker build -t ehr-nexus-ai .
docker run -p 5001:5001 ehr-nexus-ai
```

---

## 🔗 Gateway Integration with `backend-api`

The Flask backend on port 5000 communicates with this microservice via:
* Gateway client: `backend-api/services/ai/ai_client.py`
* Default URL: `http://127.0.0.1:5001` (configurable via `AI_SERVICE_URL` environment variable)
* Automatic fallback: If this microservice is stopped, the backend automatically runs the AI logic in-process so the EHR never crashes.


## Bounded authentication verification

Run from the repository root with AI dependencies installed:

```powershell
.\backend-api\venv\Scripts\python.exe security-tests/quality/ai_auth_runner.py
```

Use `Ai-System/venv/Scripts/python.exe` instead when using a dedicated AI virtual environment. The runner uses synthetic credentials, disables clinical ML, refuses external connections and fails on a 90-second deadline. It tests the actual application through TestClient and an owned ephemeral loopback HTTP server, without using the running clinic service. Safe JSON evidence is saved under `.cache/quality`.

See [Phase 9 verification and CI status](../MD%20FILES/SECURITY_PHASE_9_AI_AUTH_RELIABILITY.md). A passing local suite does not establish hosted CI, clinical or deployment approval.

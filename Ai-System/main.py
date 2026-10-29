"""
EHR NEXUS - Dedicated Clinical AI & CDSS Microservice.
Built with FastAPI for asynchronous, high-concurrency clinical decision support.
"""

from contextlib import asynccontextmanager
import os
import time
import secrets
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from clinical_core.runtime_secrets import load_ai_environment
load_ai_environment(Path(__file__).resolve().parent)
from fastapi import FastAPI, HTTPException, Security, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader

from schemas import (
    CorrelateRequest,
    MedicationCheckRequest,
    AlertsRequest,
    SuggestRequest,
    LabDocumentRequest,
    News2Request,
    QsofaRequest,
    AscvdRequest
)

from services import (
    ModelLoader,
    correlate_diagnostics,
    monitor_medications,
    generate_clinical_alerts,
    generate_suggestion,
    parse_and_extract_lab_document,
    calculate_news2_score,
    calculate_qsofa_score,
    calculate_ascvd_risk
)
from clinical_core import ENGINE_VERSION, CONTRACT_VERSION
from clinical_core.safety import medication_review

START_TIME = time.time()

# Internal service communication security
API_KEY_NAME = "X-Internal-Secret"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)
from clinical_core.runtime_secrets import internal_secret
INTERNAL_SECRET = internal_secret()

def verify_internal_access(api_key: str = Security(api_key_header)):
    """Fail closed when an internal credential has not been configured."""
    if not INTERNAL_SECRET:
        raise HTTPException(status_code=503, detail='Internal service authentication is not configured')
    # ASGI decodes header bytes as Latin-1. Comparing non-ASCII str values
    # raises TypeError; byte comparison keeps malformed credentials a 401.
    if not api_key or not secrets.compare_digest(api_key.encode('utf-8'), INTERNAL_SECRET.encode('utf-8')):
        raise HTTPException(status_code=401, detail='Unauthorized internal service request')
    return True

@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv('APP_ENV', 'development') == 'production' and not INTERNAL_SECRET:
        raise RuntimeError('INTERNAL_AI_SECRET is required in production')
    # Eagerly load pre-trained clinical ML models on startup
    print("Initializing EHR NEXUS AI Microservice...")
    loaded = ModelLoader().load_models()
    if loaded:
        print("ML Models successfully loaded into memory.")
    else:
        print("ML disabled: no compatible approved release. Unvalidated matched-finding rankings remain available.")
    yield
    print("Shutting down AI Microservice.")

app = FastAPI(
    title="EHR NEXUS AI Microservice",
    description="High-performance asynchronous Clinical Decision Support System (CDSS) for diagnosis, risk scoring, and medication safety.",
    version="2.0.0",
    lifespan=lifespan
)

# Enable CORS with explicit origins to comply with CORS specs when credentials are true
from safe_errors import install
install(app)
from clinical_core.safe_access_logging import install_access_redaction
install_access_redaction()
allowed_origins_raw = os.getenv(
    "ALLOWED_ORIGINS", 
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5000,http://127.0.0.1:5000"
)
allowed_origins = [o.strip() for o in allowed_origins_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=['X-Request-ID'],
)

@app.get("/")
def root():
    return {
        "service": "EHR NEXUS AI Microservice",
        "version": ENGINE_VERSION,
        "status": "online",
        "docs": "/docs",
        "endpoints": [
            "/health",
            "/api/v1/ai/correlate",
            "/api/v1/ai/medication-check",
            "/api/v1/ai/alerts",
            "/api/v1/ai/suggest",
            "/api/v1/ai/parse-lab-document",
            "/api/v1/ai/calculate/news2",
            "/api/v1/ai/calculate/qsofa",
            "/api/v1/ai/calculate/ascvd"
        ]
    }

@app.get("/health")
def health_check():
    loader = ModelLoader()
    return {
        "status": "healthy",
        "uptime_seconds": round(time.time() - START_TIME, 2),
        "models_loaded": loader.loaded,
        "rf_model_active": loader.rf_model is not None
        ,"engineVersion": ENGINE_VERSION, "contractVersion": CONTRACT_VERSION,
        "modelVersion": loader.model_version, "mlDisabledReason": loader.disabled_reason,
        "clinicalTools": {"diagnosticRankings":"unvalidated-research-only", "medicationScreening":"limited-manual-review-required",
                          "pce":"historical-reference-only", "probabilityClaimsAllowed":False}
    }

@app.post("/api/v1/ai/correlate", dependencies=[Depends(verify_internal_access)])
def api_correlate(req: CorrelateRequest):
    from clinical_core.input_validation import ClinicalInputError
    try:
        correlations = correlate_diagnostics(
            patient_info=req.patient,
            history=req.history,
            current=req.current
        )
        return {
            "status": "success", "contractVersion": CONTRACT_VERSION,
            "correlations": correlations,
            "count": len(correlations)
        }
    except ClinicalInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail="Diagnostic correlation could not complete. Retry or check the service.") from error

@app.post("/api/v1/ai/medication-check", dependencies=[Depends(verify_internal_access)])
def api_medication_check(req: MedicationCheckRequest):
    try:
        report = medication_review(req.new_medications, req.current_medications, req.allergies)
        return {**report, "screeningStatus": report['status'], "status": "success", "contractVersion": CONTRACT_VERSION}
    except Exception as e:
        raise HTTPException(status_code=500, detail="Clinical AI request could not complete. Please retry.")

@app.post("/api/v1/ai/alerts", dependencies=[Depends(verify_internal_access)])
def api_alerts(req: AlertsRequest):
    try:
        alerts = generate_clinical_alerts(req.patient_data)
        return {
            "status": "success", "contractVersion": CONTRACT_VERSION,
            "alerts": alerts
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="Clinical AI request could not complete. Please retry.")

@app.post("/api/v1/ai/suggest", dependencies=[Depends(verify_internal_access)])
def api_suggest(req: SuggestRequest):
    try:
        suggestion_html = generate_suggestion(
            field=req.field,
            patient_info=req.patient,
            soap_data=req.soap
        )
        return {
            "status": "success", "contractVersion": CONTRACT_VERSION,
            "field": req.field,
            "suggestion": suggestion_html
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="Clinical AI request could not complete. Please retry.")

@app.post("/api/v1/ai/parse-lab-document", dependencies=[Depends(verify_internal_access)])
def api_parse_lab(req: LabDocumentRequest):
    try:
        result = parse_and_extract_lab_document(req.text_content)
        return {
            "status": "success", "contractVersion": CONTRACT_VERSION,
            **result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="Clinical AI request could not complete. Please retry.")

@app.post("/api/v1/ai/calculate/news2", dependencies=[Depends(verify_internal_access)])
def api_news2(req: News2Request):
    try:
        return {**calculate_news2_score(req.vitals), 'contractVersion': CONTRACT_VERSION}
    except Exception as e:
        raise HTTPException(status_code=500, detail="Clinical AI request could not complete. Please retry.")

@app.post("/api/v1/ai/calculate/qsofa", dependencies=[Depends(verify_internal_access)])
def api_qsofa(req: QsofaRequest):
    try:
        return {**calculate_qsofa_score(req.vitals, req.mental_status), 'contractVersion': CONTRACT_VERSION}
    except Exception as e:
        raise HTTPException(status_code=500, detail="Clinical AI request could not complete. Please retry.")

@app.post("/api/v1/ai/calculate/ascvd", dependencies=[Depends(verify_internal_access)])
def api_ascvd(req: AscvdRequest):
    try:
        risk_pct, category = calculate_ascvd_risk(
            age=req.age,
            gender=req.gender,
            systolic=req.systolic,
            total_chol=req.total_chol,
            hdl_chol=req.hdl_chol,
            is_smoker=req.is_smoker,
            has_diabetes=req.has_diabetes,
            on_bp_meds=req.on_bp_meds, population=req.population, has_ascvd=req.has_ascvd,
            cholesterol_unit=req.cholesterol_unit
        )
        return {
            "status": "success", "contractVersion": CONTRACT_VERSION,
            "risk_score": risk_pct,
            "category": category
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="Clinical AI request could not complete. Please retry.")

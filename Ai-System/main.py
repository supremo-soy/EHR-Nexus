"""
EHR NEXUS - Dedicated Clinical AI & CDSS Microservice.
Built with FastAPI for asynchronous, high-concurrency clinical decision support.
"""

from contextlib import asynccontextmanager
import os
import time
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

START_TIME = time.time()

# Internal service communication security
API_KEY_NAME = "X-Internal-Secret"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)
INTERNAL_SECRET = os.getenv("INTERNAL_AI_SECRET", "")

def verify_internal_access(api_key: str = Security(api_key_header)):
    """Verifies internal service secret if configured."""
    if INTERNAL_SECRET:
        if not api_key or api_key != INTERNAL_SECRET:
            raise HTTPException(
                status_code=401,
                detail="Unauthorized: Missing or invalid X-Internal-Secret header"
            )
    return True

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Eagerly load pre-trained clinical ML models on startup
    print("Initializing EHR NEXUS AI Microservice...")
    loaded = ModelLoader().load_models()
    if loaded:
        print("ML Models successfully loaded into memory.")
    else:
        print("WARNING: ML Models failed to load. Operating in rule-based fallback mode.")
    yield
    print("Shutting down AI Microservice.")

app = FastAPI(
    title="EHR NEXUS AI Microservice",
    description="High-performance asynchronous Clinical Decision Support System (CDSS) for diagnosis, risk scoring, and medication safety.",
    version="2.0.0",
    lifespan=lifespan
)

# Enable CORS with explicit origins to comply with CORS specs when credentials are true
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
)

@app.get("/")
def root():
    return {
        "service": "EHR NEXUS AI Microservice",
        "version": "2.0.0",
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
    }

@app.post("/api/v1/ai/correlate", dependencies=[Depends(verify_internal_access)])
def api_correlate(req: CorrelateRequest):
    try:
        correlations = correlate_diagnostics(
            patient_info=req.patient,
            history=req.history,
            current=req.current
        )
        return {
            "status": "success",
            "correlations": correlations,
            "count": len(correlations)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Diagnostic correlation failed: {str(e)}")

@app.post("/api/v1/ai/medication-check", dependencies=[Depends(verify_internal_access)])
def api_medication_check(req: MedicationCheckRequest):
    try:
        conflicts = monitor_medications(
            new_medications=req.new_medications,
            current_medications=req.current_medications,
            allergies=req.allergies
        )
        return {
            "status": "success",
            "conflicts": conflicts,
            "is_safe": len(conflicts) == 0
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Medication check failed: {str(e)}")

@app.post("/api/v1/ai/alerts", dependencies=[Depends(verify_internal_access)])
def api_alerts(req: AlertsRequest):
    try:
        alerts = generate_clinical_alerts(req.patient_data)
        return {
            "status": "success",
            "alerts": alerts
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Alert generation failed: {str(e)}")

@app.post("/api/v1/ai/suggest", dependencies=[Depends(verify_internal_access)])
def api_suggest(req: SuggestRequest):
    try:
        suggestion_html = generate_suggestion(
            field=req.field,
            patient_info=req.patient,
            soap_data=req.soap
        )
        return {
            "status": "success",
            "field": req.field,
            "suggestion": suggestion_html
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Suggestion generation failed: {str(e)}")

@app.post("/api/v1/ai/parse-lab-document", dependencies=[Depends(verify_internal_access)])
def api_parse_lab(req: LabDocumentRequest):
    try:
        result = parse_and_extract_lab_document(req.text_content)
        return {
            "status": "success",
            **result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lab document parsing failed: {str(e)}")

@app.post("/api/v1/ai/calculate/news2", dependencies=[Depends(verify_internal_access)])
def api_news2(req: News2Request):
    try:
        return calculate_news2_score(req.vitals)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"NEWS2 calculation failed: {str(e)}")

@app.post("/api/v1/ai/calculate/qsofa", dependencies=[Depends(verify_internal_access)])
def api_qsofa(req: QsofaRequest):
    try:
        return calculate_qsofa_score(req.vitals, req.mental_status)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"qSOFA calculation failed: {str(e)}")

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
            on_bp_meds=req.on_bp_meds
        )
        return {
            "status": "success",
            "risk_score": risk_pct,
            "category": category
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ASCVD calculation failed: {str(e)}")

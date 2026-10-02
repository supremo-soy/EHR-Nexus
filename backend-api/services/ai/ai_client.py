"""
Resilient AI Gateway Client with Automatic Local In-Process Fallback.
If the FastAPI microservice on port 5001 is running, requests are routed over HTTP.
If the microservice is offline, requests seamlessly execute using local in-process domain modules.
"""

import os
import json
import urllib.request
import urllib.error

# Import local fallback implementations
from .correlator import (
    correlate_diagnostics as local_correlate,
    correlate_laboratories as local_correlate_labs,
    analyze_trends as local_analyze_trends,
    generate_suggestion as local_generate_suggestion
)
from .safety import (
    monitor_medications as local_monitor_medications,
    generate_clinical_alerts as local_generate_alerts
)
from .ocr import (
    parse_and_extract_lab_document as local_parse_lab
)
from .risk_scores import (
    calculate_news2_score as local_news2,
    calculate_qsofa_score as local_qsofa,
    calculate_ascvd_risk as local_ascvd
)
from .nlp import summarize_notes as local_summarize_notes

AI_SERVICE_URL = os.getenv('AI_SERVICE_URL', 'http://127.0.0.1:5001').rstrip('/')
REQUEST_TIMEOUT_SECONDS = float(os.getenv('AI_SERVICE_TIMEOUT', '3.0'))

def _post_json(endpoint: str, payload: dict) -> dict:
    """Helper to send HTTP POST request to FastAPI microservice using standard library urllib."""
    url = f"{AI_SERVICE_URL}{endpoint}"
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        if response.status == 200:
            return json.loads(response.read().decode('utf-8'))
        raise RuntimeError(f"Microservice returned status {response.status}")

def is_ai_service_online() -> bool:
    """Checks if the FastAPI AI microservice is responsive on port 5001."""
    try:
        url = f"{AI_SERVICE_URL}/health"
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=1.0) as resp:
            return resp.status == 200
    except Exception:
        return False

# =========================================================================
# Resilient Service Methods (Microservice First -> Local Fallback)
# =========================================================================

def correlate_diagnostics(patient_info, history, current):
    try:
        res = _post_json("/api/v1/ai/correlate", {
            "patient": patient_info or {},
            "history": history or [],
            "current": current or {}
        })
        if res.get("status") == "success" and "correlations" in res:
            return res["correlations"]
    except Exception as e:
        # Microservice offline or unreachable: fall back to local in-process engine
        pass
    return local_correlate(patient_info, history, current)

def monitor_medications(new_medications, current_medications, allergies):
    try:
        res = _post_json("/api/v1/ai/medication-check", {
            "new_medications": new_medications or [],
            "current_medications": current_medications or [],
            "allergies": allergies or []
        })
        if res.get("status") == "success" and "conflicts" in res:
            return res["conflicts"]
    except Exception:
        pass
    return local_monitor_medications(new_medications, current_medications, allergies)

def generate_clinical_alerts(patient_data):
    try:
        res = _post_json("/api/v1/ai/alerts", {
            "patient_data": patient_data or {}
        })
        if res.get("status") == "success" and "alerts" in res:
            return res["alerts"]
    except Exception:
        pass
    return local_generate_alerts(patient_data)

def generate_suggestion(field, patient_info, soap_data):
    try:
        res = _post_json("/api/v1/ai/suggest", {
            "field": field,
            "patient": patient_info or {},
            "soap": soap_data or {}
        })
        if res.get("status") == "success" and "suggestion" in res:
            return res["suggestion"]
    except Exception:
        pass
    return local_generate_suggestion(field, patient_info, soap_data)

def parse_and_extract_lab_document(text_content):
    try:
        res = _post_json("/api/v1/ai/parse-lab-document", {
            "text_content": text_content or ""
        })
        if res.get("status") == "success":
            return {
                "biomarkers": res.get("biomarkers", []),
                "detectedCount": res.get("detectedCount", 0),
                "summary": res.get("summary", ""),
                "impression": res.get("impression", "")
            }
    except Exception:
        pass
    return local_parse_lab(text_content)

def calculate_news2_score(vitals):
    try:
        res = _post_json("/api/v1/ai/calculate/news2", {
            "vitals": vitals or {}
        })
        if "score" in res:
            return res
    except Exception:
        pass
    return local_news2(vitals)

def calculate_qsofa_score(vitals, mental_status=None):
    try:
        res = _post_json("/api/v1/ai/calculate/qsofa", {
            "vitals": vitals or {},
            "mental_status": mental_status
        })
        if "score" in res:
            return res
    except Exception:
        pass
    return local_qsofa(vitals, mental_status)

def calculate_ascvd_risk(age, gender, systolic, total_chol, hdl_chol, is_smoker=False, has_diabetes=False, on_bp_meds=False):
    try:
        res = _post_json("/api/v1/ai/calculate/ascvd", {
            "age": age,
            "gender": gender,
            "systolic": systolic,
            "total_chol": total_chol,
            "hdl_chol": hdl_chol,
            "is_smoker": is_smoker,
            "has_diabetes": has_diabetes,
            "on_bp_meds": on_bp_meds
        })
        if res.get("status") == "success":
            return res["risk_score"], res["category"]
    except Exception:
        pass
    return local_ascvd(age, gender, systolic, total_chol, hdl_chol, is_smoker, has_diabetes, on_bp_meds)

correlate_laboratories = local_correlate_labs
analyze_trends = local_analyze_trends
summarize_notes = local_summarize_notes

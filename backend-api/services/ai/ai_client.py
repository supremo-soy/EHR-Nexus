"""
Resilient AI Gateway Client with Automatic Local In-Process Fallback.
If the FastAPI microservice on port 5001 is running, requests are routed over HTTP.
If the microservice is offline, requests seamlessly execute using local in-process domain modules.
"""

import os
import json
import urllib.request
import urllib.error
import logging
from functools import wraps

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
    PARSER_VERSION,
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
from clinical_core.runtime_secrets import internal_secret
INTERNAL_SECRET = internal_secret()
logger = logging.getLogger(__name__)

def observe_fallback(func):
    @wraps(func)
    def call(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as error:
            # No payload, URL credentials, patient data or provider details.
            logger.warning('AI gateway unavailable; local fallback will be used (%s)', type(error).__name__)
            raise
    return call

@observe_fallback
def _post_json(endpoint: str, payload: dict) -> dict:
    """Helper to send HTTP POST request to FastAPI microservice using standard library urllib."""
    if not INTERNAL_SECRET:
        raise RuntimeError('Internal AI credential is not configured')
    url = f"{AI_SERVICE_URL}{endpoint}"
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST"
    )
    # Authenticate only the intended request. urllib otherwise copies custom
    # headers to a redirected destination, including a different origin.
    req.add_unredirected_header('X-Internal-Secret', INTERNAL_SECRET)
    from flask import has_request_context,g
    if has_request_context():req.add_header('X-Request-ID',getattr(g,'request_id',''))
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
    from .diagnostic_engine import codex_correlator, selected_engine
    if selected_engine() == 'codex':
        try:
            rows = codex_correlator().correlate_diagnostics(patient_info, history, current)
            for row in rows:
                row.setdefault('provenance', {})['executionPath'] = 'local-codex-ai'
            return rows
        except Exception:
            logging.getLogger(__name__).exception('Codex-AI correlation failed; using the original engine')
            # Rows from the original engine carry its own version, so they are never mistaken for Codex results.
            correlations = local_correlate(patient_info, history, current)
            for item in correlations:
                item.setdefault('provenance', {})['executionPath'] = 'local-shared-core'
                item['provenance']['fallbackReason'] = 'codex-engine-failed'
            return correlations
    from clinical_core import ENGINE_VERSION
    from clinical_core.evidence_engine import ranking_policy_hash
    try:
        res = _post_json("/api/v1/ai/correlate", {
            "patient": patient_info or {},
            "history": history or [],
            "current": current or {}
        })
        rows = res.get('correlations')
        if (res.get("status") == "success" and res.get('contractVersion') == 3 and isinstance(rows, list) and rows
            and all(item.get('provenance', {}).get('engineVersion') == ENGINE_VERSION
                    and item.get('provenance', {}).get('rankingPolicyHash') == ranking_policy_hash() for item in rows)):
            for item in res['correlations']:
                item.setdefault('provenance', {})['executionPath'] = 'remote-shared-core'
            return res["correlations"]
    except Exception as e:
        # Microservice offline or unreachable: fall back to local in-process engine
        pass
    correlations = local_correlate(patient_info, history, current)
    for item in correlations:
        item.setdefault('provenance', {})['executionPath'] = 'local-shared-core'
        item['provenance']['fallbackReason'] = 'remote-unavailable-or-incompatible-contract'
    return correlations

def monitor_medications(new_medications, current_medications, allergies):
    try:
        res = _post_json("/api/v1/ai/medication-check", {
            "new_medications": new_medications or [],
            "current_medications": current_medications or [],
            "allergies": allergies or []
        })
        if res.get("status") == "success" and res.get("contractVersion") == 3 and "conflicts" in res:
            return res["conflicts"]
    except Exception:
        pass
    return local_monitor_medications(new_medications, current_medications, allergies)

def generate_clinical_alerts(patient_data):
    try:
        res = _post_json("/api/v1/ai/alerts", {
            "patient_data": patient_data or {}
        })
        if res.get("status") == "success" and res.get("contractVersion") == 3 and "alerts" in res:
            return res["alerts"]
    except Exception:
        pass
    return local_generate_alerts(patient_data)

def generate_suggestion(field, patient_info, soap_data):
    from .diagnostic_engine import codex_correlator, selected_engine
    if field == 'assessment' and selected_engine() == 'codex':
        try:
            return codex_correlator().generate_suggestion(field, patient_info, soap_data)
        except Exception:
            logging.getLogger(__name__).exception('Codex-AI suggestion failed; using the original engine')
    try:
        res = _post_json("/api/v1/ai/suggest", {
            "field": field,
            "patient": patient_info or {},
            "soap": soap_data or {}
        })
        if res.get("status") == "success" and res.get("contractVersion") == 3 and "suggestion" in res:
            return res["suggestion"]
    except Exception:
        pass
    return local_generate_suggestion(field, patient_info, soap_data)

def parse_and_extract_lab_document(text_content):
    try:
        res = _post_json("/api/v1/ai/parse-lab-document", {
            "text_content": text_content or ""
        })
        if res.get("status") == "success" and res.get("contractVersion") == 3 and res.get('parserVersion') == PARSER_VERSION:
            return {key: res.get(key) for key in ('biomarkers', 'detectedCount', 'summary', 'parserVersion', 'warnings', 'unresolvedLines')}
    except Exception:
        pass
    return local_parse_lab(text_content)

def calculate_news2_score(vitals):
    try:
        res = _post_json("/api/v1/ai/calculate/news2", {
            "vitals": vitals or {}
        })
        if res.get("contractVersion") == 3 and "score" in res:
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
        if res.get("contractVersion") == 3 and "score" in res:
            return res
    except Exception:
        pass
    return local_qsofa(vitals, mental_status)

def calculate_ascvd_risk(age, gender, systolic, total_chol, hdl_chol, is_smoker=None, has_diabetes=None, on_bp_meds=None, **context):
    try:
        res = _post_json("/api/v1/ai/calculate/ascvd", {
            "age": age,
            "gender": gender,
            "systolic": systolic,
            "total_chol": total_chol,
            "hdl_chol": hdl_chol,
            "is_smoker": is_smoker,
            "has_diabetes": has_diabetes,
            "on_bp_meds": on_bp_meds, **context
        })
        if res.get("status") == "success" and res.get("contractVersion") == 3:
            return res["risk_score"], res["category"]
    except Exception:
        pass
    return local_ascvd(age, gender, systolic, total_chol, hdl_chol, is_smoker, has_diabetes, on_bp_meds, **context)

correlate_laboratories = local_correlate_labs
analyze_trends = local_analyze_trends
summarize_notes = local_summarize_notes

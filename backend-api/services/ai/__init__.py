"""
Clinical Decision Support System (CDSS) & AI Services Package.
Provides high-cohesion submodules (nlp, risk_scores, safety, ocr, correlator),
intelligent HTTP microservice routing with automatic local fallback (ai_client),
and a unified AIEngine facade for seamless backward compatibility.
"""

from .constants import (
    VOCABULARY_MAPPINGS,
    GUIDELINE_CITATIONS,
    MULTI_MODAL_MATRIX,
    PANEL_DEFS,
    DRUG_CLASSES,
    DEFAULT_SYMPTOMS_MAP
)
from .model_loader import ModelLoader
from .nlp import is_negated, extract_symptoms, summarize_notes
from .ocr import parse_and_extract_lab_document as local_parse_and_extract_lab_document
from .risk_scores import (
    calculate_news2_score as local_calculate_news2_score,
    calculate_qsofa_score as local_calculate_qsofa_score,
    calculate_ascvd_risk as local_calculate_ascvd_risk
)
from .safety import (
    monitor_medications as local_monitor_medications,
    generate_clinical_alerts as local_generate_clinical_alerts
)
from .correlator import (
    correlate_diagnostics as local_correlate_diagnostics,
    correlate_laboratories,
    analyze_trends,
    generate_suggestion as local_generate_suggestion
)

from . import ai_client

# Resilient microservice-first functions with local fallback
correlate_diagnostics = ai_client.correlate_diagnostics
calculate_news2_score = ai_client.calculate_news2_score
calculate_qsofa_score = ai_client.calculate_qsofa_score
calculate_ascvd_risk = ai_client.calculate_ascvd_risk
parse_and_extract_lab_document = ai_client.parse_and_extract_lab_document
monitor_medications = ai_client.monitor_medications
generate_clinical_alerts = ai_client.generate_clinical_alerts
generate_suggestion = ai_client.generate_suggestion

class AIEngine:
    """
    Unified facade class connecting the EHR Nexus backend to the modularized CDSS services.
    Automatically delegates to the dedicated FastAPI AI Microservice on Port 5001 if online,
    or smoothly falls back to the in-process engine if running in standalone mode.
    """
    _is_negated = staticmethod(is_negated)
    correlate_diagnostics = staticmethod(ai_client.correlate_diagnostics)
    correlate_laboratories = staticmethod(correlate_laboratories)
    analyze_trends = staticmethod(analyze_trends)
    calculate_news2_score = staticmethod(ai_client.calculate_news2_score)
    calculate_qsofa_score = staticmethod(ai_client.calculate_qsofa_score)
    calculate_ascvd_risk = staticmethod(ai_client.calculate_ascvd_risk)
    parse_and_extract_lab_document = staticmethod(ai_client.parse_and_extract_lab_document)
    monitor_medications = staticmethod(ai_client.monitor_medications)
    generate_clinical_alerts = staticmethod(ai_client.generate_clinical_alerts)
    generate_suggestion = staticmethod(ai_client.generate_suggestion)
    summarize_notes = staticmethod(summarize_notes)
    is_microservice_online = staticmethod(ai_client.is_ai_service_online)

__all__ = [
    "AIEngine",
    "ModelLoader",
    "VOCABULARY_MAPPINGS",
    "GUIDELINE_CITATIONS",
    "MULTI_MODAL_MATRIX",
    "PANEL_DEFS",
    "DRUG_CLASSES",
    "DEFAULT_SYMPTOMS_MAP",
    "is_negated",
    "extract_symptoms",
    "summarize_notes",
    "parse_and_extract_lab_document",
    "calculate_news2_score",
    "calculate_qsofa_score",
    "calculate_ascvd_risk",
    "monitor_medications",
    "generate_clinical_alerts",
    "correlate_diagnostics",
    "correlate_laboratories",
    "analyze_trends",
    "generate_suggestion",
    "local_parse_and_extract_lab_document",
    "local_calculate_news2_score",
    "local_calculate_qsofa_score",
    "local_calculate_ascvd_risk",
    "local_monitor_medications",
    "local_generate_clinical_alerts",
    "local_correlate_diagnostics",
    "local_generate_suggestion",
    "ai_client"
]


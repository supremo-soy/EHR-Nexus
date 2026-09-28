"""
Clinical Decision Support System (CDSS) & AI Services Package.
Provides high-cohesion submodules (nlp, risk_scores, safety, ocr, correlator)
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
from .ocr import parse_and_extract_lab_document
from .risk_scores import (
    calculate_news2_score,
    calculate_qsofa_score,
    calculate_ascvd_risk
)
from .safety import monitor_medications, generate_clinical_alerts
from .correlator import (
    correlate_diagnostics,
    correlate_laboratories,
    analyze_trends,
    generate_suggestion
)

class AIEngine:
    """
    Unified facade class connecting the EHR Nexus backend to the modularized CDSS services.
    Retains complete backward compatibility with all existing Flask routes and callers.
    """
    # Expose helper static methods
    _is_negated = staticmethod(is_negated)
    correlate_diagnostics = staticmethod(correlate_diagnostics)
    correlate_laboratories = staticmethod(correlate_laboratories)
    analyze_trends = staticmethod(analyze_trends)
    calculate_news2_score = staticmethod(calculate_news2_score)
    calculate_qsofa_score = staticmethod(calculate_qsofa_score)
    calculate_ascvd_risk = staticmethod(calculate_ascvd_risk)
    parse_and_extract_lab_document = staticmethod(parse_and_extract_lab_document)
    monitor_medications = staticmethod(monitor_medications)
    generate_clinical_alerts = staticmethod(generate_clinical_alerts)
    generate_suggestion = staticmethod(generate_suggestion)
    summarize_notes = staticmethod(summarize_notes)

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
    "generate_suggestion"
]

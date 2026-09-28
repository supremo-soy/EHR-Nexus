"""
EHR NEXUS AI Microservice - Core Domain Services Package.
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

__all__ = [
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

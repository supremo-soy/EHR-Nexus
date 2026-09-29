import os
import sys

# Ensure backend directory takes precedence in sys.path
_backend_dir = os.path.abspath(os.path.dirname(__file__))
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from services.ai import (
    AIEngine,
    ModelLoader,
    VOCABULARY_MAPPINGS,
    GUIDELINE_CITATIONS,
    MULTI_MODAL_MATRIX,
    PANEL_DEFS,
    DRUG_CLASSES,
    DEFAULT_SYMPTOMS_MAP,
    is_negated,
    extract_symptoms,
    summarize_notes,
    parse_and_extract_lab_document,
    calculate_news2_score,
    calculate_qsofa_score,
    calculate_ascvd_risk,
    monitor_medications,
    generate_clinical_alerts,
    correlate_diagnostics,
    correlate_laboratories,
    analyze_trends,
    generate_suggestion
)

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

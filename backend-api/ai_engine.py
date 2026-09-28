"""
EHR NEXUS AI Engine Entrypoint.
Backward-compatibility proxy delegating directly to the modularized services.ai package.
"""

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

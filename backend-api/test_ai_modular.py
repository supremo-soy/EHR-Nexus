"""
Unit and Integration Test Suite for Modularized AI Services Package.
"""
import sys
import os

# Add backend directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def run_tests():
    print("=== TEST 1: Backward-Compatible Imports from ai_engine ===")
    from ai_engine import (
        AIEngine,
        ModelLoader,
        VOCABULARY_MAPPINGS,
        GUIDELINE_CITATIONS,
        is_negated,
        calculate_news2_score,
        calculate_qsofa_score,
        calculate_ascvd_risk,
        monitor_medications,
        generate_clinical_alerts,
        correlate_diagnostics
    )
    print("SUCCESS: Successfully imported all legacy symbols from ai_engine facade.")

    print("\n=== TEST 2: Direct Imports from services.ai Package ===")
    from services.ai import (
        AIEngine as SvcAIEngine,
        ModelLoader as SvcModelLoader,
        calculate_news2_score as svc_news2,
        calculate_qsofa_score as svc_qsofa,
        calculate_ascvd_risk as svc_ascvd,
        monitor_medications as svc_med_check,
        is_negated as svc_negated
    )
    assert SvcAIEngine is AIEngine, "AIEngine from services.ai should match ai_engine"
    print("SUCCESS: Direct modular imports match facade symbols.")

    print("\n=== TEST 3: Clinical Negation NLP Engine ===")
    test_text_1 = "Patient presents for consultation. Denies fever, no cough, but reports severe headache."
    assert is_negated(test_text_1, ["fever"]) == True, "Expected 'denies fever' to be negated"
    assert is_negated(test_text_1, ["cough"]) == True, "Expected 'no cough' to be negated"
    assert is_negated(test_text_1, ["headache"]) == False, "Expected 'headache' to NOT be negated"
    print("SUCCESS: Clinical negation correctly identified negated vs active symptoms.")

    print("\n=== TEST 4: Clinical Risk Calculators (NEWS2, qSOFA, ASCVD) ===")
    # Deteriorating vitals
    vitals_critical = {
        "respiration_rate": 26, # 2 pts
        "spo2": 90,             # 3 pts
        "bp": "85/50",          # 3 pts (sys <= 90)
        "hr": 135,              # 3 pts (hr >= 131)
        "temp": 39.5            # 2 pts (temp >= 39.1)
    }
    news2 = calculate_news2_score(vitals_critical)
    print(f"NEWS2 Critical Score: {news2['score']}, Category: {news2['category']}")
    assert news2['score'] >= 10, f"Expected high NEWS2 score, got {news2['score']}"
    assert news2['color'] == 'red', "Expected red alert color for critical NEWS2"

    qsofa = calculate_qsofa_score(vitals_critical, mental_status="Confused and altered mentation")
    print(f"qSOFA Score: {qsofa['score']}/3, isSepsisRisk: {qsofa['isSepsisRisk']}")
    assert qsofa['isSepsisRisk'] == True, "Expected qSOFA Sepsis Risk"
    assert qsofa['score'] == 3, f"Expected qSOFA score 3, got {qsofa['score']}"

    ascvd_pct, ascvd_cat = calculate_ascvd_risk(
        age=55,
        gender="Male",
        systolic=145,
        total_chol=220,
        hdl_chol=38,
        is_smoker=True,
        has_diabetes=True,
        on_bp_meds=True
    )
    print(f"ASCVD 10-Yr Risk: {ascvd_pct}%, Category: {ascvd_cat}")
    assert ascvd_pct > 15.0, f"Expected elevated ASCVD risk, got {ascvd_pct}%"
    print("SUCCESS: Clinical risk calculators verified.")

    print("\n=== TEST 5: Medication Interaction & Allergy Safety Engine ===")
    # Scenario A: Allergy match
    conflicts_allergy = monitor_medications(
        new_medications=["Amoxicillin"],
        current_medications=["Lisinopril"],
        allergies=["penicillin"]
    )
    assert len(conflicts_allergy) > 0, "Expected allergy conflict for Amoxicillin with penicillin allergy"
    assert conflicts_allergy[0]['severity'] == "CRITICAL"
    print(f"Detected allergy conflict: {conflicts_allergy[0]['title']}")

    # Scenario B: Severe Drug-Drug Interaction (Anticoagulant + NSAID)
    conflicts_ddi = monitor_medications(
        new_medications=["Ibuprofen"],
        current_medications=["Warfarin"],
        allergies=[]
    )
    assert any("Bleeding" in c['title'] or "Hemorrhage" in c['title'] for c in conflicts_ddi)
    print(f"Detected DDI: {conflicts_ddi[0]['title']}")
    print("SUCCESS: Medication interaction and allergy safety engine verified.")

    print("\n=== TEST 6: OCR Lab Report Parser ===")
    sample_ocr_text = """
    CENTRAL DIAGNOSTIC LABS
    Patient: John Doe    Date: 2026-09-20
    Hemoglobin (Hgb): 10.5 g/dL
    White Blood Cell (WBC): 14.8 K/uL
    Fasting Blood Glucose = 185 mg/dL
    Serum Creatinine: 1.8 mg/dL
    """
    ocr_result = AIEngine.parse_and_extract_lab_document(sample_ocr_text)
    print(f"OCR Parser extracted {ocr_result['detectedCount']} biomarkers:")
    for bm in ocr_result['biomarkers']:
        print(f" - {bm['name']}: {bm['value']} (Status: {bm['status']})")
    assert ocr_result['detectedCount'] >= 4, f"Expected at least 4 biomarkers, got {ocr_result['detectedCount']}"
    assert any(b['status'] == 'High' for b in ocr_result['biomarkers'])
    print("SUCCESS: OCR Document parser correctly evaluated ranges.")

    print("\n=== TEST 7: Diagnostic Correlation & Explainable AI (XAI) ===")
    sample_patient = {
        "id": "test_pt_001",
        "name": "Jane Smith",
        "age": 58,
        "gender": "Female",
        "vitals": {"bp": "142/88", "hr": "78", "temp": "37.0"}
    }
    sample_current = {
        "subjective": "Patient reports frequent urination, excessive thirst, and blurred vision over the past month.",
        "assessment": "Suspected diabetes mellitus",
        "plan": "Check fasting glucose, start lifestyle modifications."
    }
    correlations = AIEngine.correlate_diagnostics(sample_patient, [], sample_current)
    assert len(correlations) > 0, "Expected at least 1 correlation"
    top_pred = correlations[0]
    print(f"Top Diagnostic Prediction: {top_pred['condition']} (Probability: {top_pred['probability']}%, Confidence: {top_pred['confidence']})")
    assert "xaiBreakdown" in top_pred, "Missing xaiBreakdown in correlation output"
    print(f"XAI Attribution Percentages: {top_pred['xaiBreakdown']['percentages']}")
    print(f"Guideline Citation: {top_pred.get('evidenceCitation')}")
    print(f"SNOMED Code: {top_pred.get('snomedCode')}, ICD-10: {top_pred.get('icd10Code')}")
    print("SUCCESS: Diagnostic correlation and XAI attribution verified.")

    print("\n=== ALL UNIT & INTEGRATION TESTS PASSED CLEANLY! ===")

if __name__ == '__main__':
    run_tests()

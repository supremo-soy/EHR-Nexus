"""
Verification script for FastAPI AI Microservice & Resilient Gateway Client.
"""

import sys
import os

# Add paths
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend-api")))

def test_integration():
    print("=== TEST 1: Direct Services Execution in Ai-System ===")
    from services import (
        ModelLoader,
        correlate_diagnostics,
        monitor_medications,
        generate_clinical_alerts,
        calculate_news2_score,
        calculate_qsofa_score,
        calculate_ascvd_risk
    )
    
    loader = ModelLoader()
    loaded = loader.load_models()
    print(f"ModelLoader initialized: loaded={loaded}")
    
    # Test correlation
    sample_pt = {"id": "PT1", "name": "Alice", "age": 45, "gender": "Female"}
    sample_curr = {"subjective": "cough, high fever, chest pain", "assessment": "respiratory symptoms"}
    corrs = correlate_diagnostics(sample_pt, [], sample_curr)
    print(f"Direct correlation generated {len(corrs)} predictions.")
    assert len(corrs) > 0, "Expected at least 1 diagnostic correlation"
    print(f"Top finding: {corrs[0]['condition']} ({corrs[0]['probability']}%)")
    
    # Test DDI
    conflicts = monitor_medications(["Amoxicillin"], [], ["penicillin"])
    assert len(conflicts) > 0, "Expected allergy conflict"
    print(f"Direct DDI check detected: {conflicts[0]['title']}")
    
    # Test NEWS2
    news2 = calculate_news2_score({"rr": 24, "spo2": 93, "bp": "100/60", "hr": 115, "temp": 38.5})
    assert news2['score'] >= 5, "Expected medium/urgent NEWS2 score"
    print(f"Direct NEWS2 Score: {news2['score']} ({news2['category']})")
    print("SUCCESS: Direct Ai-System service domain modules verified.")

    print("\n=== TEST 2: Resilient Client Adapter in backend-api (Offline Fallback Test) ===")
    from services.ai.ai_client import (
        is_ai_service_online,
        correlate_diagnostics as client_correlate,
        monitor_medications as client_med_check,
        calculate_news2_score as client_news2
    )
    
    # Microservice is currently offline during unit test execution
    online = is_ai_service_online()
    print(f"Microservice HTTP online check: {online} (Expected False during offline unit test)")
    
    # Client should seamlessly fall back to local in-process execution without error
    fallback_corrs = client_correlate(sample_pt, [], sample_curr)
    assert len(fallback_corrs) > 0, "Fallback correlation should return valid results"
    print(f"Client fallback correlation succeeded: {fallback_corrs[0]['condition']}")
    
    fallback_ddi = client_med_check(["Ibuprofen"], ["Warfarin"], [])
    assert len(fallback_ddi) > 0, "Fallback DDI check should detect conflict"
    print(f"Client fallback DDI check succeeded: {fallback_ddi[0]['title']}")
    
    fallback_news2 = client_news2({"rr": 24, "spo2": 93, "bp": "100/60", "hr": 115, "temp": 38.5})
    assert fallback_news2['score'] >= 5, "Fallback NEWS2 calculation succeeded"
    print(f"Client fallback NEWS2 succeeded: Score {fallback_news2['score']}")
    print("SUCCESS: Resilient gateway adapter with automatic local fallback verified!")

    print("\n=== ALL AI MICROSERVICE ARCHITECTURAL INTEGRATION TESTS PASSED! ===")

if __name__ == "__main__":
    test_integration()

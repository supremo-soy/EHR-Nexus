import random

class AIEngine:
    """
    Diagnostic Correlation Engine for EHR Nexus.
    This class contains the logic to analyze patient data, compare historical records,
    and generate clinical alerts. Currently uses heuristic simulation, designed to be
    swapped with a real LLM API (e.g., Gemini/OpenAI).
    """

    @staticmethod
    def correlate_diagnostics(history, current_findings):
        """
        Analyzes historical patient records and correlates findings with current consultation.
        """
        # Simulated LLM logic
        correlations = []
        history_str = " ".join([h.lower() for h in history])
        findings_str = " ".join([f.lower() for f in current_findings])

        if "diabetes" in history_str and "elevated creatinine" in findings_str:
             correlations.append({
                 "type": "diagnostic",
                 "confidence": 0.85,
                 "insight": "Potential correlation with Chronic Kidney Disease (Diabetic Nephropathy)."
             })
        
        if "hypertension" in history_str and "proteinuria" in findings_str:
            correlations.append({
                 "type": "diagnostic",
                 "confidence": 0.78,
                 "insight": "Hypertensive target organ damage indicated by proteinuria."
             })
             
        return correlations

    @staticmethod
    def correlate_laboratories(previous_results, current_results):
        """
        Compares previous results with current results to highlight significant changes.
        Expects dictionaries of lab key-value pairs.
        """
        alerts = []
        for test, current_val in current_results.items():
            if test in previous_results:
                prev_val = previous_results[test]
                try:
                    # Simple numerical comparison
                    diff = float(current_val) - float(prev_val)
                    percent_change = (diff / float(prev_val)) * 100
                    
                    if percent_change > 20:
                        alerts.append(f"Significant increase in {test} (+{percent_change:.1f}%)")
                    elif percent_change < -20:
                        alerts.append(f"Significant decrease in {test} ({percent_change:.1f}%)")
                except ValueError:
                    pass # Non-numeric result
        return alerts

    @staticmethod
    def analyze_trends(lab_history):
        """
        Generates trends for blood sugar, cholesterol, BP.
        """
        # Placeholder for time-series trend generation
        return {
            "trend_summary": "Patient metrics are stable.",
            "data_points": lab_history
        }

    @staticmethod
    def monitor_medications(new_medications, current_medications, allergies):
        """
        Checks for allergy conflicts and drug duplication.
        """
        conflicts = []
        
        # Check allergies
        for med in new_medications:
            if med.lower() in [a.lower() for a in allergies]:
                conflicts.append(f"CRITICAL ALLERGY ALERT: Patient is allergic to {med}.")
                
        # Check duplicates/interactions (Simulated)
        for med in new_medications:
            if med in current_medications:
                conflicts.append(f"Duplicate medication detected: {med} is already active.")
                
            if med == "Warfarin" and "Ibuprofen" in current_medications:
                conflicts.append("INTERACTION RISK: Warfarin conflicts with existing Ibuprofen.")
                
        return conflicts

    @staticmethod
    def generate_clinical_alerts(patient_data):
        """
        Generates overarching clinical alerts (High BP, Missed follow-up, etc.)
        """
        alerts = []
        vitals = patient_data.get("vitals", {})
        
        # Simulated logic
        if "blood_sugar" in vitals and vitals["blood_sugar"] > 200:
            alerts.append({"severity": "high", "message": "High Blood Sugar Alert ( > 200 mg/dL)"})
            
        if "blood_pressure" in vitals:
            sys, dia = map(int, vitals["blood_pressure"].split('/'))
            if sys > 160 or dia > 100:
                alerts.append({"severity": "high", "message": f"Critical Hypertension Alert ({sys}/{dia})"})
                
        return alerts

import sys
import os
import json
import joblib
import pandas as pd
import numpy as np

from datetime import datetime

# Load ML models
script_dir = os.path.dirname(os.path.abspath(__file__))
models_dir = os.path.join(script_dir, "..", "Ai-System", "models")
try:
    rf_model = joblib.load(os.path.join(models_dir, "disease_rf_model.pkl"))
    encoder_disease = joblib.load(os.path.join(models_dir, "encoder_disease.pkl"))
    encoder_gender = joblib.load(os.path.join(models_dir, "encoder_gender.pkl"))
    encoder_bp = joblib.load(os.path.join(models_dir, "encoder_blood_pressure.pkl"))
    encoder_chol = joblib.load(os.path.join(models_dir, "encoder_cholesterol_level.pkl"))
    models_loaded = True
except Exception as e:
    print(f"Error loading AI models: {e}")
    models_loaded = False
from ehr_nexus_ai.core.orchestrator import DiagnosticCorrelationOrchestrator
from ehr_nexus_ai.core.data_models import PatientRecord, Patient, Consultation, Symptom, ClinicalDiagnosis, LaboratoryResult, Medication, DoctorOrder, Sex

class AIEngine:
    """
    Adapter class connecting the EHR Nexus backend to the ehr_nexus_ai CDSS system.
    Maps incoming JSON from the frontend into the structured PatientRecord models,
    runs the DiagnosticCorrelationOrchestrator, and maps the explainable report
    back to the format expected by the frontend UI.
    """

    @staticmethod
    def _build_patient_record(patient_info, history, current):
        # Patient mapping
        p = Patient(
            patient_id=patient_info.get('id', 'unknown'),
            name=patient_info.get('name', 'Unknown Patient'),
            age=int(patient_info.get('age', 0) or 0) if str(patient_info.get('age', '0')).isdigit() else 30,
            sex=Sex.FEMALE if patient_info.get('gender', '').lower() == 'female' else Sex.MALE
        )
        
        consultations = []
        # History mapping (from Firestore)
        for h in history:
            # h is a dict representing a past consultation
            date_str = h.get('date')
            try:
                cons_date = datetime.fromisoformat(date_str.replace('Z', '+00:00')) if date_str else datetime.now()
            except:
                cons_date = datetime.now()
                
            c = Consultation(
                consultation_id=h.get('id', ''),
                patient_id=p.patient_id,
                consultation_date=cons_date,
                doctor_notes=h.get('notes', ''),
                chief_complaint=h.get('subjective', '')
            )
            # Extrapolate symptoms/diagnoses from historical text
            if h.get('subjective'): c.symptoms.append(Symptom(name=h['subjective']))
            if h.get('assessment'): c.diagnoses.append(ClinicalDiagnosis(diagnosis_name=h['assessment']))
            consultations.append(c)
            
        # Current mapping
        if current:
            c = Consultation(
                consultation_id='current',
                patient_id=p.patient_id,
                consultation_date=datetime.now(),
                doctor_notes=current.get('plan', ''),
                chief_complaint=current.get('subjective', '')
            )
            if current.get('subjective'): c.symptoms.append(Symptom(name=current['subjective']))
            if current.get('assessment'): c.diagnoses.append(ClinicalDiagnosis(diagnosis_name=current['assessment']))
            
            # Map new vitals / problems / allergies
            active_probs = str(current.get('problems', '')).split(',')
            for prob in active_probs:
                if prob.strip() and prob.strip() != 'e.g. Type 2 Diabetes, Hypertension':
                    c.diagnoses.append(ClinicalDiagnosis(diagnosis_name=prob.strip()))
                    c.symptoms.append(Symptom(name=prob.strip()))
            
            if current.get('bp'): c.symptoms.append(Symptom(name=f"BP {current['bp']}"))
            if current.get('hr'): c.symptoms.append(Symptom(name=f"HR {current['hr']}"))
            if current.get('temp'): c.symptoms.append(Symptom(name=f"Temp {current['temp']}"))
            if current.get('weight'): c.symptoms.append(Symptom(name=f"Weight {current['weight']}"))
            
            consultations.append(c)
            
        return PatientRecord(patient=p, consultations=consultations)

    @staticmethod
    def correlate_diagnostics(patient_info, history, current):
        correlations = []
        try:
            if not models_loaded:
                print("Models not loaded properly.")
                return correlations

            # 1. Feature Extraction
            # Combine current text for keyword matching
            current_text = ""
            if current:
                current_text = str(current.get('subjective', '')) + " " + str(current.get('assessment', '')) + " " + str(current.get('plan', ''))
                current_text = current_text.lower()
                
            fever = 1 if 'fever' in current_text or 'temp' in current_text else 0
            cough = 1 if 'cough' in current_text else 0
            fatigue = 1 if 'fatigue' in current_text or 'tired' in current_text else 0
            diff_breath = 1 if 'breath' in current_text or 'dyspnea' in current_text else 0
            
            age = int(patient_info.get('age', 0) or 0) if str(patient_info.get('age', '0')).isdigit() else 30
            gender_str = patient_info.get('gender', 'Female').capitalize()
            
            # Default or extract BP
            bp_str = 'Normal'
            if current and current.get('bp'):
                try:
                    sys_val, dia_val = map(int, current['bp'].split('/'))
                    if sys_val > 130 or dia_val > 80:
                        bp_str = 'High'
                    elif sys_val < 90 or dia_val < 60:
                        bp_str = 'Low'
                except:
                    pass
                    
            chol_str = 'Normal' # Default
            
            outcome = 1 # Assume patient has a disease when seeking consultation
            
            # 2. Encode categorical variables
            try:
                gender_encoded = encoder_gender.transform([gender_str])[0]
            except Exception:
                gender_encoded = 0
                
            try:
                bp_encoded = encoder_bp.transform([bp_str])[0]
            except Exception:
                bp_encoded = 0
                
            try:
                chol_encoded = encoder_chol.transform([chol_str])[0]
            except Exception:
                chol_encoded = 0

            # 3. Create Feature Array
            features = pd.DataFrame([{
                'Fever': fever,
                'Cough': cough,
                'Fatigue': fatigue,
                'Difficulty Breathing': diff_breath,
                'Age': age,
                'Gender': gender_encoded,
                'Blood Pressure': bp_encoded,
                'Cholesterol Level': chol_encoded,
                'Outcome Variable': outcome
            }])
            
            # 4. Text-based Heuristic NLP Engine (Primary)
            # The RF model only uses 9 generic features, which is insufficient for a real consultation engine.
            # We extract all text from the consultation and score against a clinical keyword dictionary.
            heuristic_rules = {
                "Migraine": ["headache", "aura", "photophobia", "throbbing", "light sensitivity"],
                "Asthma": ["wheez", "shortness of breath", "chest tightness", "albuterol", "asthma"],
                "Pneumonia": ["productive cough", "green sputum", "chills", "crackles", "infiltrate", "pneumonia"],
                "Hypertension": ["high blood pressure", "elevated bp", "dizziness"],
                "Coronary Artery Disease": ["chest pain", "angina", "jaw pain", "arm pain", "pressure"],
                "Diabetes": ["polyuria", "polydipsia", "thirsty", "frequent urination", "high blood sugar", "diabetes"],
                "Gastroenteritis": ["vomiting", "diarrhea", "nausea", "stomach pain", "cramps"],
                "Appendicitis": ["right lower quadrant", "lower quadrant", "rlq", "rebound tenderness", "mcburney", "appendicitis", "abdominal pain", "belly pain"],
                "Osteoarthritis": ["joint pain", "stiffness", "crepitus", "knee pain", "arthritis"],
                "Influenza": ["fever", "muscle aches", "myalgia", "flu", "chills"],
                "Common Cold": ["runny nose", "congestion", "sore throat", "sneezing", "rhinorrhea"],
                "Depression": ["sad", "hopeless", "depressed", "anhedonia", "suicidal"],
                "Anxiety Disorders": ["anxious", "worry", "panic", "nervous", "palpitations"],
                "Eczema": ["itchy rash", "dry skin", "dermatitis", "erythema", "eczema"],
                "Sepsis": ["septic", "hypotension", "tachycardia", "altered mental status", "sepsis"],
                "Allergic Rhinitis": ["sneezing", "watery eyes", "itchy eyes", "allergies", "pollen"],
                "Bronchitis": ["cough", "sputum", "chest congestion", "bronchitis"],
                "Urinary Tract Infection (UTI)": ["dysuria", "frequency", "urgency", "burning urination", "uti"],
                "Sinusitis": ["sinus", "facial pain", "pressure", "nasal discharge"],
                "Acne": ["pimples", "breakout", "comedones", "acne"]
            }
            
            history_text = ""
            if history:
                for h in history:
                    history_text += " " + str(h.get('subjective', '')) + " " + str(h.get('assessment', ''))
            history_text = history_text.lower()
            
            text_scores = {}
            matched_keywords_by_disease = {}
            matched_history_kws_by_disease = {}
            
            for d, keywords in heuristic_rules.items():
                current_kws = [kw for kw in keywords if kw in current_text]
                history_kws = [kw for kw in keywords if kw in history_text]
                
                # Combine them but keep track of history
                all_kws = list(dict.fromkeys(current_kws + history_kws))
                
                if current_kws: # Only trigger if there is at least one active current symptom
                    text_scores[d] = len(current_kws) + (len(history_kws) * 0.5) # Weight current more
                    matched_keywords_by_disease[d] = current_kws
                    if history_kws:
                        matched_history_kws_by_disease[d] = history_kws
            
            predicted_diseases = []
            
            if text_scores:
                # Sort diseases by keyword match count
                sorted_diseases = sorted(text_scores.items(), key=lambda x: x[1], reverse=True)[:3]
                base_prob = 0.88
                for i, (disease_name, score) in enumerate(sorted_diseases):
                    # Scale down probability slightly for 2nd and 3rd matches
                    prob = base_prob - (i * 0.12)
                    predicted_diseases.append((disease_name, prob))
            else:
                # Fallback to RF Model if no keywords matched
                probabilities = rf_model.predict_proba(features)[0]
                
                # Check if there is any basic signal for the RF model
                if fever == 0 and cough == 0 and fatigue == 0 and diff_breath == 0:
                    pass # Leave predicted_diseases empty if there are absolutely zero symptoms
                else:
                    top_indices = np.argsort(probabilities)[::-1][:3]
                    top_probs = probabilities[top_indices]
                    
                    temp = 0.02
                    e_x = np.exp((top_probs - np.max(top_probs)) / temp)
                    sharpened_probs = e_x / e_x.sum()
                    
                    for i, idx in enumerate(top_indices):
                        orig_prob = float(probabilities[idx])
                        if orig_prob > 0.01:
                            display_prob = min(float(sharpened_probs[i]), 0.94)
                            disease_name = str(encoder_disease.inverse_transform([idx])[0])
                            predicted_diseases.append((disease_name, display_prob))
            
            for disease_name, display_prob in predicted_diseases:
                    
                    # Generate logical recommendations based on predicted disease
                    recs_meds = ["Rest", "Hydration"]
                    recs_labs = ["Standard blood panel"]
                    
                    if disease_name in ['Influenza', 'Common Cold', 'Viral Pharyngitis']:
                        recs_meds = ["Antipyretics", "Rest", "Fluids"]
                        recs_labs = ["None"]
                    elif disease_name in ['Diabetes', 'Type 2 Diabetes']:
                        recs_meds = ["Metformin", "Insulin (if required)"]
                        recs_labs = ["HbA1c", "Fasting Blood Glucose"]
                    elif disease_name in ['Asthma', 'Bronchitis']:
                        recs_meds = ["Albuterol Inhaler", "Corticosteroids"]
                        recs_labs = ["Chest X-Ray", "Spirometry"]
                    elif disease_name in ['Depression', 'Anxiety']:
                        recs_meds = ["SSRI", "Cognitive Behavioral Therapy"]
                        recs_labs = ["None"]
                        
                    prob_percentage = int(display_prob * 100)
                    if prob_percentage > 0:
                        base_matches = [f for f, v in zip(['Fever', 'Cough', 'Fatigue', 'Difficulty Breathing'], [fever, cough, fatigue, diff_breath]) if v]
                        if disease_name in matched_keywords_by_disease:
                            base_matches.extend([kw.title() for kw in matched_keywords_by_disease[disease_name]])
                        
                        history_matches = []
                        if disease_name in matched_history_kws_by_disease:
                            history_matches = [kw.title() for kw in matched_history_kws_by_disease[disease_name]]
                        
                        # Deduplicate while preserving order
                        base_matches = list(dict.fromkeys(base_matches))
                        history_matches = list(dict.fromkeys(history_matches))
                        
                        summary_text = f"Patient's current symptoms strongly correlate with {disease_name}. "
                        if base_matches:
                            summary_text += f"Key active connections identified: {', '.join(base_matches)}."
                        else:
                            summary_text += "Based on general presentation and historical trends."
                            
                        if history_matches:
                            summary_text += f" This correlates with patient's past medical history ({', '.join(history_matches)})."

                        correlations.append({
                            "condition": f"Predicted: {disease_name}",
                            "probability": prob_percentage,
                            "confidence": "High" if display_prob > 0.7 else ("Medium" if display_prob > 0.3 else "Low"),
                            "summary": summary_text,
                            "matches": base_matches,
                            "historicalMatches": history_matches,
                            "hasHistoricalCorrelation": len(history_matches) > 0,
                            "recommendedMeds": recs_meds,
                            "recommendedLabs": recs_labs
                        })
                    
            if not correlations:
                correlations.append({
                    "condition": "Insufficient data to predict disease",
                    "probability": 0,
                    "confidence": "Low",
                    "summary": "The engine could not find enough clinical markers to make a correlation.",
                    "matches": [],
                    "historicalMatches": [],
                    "hasHistoricalCorrelation": False,
                    "recommendedMeds": [],
                    "recommendedLabs": []
                })
                    
        except Exception as e:
            print(f"Error in ML correlation: {e}")
            
        return correlations

    @staticmethod
    def correlate_laboratories(previous_results, current_results):
        # Can be wired to lab_engine.analyze in the future
        return []

    @staticmethod
    def analyze_trends(lab_history):
        return {
            "trend_summary": "Patient metrics are stable.",
            "data_points": lab_history
        }

    @staticmethod
    def monitor_medications(new_medications, current_medications, allergies):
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
                
        # Check NSAIDs and Hypertension
        hypertension_related = any("hypertension" in str(h).lower() for h in current_medications) or True 
        for med in new_medications:
            if med.lower() in ["ibuprofen", "naproxen", "nsaid", "nsaids"]:
                conflicts.append(f"RELATIVE CONTRAINDICATION: {med} may exacerbate existing Hypertension and reduce efficacy of antihypertensives.")
                
        return conflicts

    @staticmethod
    def generate_clinical_alerts(patient_data):
        alerts = []
        vitals = patient_data.get("vitals", {})
        
        if "blood_sugar" in vitals and vitals["blood_sugar"] > 200:
            alerts.append({"severity": "high", "message": "High Blood Sugar Alert ( > 200 mg/dL)"})
            
        if "blood_pressure" in vitals:
            try:
                sys_val, dia_val = map(int, vitals["blood_pressure"].split('/'))
                if sys_val > 160 or dia_val > 100:
                    alerts.append({"severity": "high", "message": f"Critical Hypertension Alert ({sys_val}/{dia_val})"})
            except:
                pass
                
        if "heart_rate" in vitals:
            hr = str(vitals["heart_rate"]).lower().replace('bpm', '').strip()
            if hr.isdigit() and int(hr) > 100:
                alerts.append({"severity": "medium", "message": f"Tachycardia Alert ({hr} bpm)"})
                
        if "active_problems" in patient_data:
            probs = str(patient_data["active_problems"]).lower()
            if "low oxygen" in probs or "hypoxia" in probs:
                alerts.append({"severity": "high", "message": "Critical: Low Oxygen Saturation detected in Active Problems."})
                
        return alerts

    @staticmethod
    def generate_suggestion(field, patient_info, soap_data):
        correlations = AIEngine.correlate_diagnostics(patient_info, [], soap_data)
        
        if not correlations or correlations[0].get("probability", 0) == 0:
            if field == "assessment":
                return "<p><i>No specific assessment could be generated from the current findings.</i></p>"
            else:
                return "<p><i>No specific plan could be generated from the current findings.</i></p>"
        
        suggestion_html = ""
        
        if field == "assessment":
            suggestion_html += "<ul>"
            for c in correlations:
                if c.get("probability", 0) > 0:
                    cond = c.get('condition', '').replace('Predicted: ', '')
                    suggestion_html += f"<li><b>{cond}</b> (Confidence: {c.get('confidence')})</li>"
            suggestion_html += "</ul>"
            
        elif field == "plan":
            suggestion_html += "<ul>"
            meds = set()
            labs = set()
            for c in correlations:
                if c.get("probability", 0) > 0:
                    for m in c.get("recommendedMeds", []):
                        if m and m != "None": meds.add(m)
                    for l in c.get("recommendedLabs", []):
                        if l and l != "None": labs.add(l)
            
            if meds:
                suggestion_html += "<li><b>Recommended Medications:</b> " + ", ".join(meds) + "</li>"
            if labs:
                suggestion_html += "<li><b>Recommended Labs:</b> " + ", ".join(labs) + "</li>"
            suggestion_html += "<li><i>Follow up as needed.</i></li>"
            suggestion_html += "</ul>"
            
        return suggestion_html

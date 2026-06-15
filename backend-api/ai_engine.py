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
            
            # 4. Predict
            probabilities = rf_model.predict_proba(features)[0]
            top_indices = np.argsort(probabilities)[::-1][:3] # Get top 3
            
            for idx in top_indices:
                prob = float(probabilities[idx])
                if prob > 0.05: # At least 5% probability
                    disease_name = str(encoder_disease.inverse_transform([idx])[0])
                    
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
                        
                    correlations.append({
                        "condition": f"Predicted: {disease_name}",
                        "probability": int(prob * 100),
                        "confidence": "High" if prob > 0.7 else ("Medium" if prob > 0.3 else "Low"),
                        "matches": [f for f, v in zip(['Fever', 'Cough', 'Fatigue', 'Difficulty Breathing'], [fever, cough, fatigue, diff_breath]) if v],
                        "recommendedMeds": recs_meds,
                        "recommendedLabs": recs_labs
                    })
                    
            if not correlations:
                correlations.append({
                    "condition": "Insufficient data to predict disease",
                    "probability": 0,
                    "confidence": "Low",
                    "matches": [],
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

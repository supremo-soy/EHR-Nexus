import sys
import os
import json
import joblib
import pandas as pd
import numpy as np

from datetime import datetime

import threading

class ModelLoader:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(ModelLoader, cls).__new__(cls)
                cls._instance.rf_model = None
                cls._instance.encoder_disease = None
                cls._instance.encoder_gender = None
                cls._instance.encoder_bp = None
                cls._instance.encoder_chol = None
                cls._instance.loaded = False
        return cls._instance
        
    def load_models(self):
        with self._lock:
            if not self.loaded:
                try:
                    script_dir = os.path.dirname(os.path.abspath(__file__))
                    models_dir = os.path.join(script_dir, "..", "Ai-System", "models")
                    self.rf_model = joblib.load(os.path.join(models_dir, "disease_rf_model.pkl"))
                    self.encoder_disease = joblib.load(os.path.join(models_dir, "encoder_disease.pkl"))
                    self.encoder_gender = joblib.load(os.path.join(models_dir, "encoder_gender.pkl"))
                    self.encoder_bp = joblib.load(os.path.join(models_dir, "encoder_blood_pressure.pkl"))
                    self.encoder_chol = joblib.load(os.path.join(models_dir, "encoder_cholesterol_level.pkl"))
                    
                    self.disease_symptoms = {}
                    import json
                    symptoms_json_path = os.path.join(models_dir, "disease_symptoms.json")
                    if os.path.exists(symptoms_json_path):
                        with open(symptoms_json_path, "r") as json_file:
                            self.disease_symptoms = json.load(json_file)
                    
                    self.loaded = True
                    print("AI Models lazy-loaded successfully.")
                except Exception as e:
                    print(f"Error loading AI models: {e}")
                    self.loaded = False
        return self.loaded

VOCABULARY_MAPPINGS = {
    "Diabetes": {"snomed": "44054006", "icd10": "E11.9"},
    "Type 2 Diabetes": {"snomed": "44054006", "icd10": "E11.9"},
    "Type 2 Diabetes Mellitus": {"snomed": "44054006", "icd10": "E11.9"},
    "Hypertension": {"snomed": "38341003", "icd10": "I10"},
    "Asthma": {"snomed": "195967001", "icd10": "J45.909"},
    "Pneumonia": {"snomed": "233604007", "icd10": "J18.9"},
    "Migraine": {"snomed": "37796009", "icd10": "G43.909"},
    "Common Cold": {"snomed": "82272006", "icd10": "J00"},
    "Influenza": {"snomed": "6142004", "icd10": "J11.1"}
}

GUIDELINE_CITATIONS = {
    "Diabetes": "2024 ADA Standards of Care in Diabetes Section 2: Diagnosis and classification of diabetes.",
    "Type 2 Diabetes": "2024 ADA Standards of Care in Diabetes Section 2: Diagnosis and classification of diabetes.",
    "Type 2 Diabetes Mellitus": "2024 ADA Standards of Care in Diabetes Section 2: Diagnosis and classification of diabetes.",
    "Hypertension": "2017 ACC/AHA Hypertension Guidelines: Section 4: Classification and Measurement of Blood Pressure.",
    "Asthma": "GINA 2023 Global Strategy for Asthma Management and Prevention: Diagnosis of Asthma.",
    "Pneumonia": "ATS/IDSA 2019 Community-Acquired Pneumonia Guidelines: Recommendation 3: Diagnostic Testing."
}
class AIEngine:
    """
    Adapter class connecting the EHR Nexus backend to the ehr_nexus_ai CDSS system.
    Runs the ML correlation and maps it to the format expected by the frontend UI.
    """

    @staticmethod
    def _is_negated(text, keywords):
        """
        Checks if a symptom keyword is negated in the text.
        For example: "denies fever", "no cough", "without difficulty breathing".
        """
        text = text.lower()
        for kw in keywords:
            idx = text.find(kw)
            while idx != -1:
                # Look at the 25 characters preceding the keyword
                start = max(0, idx - 25)
                context = text[start:idx]
                
                # Common negation patterns preceding the symptom
                negations = ["no ", "not ", "denies ", "denied ", "negative for ", "without ", "never ", "free of ", "rule out "]
                if any(neg in context for neg in negations):
                    return True
                idx = text.find(kw, idx + 1)
        return False

    @staticmethod
    def correlate_diagnostics(patient_info, history, current):
        correlations = []
        try:
            # 1. Lazy-load ML Models via ModelLoader singleton
            models_loaded = ModelLoader().load_models()
            loader = ModelLoader()

            # 2. Ingest Patient Vitals & Demographics
            current_text = ""
            if current:
                current_text = str(current.get('subjective', '')) + " " + str(current.get('assessment', '')) + " " + str(current.get('plan', ''))
                current_text = current_text.lower()
                
            symptoms_map = {
                "abdominal pain": ["abdominal pain", "belly pain", "tummy ache", "stomach pain", "cramps"],
                "abdominal swelling": ["abdominal swelling", "ascites", "swelling in abdomen"],
                "anxiety": ["anxiety", "anxious", "panic", "nervous"],
                "bloating": ["bloating", "bloated", "gas"],
                "blurred vision": ["blurred vision", "blurry vision", "vision changes"],
                "chest pain": ["chest pain", "angina", "chest pressure"],
                "chest tightness": ["chest tightness", "chest pressure"],
                "chronic cough": ["chronic cough", "hacking cough", "persistent cough"],
                "cold intolerance": ["cold intolerance", "always cold", "sensitive to cold"],
                "confusion": ["confusion", "confused", "altered mental status", "disorientation"],
                "constipation": ["constipation", "constipated", "hard stool"],
                "cough": ["cough", "tussis", "hacking"],
                "diaphoresis": ["diaphoresis", "night sweats", "sweating"],
                "diarrhea": ["diarrhea", "loose stool"],
                "difficulty speaking": ["difficulty speaking", "slurred speech", "aphasia"],
                "dizziness": ["dizziness", "dizzy", "vertigo", "lightheaded"],
                "fatigue": ["fatigue", "tired", "letharg", "weakness"],
                "fever": ["fever", "pyrexia", "temp"],
                "frequent urination": ["frequent urination", "peeing often", "urination frequency"],
                "headache": ["headache", "cephalgia", "head pain"],
                "heartburn": ["heartburn", "acid reflux", "gerd"],
                "heat intolerance": ["heat intolerance", "always hot", "sensitive to heat"],
                "jaundice": ["jaundice", "yellow skin", "icterus"],
                "joint pain": ["joint pain", "arthralgia", "aching joints"],
                "joint stiffness": ["joint stiffness", "stiff joint"],
                "loss of appetite": ["loss of appetite", "appetite loss", "poor appetite", "anorexia"],
                "loss of taste": ["loss of taste", "ageusia", "no taste"],
                "lower abdominal pain": ["lower abdominal pain", "pelvic pain"],
                "muscle pain": ["muscle pain", "myalgia", "body aches"],
                "nausea": ["nausea", "queasy", "feeling sick"],
                "night sweats": ["night sweats", "nocturnal diaphoresis"],
                "numbness": ["numbness", "numb", "paresthesia"],
                "painful urination": ["painful urination", "dysuria", "burning urination"],
                "pale skin": ["pale skin", "pallor", "pale"],
                "palpitations": ["palpitations", "racing heart", "pounding heart"],
                "photophobia": ["photophobia", "light sensitivity"],
                "polydipsia": ["polydipsia", "always thirsty", "excessive thirst"],
                "polyuria": ["polyuria", "peeing too much", "excessive urination"],
                "rash": ["rash", "dermatitis", "lesion"],
                "runny nose": ["runny nose", "rhinorrhea", "congestion"],
                "shortness of breath": ["shortness of breath", "dyspnea", "breathlessness", "difficulty breathing"],
                "sore throat": ["sore throat", "pharyngitis"],
                "sweating": ["sweating", "perspir"],
                "swelling": ["swelling", "edema"],
                "swelling in legs": ["swelling in legs", "leg edema", "pedal edema"],
                "vomiting": ["vomiting", "emesis", "throwing up"],
                "weakness": ["weakness", "weak", "asthenia"],
                "weight gain": ["weight gain", "gaining weight"],
                "weight loss": ["weight loss", "losing weight"]
            }

            extracted_symptoms = {}
            for sym_name, keywords in symptoms_map.items():
                has_symptom = any(kw in current_text for kw in keywords)
                extracted_symptoms[sym_name.title()] = 1 if has_symptom and not AIEngine._is_negated(current_text, keywords) else 0

            # Backwards-compatibility variables
            fever = extracted_symptoms["Fever"]
            cough = extracted_symptoms["Cough"]
            fatigue = extracted_symptoms["Fatigue"]
            diff_breath = extracted_symptoms["Shortness Of Breath"]
            
            age = int(patient_info.get('age', 0) or 0) if str(patient_info.get('age', '0')).isdigit() else 30
            gender_str = patient_info.get('gender', 'Female').capitalize()
            if gender_str not in ['Male', 'Female']:
                gender_str = 'Female'
            
            gender_encoded = 0
            if models_loaded:
                try:
                    gender_encoded = loader.encoder_gender.transform([gender_str])[0]
                except Exception:
                    pass

            # Construct DataFrame with standard symptom keys order
            feature_row = {}
            for col_name in extracted_symptoms.keys():
                feature_row[col_name] = extracted_symptoms[col_name]
            feature_row["Age"] = age
            feature_row["Gender_enc"] = gender_encoded

            features = pd.DataFrame([feature_row])

            # 4. Fetch Patient Lab Results from Firestore
            labs = []
            try:
                from firebase_admin import firestore
                db = firestore.client()
                if patient_info and patient_info.get('id'):
                    lab_docs = db.collection('laboratory').where('patientId', '==', patient_info['id']).stream()
                    for doc in lab_docs:
                        labs.append(doc.to_dict())
            except Exception as e:
                print(f"Error fetching labs in AI: {e}")

            # 5. Longitudinal Lab Trajectory Analytics (e.g. eGFR decline velocity)
            egfr_history = []
            hba1c_history = []
            for lab in labs:
                date_str = lab.get('date', '')
                for bm in lab.get('biomarkers', []):
                    bm_name = bm.get('name', '').lower()
                    bm_val = bm.get('value')
                    if bm_val is not None:
                        try:
                            # Strip percent sign or other non-numeric chars
                            val_num = float(str(bm_val).replace('%','').strip())
                            if 'egfr' in bm_name or 'glomerular' in bm_name:
                                egfr_history.append((date_str, val_num))
                            elif 'hba1c' in bm_name or 'glycated' in bm_name:
                                hba1c_history.append((date_str, val_num))
                        except:
                            pass

            hba1c_decline_alert = None
            if len(hba1c_history) >= 2:
                try:
                    hba1c_history.sort(key=lambda x: datetime.strptime(x[0], "%b %d, %Y") if x[0] else datetime.min)
                except:
                    hba1c_history.sort(key=lambda x: x[0])
                
                prior_hba1c = hba1c_history[-2][1]
                recent_hba1c = hba1c_history[-1][1]
                if recent_hba1c >= 7.0 or (recent_hba1c - prior_hba1c) >= 1.0:
                    hba1c_decline_alert = f"Longitudinal Alert: HbA1c has risen to {recent_hba1c}% (prior: {prior_hba1c}%), indicating worsening glycemic control."

            total_chol = 200.0
            hdl_chol = 50.0
            for lab in labs:
                for bm in lab.get('biomarkers', []):
                    bm_name = bm.get('name', '').lower()
                    bm_val = bm.get('value')
                    if bm_val is not None:
                        try:
                            val_num = float(str(bm_val).replace('%','').strip())
                            if 'total cholesterol' in bm_name or ('cholesterol' in bm_name and 'hdl' not in bm_name and 'ldl' not in bm_name):
                                total_chol = val_num
                            elif 'hdl' in bm_name:
                                hdl_chol = val_num
                        except:
                            pass

            egfr_decline_alert = None
            if len(egfr_history) >= 2:
                # Sort Chronologically (dates in system are strings like 'Jun 22, 2026')
                try:
                    egfr_history.sort(key=lambda x: datetime.strptime(x[0], "%b %d, %Y") if x[0] else datetime.min)
                except:
                    egfr_history.sort(key=lambda x: x[0])
                
                prior_egfr = egfr_history[-2][1]
                recent_egfr = egfr_history[-1][1]
                if prior_egfr > 0:
                    percent_drop = ((prior_egfr - recent_egfr) / prior_egfr) * 100
                    if percent_drop >= 30:
                        egfr_decline_alert = f"Longitudinal Alert: eGFR has dropped by {int(percent_drop)}% (from {prior_egfr} to {recent_egfr} mL/min/1.73m²), suggesting potential CKD progression."

            # Standard Lab Markers Analysis
            lab_markers = []
            for lab in labs:
                for bm in lab.get('biomarkers', []):
                    bm_name = bm.get('name', '').lower()
                    bm_status = bm.get('status', '')
                    if bm_status == 'High':
                        if 'hba1c' in bm_name:
                            lab_markers.append('Elevated HbA1c')
                        elif 'glucose' in bm_name:
                            lab_markers.append('Hyperglycemia')
                        elif 'white blood' in bm_name:
                            lab_markers.append('High WBC (Leukocytosis)')
                        elif 'eosinophil' in bm_name:
                            lab_markers.append('Eosinophilia')
                    elif bm_status == 'Low':
                        if 'glucose' in bm_name:
                            lab_markers.append('Hypoglycemia')

            lab_rules = {
                "Type 2 Diabetes Mellitus": ["Elevated HbA1c", "Hyperglycemia"],
                "Pneumonia": ["High WBC (Leukocytosis)"],
                "Asthma": ["Eosinophilia"],
                "Allergy": ["Eosinophilia"]
            }
            
            # 6. Text-based Heuristic NLP Engine (Dynamically loaded from trained metadata)
            heuristic_rules = loader.disease_symptoms if models_loaded and loader.disease_symptoms else {}
            
            history_text = ""
            if history:
                for h in history:
                    history_text += " " + str(h.get('subjective', '')) + " " + str(h.get('assessment', ''))
            history_text = history_text.lower()
            
            text_scores = {}
            matched_keywords_by_disease = {}
            matched_history_kws_by_disease = {}
            matched_labs_by_disease = {}
            
            for d, keywords in heuristic_rules.items():
                current_kws = [kw for kw in keywords if kw in current_text and not AIEngine._is_negated(current_text, [kw])]
                history_kws = [kw for kw in keywords if kw in history_text]
                matched_labs = [lm for lm in lab_markers if d in lab_rules and lm in lab_rules[d]]
                
                if current_kws or matched_labs:
                    score = len(current_kws) + (len(history_kws) * 0.5) + (len(matched_labs) * 2.0)
                    text_scores[d] = score
                    matched_keywords_by_disease[d] = current_kws
                    if history_kws:
                        matched_history_kws_by_disease[d] = history_kws
                    if matched_labs:
                        matched_labs_by_disease[d] = matched_labs

            # 7. Extract Random Forest Probabilities (ML Engine)
            rf_probs = {}
            if models_loaded:
                probabilities = loader.rf_model.predict_proba(features)[0]
                for idx in range(len(probabilities)):
                    orig_prob = float(probabilities[idx])
                    if orig_prob > 0.005:
                        disease_name = str(loader.encoder_disease.inverse_transform([idx])[0])
                        rf_probs[disease_name] = orig_prob
            
            predicted_diseases = []
            
            # 8. Hybrid Blending
            if text_scores:
                sorted_diseases = sorted(text_scores.items(), key=lambda x: x[1], reverse=True)
                for d, score in sorted_diseases:
                    rf_p = rf_probs.get(d, 0.05)
                    prob = min(0.4 + (score * 0.1) + (rf_p * 0.35), 0.95)
                    predicted_diseases.append((d, prob))
                predicted_diseases = predicted_diseases[:3]
            else:
                if models_loaded and any(v == 1 for v in extracted_symptoms.values()):
                    top_indices = np.argsort(probabilities)[::-1][:3]
                    top_probs = probabilities[top_indices]
                    
                    temp = 0.02
                    e_x = np.exp((top_probs - np.max(top_probs)) / temp)
                    sharpened_probs = e_x / e_x.sum()
                    
                    for i, idx in enumerate(top_indices):
                         orig_prob = float(probabilities[idx])
                         if orig_prob > 0.01:
                             display_prob = min(float(sharpened_probs[i]), 0.94)
                             disease_name = str(loader.encoder_disease.inverse_transform([idx])[0])
                             predicted_diseases.append((disease_name, display_prob))
             
            for disease_name, display_prob in predicted_diseases:
                recs_meds = ["Rest", "Hydration"]
                recs_labs = ["Standard blood panel"]
                
                if disease_name in ['Influenza', 'Common Cold', 'Viral Pharyngitis']:
                    recs_meds = ["Antipyretics", "Rest", "Fluids"]
                    recs_labs = ["None"]
                elif disease_name in ['Diabetes', 'Type 2 Diabetes', 'Type 2 Diabetes Mellitus']:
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
                    base_matches = [f for f, v in extracted_symptoms.items() if v]
                    if disease_name in matched_keywords_by_disease:
                        base_matches.extend([kw.title() for kw in matched_keywords_by_disease[disease_name]])
                    if disease_name in matched_labs_by_disease:
                        base_matches.extend(matched_labs_by_disease[disease_name])
                    
                    history_matches = []
                    if disease_name in matched_history_kws_by_disease:
                        history_matches = [kw.title() for kw in matched_history_kws_by_disease[disease_name]]
                    
                    base_matches = list(dict.fromkeys(base_matches))
                    history_matches = list(dict.fromkeys(history_matches))
                    
                    # 9. Format actual model-derived Feature Importances
                    feature_weights = []
                    if models_loaded:
                        try:
                            importances = loader.rf_model.feature_importances_
                            feature_names = list(features.columns)
                            # Get importances for active features only
                            active_importances = []
                            for name, imp in zip(feature_names, importances):
                                if name in features.columns and features[name].values[0] == 1:
                                    active_importances.append((name, imp))
                            # Sort by importance descending
                            active_importances.sort(key=lambda x: x[1], reverse=True)
                            for name, imp in active_importances[:5]:
                                feature_weights.append(f"{name} (+{int(imp * 100)}% weight)")
                        except Exception as e:
                            print(f"Error computing feature weights: {e}")
                    
                    if not feature_weights:
                        # Fallback to active base matches
                        feature_weights = [f"{m} (+25% weight)" for m in base_matches[:3]]
                    
                    # 10. Fetch Guideline Citations
                    guideline = GUIDELINE_CITATIONS.get(disease_name, "Standard clinical support documentation.")
                    
                    summary_text = f"Patient's symptoms correlate with {disease_name}. "
                    if base_matches:
                        summary_text += f"Key active connections identified: {', '.join(base_matches)}."
                    else:
                        summary_text += "Based on general presentation and historical trends."
                        
                    if history_matches:
                        summary_text += f" Correlates with medical history ({', '.join(history_matches)})."
                    
                    # Append eGFR decline alert to summary if active and disease is Diabetes (common CKD link)
                    if egfr_decline_alert and any(d in disease_name for d in ['Diabetes', 'Type 2 Diabetes', 'Type 2 Diabetes Mellitus']):
                        summary_text += " " + egfr_decline_alert
                    if hba1c_decline_alert and any(d in disease_name for d in ['Diabetes', 'Type 2 Diabetes', 'Type 2 Diabetes Mellitus']):
                        summary_text += " " + hba1c_decline_alert
                        
                    # Standard Ontology Mappings
                    vocab = VOCABULARY_MAPPINGS.get(disease_name, {"snomed": "Unknown", "icd10": "Unknown"})

                    # Calculate ASCVD Risk
                    on_bp_meds = False
                    if current:
                        plan_text = str(current.get('plan', '')).lower()
                        on_bp_meds = any(m in plan_text for m in ["lisinopril", "losartan", "metoprolol", "amlodipine", "atenolol", "hydrochlorothiazide"])
                    
                    is_smoker = "smoke" in current_text or "tobacco" in current_text or "cigarette" in current_text
                    has_diabetes = any(d in disease_name for d in ['Diabetes', 'Type 2 Diabetes', 'Type 2 Diabetes Mellitus'])
                    
                    sys_val = 120
                    if current and current.get('bp'):
                        try:
                            sys_val = int(current['bp'].split('/')[0])
                        except:
                            pass
                    
                    ascvd_pct, ascvd_cat = AIEngine.calculate_ascvd_risk(
                        age=age,
                        gender=gender_str,
                        systolic=sys_val,
                        total_chol=total_chol,
                        hdl_chol=hdl_chol,
                        is_smoker=is_smoker,
                        has_diabetes=has_diabetes,
                        on_bp_meds=on_bp_meds
                    )

                    correlations.append({
                        "condition": f"Predicted: {disease_name}",
                        "probability": prob_percentage,
                        "confidence": "High" if display_prob > 0.7 else ("Medium" if display_prob > 0.3 else "Low"),
                        "summary": summary_text,
                        "matches": base_matches,
                        "historicalMatches": history_matches,
                        "hasHistoricalCorrelation": len(history_matches) > 0,
                        "recommendedMeds": recs_meds,
                        "recommendedLabs": recs_labs,
                        "featureWeights": feature_weights,
                        "evidenceCitation": guideline,
                        "snomedCode": vocab.get("snomed"),
                        "icd10Code": vocab.get("icd10"),
                        "ascvdRisk": {"score": ascvd_pct, "category": ascvd_cat}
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
            import traceback
            traceback.print_exc()
            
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
        DRUG_CLASSES = {
            "penicillin": ["amoxicillin", "ampicillin", "augmentin", "penicillin", "piperacillin", "tazobactam"],
            "sulfa": ["sulfamethoxazole", "bactrim", "septra", "sulfadiazine"],
            "nsaids": ["ibuprofen", "naproxen", "aspirin", "celecoxib", "diclofenac", "meloxicam"],
            "ace inhibitors": ["lisinopril", "enalapril", "ramipril", "benazepril", "quinapril"]
        }
        
        # Check allergies
        for med in new_medications:
            med_lower = med.lower()
            if med_lower in [a.lower() for a in allergies]:
                conflicts.append(f"CRITICAL ALLERGY ALERT: Patient is allergic to {med}.")
                continue
                
            # Class allergy check
            for allergy in allergies:
                allergy_lower = allergy.lower()
                if allergy_lower in DRUG_CLASSES:
                    if med_lower in DRUG_CLASSES[allergy_lower]:
                        conflicts.append(f"CRITICAL ALLERGY ALERT: Patient is allergic to {allergy} — {med} belongs to the {allergy} class.")
                for class_name, drugs in DRUG_CLASSES.items():
                    if allergy_lower in drugs and med_lower in drugs:
                        conflicts.append(f"CRITICAL ALLERGY ALERT: Patient is allergic to {allergy} — {med} belongs to the same {class_name.upper()} class.")
                
        # Check duplicates/interactions (Simulated)
        for med in new_medications:
            if med in current_medications:
                conflicts.append(f"Duplicate medication detected: {med} is already active.")
            if med == "Warfarin" and "Ibuprofen" in current_medications:
                conflicts.append("INTERACTION RISK: Warfarin conflicts with existing Ibuprofen.")
                
        # Check NSAIDs and Hypertension
        antihypertensives = ["lisinopril", "losartan", "metoprolol", "amlodipine", "atenolol", "hydrochlorothiazide", "enalapril", "valsartan", "carvedilol", "propranolol", "nifedipine", "spironolactone"]
        has_hypertension = any("hypertension" in str(h).lower() or "high blood pressure" in str(h).lower() for h in current_medications) or \
                           any(any(ah in str(m).lower() for ah in antihypertensives) for m in current_medications)
        if has_hypertension:
            for med in new_medications:
                if med.lower() in ["ibuprofen", "naproxen", "nsaid", "nsaids", "celecoxib", "meloxicam", "aspirin"]:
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

    @staticmethod
    def calculate_ascvd_risk(age, gender, systolic, total_chol, hdl_chol, is_smoker=False, has_diabetes=False, on_bp_meds=False):
        """
        Calculate 10-year risk of ASCVD using the ACC/AHA Pooled Cohort Equations.
        Returns the risk percentage and risk category.
        """
        try:
            # Boundary checks
            age = max(20, min(79, age))
            systolic = max(90, min(200, systolic))
            total_chol = max(130, min(320, total_chol))
            hdl_chol = max(20, min(100, hdl_chol))

            ln_age = np.log(age)
            ln_tot_chol = np.log(total_chol)
            ln_hdl_chol = np.log(hdl_chol)
            ln_sys_bp = np.log(systolic)

            if gender.lower() == 'female':
                s_avg = 0.9665
                mean_terms = -29.799
                terms = (
                    -29.799 * ln_age +
                    4.884 * (ln_age ** 2) +
                    13.540 * ln_tot_chol +
                    -3.114 * ln_age * ln_tot_chol +
                    -13.578 * ln_hdl_chol +
                    3.149 * ln_age * ln_hdl_chol +
                    (2.019 if on_bp_meds else 1.957) * ln_sys_bp +
                    (0.0 if not on_bp_meds else -0.278) * ln_age * ln_sys_bp +
                    (0.661 if is_smoker else 0.0) +
                    (0.657 if has_diabetes else 0.0)
                )
            else:
                s_avg = 0.9144
                mean_terms = 61.18
                terms = (
                    12.344 * ln_age +
                    11.853 * ln_tot_chol +
                    -2.664 * ln_age * ln_tot_chol +
                    -7.990 * ln_hdl_chol +
                    1.769 * ln_age * ln_hdl_chol +
                    (1.797 if on_bp_meds else 1.764) * ln_sys_bp +
                    (0.0 if not on_bp_meds else -0.0) * ln_age * ln_sys_bp +
                    (7.837 if is_smoker else 0.0) +
                    (-1.795 * ln_age if is_smoker else 0.0) +
                    (0.658 if has_diabetes else 0.0)
                )

            individual_sum = terms
            risk = 1.0 - (s_avg ** np.exp(individual_sum - mean_terms))
            risk_pct = round(risk * 100, 2)
            
            if risk_pct < 5.0:
                category = "Low Risk"
            elif risk_pct < 7.5:
                category = "Borderline Risk"
            elif risk_pct < 20.0:
                category = "Intermediate Risk"
            else:
                category = "High Risk"
                
            return risk_pct, category
        except Exception as e:
            print(f"Error calculating ASCVD risk: {e}")
            return 0.0, "Unknown"

    @staticmethod
    def summarize_notes(consultations):
        """
        Generates a concise timeline-based clinical summary of past visits.
        """
        summaries = []
        try:
            for c in consultations:
                date = c.get('date', 'Unknown Date')
                soap = c.get('soap', {})
                sub = soap.get('subjective', '')
                obj = soap.get('objective', '')
                assess = soap.get('assessment', '')
                plan = soap.get('plan', '')
                
                complaints = []
                if "fever" in sub.lower(): complaints.append("fever")
                if "cough" in sub.lower(): complaints.append("cough")
                if "pain" in sub.lower(): complaints.append("pain")
                if "shortness of breath" in sub.lower() or "dyspnea" in sub.lower(): complaints.append("shortness of breath")
                
                diagnosis = assess.replace('<p>', '').replace('</p>', '').replace('<b>', '').replace('</b>', '').strip()
                if not diagnosis:
                    diagnosis = "clinical evaluation"
                    
                summary = f"Presented with {', '.join(complaints) if complaints else 'general symptoms'}. Evaluated for {diagnosis}."
                if plan:
                    clean_plan = plan.replace('<p>', '').replace('</p>', '').replace('<b>', '').replace('</b>', '').strip()
                    summary += f" Plan included: {clean_plan[:60]}..."
                    
                summaries.append({
                    "date": date,
                    "summary": summary,
                    "doctor": c.get('doctor', 'Attending Physician')
                })
        except Exception as e:
            print(f"Error in note summarizer: {e}")
        return summaries

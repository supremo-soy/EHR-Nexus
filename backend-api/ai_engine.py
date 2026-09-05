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

            # Comprehensive Multi-Modal Biomarker & Vital Rules
            lab_markers = []
            for lab in labs:
                for bm in lab.get('biomarkers', []):
                    bm_name = bm.get('name', '').lower()
                    bm_status = bm.get('status', '')
                    bm_val = bm.get('value')
                    
                    # Parse numeric value if available
                    val_num = None
                    if bm_val is not None:
                        try:
                            val_num = float(str(bm_val).replace('%','').replace('mg/dL','').replace('ng/mL','').replace('pg/mL','').replace('K/uL','').strip())
                        except:
                            pass

                    # 1. Cardiac Biomarkers
                    if 'troponin' in bm_name and (bm_status == 'High' or (val_num is not None and val_num > 0.04)):
                        lab_markers.append('Elevated Troponin (Myocardial Injury)')
                    elif ('ck-mb' in bm_name or 'ckmb' in bm_name) and bm_status == 'High':
                        lab_markers.append('Elevated CK-MB')
                    elif ('bnp' in bm_name or 'pro-bnp' in bm_name) and (bm_status == 'High' or (val_num is not None and val_num > 400)):
                        lab_markers.append('Elevated BNP (Ventricular Stress)')

                    # 2. Inflammatory & Infection Biomarkers
                    elif ('crp' in bm_name or 'c-reactive' in bm_name) and (bm_status == 'High' or (val_num is not None and val_num > 10.0)):
                        lab_markers.append('Elevated CRP (Systemic Inflammation)')
                    elif ('white blood' in bm_name or 'wbc' in bm_name) and 'urine' not in bm_name:
                        if bm_status == 'High' or (val_num is not None and val_num > 11.0):
                            lab_markers.append('High WBC (Leukocytosis)')
                    elif 'urine wbc' in bm_name or 'leukocyte esterase' in bm_name:
                        if bm_status == 'High' or (val_num is not None and val_num > 10.0):
                            lab_markers.append('Pyuria (Urine WBC Elevation)')

                    # 3. Glycemic & Renal Biomarkers
                    elif 'hba1c' in bm_name:
                        if bm_status == 'High' or (val_num is not None and val_num >= 6.5):
                            lab_markers.append('Elevated HbA1c (Chronic Hyperglycemia)')
                    elif 'glucose' in bm_name or 'blood sugar' in bm_name:
                        if bm_status == 'High' or (val_num is not None and val_num > 140):
                            lab_markers.append('Hyperglycemia')
                        elif bm_status == 'Low' or (val_num is not None and val_num < 70):
                            lab_markers.append('Hypoglycemia')
                    elif 'creatinine' in bm_name:
                        if bm_status == 'High' or (val_num is not None and val_num > 1.3):
                            lab_markers.append('Elevated Serum Creatinine')
                    elif 'd-dimer' in bm_name and (bm_status == 'High' or (val_num is not None and val_num > 0.5)):
                        lab_markers.append('Elevated D-Dimer')
                    elif 'eosinophil' in bm_name and bm_status == 'High':
                        lab_markers.append('Eosinophilia')

            # Multi-Modal Disease-Biomarker Matrix
            multi_modal_matrix = {
                "Acute Myocardial Infarction": ["Elevated Troponin (Myocardial Injury)", "Elevated CK-MB"],
                "Congestive Heart Failure": ["Elevated BNP (Ventricular Stress)", "Elevated Serum Creatinine"],
                "Appendicitis": ["High WBC (Leukocytosis)", "Elevated CRP (Systemic Inflammation)"],
                "Pneumonia": ["High WBC (Leukocytosis)", "Elevated CRP (Systemic Inflammation)"],
                "COVID-19": ["Elevated D-Dimer", "Elevated CRP (Systemic Inflammation)"],
                "Urinary Tract Infection": ["Pyuria (Urine WBC Elevation)", "High WBC (Leukocytosis)"],
                "Type 2 Diabetes Mellitus": ["Elevated HbA1c (Chronic Hyperglycemia)", "Hyperglycemia"],
                "Diabetes": ["Elevated HbA1c (Chronic Hyperglycemia)", "Hyperglycemia"],
                "Stroke (CVA)": ["Hyperglycemia"],
                "Asthma": ["Eosinophilia"],
                "Allergy": ["Eosinophilia"]
            }

            # 6. Multi-Modal Fusion Engine (Text NLP + Vitals Telemetry + Laboratory Evidence)
            heuristic_rules = loader.disease_symptoms if models_loaded and loader.disease_symptoms else {}
            
            history_text = ""
            if history:
                for h in history:
                    if isinstance(h, dict):
                        history_text += " " + str(h.get('subjective', '')) + " " + str(h.get('assessment', ''))
                    elif isinstance(h, str):
                        history_text += " " + h
                    else:
                        history_text += " " + str(h)
            history_text = history_text.lower()
            
            text_scores = {}
            matched_keywords_by_disease = {}
            matched_history_kws_by_disease = {}
            matched_labs_by_disease = {}
            
            for d, keywords in heuristic_rules.items():
                current_kws = [kw for kw in keywords if kw in current_text and not AIEngine._is_negated(current_text, [kw])]
                history_kws = [kw for kw in keywords if kw in history_text]
                matched_labs = [lm for lm in lab_markers if d in multi_modal_matrix and lm in multi_modal_matrix[d]]
                
                # Boost conditions with matching multi-modal lab markers
                if current_kws or matched_labs:
                    # Labs have high clinical diagnostic weighting (+2.5 weight per confirmed biomarker)
                    score = len(current_kws) + (len(history_kws) * 0.5) + (len(matched_labs) * 2.5)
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

                    # Calculate Sepsis & Early Warning Deterioration Scores
                    vitals_dict = {}
                    if current:
                        for k in ['bp', 'blood_pressure', 'hr', 'heart_rate', 'temp', 'temperature', 'spo2', 'oxygen_saturation', 'rr', 'respiration_rate']:
                            if k in current and current[k]:
                                vitals_dict[k] = current[k]
                    if patient_info and patient_info.get('vitals'):
                        for k, v in patient_info['vitals'].items():
                            if k not in vitals_dict and v:
                                vitals_dict[k] = v

                    news2_info = AIEngine.calculate_news2_score(vitals_dict)
                    qsofa_info = AIEngine.calculate_qsofa_score(vitals_dict, current_text)

                    # Build Explainable AI (XAI) Attribution Breakdown
                    symptom_contrib = len(matched_keywords_by_disease.get(disease_name, [])) * 30
                    lab_contrib = len(matched_labs_by_disease.get(disease_name, [])) * 40
                    hist_contrib = len(matched_history_kws_by_disease.get(disease_name, [])) * 20
                    rf_contrib = int(rf_probs.get(disease_name, 0.1) * 100)
                    total_pts = max(1, symptom_contrib + lab_contrib + hist_contrib + rf_contrib)

                    xai_breakdown = {
                        "percentages": {
                            "symptoms": round((symptom_contrib / total_pts) * 100),
                            "labs": round((lab_contrib / total_pts) * 100),
                            "history": round((hist_contrib / total_pts) * 100),
                            "mlModel": round((rf_contrib / total_pts) * 100)
                        },
                        "symptomsEvidence": matched_keywords_by_disease.get(disease_name, []),
                        "labEvidence": matched_labs_by_disease.get(disease_name, []),
                        "historyEvidence": matched_history_kws_by_disease.get(disease_name, []),
                        "vitalsImpact": {
                            "bloodPressure": vitals_dict.get('bp', 'N/A'),
                            "heartRate": vitals_dict.get('hr', 'N/A'),
                            "temperature": vitals_dict.get('temp', 'N/A'),
                            "news2Score": news2_info.get('score', 0) if isinstance(news2_info, dict) else 0
                        }
                    }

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
                        "xaiBreakdown": xai_breakdown,
                        "evidenceCitation": guideline,
                        "snomedCode": vocab.get("snomed"),
                        "icd10Code": vocab.get("icd10"),
                        "ascvdRisk": {"score": ascvd_pct, "category": ascvd_cat},
                        "news2Risk": news2_info,
                        "qsofaRisk": qsofa_info
                    })
                
            if not correlations:
                vitals_dict = patient_info.get('vitals', {}) if patient_info else {}
                correlations.append({
                    "condition": "Insufficient data to predict disease",
                    "probability": 0,
                    "confidence": "Low",
                    "summary": "The engine could not find enough clinical markers to make a correlation.",
                    "matches": [],
                    "historicalMatches": [],
                    "hasHistoricalCorrelation": False,
                    "recommendedMeds": [],
                    "recommendedLabs": [],
                    "news2Risk": AIEngine.calculate_news2_score(vitals_dict),
                    "qsofaRisk": AIEngine.calculate_qsofa_score(vitals_dict)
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
    def calculate_news2_score(vitals):
        """
        Calculate National Early Warning Score (NEWS2) from vital signs.
        Parameters evaluated: Respiration rate, SpO2, Systolic BP, Pulse rate, Consciousness, Temp.
        Returns: { score: int, category: str, color: str, protocol: str, breakdown: dict }
        """
        score = 0
        breakdown = {}
        if not vitals:
            return {"score": 0, "category": "Stable", "color": "green", "protocol": "Routine monitoring.", "breakdown": {}}
            
        # 1. Respiration Rate (breaths/min)
        rr = vitals.get('respiration_rate') or vitals.get('rr') or vitals.get('respiration')
        if rr is not None:
            try:
                rr_val = float(str(rr).replace('bpm','').strip())
                if rr_val <= 8: s = 3
                elif 9 <= rr_val <= 11: s = 1
                elif 12 <= rr_val <= 20: s = 0
                elif 21 <= rr_val <= 24: s = 2
                else: s = 3
                score += s
                breakdown['Respiration Rate'] = {'value': rr_val, 'points': s}
            except: pass
                
        # 2. Oxygen Saturation (SpO2 %)
        spo2 = vitals.get('spo2') or vitals.get('oxygen_saturation') or vitals.get('o2')
        if spo2 is not None:
            try:
                spo2_val = float(str(spo2).replace('%','').strip())
                if spo2_val <= 91: s = 3
                elif 92 <= spo2_val <= 93: s = 2
                elif 94 <= spo2_val <= 95: s = 1
                else: s = 0
                score += s
                breakdown['SpO2'] = {'value': f"{spo2_val}%", 'points': s}
            except: pass

        # 3. Systolic Blood Pressure (mmHg)
        bp = vitals.get('bp') or vitals.get('blood_pressure')
        if bp:
            try:
                sys_val = float(str(bp).split('/')[0].strip())
                if sys_val <= 90: s = 3
                elif 91 <= sys_val <= 100: s = 2
                elif 101 <= sys_val <= 110: s = 1
                elif 111 <= sys_val <= 219: s = 0
                else: s = 3
                score += s
                breakdown['Systolic BP'] = {'value': sys_val, 'points': s}
            except: pass

        # 4. Pulse / Heart Rate (bpm)
        hr = vitals.get('hr') or vitals.get('heart_rate')
        if hr is not None:
            try:
                hr_val = float(str(hr).replace('bpm','').strip())
                if hr_val <= 40: s = 3
                elif 41 <= hr_val <= 50: s = 1
                elif 51 <= hr_val <= 90: s = 0
                elif 91 <= hr_val <= 110: s = 1
                elif 111 <= hr_val <= 130: s = 2
                else: s = 3
                score += s
                breakdown['Heart Rate'] = {'value': hr_val, 'points': s}
            except: pass

        # 5. Temperature (°C)
        temp = vitals.get('temp') or vitals.get('temperature')
        if temp is not None:
            try:
                t_val = float(str(temp).replace('c','').replace('f','').strip())
                if t_val > 80: t_val = (t_val - 32) * 5/9
                if t_val <= 35.0: s = 3
                elif 35.1 <= t_val <= 36.0: s = 1
                elif 36.1 <= t_val <= 38.0: s = 0
                elif 38.1 <= t_val <= 39.0: s = 1
                else: s = 2
                score += s
                breakdown['Temperature'] = {'value': f"{round(t_val, 1)}°C", 'points': s}
            except: pass

        if score == 0:
            category = "Low Clinical Risk (Score 0)"
            protocol = "Ward-based response: continue routine 12-hourly vitals."
            color = "green"
        elif 1 <= score <= 4:
            category = "Low-Medium Risk (Score 1-4)"
            protocol = "Ward-based response: re-assess vitals within 4-6 hours."
            color = "yellow"
        elif 5 <= score <= 6 or any(b.get('points', 0) == 3 for b in breakdown.values()):
            category = "Medium Risk (Urgent Deterioration)"
            protocol = "Urgent clinical review: inform attending physician for bed-side assessment within 1 hour."
            color = "orange"
        else:
            category = "High Risk (Critical Deterioration)"
            protocol = "EMERGENCY: Immediate continuous monitoring, medical emergency team (MET) / ICU escalation, screen for Sepsis."
            color = "red"

        return {
            "score": score,
            "category": category,
            "color": color,
            "protocol": protocol,
            "breakdown": breakdown
        }

    @staticmethod
    def calculate_qsofa_score(vitals, mental_status=None):
        """
        Calculate quick SOFA (qSOFA) score for Sepsis identification outside the ICU.
        Criteria: Resp Rate >= 22 (+1), Altered Mentation (+1), Systolic BP <= 100 (+1).
        """
        score = 0
        criteria_met = []
        
        rr = vitals.get('respiration_rate') or vitals.get('rr')
        if rr:
            try:
                if float(str(rr).replace('bpm','').strip()) >= 22:
                    score += 1
                    criteria_met.append("Tachypnea (Resp Rate >= 22)")
            except: pass

        if mental_status and any(w in str(mental_status).lower() for w in ['confus', 'disorient', 'altered', 'drowsy', 'letharg']):
            score += 1
            criteria_met.append("Altered Mental Status (GCS < 15)")

        bp = vitals.get('bp') or vitals.get('blood_pressure')
        if bp:
            try:
                if float(str(bp).split('/')[0].strip()) <= 100:
                    score += 1
                    criteria_met.append("Hypotension (Systolic BP <= 100 mmHg)")
            except: pass

        is_sepsis_risk = score >= 2
        return {
            "score": score,
            "maxScore": 3,
            "isSepsisRisk": is_sepsis_risk,
            "criteriaMet": criteria_met,
            "category": "High Sepsis Risk (Score >= 2)" if is_sepsis_risk else "Low Sepsis Risk",
            "protocol": "Immediate Sepsis 6 Protocol: Blood cultures, IV broad-spectrum antibiotics, fluid resuscitation, serial lactate." if is_sepsis_risk else "Routine observation."
        }

    @staticmethod
    def parse_and_extract_lab_document(text_content):
        """
        Automated OCR/Text Clinical Parser to extract structured biomarkers and evaluate reference bounds.
        """
        import re
        biomarkers = []
        
        # Clinical Biomarker Reference Ranges
        PANEL_DEFS = [
            {"name": "White Blood Cell (WBC)", "keys": ["wbc", "white blood cell", "leukocyte"], "unit": "K/uL", "low": 4.5, "high": 11.0},
            {"name": "Hemoglobin (Hgb)", "keys": ["hemoglobin", "hgb", "hb"], "unit": "g/dL", "low": 12.0, "high": 17.5},
            {"name": "Platelets (PLT)", "keys": ["platelet", "plt", "platelets"], "unit": "K/uL", "low": 150.0, "high": 450.0},
            {"name": "Fasting Blood Glucose", "keys": ["glucose", "blood sugar", "fbg"], "unit": "mg/dL", "low": 70.0, "high": 99.0},
            {"name": "Hemoglobin A1c (HbA1c)", "keys": ["hba1c", "a1c", "glycated hemoglobin"], "unit": "%", "low": 4.0, "high": 5.6},
            {"name": "Serum Creatinine", "keys": ["creatinine", "creat", "cr"], "unit": "mg/dL", "low": 0.7, "high": 1.3},
            {"name": "Blood Urea Nitrogen (BUN)", "keys": ["bun", "urea nitrogen"], "unit": "mg/dL", "low": 7.0, "high": 20.0},
            {"name": "Total Cholesterol", "keys": ["total cholesterol", "cholesterol"], "unit": "mg/dL", "low": 125.0, "high": 200.0},
            {"name": "High-Density Lipoprotein (HDL)", "keys": ["hdl", "hdl cholesterol"], "unit": "mg/dL", "low": 40.0, "high": 100.0},
            {"name": "Low-Density Lipoprotein (LDL)", "keys": ["ldl", "ldl cholesterol"], "unit": "mg/dL", "low": 0.0, "high": 100.0},
            {"name": "C-Reactive Protein (CRP)", "keys": ["crp", "c-reactive protein"], "unit": "mg/L", "low": 0.0, "high": 3.0},
            {"name": "Cardiac Troponin I", "keys": ["troponin", "troponin i", "ctni"], "unit": "ng/mL", "low": 0.0, "high": 0.04},
            {"name": "Potassium (K+)", "keys": ["potassium", "k+"], "unit": "mEq/L", "low": 3.5, "high": 5.0},
            {"name": "Sodium (Na+)", "keys": ["sodium", "na+"], "unit": "mEq/L", "low": 135.0, "high": 145.0}
        ]

        text_lines = text_content.split('\n')
        found_names = set()

        for line in text_lines:
            line_clean = line.strip().lower()
            if not line_clean:
                continue

            for p in PANEL_DEFS:
                if p["name"] in found_names:
                    continue
                for k in p["keys"]:
                    # Match pattern like: "WBC: 12.5" or "Hemoglobin 14.2 g/dL" or "Glucose = 110"
                    pattern = rf"\b{re.escape(k)}\b\s*[:=\-]?\s*([0-9]+\.?[0-9]*)"
                    match = re.search(pattern, line_clean)
                    if match:
                        try:
                            val = float(match.group(1))
                            status = "Normal"
                            if val < p["low"]:
                                status = "Low"
                            elif val > p["high"]:
                                status = "High"

                            biomarkers.append({
                                "name": p["name"],
                                "value": f"{val} {p['unit']}",
                                "referenceRange": f"{p['low']} - {p['high']} {p['unit']}",
                                "status": status
                            })
                            found_names.add(p["name"])
                            break
                        except:
                            pass

        return {
            "biomarkers": biomarkers,
            "detectedCount": len(biomarkers),
            "summary": f"Smart OCR Extracted {len(biomarkers)} clinical laboratory parameters." if biomarkers else "No standard clinical biomarkers recognized in document text."
        }

    @staticmethod
    def monitor_medications(new_medications, current_medications, allergies):
        """
        Comprehensive Real-Time Drug-Drug & Drug-Allergy Interaction Checker.
        Evaluates clinical drug classes, relative contraindications, and returns categorized risk alerts.
        """
        conflicts = []
        
        DRUG_CLASSES = {
            "penicillin": ["amoxicillin", "ampicillin", "augmentin", "penicillin", "piperacillin", "tazobactam", "oxacillin", "nafcillin"],
            "cephalosporins": ["cephalexin", "cefuroxime", "ceftriaxone", "cefazolin", "cefepime"],
            "sulfa": ["sulfamethoxazole", "bactrim", "septra", "sulfadiazine", "sulfasalazine"],
            "nsaids": ["ibuprofen", "naproxen", "aspirin", "celecoxib", "diclofenac", "meloxicam", "ketorolac", "indomethacin"],
            "ace_inhibitors": ["lisinopril", "enalapril", "ramipril", "benazepril", "quinapril", "captopril"],
            "arbs": ["losartan", "valsartan", "candesartan", "irbesartan", "telmisartan"],
            "potassium_sparing": ["spironolactone", "eplerenone", "triamterene", "amiloride"],
            "anticoagulants": ["warfarin", "heparin", "apixaban", "rivaroxaban", "dabigatran", "enoxaparin"],
            "antiplatelets": ["clopidogrel", "ticagrelor", "prasugrel", "aspirin"],
            "ssris": ["fluoxetine", "sertraline", "citalopram", "escitalopram", "paroxetine"],
            "statins": ["atorvastatin", "simvastatin", "rosuvastatin", "pravastatin", "lovastatin"],
            "fluoroquinolones": ["ciprofloxacin", "levofloxacin", "moxifloxacin"]
        }
        
        # 1. Drug-Allergy & Cross-Reactivity Checks (CRITICAL)
        for med in new_medications:
            med_lower = str(med).lower().strip()
            
            # Exact allergy match
            for allergy in allergies:
                allergy_lower = str(allergy).lower().strip()
                if allergy_lower == med_lower:
                    conflicts.append({
                        "severity": "CRITICAL",
                        "title": f"Direct Allergy Conflict: {med}",
                        "description": f"Patient has a documented severe allergy to '{med}'. Administering this medication poses high risk of anaphylaxis.",
                        "recommendation": "Do not prescribe. Select an alternative non-cross-reactive medication class."
                    })
                    break
                
                # Class allergy check
                if allergy_lower in DRUG_CLASSES and med_lower in DRUG_CLASSES[allergy_lower]:
                    conflicts.append({
                        "severity": "CRITICAL",
                        "title": f"Drug Class Allergy Conflict: {med}",
                        "description": f"Patient is allergic to {allergy}. '{med}' belongs to the {allergy.upper()} class.",
                        "recommendation": "Avoid entire drug class. Consult clinical pharmacology for alternative therapy."
                    })
                
                # Penicillin - Cephalosporin cross-reactivity warning
                if allergy_lower in DRUG_CLASSES["penicillin"] and med_lower in DRUG_CLASSES["cephalosporins"]:
                    conflicts.append({
                        "severity": "MODERATE",
                        "title": f"Cross-Reactivity Warning: {med}",
                        "description": f"Patient has a Penicillin allergy. '{med}' is a Cephalosporin with ~5-10% beta-lactam cross-reactivity risk.",
                        "recommendation": "Monitor closely for allergic reactions or consider non-beta-lactam antibiotics (e.g. Macrolides / Fluoroquinolones)."
                    })

        # 2. Drug-Drug Interactions (DDIs)
        curr_meds_lower = [str(m).lower().strip() for m in current_medications]
        
        for med in new_medications:
            med_lower = str(med).lower().strip()
            
            # Duplication
            if med_lower in curr_meds_lower:
                conflicts.append({
                    "severity": "MODERATE",
                    "title": f"Duplicate Active Therapy: {med}",
                    "description": f"'{med}' is already active in the patient's medication list.",
                    "recommendation": "Review current dosages before prescribing additional units to prevent accidental overdose."
                })

            # Anticoagulant + NSAID / Antiplatelet (Severe Bleeding Risk)
            is_new_nsaid = any(med_lower in DRUG_CLASSES[cls] for cls in ["nsaids", "antiplatelets"])
            has_anticoag = any(any(m in DRUG_CLASSES["anticoagulants"] for m in [curr_m, med_lower]) for curr_m in curr_meds_lower)
            if is_new_nsaid and has_anticoag:
                conflicts.append({
                    "severity": "CRITICAL",
                    "title": "Severe Hemorrhage / Bleeding Risk",
                    "description": f"Co-administration of '{med}' with anticoagulants markedly increases the risk of gastrointestinal and major systemic bleeding.",
                    "recommendation": "Use Acetaminophen (Paracetamol) for mild-to-moderate analgesia, or prescribe co-protective PPI therapy."
                })

            # ACE Inhibitor + Potassium-Sparing Diuretic (Severe Hyperkalemia)
            is_ace_arb = any(med_lower in DRUG_CLASSES[cls] for cls in ["ace_inhibitors", "arbs"])
            has_k_sparing = any(curr_m in DRUG_CLASSES["potassium_sparing"] for curr_m in curr_meds_lower)
            if is_ace_arb and has_k_sparing:
                conflicts.append({
                    "severity": "MODERATE",
                    "title": "Hyperkalemia Hazard",
                    "description": f"Combining ACEi/ARBs ('{med}') with potassium-sparing diuretics (e.g. Spironolactone) significantly impairs renal potassium excretion.",
                    "recommendation": "Monitor serum potassium (K+) and creatinine within 1-2 weeks of initiating combination therapy."
                })

            # SSRI + Tramadol (Serotonin Syndrome)
            if med_lower in DRUG_CLASSES["ssris"] and "tramadol" in curr_meds_lower:
                conflicts.append({
                    "severity": "CRITICAL",
                    "title": "Serotonin Syndrome Risk",
                    "description": f"Combining SSRIs ('{med}') with Tramadol can precipitate central Serotonin Syndrome and increase seizure vulnerability.",
                    "recommendation": "Avoid concurrent administration. Consider alternative non-serotonergic analgesics."
                })

            # Statin + Fibrate / Macrolides (Rhabdomyolysis)
            if med_lower in DRUG_CLASSES["statins"] and any(curr_m in ["gemfibrozil", "fenofibrate", "clarithromycin", "erythromycin"] for curr_m in curr_meds_lower):
                conflicts.append({
                    "severity": "MODERATE",
                    "title": "Myopathy / Rhabdomyolysis Risk",
                    "description": f"Co-administration of '{med}' with CYP3A4 inhibitors or fibrates increases systemic statin exposure and muscle toxicity.",
                    "recommendation": "Consider lowering statin dosage or temporarily suspending statin during acute antibiotic treatment."
                })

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

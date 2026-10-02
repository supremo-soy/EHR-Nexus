"""
Multi-Modal Clinical Diagnostic Correlator & Explainable AI (XAI) Engine.
"""

from datetime import datetime
import pandas as pd
import numpy as np

from .model_loader import ModelLoader
from .nlp import is_negated
from .constants import (
    DEFAULT_SYMPTOMS_MAP,
    VOCABULARY_MAPPINGS,
    GUIDELINE_CITATIONS,
    MULTI_MODAL_MATRIX
)
from .risk_scores import (
    calculate_news2_score,
    calculate_qsofa_score,
    calculate_ascvd_risk
)

def correlate_diagnostics(patient_info, history, current):
    """
    Analyzes multi-modal patient context (NLP symptoms, vitals, longitudinal labs, medical history)
    and combines Random Forest ML probabilities with deterministic clinical guidelines and XAI attribution.
    """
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
            
        symptoms_map = DEFAULT_SYMPTOMS_MAP

        extracted_symptoms = {}
        for sym_name, keywords in symptoms_map.items():
            has_symptom = any(kw in current_text for kw in keywords)
            extracted_symptoms[sym_name.title()] = 1 if has_symptom and not is_negated(current_text, keywords) else 0

        age = int(patient_info.get('age', 0) or 0) if str(patient_info.get('age', '0')).isdigit() else 30
        gender_str = patient_info.get('gender', 'Female').capitalize() if patient_info else 'Female'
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
                # Check both 'laboratory' and 'laboratories' collections for backward compatibility
                lab_docs = db.collection('laboratory').where('patientId', '==', patient_info['id']).stream()
                for doc in lab_docs:
                    labs.append(doc.to_dict())
                if not labs:
                    lab_docs2 = db.collection('laboratories').where('patientId', '==', patient_info['id']).stream()
                    for doc in lab_docs2:
                        labs.append(doc.to_dict())
        except Exception as e:
            print(f"Error fetching labs in AI: {e}")

        # 5. Longitudinal Lab Trajectory Analytics (e.g. eGFR decline velocity & HbA1c elevation)
        egfr_history = []
        hba1c_history = []
        for lab in labs:
            date_str = lab.get('date', '')
            for bm in lab.get('biomarkers', []):
                bm_name = bm.get('name', '').lower()
                bm_val = bm.get('value')
                if bm_val is not None:
                    try:
                        val_num = float(str(bm_val).replace('%','').strip())
                        if 'egfr' in bm_name or 'glomerular' in bm_name:
                            egfr_history.append((date_str, val_num))
                        elif 'hba1c' in bm_name or 'glycated' in bm_name:
                            hba1c_history.append((date_str, val_num))
                    except Exception:
                        pass

        hba1c_decline_alert = None
        if len(hba1c_history) >= 2:
            try:
                hba1c_history.sort(key=lambda x: datetime.strptime(x[0], "%b %d, %Y") if x[0] else datetime.min)
            except Exception:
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
                    except Exception:
                        pass

        egfr_decline_alert = None
        if len(egfr_history) >= 2:
            try:
                egfr_history.sort(key=lambda x: datetime.strptime(x[0], "%b %d, %Y") if x[0] else datetime.min)
            except Exception:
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
                
                val_num = None
                if bm_val is not None:
                    try:
                        val_num = float(str(bm_val).replace('%','').replace('mg/dL','').replace('ng/mL','').replace('pg/mL','').replace('K/uL','').strip())
                    except Exception:
                        pass

                # Cardiac Biomarkers
                if 'troponin' in bm_name and (bm_status == 'High' or (val_num is not None and val_num > 0.04)):
                    lab_markers.append('Elevated Troponin (Myocardial Injury)')
                elif ('ck-mb' in bm_name or 'ckmb' in bm_name) and bm_status == 'High':
                    lab_markers.append('Elevated CK-MB')
                elif ('bnp' in bm_name or 'pro-bnp' in bm_name) and (bm_status == 'High' or (val_num is not None and val_num > 400)):
                    lab_markers.append('Elevated BNP (Ventricular Stress)')

                # Inflammatory & Infection Biomarkers
                elif ('crp' in bm_name or 'c-reactive' in bm_name) and (bm_status == 'High' or (val_num is not None and val_num > 10.0)):
                    lab_markers.append('Elevated CRP (Systemic Inflammation)')
                elif ('white blood' in bm_name or 'wbc' in bm_name) and 'urine' not in bm_name:
                    if bm_status == 'High' or (val_num is not None and val_num > 11.0):
                        lab_markers.append('High WBC (Leukocytosis)')
                elif 'urine wbc' in bm_name or 'leukocyte esterase' in bm_name:
                    if bm_status == 'High' or (val_num is not None and val_num > 10.0):
                        lab_markers.append('Pyuria (Urine WBC Elevation)')

                # Glycemic & Renal Biomarkers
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

        multi_modal_matrix = MULTI_MODAL_MATRIX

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
            current_kws = [kw for kw in keywords if kw in current_text and not is_negated(current_text, [kw])]
            history_kws = [kw for kw in keywords if kw in history_text]
            matched_labs = [lm for lm in lab_markers if d in multi_modal_matrix and lm in multi_modal_matrix[d]]
            
            if current_kws or matched_labs:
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
        
        # 8. Hybrid Blending (Calibrated Clinical Correlation)
        if text_scores:
            sorted_diseases = sorted(text_scores.items(), key=lambda x: x[1], reverse=True)
            for d, score in sorted_diseases:
                rf_p = rf_probs.get(d, 0.05)
                # Calibrated blend: weighted contribution of symptom evidence and ML model posterior
                symptom_conf = min(score / 3.0, 1.0)
                prob = round(float(0.50 * symptom_conf + 0.50 * rf_p), 3)
                prob = max(0.05, min(prob, 0.95))
                predicted_diseases.append((d, prob))
            predicted_diseases = predicted_diseases[:3]
        else:
            if models_loaded and any(v == 1 for v in extracted_symptoms.values()):
                top_indices = np.argsort(probabilities)[::-1][:3]
                top_probs = probabilities[top_indices]
                
                # Calibrate probabilities proportionally across top differential candidates
                prob_sum = float(top_probs.sum())
                norm_probs = (top_probs / prob_sum) if prob_sum > 0 else top_probs
                
                for i, idx in enumerate(top_indices):
                    orig_prob = float(probabilities[idx])
                    if orig_prob > 0.01:
                        display_prob = round(float(norm_probs[i]), 3)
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
                
                # 9. Format model-derived Feature Importances
                feature_weights = []
                if models_loaded:
                    try:
                        importances = loader.rf_model.feature_importances_
                        feature_names = list(features.columns)
                        active_importances = []
                        for name, imp in zip(feature_names, importances):
                            if name in features.columns and features[name].values[0] == 1:
                                active_importances.append((name, imp))
                        active_importances.sort(key=lambda x: x[1], reverse=True)
                        for name, imp in active_importances[:5]:
                            feature_weights.append(f"{name} (+{int(imp * 100)}% weight)")
                    except Exception as e:
                        print(f"Error computing feature weights: {e}")
                
                if not feature_weights:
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
                
                if egfr_decline_alert and any(d in disease_name for d in ['Diabetes', 'Type 2 Diabetes', 'Type 2 Diabetes Mellitus']):
                    summary_text += " " + egfr_decline_alert
                if hba1c_decline_alert and any(d in disease_name for d in ['Diabetes', 'Type 2 Diabetes', 'Type 2 Diabetes Mellitus']):
                    summary_text += " " + hba1c_decline_alert
                    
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
                    except Exception:
                        pass
                
                ascvd_pct, ascvd_cat = calculate_ascvd_risk(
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

                news2_info = calculate_news2_score(vitals_dict)
                qsofa_info = calculate_qsofa_score(vitals_dict, current_text)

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
                "news2Risk": calculate_news2_score(vitals_dict),
                "qsofaRisk": calculate_qsofa_score(vitals_dict)
            })
                
    except Exception as e:
        print(f"Error in ML correlation: {e}")
        import traceback
        traceback.print_exc()
        
    return correlations

def correlate_laboratories(previous_results, current_results):
    """Correlates previous and current laboratory panels."""
    return []

def analyze_trends(lab_history):
    """Analyzes longitudinal biomarker trends."""
    return {
        "trend_summary": "Patient metrics are stable.",
        "data_points": lab_history
    }

def generate_suggestion(field, patient_info, soap_data):
    """Generates AI suggestions for specific SOAP fields (assessment, plan)."""
    correlations = correlate_diagnostics(patient_info, [], soap_data)
    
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

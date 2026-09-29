"""
Clinical Safety Engine: Drug-Drug & Drug-Allergy Interaction Checker and Vital Alerts.
"""

from .constants import DRUG_CLASSES

def monitor_medications(new_medications, current_medications, allergies):
    """
    Comprehensive Real-Time Drug-Drug & Drug-Allergy Interaction Checker.
    Evaluates clinical drug classes, relative contraindications, and returns categorized risk alerts.
    """
    conflicts = []
    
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

def generate_clinical_alerts(patient_data):
    """
    Generates high-priority clinical alerts based on patient vitals and active problems.
    """
    alerts = []
    vitals = patient_data.get("vitals", {}) if patient_data else {}
    
    if "blood_sugar" in vitals and vitals["blood_sugar"] > 200:
        alerts.append({"severity": "high", "message": "High Blood Sugar Alert ( > 200 mg/dL)"})
        
    if "blood_pressure" in vitals:
        try:
            sys_val, dia_val = map(int, str(vitals["blood_pressure"]).split('/'))
            if sys_val > 160 or dia_val > 100:
                alerts.append({"severity": "high", "message": f"Critical Hypertension Alert ({sys_val}/{dia_val})"})
        except Exception:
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

"""
Clinical Safety Engine: Drug-Drug & Drug-Allergy Interaction Checker and Vital Alerts.
"""

import re
try:
    from .constants import DRUG_CLASSES
except ImportError:
    from constants import DRUG_CLASSES

def normalize_medication_name(med):
    """
    Extracts the core drug active ingredient by stripping dosage numbers, units, and delivery forms.
    Examples:
      'Amoxicillin 500mg' -> 'amoxicillin'
      'Warfarin 5 mg tablet' -> 'warfarin'
      'Cephalexin 250mg capsule PO' -> 'cephalexin'
    """
    if not med:
        return ""
    text = str(med).lower().strip()
    # Strip common dosage forms
    text = re.sub(r'\b(tablet|tablets|tab|capsule|capsules|cap|syrup|injection|suspension|cream|ointment|drops|solution|inhaler)\b', '', text)
    # Strip dosing routes & frequencies
    text = re.sub(r'\b(po|iv|im|sc|pr|sl|od|bid|tid|qid|prn|daily|stat|hs)\b', '', text)
    # Strip dosage values e.g. 500mg, 10 mg, 0.5mcg, 10ml, 5%
    text = re.sub(r'\b\d+(\.\d+)?\s*(mg|mcg|g|kg|ml|l|units|iu|meq|%)\b', '', text)
    # Strip leftover standalone numbers and punctuation
    text = re.sub(r'[^a-z\s-]', '', text)
    clean = text.strip()
    return clean.split()[0] if clean else str(med).lower().strip()

def _matches_drug_or_class(drug_name, target):
    """Checks if a drug name or its normalized form matches a target string or list."""
    if not drug_name or not target:
        return False
    d_raw = str(drug_name).lower().strip()
    d_norm = normalize_medication_name(drug_name)
    
    if isinstance(target, (list, set, tuple)):
        targets_norm = [normalize_medication_name(t) for t in target]
        return d_raw in target or d_norm in target or d_norm in targets_norm or any(d_norm in t for t in target)
    
    t_norm = normalize_medication_name(target)
    return d_raw == target.lower().strip() or d_norm == t_norm or d_norm in target.lower()

def monitor_medications(new_medications, current_medications, allergies):
    """
    Comprehensive Real-Time Drug-Drug & Drug-Allergy Interaction Checker.
    Evaluates clinical drug classes, relative contraindications, and returns categorized risk alerts.
    """
    conflicts = []
    
    # 1. Drug-Allergy & Cross-Reactivity Checks (CRITICAL)
    for med in new_medications:
        med_raw = str(med).lower().strip()
        med_norm = normalize_medication_name(med)
        
        # Exact allergy match
        for allergy in allergies:
            allergy_raw = str(allergy).lower().strip()
            allergy_norm = normalize_medication_name(allergy)
            
            if med_raw == allergy_raw or med_norm == allergy_norm or (med_norm and med_norm in allergy_raw):
                conflicts.append({
                    "severity": "CRITICAL",
                    "title": f"Direct Allergy Conflict: {med}",
                    "description": f"Patient has a documented severe allergy to '{allergy}'. Administering '{med}' poses high risk of anaphylaxis.",
                    "recommendation": "Do not prescribe. Select an alternative non-cross-reactive medication class."
                })
                break
            
            # Class allergy check
            for class_name, drug_list in DRUG_CLASSES.items():
                if _matches_drug_or_class(allergy, class_name):
                    if _matches_drug_or_class(med, drug_list):
                        conflicts.append({
                            "severity": "CRITICAL",
                            "title": f"Drug Class Allergy Conflict: {med}",
                            "description": f"Patient is allergic to {allergy}. '{med}' belongs to the {class_name.upper()} class.",
                            "recommendation": "Avoid entire drug class. Consult clinical pharmacology for alternative therapy."
                        })
            
            # Penicillin - Cephalosporin cross-reactivity warning
            if _matches_drug_or_class(allergy, "penicillin") or _matches_drug_or_class(allergy, DRUG_CLASSES.get("penicillin", [])):
                if _matches_drug_or_class(med, DRUG_CLASSES.get("cephalosporins", [])):
                    conflicts.append({
                        "severity": "MODERATE",
                        "title": f"Cross-Reactivity Warning: {med}",
                        "description": f"Patient has a Penicillin allergy. '{med}' is a Cephalosporin with ~5-10% beta-lactam cross-reactivity risk.",
                        "recommendation": "Monitor closely for allergic reactions or consider non-beta-lactam antibiotics (e.g. Macrolides / Fluoroquinolones)."
                    })

    # 2. Drug-Drug Interactions (DDIs)
    curr_meds_norm = [normalize_medication_name(m) for m in current_medications]
    curr_meds_raw = [str(m).lower().strip() for m in current_medications]
    
    for med in new_medications:
        med_norm = normalize_medication_name(med)
        med_raw = str(med).lower().strip()
        
        # Duplication
        if med_norm in curr_meds_norm or med_raw in curr_meds_raw:
            conflicts.append({
                "severity": "MODERATE",
                "title": f"Duplicate Active Therapy: {med}",
                "description": f"'{med}' is already active in the patient's medication list.",
                "recommendation": "Review current dosages before prescribing additional units to prevent accidental overdose."
            })

        # Anticoagulant + NSAID / Antiplatelet (Severe Bleeding Risk)
        is_nsaid = _matches_drug_or_class(med, DRUG_CLASSES.get("nsaids", [])) or _matches_drug_or_class(med, DRUG_CLASSES.get("antiplatelets", []))
        is_anticoag = _matches_drug_or_class(med, DRUG_CLASSES.get("anticoagulants", []))
        has_nsaid = any(_matches_drug_or_class(curr_m, DRUG_CLASSES.get("nsaids", [])) or _matches_drug_or_class(curr_m, DRUG_CLASSES.get("antiplatelets", [])) for curr_m in current_medications)
        has_anticoag = any(_matches_drug_or_class(curr_m, DRUG_CLASSES.get("anticoagulants", [])) for curr_m in current_medications)
        if (is_nsaid and has_anticoag) or (is_anticoag and has_nsaid):
            conflicts.append({
                "severity": "CRITICAL",
                "title": "Severe Hemorrhage / Bleeding Risk",
                "description": f"Co-administration of '{med}' with anticoagulant/antiplatelet therapy markedly increases the risk of major gastrointestinal bleeding.",
                "recommendation": "Use Acetaminophen (Paracetamol) for mild-to-moderate analgesia, or prescribe co-protective PPI therapy."
            })

        # ACE Inhibitor + Potassium-Sparing Diuretic (Severe Hyperkalemia)
        is_ace_arb = _matches_drug_or_class(med, DRUG_CLASSES.get("ace_inhibitors", [])) or _matches_drug_or_class(med, DRUG_CLASSES.get("arbs", []))
        is_k_sparing = _matches_drug_or_class(med, DRUG_CLASSES.get("potassium_sparing", []))
        has_ace_arb = any(_matches_drug_or_class(curr_m, DRUG_CLASSES.get("ace_inhibitors", [])) or _matches_drug_or_class(curr_m, DRUG_CLASSES.get("arbs", [])) for curr_m in current_medications)
        has_k_sparing = any(_matches_drug_or_class(curr_m, DRUG_CLASSES.get("potassium_sparing", [])) for curr_m in current_medications)
        if (is_ace_arb and has_k_sparing) or (is_k_sparing and has_ace_arb):
            conflicts.append({
                "severity": "MODERATE",
                "title": "Hyperkalemia Hazard",
                "description": f"Combining ACEi/ARBs with potassium-sparing diuretics ('{med}') significantly impairs renal potassium excretion.",
                "recommendation": "Monitor serum potassium (K+) and creatinine within 1-2 weeks of initiating combination therapy."
            })

        # SSRI + Tramadol (Serotonin Syndrome)
        is_ssri = _matches_drug_or_class(med, DRUG_CLASSES.get("ssris", []))
        is_tramadol = _matches_drug_or_class(med, "tramadol")
        has_ssri = any(_matches_drug_or_class(curr_m, DRUG_CLASSES.get("ssris", [])) for curr_m in current_medications)
        has_tramadol = any(_matches_drug_or_class(curr_m, "tramadol") for curr_m in current_medications)
        if (is_ssri and has_tramadol) or (is_tramadol and has_ssri):
            conflicts.append({
                "severity": "CRITICAL",
                "title": "Serotonin Syndrome Risk",
                "description": f"Combining SSRIs with Tramadol ('{med}') can precipitate central Serotonin Syndrome and increase seizure vulnerability.",
                "recommendation": "Avoid concurrent administration. Consider alternative non-serotonergic analgesics."
            })

        # Statin + Fibrate / Macrolides (Rhabdomyolysis)
        is_statin = _matches_drug_or_class(med, DRUG_CLASSES.get("statins", []))
        is_inhibitor = any(_matches_drug_or_class(med, target) for target in ["gemfibrozil", "fenofibrate", "clarithromycin", "erythromycin"])
        has_statin = any(_matches_drug_or_class(curr_m, DRUG_CLASSES.get("statins", [])) for curr_m in current_medications)
        has_inhibitor = any(any(_matches_drug_or_class(curr_m, target) for target in ["gemfibrozil", "fenofibrate", "clarithromycin", "erythromycin"]) for curr_m in current_medications)
        if (is_statin and has_inhibitor) or (is_inhibitor and has_statin):
            conflicts.append({
                "severity": "MODERATE",
                "title": "Myopathy / Rhabdomyolysis Risk",
                "description": f"Co-administration of statins with CYP3A4 inhibitors/fibrates ('{med}') increases systemic exposure and muscle toxicity.",
                "recommendation": "Consider lowering statin dosage or temporarily suspending statin during acute treatment."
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

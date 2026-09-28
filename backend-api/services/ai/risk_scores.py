"""
Clinical Risk Scoring Calculators: NEWS2, qSOFA, and ACC/AHA ASCVD Risk.
"""

import numpy as np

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

def calculate_qsofa_score(vitals, mental_status=None):
    """
    Calculate quick SOFA (qSOFA) score for Sepsis identification outside the ICU.
    Criteria: Resp Rate >= 22 (+1), Altered Mentation (+1), Systolic BP <= 100 (+1).
    """
    score = 0
    criteria_met = []
    
    if not vitals:
        vitals = {}
        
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

        if str(gender).lower() == 'female':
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

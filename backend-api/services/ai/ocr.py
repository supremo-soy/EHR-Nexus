"""
Clinical Document & Laboratory Report OCR Text Extraction Engine.
Provides universal multi-modal extraction across standard panels, dynamic structural parsing,
and automated Clinical AI Impression generation.
"""

import re
from .constants import PANEL_DEFS

IGNORE_METADATA_WORDS = {
    'doctor', 'dr', 'dr.', 'patient', 'name', 'date', 'time', 'hospital', 'clinic',
    'page', 'id', 'sample', 'specimen', 'age', 'sex', 'gender', 'phone', 'tel',
    'address', 'signature', 'medication', 'physician', 'registered', 'technologist',
    'pathologist', 'license', 'received', 'verified', 'reported', 'collected', 'status'
}

def clean_ocr_line(line):
    # Remove leading noise, bullets, brackets
    cleaned = re.sub(r'^[oO0\-\*\•\|\:\>\)\.\~\_]+\s*', '', line.strip())
    # Clean OCR misread of colons
    cleaned = re.sub(r'\b(or|of|at|is)\s+(?=[0-9])', ': ', cleaned, flags=re.IGNORECASE)
    return cleaned

def generate_clinical_impression(biomarkers):
    """
    Synthesizes a structured AI clinical impression from parsed biomarkers,
    categorizing findings by physiological system and highlighting abnormal flags.
    """
    if not biomarkers:
        return "No diagnostic biomarkers were detected in the provided document text."

    abnormal_high = [b for b in biomarkers if b.get('status') == 'High']
    abnormal_low = [b for b in biomarkers if b.get('status') == 'Low']
    total = len(biomarkers)
    abnormal_count = len(abnormal_high) + len(abnormal_low)

    sentences = []
    if abnormal_count > 0:
        sentences.append(f"Automated Clinical Evaluation: Identified {abnormal_count} abnormal parameter(s) out of {total} recognized biomarker(s).")
    else:
        sentences.append(f"Automated Clinical Evaluation: All {total} recognized laboratory parameter(s) fall within standard reference intervals.")

    system_abnormalities = {}
    for b in abnormal_high:
        sys_name = b.get('system', 'General')
        system_abnormalities.setdefault(sys_name, []).append(f"Elevated {b['name']} ({b['value']}, Ref: {b['referenceRange']})")

    for b in abnormal_low:
        sys_name = b.get('system', 'General')
        system_abnormalities.setdefault(sys_name, []).append(f"Decreased {b['name']} ({b['value']}, Ref: {b['referenceRange']})")

    for sys_name, findings in system_abnormalities.items():
        if sys_name != 'General':
            sentences.append(f"[{sys_name} Profile]: {'; '.join(findings)}.")
        else:
            sentences.append(f"Significant Findings: {'; '.join(findings)}.")

    interpretations = []
    names_lower = [b['name'].lower() for b in abnormal_high + abnormal_low]

    if any(k in n for n in names_lower for k in ['alt', 'sgpt', 'ast', 'sgot', 'bilirubin', 'alkaline phosphatase']):
        interpretations.append("Hepatic indicators suggest hepatocellular inflammation or biliary alteration; consider liver function monitoring and clinical correlation with abdominal history.")

    if any(k in n for n in names_lower for k in ['prothrombin', 'pt', 'inr', 'aptt', 'coagulation']):
        interpretations.append("Coagulation profile alteration noted; review anticoagulant history and screen for hemostatic or bleeding risks.")

    if any(k in n for n in names_lower for k in ['creatinine', 'bun', 'gfr', 'uric acid']):
        interpretations.append("Renal clearance metrics indicate altered glomerular filtration; assess hydration status and review nephrotoxic medications.")

    if any(k in n for n in names_lower for k in ['wbc', 'crp', 'neutrophil', 'esr']):
        interpretations.append("Inflammatory and hematologic markers indicate potential systemic inflammatory response or infection.")

    if any(k in n for n in names_lower for k in ['glucose', 'hba1c']):
        interpretations.append("Glycemic markers reflect altered metabolic regulation; correlate with diabetic management protocol.")

    if any(k in n for n in names_lower for k in ['troponin', 'bnp', 'ck-mb']):
        interpretations.append("Cardiovascular biomarkers indicate potential myocardial strain or injury; clinical review recommended.")

    if any(k in n for n in names_lower for k in ['tsh', 'thyroxine', 'ft4', 'ft3']):
        interpretations.append("Thyroid indices deviate from euthyroid reference range; clinical endocrine follow-up advised.")

    if interpretations:
        sentences.append(" ".join(interpretations))
    elif abnormal_count > 0:
        sentences.append("Recommend clinical correlation with patient symptoms, physical examination, and repeat longitudinal testing as appropriate.")

    return " ".join(sentences)

def parse_and_extract_lab_document(text_content):
    """
    Automated OCR/Text Clinical Parser to extract structured biomarkers,
    evaluate reference bounds, and generate AI clinical impression.
    """
    if not text_content or not text_content.strip():
        return {
            "biomarkers": [],
            "detectedCount": 0,
            "summary": "No document text content provided.",
            "impression": "No text provided for analysis."
        }

    biomarkers = []
    found_names = set()
    consumed_line_indices = set()
    raw_lines = text_content.split('\n')
    lines = [clean_ocr_line(l) for l in raw_lines if l.strip()]

    # 1. Extended Dictionary Matching
    # Sort panels by longest key first to avoid partial collision (e.g. 'pt inr' before 'pt')
    sorted_panels = sorted(PANEL_DEFS, key=lambda p: max(len(k) for k in p['keys']), reverse=True)

    for p in sorted_panels:
        if p["name"] in found_names:
            continue
        for k in sorted(p["keys"], key=len, reverse=True):
            matched = False
            for idx, line in enumerate(lines):
                if idx in consumed_line_indices:
                    continue

                # Don't match patient PT to a control line if another line exists
                if "control" in line.lower() and "patient" not in line.lower() and p["name"].startswith("Prothrombin Time"):
                    continue

                # Check for key in current line
                if re.search(rf'(?:^|[\W_]){re.escape(k)}(?:[\W_]|$)', line.lower()):
                    combined = line
                    consumed_indices = [idx]
                    # Look ahead 1 line if current line has no number
                    if not re.search(r'[0-9]+(?:\.[0-9]+)?', line) and idx + 1 < len(lines):
                        combined += ' ' + lines[idx + 1]
                        consumed_indices.append(idx + 1)

                    # Pattern: Key + optional separator + optional qualifier (<, >, less than) + number
                    m = re.search(rf'{re.escape(k)}[^\d\n\r]*?(less\s+than|greater\s+than|[<>])?\s*([0-9]+(?:\.[0-9]+)?)', combined.lower())
                    if not m:
                        m = re.search(r'(?:less\s+than|greater\s+than|[<>])?\s*([0-9]+(?:\.[0-9]+)?)', combined.lower())

                    if m:
                        qualifier = m.group(1) or ''
                        val_str = m.group(2)
                        try:
                            val_num = float(val_str)
                            # Exclude barcode numbers (over 10,000 for unitless or sec)
                            if val_num > 10000 and p['unit'] in ['sec', '']:
                                continue

                            status = "Normal"
                            if val_num < p["low"]:
                                status = "Low"
                            elif val_num > p["high"]:
                                status = "High"

                            unit_str = f" {p['unit']}" if p['unit'] else ""
                            disp_val = f"{qualifier} {val_str}".strip() + unit_str
                            ref_range = f"{p['low']} - {p['high']}{unit_str}".strip()

                            biomarkers.append({
                                "name": p["name"],
                                "value": disp_val,
                                "referenceRange": ref_range,
                                "status": status,
                                "system": p.get("system", "General")
                            })
                            found_names.add(p["name"])
                            consumed_line_indices.update(consumed_indices)
                            matched = True
                            break
                        except Exception:
                            pass
            if matched:
                break

    # 2. Universal Dynamic Fallback for Any Other Unlisted Test
    for idx, line in enumerate(lines):
        if idx in consumed_line_indices:
            continue
        line_clean = line.strip()
        if not line_clean or len(line_clean) < 4:
            continue

        # Skip if line was already used by a dictionary match
        if any(b["name"].lower() in line_clean.lower() for b in biomarkers):
            continue

        # A: Qualitative universal check (e.g. Dengue NS1: Negative, Hepatitis B: Non-Reactive)
        q_match = re.search(r'^[\s\W]*([A-Za-z0-9\s\(\)\/\-\+]{2,40}?)\s*[:=\-]\s*(positive|negative|reactive|non-reactive|normal|abnormal|detected|not detected|present|absent)\b', line_clean, re.IGNORECASE)
        if q_match:
            test_name = q_match.group(1).strip()
            if not any(ig in test_name.lower().split() for ig in IGNORE_METADATA_WORDS) and test_name not in found_names:
                val = q_match.group(2).title()
                status = "Normal" if val.lower() in ['negative', 'non-reactive', 'normal', 'not detected', 'absent'] else "High"
                biomarkers.append({
                    "name": test_name.title(),
                    "value": val,
                    "referenceRange": "Negative / Non-Reactive",
                    "status": status,
                    "system": "Diagnostic Serology"
                })
                found_names.add(test_name)
                continue

        # B: Quantitative universal check (e.g. Cortisol: 14.2 mcg/dL (Ref: 5.0 - 23.0), Prolactin: 28.5 ng/mL)
        n_match = re.search(r'^[\s\W]*([A-Za-z\s\(\)\/\-\+]{2,40}?)\s*[:=\-]\s*([0-9]+(?:\.[0-9]+)?)\s*([a-zA-Z\%\/\^0-9\.\-]+)?(?:\s*\(?(?:ref|range)?\s*[:=\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*[-–—to]+\s*([0-9]+(?:\.[0-9]+)?)\)?)?', line_clean, re.IGNORECASE)
        if n_match:
            test_name = n_match.group(1).strip()
            if not any(ig in test_name.lower().split() for ig in IGNORE_METADATA_WORDS) and test_name not in found_names:
                try:
                    val_num = float(n_match.group(2))
                    unit = n_match.group(3) or ""
                    low = float(n_match.group(4)) if n_match.group(4) else None
                    high = float(n_match.group(5)) if n_match.group(5) else None
                    status = "Normal"
                    ref_str = "Observed Parameter"
                    if low is not None and high is not None:
                        ref_str = f"{low} - {high} {unit}".strip()
                        if val_num < low:
                            status = "Low"
                        elif val_num > high:
                            status = "High"

                    disp_val = f"{val_num} {unit}".strip()
                    biomarkers.append({
                        "name": test_name.title(),
                        "value": disp_val,
                        "referenceRange": ref_str,
                        "status": status,
                        "system": "Specialized Panel"
                    })
                    found_names.add(test_name)
                except Exception:
                    pass

    impression = generate_clinical_impression(biomarkers)
    count = len(biomarkers)

    return {
        "biomarkers": biomarkers,
        "detectedCount": count,
        "summary": f"Smart Universal Parser Extracted {count} clinical laboratory parameters." if count else "No standard clinical biomarkers recognized in document text.",
        "impression": impression
    }


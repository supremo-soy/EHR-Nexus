"""
Clinical Document & Laboratory Report OCR Text Extraction Engine.
"""

import re
from .constants import PANEL_DEFS

def parse_and_extract_lab_document(text_content):
    """
    Automated OCR/Text Clinical Parser to extract structured biomarkers and evaluate reference bounds.
    """
    if not text_content:
        return {
            "biomarkers": [],
            "detectedCount": 0,
            "summary": "No document text content provided."
        }

    biomarkers = []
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
                # Match pattern like: "WBC: 12.5" or "Hemoglobin (Hgb): 10.5 g/dL" or "Glucose = 110"
                pattern = rf"\b{re.escape(k)}\b(?:\s*\([^)]*\))?\)?\s*[:=\-]?\s*([0-9]+\.?[0-9]*)"
                match = re.search(pattern, line_clean)
                if match:
                    try:
                        val = float(match.group(1))
                        tail = line.strip()[match.end():]
                        unit_match = re.match(r'\s*(mg/dL|mmol/L|g/dL|mL/min/1\.73m[\u00b22]|ng/mL|pg/mL|K/uL|10\^9/L|U/L|mIU/L|%)', tail, re.IGNORECASE)
                        unit = unit_match.group(1) if unit_match else None
                        range_match = re.search(r'(?:ref(?:erence)?|range|\()[\s:]*([0-9]+(?:\.[0-9]+)?\s*[-\u2013]\s*[0-9]+(?:\.[0-9]+)?)', tail, re.IGNORECASE)
                        biomarkers.append({
                            'name': p['name'], 'value': val, 'unit': unit,
                            'referenceRange': range_match.group(1) if range_match else None,
                            'status': 'uninterpreted', 'sourceText': line.strip()
                        })
                        found_names.add(p["name"])
                        break
                    except Exception:
                        pass

    return {
        "biomarkers": biomarkers,
        "detectedCount": len(biomarkers),
        "summary": f"Smart OCR Extracted {len(biomarkers)} clinical laboratory parameters." if biomarkers else "No standard clinical biomarkers recognized in document text."
    }

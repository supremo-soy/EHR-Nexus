# Reference ranges for common laboratory biomarkers.
# Each range defines 'low', 'high', and 'unit'.

REFERENCE_RANGES = {
    "hba1c": {"low": 4.0, "high": 5.6, "unit": "%"},
    "fasting blood glucose": {"low": 70, "high": 99, "unit": "mg/dL"},
    "fasting blood sugar": {"low": 70, "high": 99, "unit": "mg/dL"},
    "white blood cells": {"low": 4.0, "high": 11.0, "unit": "x10^3/uL"},
    "white blood cell": {"low": 4.0, "high": 11.0, "unit": "x10^3/uL"},
    "wbc": {"low": 4.0, "high": 11.0, "unit": "x10^3/uL"},
    "platelets": {"low": 150, "high": 450, "unit": "x10^3/uL"},
    "platelet": {"low": 150, "high": 450, "unit": "x10^3/uL"},
    "hemoglobin": {"low": 12.0, "high": 17.5, "unit": "g/dL"},
    "cholesterol": {"low": 120, "high": 200, "unit": "mg/dL"},
    "total cholesterol": {"low": 120, "high": 200, "unit": "mg/dL"},
    "triglycerides": {"low": 50, "high": 150, "unit": "mg/dL"},
    "hdl": {"low": 40, "high": 60, "unit": "mg/dL"},
    "hdl cholesterol": {"low": 40, "high": 60, "unit": "mg/dL"},
    "ldl": {"low": 50, "high": 100, "unit": "mg/dL"},
    "ldl cholesterol": {"low": 50, "high": 100, "unit": "mg/dL"},
    "creatinine": {"low": 0.5, "high": 1.2, "unit": "mg/dL"},
    "egfr": {"low": 60, "high": 150, "unit": "mL/min/1.73m²"},
    "potassium": {"low": 3.5, "high": 5.0, "unit": "mEq/L"},
    "sodium": {"low": 135, "high": 145, "unit": "mEq/L"}
}

def analyze_biomarker(name, value, age=None, gender=None):
    """
    Checks if a biomarker value is 'Low', 'High', or 'Normal' based on reference ranges,
    adjusted dynamically for patient age and biological sex when provided.
    Returns status and reference range string.
    """
    name_clean = str(name).lower().strip()
    status = "Normal"
    ref_str = "N/A"
    
    # Demographic parsing
    parsed_age = None
    if age is not None:
        try:
            parsed_age = float(age)
        except (ValueError, TypeError):
            pass

    gender_norm = str(gender).lower().strip() if gender else ''
    is_female = 'f' in gender_norm
    is_male = 'm' in gender_norm and not is_female
    
    # Try to find a match in REFERENCE_RANGES
    matched_range = None
    # Longest name first, so 'hdl cholesterol' is not read as plain 'cholesterol'.
    for key, val in sorted(REFERENCE_RANGES.items(), key=lambda item: -len(item[0])):
        if key in name_clean:
            matched_range = val.copy()
            break
            
    if matched_range:
        low = matched_range["low"]
        high = matched_range["high"]
        unit = matched_range["unit"]

        # 1. Demographic adjustment: Hemoglobin
        if "hemoglobin" in name_clean:
            if parsed_age is not None and parsed_age < 12:
                low, high = 11.0, 14.5
            elif is_female:
                low, high = 12.0, 15.5
            elif is_male:
                low, high = 13.5, 17.5

        # 2. Demographic adjustment: Serum Creatinine
        elif "creatinine" in name_clean:
            if parsed_age is not None and parsed_age < 12:
                low, high = 0.3, 0.7
            elif is_female:
                low, high = 0.5, 1.1
            elif is_male:
                low, high = 0.7, 1.3

        # 3. Demographic adjustment: WBC
        elif "wbc" in name_clean or "white blood cells" in name_clean:
            if parsed_age is not None and parsed_age < 2:
                low, high = 6.0, 17.5
            elif parsed_age is not None and parsed_age < 12:
                low, high = 5.0, 14.5

        ref_str = f"{low} - {high} {unit}"
        
        try:
            val_num = float(str(value).replace('%','').strip())
            if val_num < low:
                status = "Low"
            elif val_num > high:
                status = "High"
        except:
            pass
            
    return status, ref_str

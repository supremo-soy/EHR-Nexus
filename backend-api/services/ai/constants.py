"""
Clinical Ontologies, Practice Guidelines, and Diagnostic Reference Constants.
"""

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

# Multi-Modal Disease-Biomarker Correlation Matrix
MULTI_MODAL_MATRIX = {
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

# Standard Clinical Laboratory Panel Ranges for OCR parsing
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

# Drug Classes for Drug-Drug and Allergy Interaction Screening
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

# Symptom keywords mapping dictionary
DEFAULT_SYMPTOMS_MAP = {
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

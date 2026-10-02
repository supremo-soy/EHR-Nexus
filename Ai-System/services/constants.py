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

# Standard Clinical Laboratory Panel Ranges for OCR parsing & Clinical Decision Support
PANEL_DEFS = [
    # Coagulation
    {"name": "Prothrombin Time (PT)", "keys": ["prothrombin time", "pt patient", "pt control", "pt"], "unit": "sec", "low": 11.0, "high": 13.5, "system": "Coagulation"},
    {"name": "International Normalized Ratio (INR)", "keys": ["pt inr", "prothrombin inr", "pt/inr", "inr"], "unit": "", "low": 0.8, "high": 1.2, "system": "Coagulation"},
    {"name": "Activated Partial Thromboplastin Time (aPTT)", "keys": ["aptt", "partial thromboplastin time", "ptt"], "unit": "sec", "low": 25.0, "high": 35.0, "system": "Coagulation"},
    {"name": "D-Dimer", "keys": ["d-dimer", "d dimer", "ddimer"], "unit": "mcg/mL", "low": 0.0, "high": 0.5, "system": "Coagulation"},

    # Liver Function (LFT)
    {"name": "Alanine Aminotransferase (ALT/SGPT)", "keys": ["alt (sgpt)", "alt/sgpt", "sgpt", "alt", "alanine aminotransferase", "alanine transaminase"], "unit": "U/L", "low": 7.0, "high": 56.0, "system": "Hepatic"},
    {"name": "Aspartate Aminotransferase (AST/SGOT)", "keys": ["ast (sgot)", "ast/sgot", "sgot", "ast", "aspartate aminotransferase", "aspartate transaminase"], "unit": "U/L", "low": 10.0, "high": 40.0, "system": "Hepatic"},
    {"name": "Total Bilirubin", "keys": ["total bilirubin", "t. bilirubin", "t-bilirubin", "bilirubin total", "bili total", "bilirubin"], "unit": "mg/dL", "low": 0.1, "high": 1.2, "system": "Hepatic"},
    {"name": "Direct Bilirubin", "keys": ["direct bilirubin", "d. bilirubin", "d-bilirubin", "conjugated bilirubin"], "unit": "mg/dL", "low": 0.0, "high": 0.3, "system": "Hepatic"},
    {"name": "Alkaline Phosphatase (ALP)", "keys": ["alkaline phosphatase", "alp", "alk phos"], "unit": "U/L", "low": 44.0, "high": 147.0, "system": "Hepatic"},
    {"name": "Serum Albumin", "keys": ["serum albumin", "albumin", "alb"], "unit": "g/dL", "low": 3.4, "high": 5.4, "system": "Hepatic"},
    {"name": "Total Protein", "keys": ["total protein", "t. protein", "serum protein"], "unit": "g/dL", "low": 6.0, "high": 8.3, "system": "Hepatic"},

    # Complete Blood Count (CBC)
    {"name": "White Blood Cell (WBC)", "keys": ["white blood cell", "white blood count", "leukocyte count", "leukocyte", "wbc"], "unit": "K/uL", "low": 4.5, "high": 11.0, "system": "Hematology"},
    {"name": "Hemoglobin (Hgb)", "keys": ["hemoglobin", "hgb", "hb"], "unit": "g/dL", "low": 12.0, "high": 17.5, "system": "Hematology"},
    {"name": "Hematocrit (Hct)", "keys": ["hematocrit", "packed cell volume", "hct", "pcv"], "unit": "%", "low": 36.0, "high": 50.0, "system": "Hematology"},
    {"name": "Platelets (PLT)", "keys": ["platelet count", "platelets", "platelet", "thrombocyte", "plt"], "unit": "K/uL", "low": 150.0, "high": 450.0, "system": "Hematology"},
    {"name": "Red Blood Cell (RBC)", "keys": ["red blood cell", "red blood count", "erythrocyte", "rbc"], "unit": "M/uL", "low": 4.2, "high": 5.9, "system": "Hematology"},
    {"name": "Mean Corpuscular Volume (MCV)", "keys": ["mean corpuscular volume", "mcv"], "unit": "fL", "low": 80.0, "high": 100.0, "system": "Hematology"},
    {"name": "Neutrophils", "keys": ["neutrophils", "neutrophil", "polys", "segs"], "unit": "%", "low": 40.0, "high": 75.0, "system": "Hematology"},
    {"name": "Lymphocytes", "keys": ["lymphocytes", "lymphocyte", "lymphs"], "unit": "%", "low": 20.0, "high": 45.0, "system": "Hematology"},
    {"name": "Monocytes", "keys": ["monocytes", "monocyte", "monos"], "unit": "%", "low": 2.0, "high": 10.0, "system": "Hematology"},
    {"name": "Eosinophils", "keys": ["eosinophils", "eosinophil", "eos"], "unit": "%", "low": 1.0, "high": 6.0, "system": "Hematology"},

    # Renal & Metabolic
    {"name": "Fasting Blood Glucose", "keys": ["fasting blood sugar", "fasting blood glucose", "blood sugar", "glucose", "fbg", "fbs"], "unit": "mg/dL", "low": 70.0, "high": 99.0, "system": "Metabolic"},
    {"name": "Hemoglobin A1c (HbA1c)", "keys": ["hemoglobin a1c", "glycated hemoglobin", "glycohemoglobin", "hba1c", "a1c"], "unit": "%", "low": 4.0, "high": 5.6, "system": "Metabolic"},
    {"name": "Serum Creatinine", "keys": ["serum creatinine", "creatinine", "creat", "cr"], "unit": "mg/dL", "low": 0.7, "high": 1.3, "system": "Renal"},
    {"name": "Blood Urea Nitrogen (BUN)", "keys": ["blood urea nitrogen", "urea nitrogen", "blood urea", "bun"], "unit": "mg/dL", "low": 7.0, "high": 20.0, "system": "Renal"},
    {"name": "Estimated GFR (eGFR)", "keys": ["estimated glomerular filtration rate", "glomerular filtration rate", "egfr", "gfr"], "unit": "mL/min", "low": 60.0, "high": 120.0, "system": "Renal"},
    {"name": "Serum Uric Acid", "keys": ["serum uric acid", "uric acid", "urate"], "unit": "mg/dL", "low": 3.5, "high": 7.2, "system": "Metabolic"},

    # Thyroid & Endocrine
    {"name": "Thyroid Stimulating Hormone (TSH)", "keys": ["thyroid stimulating hormone", "thyrotropin", "tsh"], "unit": "uIU/mL", "low": 0.4, "high": 4.0, "system": "Endocrine"},
    {"name": "Free Thyroxine (FT4)", "keys": ["free thyroxine", "free t4", "ft4"], "unit": "ng/dL", "low": 0.8, "high": 1.8, "system": "Endocrine"},
    {"name": "Free Triiodothyronine (FT3)", "keys": ["free triiodothyronine", "free t3", "ft3"], "unit": "pg/mL", "low": 2.3, "high": 4.2, "system": "Endocrine"},
    {"name": "Serum Cortisol", "keys": ["serum cortisol", "cortisol"], "unit": "mcg/dL", "low": 5.0, "high": 23.0, "system": "Endocrine"},

    # Lipids & Cardiovascular
    {"name": "Total Cholesterol", "keys": ["total cholesterol", "cholesterol", "chol"], "unit": "mg/dL", "low": 125.0, "high": 200.0, "system": "Cardiovascular"},
    {"name": "Triglycerides", "keys": ["triglycerides", "triglyceride", "tg"], "unit": "mg/dL", "low": 0.0, "high": 150.0, "system": "Cardiovascular"},
    {"name": "High-Density Lipoprotein (HDL)", "keys": ["high density lipoprotein", "hdl cholesterol", "hdl"], "unit": "mg/dL", "low": 40.0, "high": 100.0, "system": "Cardiovascular"},
    {"name": "Low-Density Lipoprotein (LDL)", "keys": ["low density lipoprotein", "ldl cholesterol", "ldl"], "unit": "mg/dL", "low": 0.0, "high": 100.0, "system": "Cardiovascular"},

    # Electrolytes
    {"name": "Sodium (Na+)", "keys": ["serum sodium", "sodium", "na+"], "unit": "mEq/L", "low": 135.0, "high": 145.0, "system": "Electrolytes"},
    {"name": "Potassium (K+)", "keys": ["serum potassium", "potassium", "k+"], "unit": "mEq/L", "low": 3.5, "high": 5.0, "system": "Electrolytes"},
    {"name": "Chloride (Cl-)", "keys": ["serum chloride", "chloride", "cl-"], "unit": "mEq/L", "low": 96.0, "high": 106.0, "system": "Electrolytes"},
    {"name": "Calcium (Ca2+)", "keys": ["serum calcium", "total calcium", "calcium", "ca2+"], "unit": "mg/dL", "low": 8.5, "high": 10.5, "system": "Electrolytes"},
    {"name": "Magnesium (Mg2+)", "keys": ["serum magnesium", "magnesium", "mg2+"], "unit": "mg/dL", "low": 1.7, "high": 2.2, "system": "Electrolytes"},

    # Cardiac & Inflammatory
    {"name": "Cardiac Troponin I", "keys": ["cardiac troponin i", "troponin i", "ctni", "troponin"], "unit": "ng/mL", "low": 0.0, "high": 0.04, "system": "Cardiovascular"},
    {"name": "Creatine Kinase-MB (CK-MB)", "keys": ["creatine kinase-mb", "ck-mb", "ckmb"], "unit": "ng/mL", "low": 0.0, "high": 5.0, "system": "Cardiovascular"},
    {"name": "Brain Natriuretic Peptide (BNP)", "keys": ["brain natriuretic peptide", "pro-bnp", "nt-probnp", "bnp"], "unit": "pg/mL", "low": 0.0, "high": 100.0, "system": "Cardiovascular"},
    {"name": "C-Reactive Protein (CRP)", "keys": ["c-reactive protein", "crp"], "unit": "mg/L", "low": 0.0, "high": 3.0, "system": "Inflammatory"},
    {"name": "Erythrocyte Sedimentation Rate (ESR)", "keys": ["erythrocyte sedimentation rate", "sed rate", "esr"], "unit": "mm/hr", "low": 0.0, "high": 20.0, "system": "Inflammatory"}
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

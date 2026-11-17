"""Condition profiles written from clinical guidelines, and guideline-based
additions to DDXPlus conditions.

DDXPlus has no laboratory values and lacks several conditions common in
Philippine outpatient care. These profiles fill those gaps. Each finding has a
strength rather than an invented percentage:

    defining   - a diagnostic criterion on its own (for example HbA1c >= 6.5%)
    key        - strongly suggests the condition
    supporting - makes the condition more likely
    weak       - slight support

`requires_any` lists findings of which at least one must be present before the
condition is suggested (for example fever for dengue).

STATUS: drafted from the cited sources by the engineering team. Every profile
must be reviewed and approved by a physician before clinical release.
"""

PREVALENCE_TIERS = ('common', 'occasional', 'rare')

PROFILES = {
    'Dengue': {
        'icd10': 'A97', 'prevalence': 'common', 'severity': 2,
        'sources': ['2009 WHO dengue case classification, adopted by the PH Dengue CPG 2023 (PCP/DOH)',
                    'PH Dengue CPG 2023, recommendations 2A and 2B (signs for in-hospital management)'],
        'requires_any': ['fever', 'measured fever'],
        'findings': {'dengue test positive': 'defining', 'fever': 'supporting', 'measured fever': 'supporting',
                     'low platelets': 'key', 'low white cell count': 'key', 'tourniquet test positive': 'key',
                     'eye pain': 'key', 'headache': 'supporting', 'muscle pain': 'supporting', 'joint pain': 'supporting',
                     'rash': 'supporting', 'nausea': 'supporting', 'vomiting': 'supporting', 'bleeding': 'supporting',
                     'abdominal pain': 'weak', 'raised liver enzymes': 'weak'},
        'warning_signs': ['vomiting', 'abdominal pain', 'fatigue', 'bleeding', 'reduced consciousness', 'confusion', 'enlarged liver',
                          'raised liver enzymes', 'low platelets', 'low blood pressure'],
        'warning_note': 'PH Dengue CPG 2023 recommendations 2A/2B: any one of these supports in-hospital management.',
    },
    'Hypertension': {
        'icd10': 'I10', 'prevalence': 'common', 'severity': 3,
        'sources': ['2020 Philippine CPG for hypertension (PHA/PSH): office BP >= 140/90 mmHg, confirmed on separate days'],
        'requires_any': ['high blood pressure reading', 'hypertension history'],
        'findings': {'high blood pressure reading': 'key', 'severely high blood pressure': 'key', 'hypertension history': 'defining',
                     'headache': 'weak', 'dizziness': 'weak'},
        'note': 'One elevated reading supports, but does not establish, the diagnosis; the guideline requires confirmation.',
    },
    'Type 2 Diabetes Mellitus': {
        'icd10': 'E11', 'prevalence': 'common', 'severity': 3,
        'sources': ['ADA Standards of Care: HbA1c >= 6.5%, fasting glucose >= 126 mg/dL, or random glucose >= 200 mg/dL with symptoms'],
        'requires_any': ['hba1c in diabetes range', 'fasting glucose in diabetes range', 'high blood glucose', 'diabetes history', 'excessive thirst'],
        'findings': {'hba1c in diabetes range': 'defining', 'fasting glucose in diabetes range': 'defining', 'high blood glucose': 'key',
                     'diabetes history': 'defining', 'excessive thirst': 'supporting', 'frequent urination': 'weak',
                     'weight loss': 'weak', 'fatigue': 'weak', 'hba1c in prediabetes range': 'supporting', 'obesity': 'weak'},
    },
    'Dyslipidemia': {
        'icd10': 'E78.5', 'prevalence': 'common', 'severity': 4,
        'sources': ['NCEP ATP III lipid categories'],
        'requires_any': ['high cholesterol level', 'high cholesterol history'],
        'findings': {'high cholesterol level': 'defining', 'high cholesterol history': 'defining'},
    },
    'Chronic Kidney Disease': {
        'icd10': 'N18', 'prevalence': 'occasional', 'severity': 3,
        'sources': ['KDIGO 2012/2024 CKD definition (eGFR < 60 for > 3 months, or markers of kidney damage)'],
        'requires_any': ['reduced egfr', 'raised creatinine', 'kidney disease history'],
        'findings': {'reduced egfr': 'defining', 'raised creatinine': 'key', 'kidney disease history': 'defining', 'high potassium': 'supporting',
                     'leg swelling': 'weak', 'swelling': 'weak', 'fatigue': 'weak', 'nausea': 'weak', 'loss of appetite': 'weak',
                     'diabetes history': 'weak', 'hypertension history': 'weak'},
        'note': 'A single reduced eGFR or raised creatinine can also reflect acute kidney injury; chronicity needs repeat testing.',
    },
    'Urinary Tract Infection (cystitis)': {
        'icd10': 'N39.0', 'prevalence': 'common', 'severity': 4,
        'sources': ['IDSA/ESCMID uncomplicated cystitis guidance; Columbia disease-symptom database (dysuria, hematuria) as cross-check'],
        'requires_any': ['painful urination', 'frequent urination', 'pyuria'],
        'findings': {'painful urination': 'key', 'frequent urination': 'supporting', 'suprapubic pain': 'supporting', 'pyuria': 'key',
                     'blood in urine': 'supporting', 'fever': 'weak'},
    },
    'Pyelonephritis': {
        'icd10': 'N10', 'prevalence': 'occasional', 'severity': 2,
        'sources': ['IDSA/ESCMID acute pyelonephritis guidance; Columbia disease-symptom database as cross-check'],
        'requires_any': ['flank pain', 'pyuria', 'painful urination'],
        'findings': {'flank pain': 'key', 'fever': 'key', 'measured fever': 'key', 'pyuria': 'key', 'painful urination': 'supporting',
                     'chills': 'supporting', 'vomiting': 'weak', 'nausea': 'weak', 'high white cell count': 'supporting'},
    },
    'Acute Gastroenteritis': {
        'icd10': 'A09', 'prevalence': 'common', 'severity': 4,
        'sources': ['WHO diarrhoeal disease definition (three or more loose stools in 24 hours)'],
        'requires_any': ['diarrhea', 'vomiting'],
        'findings': {'diarrhea': 'key', 'vomiting': 'supporting', 'nausea': 'supporting', 'abdominal pain': 'supporting',
                     'fever': 'weak', 'measured fever': 'weak', 'fatigue': 'weak'},
    },
    'Hypothyroidism': {
        'icd10': 'E03.9', 'prevalence': 'occasional', 'severity': 4,
        'sources': ['ATA hypothyroidism guidelines (raised TSH)'],
        'requires_any': ['high tsh', 'cold intolerance', 'weight gain'],
        'findings': {'high tsh': 'defining', 'fatigue': 'weak', 'weight gain': 'supporting', 'cold intolerance': 'supporting',
                     'constipation': 'weak', 'dry skin': 'weak', 'goiter': 'supporting', 'slow heart rate': 'weak'},
    },
    'Hyperthyroidism': {
        'icd10': 'E05.9', 'prevalence': 'occasional', 'severity': 3,
        'sources': ['ATA hyperthyroidism guidelines (suppressed TSH)'],
        'requires_any': ['low tsh', 'heat intolerance', 'tremor', 'goiter', 'palpitations'],
        'findings': {'low tsh': 'defining', 'palpitations': 'supporting', 'fast heart rate': 'supporting', 'weight loss': 'supporting',
                     'heat intolerance': 'supporting', 'tremor': 'supporting', 'goiter': 'supporting', 'sweating': 'weak',
                     'anxiety': 'weak', 'diarrhea': 'weak'},
    },
    'Heart Failure': {
        'icd10': 'I50.9', 'prevalence': 'occasional', 'severity': 2,
        'sources': ['ESC 2021 heart failure guidelines (typical symptoms and signs); Columbia database (orthopnea, JVD, rales) as cross-check'],
        'requires_any': ['shortness of breath', 'breathless on exertion', 'breathless lying flat', 'leg swelling'],
        'findings': {'breathless lying flat': 'key', 'neck vein distension': 'key', 'crackles': 'supporting', 'leg swelling': 'supporting',
                     'breathless on exertion': 'supporting', 'shortness of breath': 'supporting', 'fatigue': 'weak',
                     'heart failure history': 'defining', 'heart disease history': 'supporting', 'hypertension history': 'weak'},
    },
    'Stroke': {
        'icd10': 'I64', 'prevalence': 'occasional', 'severity': 1,
        'sources': ['AHA/ASA stroke recognition (BE-FAST); Columbia database (dysarthria, hemiplegia) as cross-check'],
        'requires_any': ['one-sided weakness', 'slurred speech'],
        'findings': {'one-sided weakness': 'key', 'slurred speech': 'key', 'sudden onset': 'supporting', 'numbness': 'supporting',
                     'confusion': 'supporting', 'reduced consciousness': 'supporting', 'double vision': 'weak', 'dizziness': 'weak',
                     'severely high blood pressure': 'supporting', 'hypertension history': 'weak'},
    },
}

# Guideline-based findings added to DDXPlus conditions (labs, vitals and
# findings DDXPlus does not record). Strengths follow the same scale.
# Risk factors use guideline sources (DDXPlus simulated risk-factor rates are unrealistic):
# GINA 2024 (asthma), GOLD 2024 (COPD), ACC/AHA chest pain guideline 2021 (coronary risk factors),
# Wells criteria for pulmonary embolism, WHO TB guidance (immunosuppression), DDXPlus condition
# definition for acute dystonic reactions (recent antipsychotic or antiemetic exposure).
CORONARY_RISK = {'heart disease history': 'supporting', 'smoker': 'weak', 'diabetes history': 'weak', 'hypertension history': 'weak',
                 'high cholesterol history': 'weak'}
DDXPLUS_ADDITIONS = {
    'Bronchospasm / acute asthma exacerbation': {'asthma history': 'key'},
    'Acute COPD exacerbation / infection': {'copd history': 'key', 'smoker': 'supporting', 'former smoker': 'supporting'},
    'Stable angina': dict(CORONARY_RISK),
    'Acute dystonic reactions': {'antipsychotic use': 'key'},
    'Pulmonary neoplasm': {'smoker': 'supporting', 'former smoker': 'weak'},
    'Spontaneous pneumothorax': {'smoker': 'weak'},
    'Pneumonia': {'crackles': 'key', 'low oxygen saturation': 'supporting', 'fast breathing': 'supporting', 'high white cell count': 'supporting',
                  'raised crp': 'supporting', 'measured fever': 'supporting'},
    'Possible NSTEMI / STEMI': {'raised troponin': 'defining', **CORONARY_RISK},
    'Unstable angina': {'raised troponin': 'supporting', **CORONARY_RISK},
    'Anemia': {'low hemoglobin': 'defining'},
    'Pulmonary embolism': {'low oxygen saturation': 'supporting', 'fast heart rate': 'supporting', 'fast breathing': 'supporting',
                           'recent immobility or surgery': 'key', 'past blood clot': 'key', 'cancer history': 'supporting'},
    'Atrial fibrillation': {'fast heart rate': 'supporting'},
    'Acute pulmonary edema': {'crackles': 'key', 'low oxygen saturation': 'supporting', 'fast breathing': 'supporting', 'neck vein distension': 'supporting'},
    'Tuberculosis': {'cough 2 weeks or more': 'key', 'night sweats': 'supporting', 'immunosuppressed': 'supporting'},
    'Influenza': {'measured fever': 'supporting'},
    'URTI': {'measured fever': 'weak'},
    'Anaphylaxis': {'low blood pressure': 'key'},
    'Myocarditis': {'raised troponin': 'supporting'},
    'Pericarditis': {'raised troponin': 'weak'},
}

# Philippine outpatient relevance of the DDXPlus conditions (prior tier), and
# conditions outside this clinic's scope. Requires physician review.
DDXPLUS_PREVALENCE = {
    'common': ['URTI', 'Influenza', 'Viral pharyngitis', 'Bronchitis', 'Pneumonia', 'GERD', 'Acute rhinosinusitis', 'Allergic sinusitis',
               'Bronchospasm / acute asthma exacerbation', 'Anemia', 'Acute otitis media', 'Tuberculosis'],
    'occasional': ['Acute COPD exacerbation / infection', 'Atrial fibrillation', 'Unstable angina', 'Stable angina', 'Possible NSTEMI / STEMI',
                   'Pulmonary embolism', 'Acute pulmonary edema', 'Pericarditis', 'Panic attack', 'Cluster headache', 'Acute laryngitis',
                   'Chronic rhinosinusitis', 'Inguinal hernia', 'Localized edema', 'Whooping cough', 'Spontaneous pneumothorax', 'Anaphylaxis',
                   'HIV (initial infection)', 'PSVT', 'Bronchiectasis', 'Pulmonary neoplasm', 'Myocarditis', 'SLE'],
    'rare': ['Boerhaave', 'Epiglottitis', 'Guillain-Barré syndrome', 'Myasthenia gravis', 'Sarcoidosis', 'Scombroid food poisoning',
             'Pancreatic neoplasm', 'Larygospasm', 'Spontaneous rib fracture', 'Acute dystonic reactions'],
}
OUT_OF_SCOPE = {
    'Ebola': 'Not endemic in the Philippines',
    'Chagas': 'Not endemic in the Philippines',
    'Croup': 'Pediatric condition; the current engine scope is adults',
    'Bronchiolitis': 'Pediatric condition; the current engine scope is adults',
}

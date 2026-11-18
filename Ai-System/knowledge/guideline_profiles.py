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

# Research-based additions (17 November 2026). Same status: draft pending physician review.
PROFILES.update({
    'Leptospirosis': {
        'icd10': 'A27.9', 'prevalence': 'occasional', 'severity': 2,
        'sources': ['PH Leptospirosis CPG 2010 (PSMID/PSN/PCCP), case definition p. 7, via PhilHealth policy recommendations',
                    'Admission criteria p. 10 (warning signs)'],
        'requires_any': ['floodwater exposure'],
        'findings': {'floodwater exposure': 'key', 'fever': 'supporting', 'measured fever': 'supporting', 'calf pain': 'key',
                     'conjunctival suffusion': 'key', 'muscle pain': 'supporting', 'chills': 'supporting', 'headache': 'supporting',
                     'abdominal pain': 'weak', 'jaundice': 'supporting', 'decreased urine output': 'supporting', 'raised creatinine': 'supporting',
                     'low platelets': 'weak', 'raised liver enzymes': 'weak'},
        'warning_signs': ['jaundice', 'abdominal pain', 'vomiting', 'diarrhea', 'decreased urine output', 'confusion', 'reduced consciousness',
                          'shortness of breath', 'coughing blood', 'low blood pressure'],
        'warning_note': 'PH Leptospirosis CPG 2010 (p. 10): any of these means the patient is best managed in hospital.',
    },
    'Typhoid Fever': {
        'icd10': 'A01.0', 'prevalence': 'occasional', 'severity': 2,
        'sources': ['WHO typhoid fever surveillance standards and clinical description (prolonged fever with abdominal symptoms)',
                    'PSMID 2017 typhoid CPG (official copy not obtained; pending physician check)'],
        'requires_any': ['prolonged fever', 'typhoid test positive'],
        'findings': {'typhoid test positive': 'key', 'prolonged fever': 'key', 'abdominal pain': 'supporting', 'headache': 'supporting',
                     'constipation': 'supporting', 'diarrhea': 'weak', 'coated tongue': 'supporting', 'enlarged spleen': 'supporting',
                     'enlarged liver': 'weak', 'loss of appetite': 'weak', 'fatigue': 'weak', 'low white cell count': 'weak', 'rash': 'weak'},
        'warning_signs': ['confusion', 'reduced consciousness', 'black stools', 'blood in stool', 'low blood pressure'],
        'warning_note': 'Possible complications (encephalopathy, intestinal bleeding or perforation, shock): urgent assessment.',
        'note': 'Widal and rapid antibody tests have limited accuracy; blood culture confirms.',
    },
    'Cellulitis or Skin Abscess': {
        'icd10': 'L03.9', 'prevalence': 'occasional', 'severity': 3,
        'sources': ['IDSA 2014 practice guideline for skin and soft tissue infections'],
        'requires_any': ['skin redness', 'pus or abscess'],
        'findings': {'skin redness': 'key', 'pus or abscess': 'key', 'swelling': 'supporting', 'fever': 'weak', 'measured fever': 'weak',
                     'chills': 'weak', 'high white cell count': 'weak'},
    },
    'Conjunctivitis': {
        'icd10': 'H10.9', 'prevalence': 'common', 'severity': 5,
        'sources': ['AAO Preferred Practice Pattern: Conjunctivitis'],
        'requires_any': ['red eyes', 'eye discharge'],
        'findings': {'red eyes': 'key', 'eye discharge': 'key', 'itchy eyes or nose': 'supporting', 'runny nose': 'weak'},
    },
    'Otitis Externa': {
        'icd10': 'H60.9', 'prevalence': 'occasional', 'severity': 5,
        'sources': ['AAO-HNSF Clinical Practice Guideline: Acute Otitis Externa (2014)'],
        'requires_any': ['ear pain', 'ear discharge', 'tragal tenderness'],
        'findings': {'tragal tenderness': 'key', 'ear pain': 'supporting', 'ear discharge': 'supporting', 'itching': 'weak'},
    },
    'Scabies': {
        'icd10': 'B86', 'prevalence': 'occasional', 'severity': 5,
        'sources': ['IACS 2020 consensus criteria for the diagnosis of scabies'],
        'requires_any': ['itching', 'itch worse at night', 'burrows'],
        'findings': {'burrows': 'key', 'itch worse at night': 'key', 'itching': 'supporting', 'rash': 'supporting', 'sick contact': 'supporting'},
    },
    'Tinea (Fungal Skin Infection)': {
        'icd10': 'B35.9', 'prevalence': 'common', 'severity': 5,
        'sources': ['AAD clinical guidance on tinea corporis/cruris'],
        'requires_any': ['ring-shaped rash'],
        'findings': {'ring-shaped rash': 'key', 'itching': 'supporting', 'rash': 'weak'},
    },
    'Viral Hepatitis': {
        'icd10': 'B19.9', 'prevalence': 'occasional', 'severity': 3,
        'sources': ['WHO hepatitis guidance (acute hepatitis clinical case definition: jaundice or raised ALT with compatible symptoms)'],
        'requires_any': ['jaundice', 'raised liver enzymes', 'dark urine'],
        'findings': {'jaundice': 'key', 'raised liver enzymes': 'key', 'dark urine': 'supporting', 'right upper abdominal pain': 'supporting',
                     'nausea': 'weak', 'loss of appetite': 'supporting', 'fatigue': 'weak', 'fever': 'weak'},
    },
    'Migraine': {
        'icd10': 'G43.9', 'prevalence': 'occasional', 'severity': 4,
        'sources': ['ICHD-3 (International Headache Society) criteria 1.1 and 1.2'],
        'requires_any': ['headache'],
        'findings': {'headache': 'weak', 'one-sided headache': 'supporting', 'throbbing headache': 'supporting', 'light sensitivity': 'key',
                     'sound sensitivity': 'supporting', 'nausea': 'supporting', 'vomiting': 'supporting', 'aura': 'key', 'recurrent headaches': 'supporting'},
        'warning_signs': ['sudden onset', 'confusion', 'one-sided weakness', 'slurred speech', 'measured fever', 'reduced consciousness'],
        'warning_note': 'Headache red flags (sudden or thunderclap onset, neurological deficit, fever, altered consciousness) need urgent evaluation for a secondary cause.',
    },
    'Tension-type Headache': {
        'icd10': 'G44.2', 'prevalence': 'common', 'severity': 5,
        'sources': ['ICHD-3 (International Headache Society) criteria 2.1-2.3'],
        'requires_any': ['headache'],
        'findings': {'headache': 'weak', 'band-like headache': 'key', 'bilateral headache': 'supporting', 'neck muscle tightness': 'supporting',
                     'stress': 'weak', 'recurrent headaches': 'weak'},
        'warning_signs': ['sudden onset', 'confusion', 'one-sided weakness', 'slurred speech', 'measured fever', 'reduced consciousness'],
        'warning_note': 'Headache red flags (sudden or thunderclap onset, neurological deficit, fever, altered consciousness) need urgent evaluation for a secondary cause.',
    },
    'Benign Paroxysmal Positional Vertigo': {
        'icd10': 'H81.1', 'prevalence': 'occasional', 'severity': 4,
        'sources': ['AAO-HNSF Clinical Practice Guideline: BPPV (2017)'],
        'requires_any': ['positional vertigo'],
        'findings': {'positional vertigo': 'key', 'dizziness': 'supporting', 'nausea': 'weak', 'vomiting': 'weak'},
        'warning_signs': ['one-sided weakness', 'slurred speech', 'double vision', 'severely high blood pressure'],
        'warning_note': 'Neurological signs with vertigo suggest a central cause such as stroke; urgent assessment.',
    },
    'Gout': {
        'icd10': 'M10.9', 'prevalence': 'occasional', 'severity': 4,
        'sources': ['2015 ACR/EULAR gout classification criteria'],
        'requires_any': ['joint swelling', 'big toe pain', 'joint pain'],
        'findings': {'big toe pain': 'key', 'joint swelling': 'supporting', 'joint pain': 'supporting', 'high uric acid': 'key',
                     'previous gout attacks': 'key', 'sudden onset': 'supporting'},
    },
    'Osteoarthritis': {
        'icd10': 'M19.9', 'prevalence': 'common', 'severity': 5,
        'sources': ['ACR clinical classification criteria for knee and hand osteoarthritis'],
        'requires_any': ['knee pain', 'joint pain'],
        'findings': {'knee pain': 'supporting', 'joint pain': 'supporting', 'joint stiffness': 'supporting', 'crepitus': 'key',
                     'pain worse with movement': 'weak', 'obesity': 'weak'},
    },
    'Mechanical Low Back Pain': {
        'icd10': 'M54.5', 'prevalence': 'common', 'severity': 5,
        'sources': ['ACP 2017 guideline for acute, subacute and chronic low back pain'],
        'requires_any': ['back pain'],
        'findings': {'back pain': 'key', 'pain worse with movement': 'supporting'},
        'warning_signs': ['measured fever', 'fever', 'weight loss', 'cancer history', 'numbness', 'limb weakness', 'immunosuppressed'],
        'warning_note': 'Back-pain red flags (fever, weight loss, cancer, immunosuppression, neurological deficit) need evaluation for a serious cause.',
    },
    'Gastritis or Dyspepsia': {
        'icd10': 'K30', 'prevalence': 'common', 'severity': 4,
        'sources': ['ACG/CAG 2017 clinical guideline on the management of dyspepsia'],
        'requires_any': ['epigastric pain', 'bloating'],
        'findings': {'epigastric pain': 'key', 'bloating': 'supporting', 'nausea': 'supporting', 'worse after eating': 'supporting',
                     'heartburn': 'weak', 'nsaid use': 'supporting', 'heavy alcohol use': 'weak'},
        'warning_signs': ['black stools', 'vomiting blood', 'weight loss', 'difficulty swallowing', 'low hemoglobin'],
        'warning_note': 'Dyspepsia alarm features (bleeding, weight loss, dysphagia, anemia) need endoscopic evaluation.',
    },
    'Peptic Ulcer Disease': {
        'icd10': 'K27.9', 'prevalence': 'occasional', 'severity': 3,
        'sources': ['ACG 2017 guideline on H. pylori and peptic ulcer disease'],
        'requires_any': ['epigastric pain', 'black stools', 'vomiting blood'],
        'findings': {'epigastric pain': 'key', 'pain relieved by eating': 'supporting', 'black stools': 'key', 'vomiting blood': 'key',
                     'nsaid use': 'supporting', 'nausea': 'weak', 'low hemoglobin': 'weak'},
        'warning_signs': ['black stools', 'vomiting blood', 'low blood pressure', 'fast heart rate'],
        'warning_note': 'Signs of upper GI bleeding: urgent assessment.',
    },
    'Gallstone Disease or Cholecystitis': {
        'icd10': 'K80.2', 'prevalence': 'occasional', 'severity': 3,
        'sources': ['Tokyo Guidelines 2018 (TG18) diagnostic criteria for acute cholecystitis'],
        'requires_any': ['right upper abdominal pain', 'murphy sign'],
        'findings': {'right upper abdominal pain': 'key', 'murphy sign': 'key', 'pain after fatty meals': 'supporting', 'nausea': 'supporting',
                     'vomiting': 'supporting', 'fever': 'supporting', 'measured fever': 'supporting', 'high white cell count': 'supporting',
                     'jaundice': 'weak'},
        'warning_signs': ['jaundice', 'measured fever', 'confusion', 'low blood pressure'],
        'warning_note': 'Fever with jaundice (with or without confusion or low blood pressure) suggests cholangitis: urgent referral.',
    },
    'Depression': {
        'icd10': 'F32.9', 'prevalence': 'occasional', 'severity': 3,
        'sources': ['PHQ-9 item content (Kroenke et al. 2001); WHO mhGAP Intervention Guide'],
        'requires_any': ['depressed mood', 'loss of interest'],
        'findings': {'depressed mood': 'key', 'loss of interest': 'key', 'sleep problems': 'supporting', 'fatigue': 'supporting',
                     'loss of appetite': 'weak', 'poor concentration': 'supporting', 'worthlessness': 'supporting', 'suicidal thoughts': 'supporting'},
        'warning_signs': ['suicidal thoughts'],
        'warning_note': 'Thoughts of death or self-harm: assess suicide risk now (WHO mhGAP).',
    },
    'Generalized Anxiety Disorder': {
        'icd10': 'F41.1', 'prevalence': 'occasional', 'severity': 4,
        'sources': ['GAD-7 item content (Spitzer et al. 2006); WHO mhGAP Intervention Guide'],
        'requires_any': ['excessive worry', 'anxiety'],
        'findings': {'excessive worry': 'key', 'anxiety': 'supporting', 'restlessness': 'supporting', 'irritability': 'supporting',
                     'sleep problems': 'supporting', 'poor concentration': 'weak', 'fatigue': 'weak', 'palpitations': 'weak'},
    },
    'Prediabetes': {
        'icd10': 'R73.03', 'prevalence': 'common', 'severity': 4,
        'sources': ['ADA Standards of Care: HbA1c 5.7-6.4% or fasting glucose 100-125 mg/dL'],
        'requires_any': ['hba1c in prediabetes range', 'fasting glucose in prediabetes range'],
        'findings': {'hba1c in prediabetes range': 'defining', 'fasting glucose in prediabetes range': 'defining', 'obesity': 'weak'},
    },
})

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


# --- Recommended tests -------------------------------------------------------
# Tests that help confirm or rule out a suggested condition. A test is shown as
# already on file when a verified result for one of `on_file` (canonical lab
# names from the document reader) or a recorded finding in `on_file_findings`
# exists. Suggesting tests is diagnostic support; the clinician decides what to
# order. Requires physician review.
TESTS = {
    'cbc': {'name': 'Complete blood count (CBC) with platelets', 'on_file': ['Hemoglobin (Hgb)', 'White Blood Cell (WBC)', 'Platelets (PLT)']},
    'dengue antigen': {'name': 'Dengue NS1 antigen or NS1/IgM/IgG rapid test', 'on_file': ['Dengue NS1 Antigen', 'Dengue IgM', 'Dengue IgG'],
                       'on_file_findings': ['dengue test positive']},
    'troponin': {'name': 'Troponin', 'on_file': ['Cardiac Troponin I']},
    'ecg': {'name': '12-lead ECG'},
    'chest x-ray': {'name': 'Chest X-ray'},
    'hba1c': {'name': 'HbA1c', 'on_file': ['Hemoglobin A1c (HbA1c)']},
    'fasting glucose': {'name': 'Fasting blood glucose', 'on_file': ['Fasting Blood Glucose']},
    'capillary glucose': {'name': 'Capillary blood glucose', 'on_file': ['Glucose', 'Fasting Blood Glucose']},
    'lipid profile': {'name': 'Lipid profile', 'on_file': ['Total Cholesterol', 'Low-Density Lipoprotein (LDL)']},
    'creatinine': {'name': 'Serum creatinine with eGFR', 'on_file': ['Serum Creatinine', 'Estimated GFR (eGFR)']},
    'electrolytes': {'name': 'Serum sodium and potassium', 'on_file': ['Sodium (Na+)', 'Potassium (K+)']},
    'urinalysis': {'name': 'Urinalysis', 'on_file': ['Urine Pus Cells', 'Urine RBC', 'Urine Protein', 'Urine Nitrite', 'Urine Leukocyte Esterase'],
                   'on_file_findings': ['pyuria']},
    'urine albumin': {'name': 'Urine albumin-to-creatinine ratio'},
    'urine culture': {'name': 'Urine culture'},
    'blood culture': {'name': 'Blood culture'},
    'sputum tb': {'name': 'Sputum Xpert MTB/RIF (or sputum smear microscopy)'},
    'tsh': {'name': 'TSH', 'on_file': ['Thyroid Stimulating Hormone (TSH)']},
    'free t4': {'name': 'Free T4'},
    'uric acid': {'name': 'Serum uric acid', 'on_file': ['Uric Acid']},
    'liver enzymes': {'name': 'Liver enzymes (ALT, AST)', 'on_file': ['Alanine Aminotransferase (ALT)', 'Aspartate Aminotransferase (AST)']},
    'hepatitis serology': {'name': 'Hepatitis serology (HBsAg, anti-HAV IgM, anti-HCV)', 'on_file': ['HBsAg', 'Anti-HCV']},
    'leptospira test': {'name': 'Leptospira test (PCR in the first week, or IgM / MAT)', 'on_file': ['Leptospira IgM']},
    'crp': {'name': 'CRP', 'on_file': ['C-Reactive Protein (CRP)']},
    'natriuretic peptide': {'name': 'BNP or NT-proBNP'},
    'echocardiogram': {'name': 'Echocardiogram'},
    'pe imaging': {'name': 'D-dimer if pretest probability is low, otherwise CT pulmonary angiography'},
    'spirometry': {'name': 'Spirometry or peak expiratory flow'},
    'gallbladder ultrasound': {'name': 'Abdominal ultrasound (gallbladder)'},
    'brain imaging': {'name': 'Urgent brain CT or MRI'},
    'h pylori': {'name': 'H. pylori test (urea breath test or stool antigen)'},
    'iron studies': {'name': 'Iron studies or peripheral blood smear'},
    'stool exam': {'name': 'Stool examination (if diarrhea is bloody or persists beyond 3 days)'},
    'hiv test': {'name': 'HIV antigen/antibody test'},
    'ana': {'name': 'Antinuclear antibody (ANA)'},
    'stress test': {'name': 'Exercise stress test or coronary imaging'},
    'chest ct': {'name': 'Chest CT'},
    'skin scraping': {'name': 'KOH skin scraping, if the diagnosis is uncertain'},
    'knee x-ray': {'name': 'Joint X-ray, if the diagnosis is uncertain'},
    'phq9': {'name': 'PHQ-9 questionnaire (and suicide-risk assessment)'},
    'gad7': {'name': 'GAD-7 questionnaire'},
}

RECOMMENDED_TESTS = {
    'Dengue': (['cbc', 'dengue antigen'], 'PH Dengue CPG 2023, recommendations 1A, 1B and 3 (baseline CBC; NS1 or combined rapid test)'),
    'Leptospirosis': (['cbc', 'creatinine', 'liver enzymes', 'leptospira test'], 'PH Leptospirosis CPG 2010'),
    'Typhoid Fever': (['blood culture', 'cbc'], 'WHO typhoid fever guidance (blood culture confirms)'),
    'Pneumonia': (['chest x-ray', 'cbc'], 'PH CAP CPG 2016 (chest radiograph for diagnosis)'),
    'Possible NSTEMI / STEMI': (['ecg', 'troponin'], 'ESC 2023 acute coronary syndrome guideline'),
    'Unstable angina': (['ecg', 'troponin'], 'ESC 2023 acute coronary syndrome guideline'),
    'Stable angina': (['ecg', 'stress test', 'lipid profile', 'fasting glucose'], 'ESC 2024 chronic coronary syndrome guideline'),
    'Myocarditis': (['ecg', 'troponin', 'echocardiogram'], 'ESC myocarditis position statement'),
    'Pericarditis': (['ecg', 'crp', 'echocardiogram'], 'ESC 2015 pericardial disease guideline'),
    'Atrial fibrillation': (['ecg', 'tsh', 'echocardiogram'], 'ESC 2024 atrial fibrillation guideline'),
    'PSVT': (['ecg'], 'ESC 2019 supraventricular tachycardia guideline'),
    'Pulmonary embolism': (['pe imaging'], 'ESC 2019 acute pulmonary embolism guideline'),
    'Acute pulmonary edema': (['chest x-ray', 'natriuretic peptide', 'ecg', 'troponin'], 'ESC 2021 heart failure guideline'),
    'Heart Failure': (['natriuretic peptide', 'echocardiogram', 'chest x-ray', 'ecg', 'creatinine', 'electrolytes'], 'ESC 2021 heart failure guideline'),
    'Tuberculosis': (['sputum tb', 'chest x-ray'], 'National TB Control Program Manual of Procedures (presumptive TB work-up)'),
    'Acute COPD exacerbation / infection': (['chest x-ray', 'cbc'], 'GOLD 2024 report'),
    'Bronchospasm / acute asthma exacerbation': (['spirometry'], 'GINA 2024 report'),
    'Anemia': (['cbc', 'iron studies'], 'WHO anaemia guidance'),
    'HIV (initial infection)': (['hiv test'], 'WHO HIV testing guidelines'),
    'SLE': (['ana', 'cbc', 'urinalysis'], 'EULAR/ACR 2019 SLE classification criteria (ANA entry criterion)'),
    'Pulmonary neoplasm': (['chest ct'], 'ACCP lung cancer evaluation guidance'),
    'Hypertension': (['creatinine', 'electrolytes', 'fasting glucose', 'lipid profile', 'urinalysis', 'ecg'],
                     '2020 Philippine hypertension CPG (baseline evaluation)'),
    'Type 2 Diabetes Mellitus': (['hba1c', 'fasting glucose', 'creatinine', 'lipid profile', 'urine albumin'], 'ADA Standards of Care'),
    'Prediabetes': (['hba1c', 'fasting glucose', 'lipid profile'], 'ADA Standards of Care'),
    'Dyslipidemia': (['lipid profile', 'fasting glucose'], 'NCEP ATP III'),
    'Chronic Kidney Disease': (['creatinine', 'electrolytes', 'urine albumin', 'urinalysis'], 'KDIGO CKD guideline (repeat after 3 months; albuminuria)'),
    'Urinary Tract Infection (cystitis)': (['urinalysis'], 'IDSA/ESCMID uncomplicated cystitis guidance (culture if recurrent or complicated)'),
    'Pyelonephritis': (['urinalysis', 'urine culture', 'cbc', 'creatinine'], 'IDSA/ESCMID acute pyelonephritis guidance'),
    'Acute Gastroenteritis': (['stool exam'], 'WHO diarrhoeal disease guidance'),
    'Hypothyroidism': (['tsh', 'free t4'], 'ATA hypothyroidism guidelines'),
    'Hyperthyroidism': (['tsh', 'free t4'], 'ATA hyperthyroidism guidelines'),
    'Stroke': (['brain imaging', 'capillary glucose', 'ecg'], 'AHA/ASA acute ischemic stroke guideline'),
    'Viral Hepatitis': (['liver enzymes', 'hepatitis serology'], 'WHO hepatitis guidance'),
    'Gout': (['uric acid', 'creatinine'], '2020 ACR gout management guideline (urate checked after the flare)'),
    'Osteoarthritis': (['knee x-ray'], 'ACR osteoarthritis guidance (clinical diagnosis; imaging only if uncertain)'),
    'Gastritis or Dyspepsia': (['h pylori'], 'ACG/CAG 2017 dyspepsia guideline (test and treat H. pylori)'),
    'Peptic Ulcer Disease': (['h pylori', 'cbc'], 'ACG 2017 H. pylori guideline'),
    'Gallstone Disease or Cholecystitis': (['gallbladder ultrasound', 'cbc', 'liver enzymes'], 'Tokyo Guidelines 2018'),
    'Tinea (Fungal Skin Infection)': (['skin scraping'], 'AAD tinea guidance'),
    'Depression': (['phq9', 'tsh'], 'WHO mhGAP; PHQ-9'),
    'Generalized Anxiety Disorder': (['gad7'], 'WHO mhGAP; GAD-7'),
}

# Usually clinical diagnoses: routine tests are not needed (shown as a note).
NO_ROUTINE_TESTS = [
    'URTI', 'Influenza', 'Viral pharyngitis', 'Bronchitis', 'Acute rhinosinusitis', 'Allergic sinusitis', 'Chronic rhinosinusitis',
    'Acute otitis media', 'Acute laryngitis', 'GERD', 'Conjunctivitis', 'Otitis Externa', 'Scabies', 'Migraine', 'Tension-type Headache',
    'Benign Paroxysmal Positional Vertigo', 'Mechanical Low Back Pain', 'Cellulitis or Skin Abscess', 'Panic attack', 'Cluster headache',
]

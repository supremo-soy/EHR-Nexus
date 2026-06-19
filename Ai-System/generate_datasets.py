import os
import csv
import random

# Configuration
DATA_DIR = os.path.join(os.path.dirname(__file__), 'ehr_nexus_ai', 'data')
os.makedirs(DATA_DIR, exist_ok=True)

SYMPTOM_PAIRS_FILE = os.path.join(DATA_DIR, 'symptom_pairs.csv')
DIAGNOSIS_DATA_FILE = os.path.join(DATA_DIR, 'diagnosis_data.csv')

def generate_symptom_pairs(num_rows=10000):
    print(f"Generating {num_rows} symptom pairs...")
    
    # Define synonymous symptom clusters
    synonym_clusters = [
        ["headache", "cephalgia", "head pain", "migraine", "tension headache"],
        ["fever", "pyrexia", "elevated temperature", "high body temp", "febrile"],
        ["nausea", "feeling sick", "queasy", "upset stomach"],
        ["vomiting", "emesis", "throwing up", "puking"],
        ["shortness of breath", "dyspnea", "breathlessness", "difficulty breathing", "gasping"],
        ["chest pain", "angina", "chest tightness", "chest pressure", "thoracic pain"],
        ["fatigue", "tiredness", "exhaustion", "lethargy", "weakness", "malaise"],
        ["cough", "tussis", "hacking", "dry cough", "productive cough"],
        ["sore throat", "pharyngitis", "throat pain", "scratchy throat"],
        ["abdominal pain", "stomach ache", "belly pain", "tummy ache", "cramps", "gastric pain"],
        ["dizziness", "vertigo", "lightheadedness", "unsteadiness", "faintness"],
        ["muscle pain", "myalgia", "body aches", "muscle soreness"],
        ["joint pain", "arthralgia", "joint stiffness", "aching joints"],
        ["sweating", "diaphoresis", "perspiration", "night sweats"],
        ["palpitations", "racing heart", "pounding heart", "irregular heartbeat"],
        ["confusion", "altered mental status", "disorientation", "brain fog"],
        ["frequent urination", "polyuria", "peeing often"],
        ["excessive thirst", "polydipsia", "always thirsty"],
        ["diarrhea", "loose stools", "watery stool"],
        ["constipation", "hard stool", "infrequent bowel movements"]
    ]
    
    severities = ["mild", "moderate", "severe"]
    
    with open(SYMPTOM_PAIRS_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['symptom_a', 'symptom_b', 'label', 'severity_a', 'severity_b'])
        
        for _ in range(num_rows):
            is_positive = random.choice([True, False])
            
            if is_positive:
                cluster = random.choice(synonym_clusters)
                while len(cluster) < 2:
                    cluster = random.choice(synonym_clusters)
                sym_a, sym_b = random.sample(cluster, 2)
                label = 1
            else:
                cluster_a, cluster_b = random.sample(synonym_clusters, 2)
                sym_a = random.choice(cluster_a)
                sym_b = random.choice(cluster_b)
                label = 0
                
            sev_a = random.choice(severities)
            sev_b = random.choice(severities)
            
            writer.writerow([sym_a, sym_b, label, sev_a, sev_b])
            
    print(f"Saved {SYMPTOM_PAIRS_FILE}")

def generate_diagnosis_data(num_rows=50000):
    print(f"Generating {num_rows} diagnosis records...")
    
    diseases = [
        # Respiratory
        {"name": "Pneumonia", "code": "J15.9", "symptoms": ["fever", "cough", "shortness of breath", "chest pain", "fatigue", "sweating"], "labs": {"WBC": (12.0, 25.0, "K/uL"), "CRP": (10.0, 150.0, "mg/L")}},
        {"name": "Asthma", "code": "J45.9", "symptoms": ["shortness of breath", "chest tightness", "cough"], "labs": {"WBC": (4.0, 10.0, "K/uL")}},
        {"name": "COPD", "code": "J44.9", "symptoms": ["shortness of breath", "chronic cough", "fatigue"], "labs": {"Hemoglobin": (15.0, 19.0, "g/dL")}},
        {"name": "Upper Respiratory Infection", "code": "J06.9", "symptoms": ["sore throat", "cough", "fever", "fatigue", "runny nose"], "labs": {"WBC": (4.0, 11.0, "K/uL"), "CRP": (0.0, 10.0, "mg/L")}},
        {"name": "Tuberculosis", "code": "A15.9", "symptoms": ["chronic cough", "weight loss", "night sweats", "fever", "chest pain"], "labs": {"WBC": (10.0, 15.0, "K/uL"), "CRP": (20.0, 100.0, "mg/L")}},
        {"name": "COVID-19", "code": "U07.1", "symptoms": ["fever", "cough", "fatigue", "loss of taste", "shortness of breath", "muscle pain"], "labs": {"WBC": (3.0, 8.0, "K/uL"), "CRP": (5.0, 50.0, "mg/L"), "D-Dimer": (0.5, 3.0, "mg/L")}},
        
        # Endocrine
        {"name": "Type 2 Diabetes Mellitus", "code": "E11.9", "symptoms": ["fatigue", "polydipsia", "polyuria", "blurred vision"], "labs": {"Glucose": (126.0, 300.0, "mg/dL"), "HbA1c": (6.5, 12.0, "%")}},
        {"name": "Hypothyroidism", "code": "E03.9", "symptoms": ["fatigue", "weight gain", "cold intolerance", "constipation"], "labs": {"TSH": (5.0, 50.0, "mIU/L"), "Free T4": (0.1, 0.8, "ng/dL")}},
        {"name": "Hyperthyroidism", "code": "E05.9", "symptoms": ["weight loss", "palpitations", "sweating", "heat intolerance", "anxiety"], "labs": {"TSH": (0.01, 0.3, "mIU/L"), "Free T4": (2.0, 5.0, "ng/dL")}},
        
        # Cardiovascular
        {"name": "Acute Myocardial Infarction", "code": "I21.9", "symptoms": ["chest pain", "shortness of breath", "nausea", "diaphoresis", "dizziness"], "labs": {"Troponin": (0.05, 5.0, "ng/mL"), "CK-MB": (5.0, 50.0, "ng/mL")}},
        {"name": "Hypertension", "code": "I10", "symptoms": ["headache", "dizziness", "blurred vision", "chest pain"], "labs": {"Creatinine": (0.6, 1.5, "mg/dL"), "BUN": (7.0, 25.0, "mg/dL")}},
        {"name": "Congestive Heart Failure", "code": "I50.9", "symptoms": ["shortness of breath", "fatigue", "swelling in legs", "palpitations"], "labs": {"BNP": (100.0, 1000.0, "pg/mL"), "Creatinine": (1.0, 2.5, "mg/dL")}},
        {"name": "Atrial Fibrillation", "code": "I48.9", "symptoms": ["palpitations", "shortness of breath", "dizziness", "fatigue"], "labs": {"TSH": (0.4, 4.0, "mIU/L")}},
        
        # Gastrointestinal / Hepatic
        {"name": "Gastroenteritis", "code": "A09", "symptoms": ["nausea", "vomiting", "abdominal pain", "diarrhea", "fever"], "labs": {"WBC": (4.0, 12.0, "K/uL"), "Potassium": (3.0, 4.5, "mmol/L")}},
        {"name": "Liver Cirrhosis", "code": "K74.6", "symptoms": ["fatigue", "jaundice", "abdominal swelling", "confusion"], "labs": {"AST": (50.0, 300.0, "U/L"), "ALT": (50.0, 300.0, "U/L"), "Bilirubin": (2.0, 10.0, "mg/dL"), "Albumin": (2.0, 3.4, "g/dL")}},
        {"name": "Peptic Ulcer Disease", "code": "K27.9", "symptoms": ["abdominal pain", "nausea", "bloating", "heartburn"], "labs": {"Hemoglobin": (8.0, 13.0, "g/dL")}},
        {"name": "Appendicitis", "code": "K35.8", "symptoms": ["abdominal pain", "nausea", "vomiting", "fever", "loss of appetite"], "labs": {"WBC": (12.0, 20.0, "K/uL"), "CRP": (10.0, 100.0, "mg/L")}},
        
        # Renal / Urinary
        {"name": "Chronic Kidney Disease", "code": "N18.9", "symptoms": ["fatigue", "swelling", "nausea", "confusion"], "labs": {"Creatinine": (1.5, 8.0, "mg/dL"), "BUN": (25.0, 100.0, "mg/dL"), "GFR": (10.0, 59.0, "mL/min")}},
        {"name": "Urinary Tract Infection", "code": "N39.0", "symptoms": ["frequent urination", "painful urination", "lower abdominal pain", "fever"], "labs": {"WBC": (10.0, 18.0, "K/uL"), "Urine WBC": (10.0, 100.0, "hpf")}},
        
        # Neurological
        {"name": "Stroke (CVA)", "code": "I63.9", "symptoms": ["weakness", "numbness", "confusion", "dizziness", "difficulty speaking"], "labs": {"Glucose": (70.0, 140.0, "mg/dL"), "Cholesterol": (200.0, 300.0, "mg/dL")}},
        {"name": "Migraine", "code": "G43.9", "symptoms": ["headache", "nausea", "photophobia", "vomiting"], "labs": {"WBC": (4.0, 10.0, "K/uL")}},
        
        # Autoimmune / Rheumatic
        {"name": "Rheumatoid Arthritis", "code": "M06.9", "symptoms": ["joint pain", "joint stiffness", "fatigue", "swelling"], "labs": {"Rheumatoid Factor": (20.0, 200.0, "IU/mL"), "CRP": (5.0, 50.0, "mg/L")}},
        {"name": "Lupus (SLE)", "code": "M32.9", "symptoms": ["fatigue", "joint pain", "rash", "fever"], "labs": {"ANA": (1.0, 1.0, "Positive"), "WBC": (2.0, 4.0, "K/uL")}},
        
        # Hematology / Infectious
        {"name": "Anemia", "code": "D64.9", "symptoms": ["fatigue", "weakness", "dizziness", "shortness of breath", "pale skin"], "labs": {"Hemoglobin": (7.0, 11.5, "g/dL"), "Hematocrit": (20.0, 35.0, "%")}},
        {"name": "Dengue Fever", "code": "A90", "symptoms": ["fever", "headache", "muscle pain", "joint pain", "rash", "vomiting"], "labs": {"Platelets": (20.0, 100.0, "K/uL"), "WBC": (2.0, 4.0, "K/uL")}}
    ]
    
    with open(DIAGNOSIS_DATA_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['patient_id', 'age', 'sex', 'symptom_names', 'confirmed_diagnosis', 'diagnosis_code', 'lab_parameters', 'lab_values'])
        
        for i in range(num_rows):
            patient_id = f"P{str(i+1).zfill(5)}"
            age = random.randint(18, 90)
            sex = random.choice(["Male", "Female"])
            
            disease = random.choice(diseases)
            
            num_symptoms = random.randint(1, len(disease["symptoms"]))
            selected_symptoms = random.sample(disease["symptoms"], num_symptoms)
            
            # Add noise 40% of the time
            if random.random() < 0.4:
                all_possible_symptoms = [s for d in diseases for s in d["symptoms"]]
                noisy_symptom = random.choice(all_possible_symptoms)
                if noisy_symptom not in selected_symptoms:
                    selected_symptoms.append(noisy_symptom)
                    
            symptom_names = ",".join(selected_symptoms)
            
            lab_params = []
            lab_vals = []
            
            for param, (low, high, unit) in disease["labs"].items():
                if isinstance(low, float) or isinstance(low, int):
                    val = round(random.uniform(low, high), 1)
                    lab_vals.append(str(val))
                else: # Categorical like Positive/Negative
                    lab_vals.append(low)
                lab_params.append(param)
                
            # Add random normal labs to fill out profile
            normal_labs = [
                ("Hemoglobin", 12.0, 16.0),
                ("Creatinine", 0.6, 1.2),
                ("Glucose", 70.0, 100.0),
                ("Potassium", 3.5, 5.0)
            ]
            for n_param, n_low, n_high in normal_labs:
                if n_param not in lab_params and random.random() < 0.6:
                    lab_params.append(n_param)
                    lab_vals.append(str(round(random.uniform(n_low, n_high), 1)))
                
            lab_parameters_str = ",".join(lab_params) if lab_params else "None"
            lab_values_str = ",".join(lab_vals) if lab_vals else "None"
            
            writer.writerow([
                patient_id, age, sex, symptom_names, 
                disease["name"], disease["code"], 
                lab_parameters_str, lab_values_str
            ])
            
    print(f"Saved {DIAGNOSIS_DATA_FILE}")

if __name__ == "__main__":
    print("=== Generating MASSIVE Synthetic ML Datasets ===")
    generate_symptom_pairs(10000)
    generate_diagnosis_data(50000)
    print("Done!")

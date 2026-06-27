"""
Retrain the ML models that ai_engine.py expects, compatible with Python 3.14.
This version trains on the high-quality 50,000-row diagnosis_data.csv dataset,
mapping 49 unique clinical symptoms, and outputting compatibility encoders.
"""
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

models_dir = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(models_dir, exist_ok=True)

print("=" * 60)
print("Retraining EHR Nexus ML Models on 50k Clinical Dataset")
print("=" * 60)

# --- Step 1: Load and preprocess actual clinical dataset ---
dataset_path = os.path.join(os.path.dirname(__file__), "ehr_nexus_ai", "data", "diagnosis_data.csv")
if not os.path.exists(dataset_path):
    raise FileNotFoundError(f"Clinical dataset not found at: {dataset_path}")

print(f"Loading actual dataset from: {dataset_path}")
df_raw = pd.read_csv(dataset_path)

# Drop any rows with missing values
df = df_raw.dropna().copy()

symptom_list = [
    'abdominal pain', 'abdominal swelling', 'anxiety', 'bloating', 'blurred vision', 'chest pain',
    'chest tightness', 'chronic cough', 'cold intolerance', 'confusion', 'constipation', 'cough',
    'diaphoresis', 'diarrhea', 'difficulty speaking', 'dizziness', 'fatigue', 'fever',
    'frequent urination', 'headache', 'heartburn', 'heat intolerance', 'jaundice', 'joint pain',
    'joint stiffness', 'loss of appetite', 'loss of taste', 'lower abdominal pain', 'muscle pain',
    'nausea', 'night sweats', 'numbness', 'painful urination', 'pale skin', 'palpitations',
    'photophobia', 'polydipsia', 'polyuria', 'rash', 'runny nose', 'shortness of breath',
    'sore throat', 'sweating', 'swelling', 'swelling in legs', 'vomiting', 'weakness',
    'weight gain', 'weight loss'
]

# Map each symptom to a binary column
print("Extracting symptom features...")
for symptom in symptom_list:
    col_name = symptom.title()
    df[col_name] = df["symptom_names"].apply(lambda x: 1 if isinstance(x, str) and symptom in x.lower() else 0)

# --- Step 2: Encode categorical variables ---
encoder_disease = LabelEncoder()
encoder_gender = LabelEncoder()

df["Disease_enc"] = encoder_disease.fit_transform(df["confirmed_diagnosis"])
df["Gender_enc"] = encoder_gender.fit_transform(df["sex"])

print(f"Disease classes: {len(encoder_disease.classes_)} classes detected.")
print(f"Gender classes: {list(encoder_gender.classes_)}")

# --- Step 3: Train / Test Split & Random Forest Training ---
feature_cols = [s.title() for s in symptom_list] + ["age", "Gender_enc"]
X = df[feature_cols]
# Rename age to Age for model compatibility
X = X.rename(columns={"age": "Age"})
y = df["Disease_enc"]

# Stratified split to ensure class balance
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

print(f"Training on {len(X_train)} samples, testing on {len(X_test)} samples...")

# RandomForestClassifier with max_depth=15
rf = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=15, class_weight='balanced')
rf.fit(X_train, y_train)

# Evaluate model generalizability
train_acc = rf.score(X_train, y_train)
test_acc = rf.score(X_test, y_test)
print(f"\nTraining Accuracy: {train_acc:.2%}")
print(f"Testing Accuracy: {test_acc:.2%}")

# Print detailed classification report
print("\nClassification Report (Test Set):")
y_pred = rf.predict(X_test)
print(classification_report(y_test, y_pred, target_names=encoder_disease.classes_))

# --- Step 4: Save models and mock/compatibility encoders ---
print("\nSaving model files...")
joblib.dump(rf, os.path.join(models_dir, "disease_rf_model.pkl"))
joblib.dump(encoder_disease, os.path.join(models_dir, "encoder_disease.pkl"))
joblib.dump(encoder_gender, os.path.join(models_dir, "encoder_gender.pkl"))

# Save mock label encoders for BP and Cholesterol to prevent backend loader crashes
encoder_bp = LabelEncoder()
encoder_bp.fit(["Normal", "High", "Low"])
joblib.dump(encoder_bp, os.path.join(models_dir, "encoder_blood_pressure.pkl"))

encoder_chol = LabelEncoder()
encoder_chol.fit(["Normal", "High", "Low"])
joblib.dump(encoder_chol, os.path.join(models_dir, "encoder_cholesterol_level.pkl"))

# Dynamically extract symptom-disease relationships to construct heuristic rules without hardcoding
disease_symptoms = {}
for disease in encoder_disease.classes_:
    df_disease = df[df["confirmed_diagnosis"] == disease]
    kws = []
    for symptom in symptom_list:
        col_name = symptom.title()
        pct = df_disease[col_name].mean()
        if pct > 0.15:  # If more than 15% of patients with this disease have this symptom
            kws.append(symptom)
    disease_symptoms[disease] = kws

import json
with open(os.path.join(models_dir, "disease_symptoms.json"), "w") as json_file:
    json.dump(disease_symptoms, json_file, indent=4)

expected_files = [
    "disease_rf_model.pkl",
    "encoder_disease.pkl",
    "encoder_gender.pkl",
    "encoder_blood_pressure.pkl",
    "encoder_cholesterol_level.pkl",
    "disease_symptoms.json"
]
for filename in expected_files:
    filepath = os.path.join(models_dir, filename)
    assert os.path.exists(filepath), f"Missing expected model file: {filename}"
    assert os.path.getsize(filepath) > 0, f"Model file is empty: {filename}"

print("\n[SUCCESS] All 5 models and compatibility encoders saved and verified in:", models_dir)
for f in os.listdir(models_dir):
    if f.endswith('.pkl'):
        size = os.path.getsize(os.path.join(models_dir, f))
        print(f"  {f} ({size:,} bytes / {size / (1024*1024):.2f} MB)")

print("\nDone!")

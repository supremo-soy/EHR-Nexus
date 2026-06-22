"""
Retrain the 5 ML models that ai_engine.py expects, compatible with Python 3.14.
These are simple label encoders + a RandomForest classifier trained on synthetic data.
"""
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

models_dir = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(models_dir, exist_ok=True)

print("=" * 50)
print("Retraining EHR Nexus ML Models for Python 3.14")
print("=" * 50)

# --- Step 1: Create synthetic training data ---
# The ai_engine.py feature extractor creates these 9 columns:
#   Fever (0/1), Cough (0/1), Fatigue (0/1), Difficulty Breathing (0/1),
#   Age (int), Gender (encoded), Blood Pressure (encoded), Cholesterol Level (encoded),
#   Outcome Variable (0/1)
# The target is a Disease label.

np.random.seed(42)
n_samples = 100000

diseases = [
    "Influenza", "Pneumonia", "Asthma", "Hypertension",
    "Diabetes", "Coronary Artery Disease", "Migraine",
    "Gastroenteritis", "Appendicitis", "Osteoarthritis",
    "Common Cold", "Depression", "Anxiety Disorders",
    "Bronchitis", "Urinary Tract Infection (UTI)", "Sinusitis",
    "Allergic Rhinitis", "Eczema", "Sepsis", "Acne"
]

# Build symptom profiles for each disease
disease_profiles = {
    "Influenza":              {"fever": 0.9, "cough": 0.7, "fatigue": 0.8, "breath": 0.2},
    "Pneumonia":              {"fever": 0.85, "cough": 0.9, "fatigue": 0.7, "breath": 0.8},
    "Asthma":                 {"fever": 0.1, "cough": 0.6, "fatigue": 0.3, "breath": 0.9},
    "Hypertension":           {"fever": 0.05, "cough": 0.05, "fatigue": 0.4, "breath": 0.2},
    "Diabetes":               {"fever": 0.05, "cough": 0.05, "fatigue": 0.6, "breath": 0.1},
    "Coronary Artery Disease":{"fever": 0.1, "cough": 0.1, "fatigue": 0.7, "breath": 0.6},
    "Migraine":               {"fever": 0.1, "cough": 0.05, "fatigue": 0.5, "breath": 0.05},
    "Gastroenteritis":        {"fever": 0.5, "cough": 0.05, "fatigue": 0.6, "breath": 0.05},
    "Appendicitis":           {"fever": 0.7, "cough": 0.05, "fatigue": 0.5, "breath": 0.1},
    "Osteoarthritis":         {"fever": 0.05, "cough": 0.05, "fatigue": 0.4, "breath": 0.05},
    "Common Cold":            {"fever": 0.3, "cough": 0.8, "fatigue": 0.4, "breath": 0.1},
    "Depression":             {"fever": 0.05, "cough": 0.05, "fatigue": 0.8, "breath": 0.05},
    "Anxiety Disorders":      {"fever": 0.05, "cough": 0.05, "fatigue": 0.5, "breath": 0.3},
    "Bronchitis":             {"fever": 0.4, "cough": 0.9, "fatigue": 0.5, "breath": 0.4},
    "Urinary Tract Infection (UTI)": {"fever": 0.4, "cough": 0.05, "fatigue": 0.4, "breath": 0.05},
    "Sinusitis":              {"fever": 0.3, "cough": 0.3, "fatigue": 0.3, "breath": 0.1},
    "Allergic Rhinitis":      {"fever": 0.05, "cough": 0.2, "fatigue": 0.2, "breath": 0.1},
    "Eczema":                 {"fever": 0.05, "cough": 0.05, "fatigue": 0.2, "breath": 0.05},
    "Sepsis":                 {"fever": 0.95, "cough": 0.2, "fatigue": 0.9, "breath": 0.5},
    "Acne":                   {"fever": 0.05, "cough": 0.05, "fatigue": 0.1, "breath": 0.05},
}

genders = ["Male", "Female"]
bp_levels = ["Low", "Normal", "High"]
chol_levels = ["Low", "Normal", "High"]

rows = []
for _ in range(n_samples):
    disease = np.random.choice(diseases)
    profile = disease_profiles[disease]
    
    fever = int(np.random.random() < profile["fever"])
    cough = int(np.random.random() < profile["cough"])
    fatigue = int(np.random.random() < profile["fatigue"])
    breath = int(np.random.random() < profile["breath"])
    age = np.random.randint(18, 80)
    gender = np.random.choice(genders)
    bp = np.random.choice(bp_levels, p=[0.15, 0.55, 0.30]) if disease != "Hypertension" else np.random.choice(bp_levels, p=[0.05, 0.15, 0.80])
    chol = np.random.choice(chol_levels, p=[0.15, 0.55, 0.30]) if disease != "Coronary Artery Disease" else np.random.choice(chol_levels, p=[0.05, 0.15, 0.80])
    outcome = 1
    
    rows.append({
        "Disease": disease,
        "Fever": fever,
        "Cough": cough,
        "Fatigue": fatigue,
        "Difficulty Breathing": breath,
        "Age": age,
        "Gender": gender,
        "Blood Pressure": bp,
        "Cholesterol Level": chol,
        "Outcome Variable": outcome
    })

df = pd.DataFrame(rows)
print(f"Generated {len(df)} synthetic training samples across {len(diseases)} diseases.")

# --- Step 2: Encode categorical variables ---
encoder_disease = LabelEncoder()
encoder_gender = LabelEncoder()
encoder_bp = LabelEncoder()
encoder_chol = LabelEncoder()

df["Disease_enc"] = encoder_disease.fit_transform(df["Disease"])
df["Gender_enc"] = encoder_gender.fit_transform(df["Gender"])
df["BP_enc"] = encoder_bp.fit_transform(df["Blood Pressure"])
df["Chol_enc"] = encoder_chol.fit_transform(df["Cholesterol Level"])

print(f"Disease classes: {list(encoder_disease.classes_)}")
print(f"Gender classes: {list(encoder_gender.classes_)}")
print(f"BP classes: {list(encoder_bp.classes_)}")
print(f"Cholesterol classes: {list(encoder_chol.classes_)}")

# --- Step 3: Train Random Forest ---
feature_cols = ["Fever", "Cough", "Fatigue", "Difficulty Breathing", "Age", "Gender_enc", "BP_enc", "Chol_enc", "Outcome Variable"]
X = df[feature_cols]
y = df["Disease_enc"]

rf = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=12)
rf.fit(X, y)

# Quick accuracy check
train_acc = rf.score(X, y)
print(f"\nTraining accuracy: {train_acc:.2%}")

# --- Step 4: Save all 5 model files ---
joblib.dump(rf, os.path.join(models_dir, "disease_rf_model.pkl"))
joblib.dump(encoder_disease, os.path.join(models_dir, "encoder_disease.pkl"))
joblib.dump(encoder_gender, os.path.join(models_dir, "encoder_gender.pkl"))
joblib.dump(encoder_bp, os.path.join(models_dir, "encoder_blood_pressure.pkl"))
joblib.dump(encoder_chol, os.path.join(models_dir, "encoder_cholesterol_level.pkl"))

print("\n[SUCCESS] All 5 models saved to:", models_dir)
for f in os.listdir(models_dir):
    if f.endswith('.pkl'):
        size = os.path.getsize(os.path.join(models_dir, f))
        print(f"  {f} ({size:,} bytes)")

print("\nDone! Restart the Flask backend to load the fresh models.")

"""Explicit offline research training; output never replaces a deployed model release."""
import os
import joblib
import pandas as pd
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

def train(dataset, output_dir):
    if output_dir.resolve() == (Path(__file__).resolve().parent / 'models'):
        raise ValueError('Use a new staging output directory; deployed artifacts cannot be overwritten')
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError('Training output must be a new or empty directory')
    models_dir = str(output_dir)
    os.makedirs(models_dir, exist_ok=True)

    print("=" * 60)
    print("Training research artifacts on an explicitly supplied unverified dataset")
    print("=" * 60)

    # --- Step 1: Load and preprocess unverified research dataset ---
    dataset_path = str(dataset)
    if not os.path.exists(dataset_path):
        raise FileNotFoundError(f"Clinical dataset not found at: {dataset_path}")

    print(f"Loading unverified dataset from: {dataset_path}")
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

    # Dynamically extract symptom-disease relationships to construct heuristic rules without hardcoding
    disease_symptoms = {}
    for disease in encoder_disease.classes_:
        training_rows = df.loc[X_train.index]
        df_disease = training_rows[training_rows["confirmed_diagnosis"] == disease]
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
        "disease_symptoms.json"
    ]
    for filename in expected_files:
        filepath = os.path.join(models_dir, filename)
        assert os.path.exists(filepath), f"Missing expected model file: {filename}"
        assert os.path.getsize(filepath) > 0, f"Model file is empty: {filename}"

    print("\n[SUCCESS] Research model, encoders and keyword artifact saved in:", models_dir)
    for f in os.listdir(models_dir):
        if f.endswith('.pkl'):
            size = os.path.getsize(os.path.join(models_dir, f))
            print(f"  {f} ({size:,} bytes / {size / (1024*1024):.2f} MB)")

    print("\nDone!")

    import sklearn
    with open(os.path.join(models_dir, 'research_manifest.json'), 'w') as output:
        json.dump({'status': 'research-only', 'validationStatus': 'not-independently-validated',
                   'sklearnVersion': sklearn.__version__, 'splitMethod': 'random-row; not independent clinical validation',
                   'datasetSource': str(dataset), 'trainingRows': len(X_train), 'testingRows': len(X_test)}, output, indent=2)

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--train-offline', action='store_true')
    parser.add_argument('--dataset', type=Path)
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args()
    if not args.train_offline:
        print('No training or writes. Explicit --train-offline, --dataset and new --output-dir are required.')
    elif not args.dataset or not args.output_dir:
        parser.error('Training requires an explicit dataset and staging output directory')
    else:
        train(args.dataset, args.output_dir)

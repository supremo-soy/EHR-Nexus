import pandas as pd
import os
import joblib
from sklearn.preprocessing import LabelEncoder

# 1. Setup paths
script_dir = os.path.dirname(os.path.abspath(__file__))
dataset_path = os.path.join(script_dir, "..", "datasets", "dataset_2", "Disease_symptom_and_patient_profile_dataset.csv")
output_path = os.path.join(script_dir, "..", "datasets", "dataset_2", "preprocessed_dataset.csv")
models_dir = os.path.join(script_dir, "..", "models")

# Ensure models directory exists
os.makedirs(models_dir, exist_ok=True)

print("Loading dataset...")
df = pd.read_csv(dataset_path)

# 2. Convert Yes/No columns to 1/0
binary_cols = ['Fever', 'Cough', 'Fatigue', 'Difficulty Breathing']
for col in binary_cols:
    df[col] = df[col].map({'Yes': 1, 'No': 0})
    
# 3. Encode Outcome Variable (Positive/Negative -> 1/0)
if 'Outcome Variable' in df.columns:
    df['Outcome Variable'] = df['Outcome Variable'].map({'Positive': 1, 'Negative': 0})

# 4. Initialize LabelEncoders for Categorical data
# We need to save these encoders so our Flask API can use them later!
encoders = {}
categorical_cols = ['Gender', 'Blood Pressure', 'Cholesterol Level']

for col in categorical_cols:
    le = LabelEncoder()
    df[col] = le.fit_transform(df[col])
    encoders[col] = le
    # Save the encoder
    joblib.dump(le, os.path.join(models_dir, f'encoder_{col.replace(" ", "_").lower()}.pkl'))

# 5. Encode the Target Variable (Disease)
target_le = LabelEncoder()
df['Disease'] = target_le.fit_transform(df['Disease'])
joblib.dump(target_le, os.path.join(models_dir, 'encoder_disease.pkl'))

print("\n--- Data Preprocessing Complete ---")
print("First 5 rows of fully numeric data:")
print(df.head().to_string())

# 6. Save the cleaned dataset
df.to_csv(output_path, index=False)
print(f"\nSaved preprocessed dataset to: {output_path}")
print("Saved all LabelEncoders to the 'Ai-System/models/' folder.")

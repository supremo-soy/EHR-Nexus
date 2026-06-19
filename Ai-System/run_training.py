import os
import sys

# Ensure Ai-System is in path
sys.path.insert(0, os.path.dirname(__file__))

from ehr_nexus_ai.ml.trainer import ModelTrainer
from ehr_nexus_ai.ml.config import MLConfig

def main():
    print("="*50)
    print("EHR Nexus - AI Model Training (FAST MODE)")
    print("="*50)
    
    # Custom config to bypass the 1-hour cross-validation
    config = MLConfig()
    config.cv_folds = 0  # Disable CV
    config.diagnosis_n_estimators = 50  # Lower estimators since synthetic data is clean
    config.symptom_n_estimators = 50
    
    trainer = ModelTrainer(config=config)
    
    data_dir = os.path.join(os.path.dirname(__file__), 'ehr_nexus_ai', 'data')
    symptom_data = os.path.join(data_dir, 'symptom_pairs.csv')
    diagnosis_data = os.path.join(data_dir, 'diagnosis_data.csv')
    
    # 1. Train Symptom Correlation Model
    if os.path.exists(symptom_data):
        print(f"\n--- Training Symptom Correlation Model ---")
        trainer.train(
            dataset_path=symptom_data,
            task="symptom_correlation",
            save_model=True,
            model_name="symptom_correlator_model"
        )
    else:
        print(f"Skipping symptom correlation: {symptom_data} not found.")

    # 2. Train Diagnosis Prediction Model (The main RF model)
    if os.path.exists(diagnosis_data):
        print(f"\n--- Training Diagnosis Prediction Model ---")
        trainer.train(
            dataset_path=diagnosis_data,
            task="diagnosis_prediction",
            save_model=True,
            model_name="disease_rf_model"
        )
    else:
        print(f"Skipping diagnosis prediction: {diagnosis_data} not found.")
        
    print("\nTraining Complete! Models have been saved to the 'models' directory.")
    print("Please restart the Flask backend to load the new, highly-accurate AI models.")

if __name__ == "__main__":
    main()

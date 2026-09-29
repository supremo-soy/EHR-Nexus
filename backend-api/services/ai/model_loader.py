"""
Thread-Safe Singleton Model Loader for Pre-Trained Clinical Diagnostic ML Models.
"""

import os
import json
import joblib
import threading

class ModelLoader:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(ModelLoader, cls).__new__(cls)
                cls._instance.rf_model = None
                cls._instance.encoder_disease = None
                cls._instance.encoder_gender = None
                cls._instance.encoder_bp = None
                cls._instance.encoder_chol = None
                cls._instance.disease_symptoms = {}
                cls._instance.loaded = False
        return cls._instance
        
    def load_models(self):
        with self._lock:
            if not self.loaded:
                try:
                    # Resolve models directory dynamically across different execution directories
                    current_dir = os.path.dirname(os.path.abspath(__file__))
                    possible_paths = [
                        os.path.abspath(os.path.join(current_dir, "..", "..", "..", "Ai-System", "models")),
                        os.path.abspath(os.path.join(current_dir, "..", "..", "Ai-System", "models")),
                        os.path.abspath(os.path.join(current_dir, "..", "Ai-System", "models")),
                        os.path.abspath(os.path.join(current_dir, "..", "models")),
                    ]
                    
                    models_dir = None
                    for path in possible_paths:
                        if os.path.exists(path) and os.path.exists(os.path.join(path, "disease_rf_model.pkl")):
                            models_dir = path
                            break
                            
                    if not models_dir:
                        raise FileNotFoundError(f"Could not find Ai-System/models directory. Checked: {possible_paths}")

                    self.rf_model = joblib.load(os.path.join(models_dir, "disease_rf_model.pkl"))
                    self.encoder_disease = joblib.load(os.path.join(models_dir, "encoder_disease.pkl"))
                    self.encoder_gender = joblib.load(os.path.join(models_dir, "encoder_gender.pkl"))
                    self.encoder_bp = joblib.load(os.path.join(models_dir, "encoder_blood_pressure.pkl"))
                    self.encoder_chol = joblib.load(os.path.join(models_dir, "encoder_cholesterol_level.pkl"))
                    
                    symptoms_json_path = os.path.join(models_dir, "disease_symptoms.json")
                    if os.path.exists(symptoms_json_path):
                        with open(symptoms_json_path, "r") as json_file:
                            self.disease_symptoms = json.load(json_file)
                    
                    self.loaded = True
                    print(f"AI Models successfully loaded from {models_dir}")
                except Exception as e:
                    print(f"Error loading AI models: {e}")
                    self.loaded = False
        return self.loaded

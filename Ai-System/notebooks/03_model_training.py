import pandas as pd
import os
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report

# 1. Setup paths
script_dir = os.path.dirname(os.path.abspath(__file__))
dataset_path = os.path.join(script_dir, "..", "datasets", "dataset_2", "preprocessed_dataset.csv")
model_path = os.path.join(script_dir, "..", "models", "disease_rf_model.pkl")

print("Loading preprocessed dataset...")
df = pd.read_csv(dataset_path)

# 2. Separate Features (X) and Target (y)
# The AI uses X to predict y
X = df.drop(columns=['Disease'])
y = df['Disease']

# 3. Split the data
# We hide 20% of the data to test the AI later (so it doesn't just memorize the answers!)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

print(f"Training on {len(X_train)} patients, testing on {len(X_test)} patients...\n")

# 4. Train the Model
# We are using a Random Forest Classifier (an ensemble of decision trees)
print("Training the Random Forest model...")
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# 5. Evaluate the Model
print("Evaluating model on the hidden test set...")
predictions = model.predict(X_test)

accuracy = accuracy_score(y_test, predictions)
print(f"\n--- Results ---")
print(f"Model Accuracy: {accuracy * 100:.2f}%")

# (Optional) Print a detailed classification report
# print("\nDetailed Report:\n", classification_report(y_test, predictions, zero_division=0))

# 6. Save the trained model
joblib.dump(model, model_path)
print(f"\nSaved the trained AI model to: {model_path}")
print("Your AI is ready to be plugged into the backend!")

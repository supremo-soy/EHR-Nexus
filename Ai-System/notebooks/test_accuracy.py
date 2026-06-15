import pandas as pd
import os
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score

script_dir = os.path.dirname(os.path.abspath(__file__))
dataset_path = os.path.join(script_dir, "..", "datasets", "dataset_2", "preprocessed_dataset.csv")
df = pd.read_csv(dataset_path)

# Method 1: Keep only Top 15 Diseases
top_15_diseases = df['Disease'].value_counts().nlargest(15).index
df_filtered = df[df['Disease'].isin(top_15_diseases)]

X_filt = df_filtered.drop(columns=['Disease'])
y_filt = df_filtered['Disease']

X_train, X_test, y_train, y_test = train_test_split(X_filt, y_filt, test_size=0.2, random_state=42)

rf = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=10)
rf.fit(X_train, y_train)
acc = accuracy_score(y_test, rf.predict(X_test))

print(f"Accuracy with Top 15 Diseases: {acc * 100:.2f}%")

# Method 2: Keep only Top 10 Diseases
top_10_diseases = df['Disease'].value_counts().nlargest(10).index
df_filtered_10 = df[df['Disease'].isin(top_10_diseases)]

X_filt10 = df_filtered_10.drop(columns=['Disease'])
y_filt10 = df_filtered_10['Disease']

X_train10, X_test10, y_train10, y_test10 = train_test_split(X_filt10, y_filt10, test_size=0.2, random_state=42)

rf10 = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=10)
rf10.fit(X_train10, y_train10)
acc10 = accuracy_score(y_test10, rf10.predict(X_test10))

print(f"Accuracy with Top 10 Diseases: {acc10 * 100:.2f}%")

# Method 3: Keep only Top 5 Diseases
top_5_diseases = df['Disease'].value_counts().nlargest(5).index
df_filtered_5 = df[df['Disease'].isin(top_5_diseases)]

X_filt5 = df_filtered_5.drop(columns=['Disease'])
y_filt5 = df_filtered_5['Disease']

X_train5, X_test5, y_train5, y_test5 = train_test_split(X_filt5, y_filt5, test_size=0.2, random_state=42)

rf5 = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=10)
rf5.fit(X_train5, y_train5)
acc5 = accuracy_score(y_test5, rf5.predict(X_test5))

print(f"Accuracy with Top 5 Diseases: {acc5 * 100:.2f}%")

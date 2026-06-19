# %% [markdown]
# # Step 1: Data Exploration (EDA)
# In this script, we will load the `Disease_symptom_and_patient_profile_dataset.csv` 
# from Kaggle to understand its structure, check for missing values, and see the distribution of diseases.
# 
# **Note:** You can run this file interactively in VS Code by clicking "Run Cell" above the `# %%` markers.

# %%
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os

# Set plotting style
sns.set_theme(style="whitegrid")

# %% [markdown]
# ## 1. Load the Dataset
# We are loading the dataset from the `datasets/dataset_2` folder.

# %%
# Path to the dataset
script_dir = os.path.dirname(os.path.abspath(__file__))
dataset_path = os.path.join(script_dir, "..", "datasets", "dataset_2", "Disease_symptom_and_patient_profile_dataset.csv")

try:
    df = pd.read_csv(dataset_path)
    print(f"Successfully loaded dataset! Shape: {df.shape}")
    print(f"Total Rows (Patients): {df.shape[0]}")
    print(f"Total Columns (Features): {df.shape[1]}")
except FileNotFoundError:
    print(f"Error: Could not find the file at {dataset_path}.")
    print("Please make sure you extracted the CSV file into 'Ai-System/datasets/dataset_2/'.")

# %% [markdown]
# ## 2. Preview the Data
# Let's look at the first 5 rows to understand what our columns represent.

# %%
if 'df' in locals():
    # Display the first 5 rows
    print(df.head().to_string())

# %% [markdown]
# ## 3. Check for Missing Data & Data Types
# Machine Learning models hate missing data! Let's see if we have any `null` values.

# %%
if 'df' in locals():
    print("Dataset Information:")
    df.info()
    
    print("\nMissing Values per Column:")
    print(df.isnull().sum())

# %% [markdown]
# ## 4. Analyze the Target Variable (Diseases)
# Our goal is to classify diseases. Let's see how many unique diseases we have and their distribution.

# %%
if 'df' in locals():
    # Check if 'Disease' column exists (the exact column name might differ, e.g., 'disease' or 'Disease')
    disease_col = [col for col in df.columns if 'disease' in col.lower()]
    
    if disease_col:
        col_name = disease_col[0]
        disease_counts = df[col_name].value_counts()
        
        print(f"\nFound {len(disease_counts)} unique diseases.")
        print("\nTop 10 most common diseases in dataset:")
        print(disease_counts.head(10))
        
        # Plot the top 15 diseases
        plt.figure(figsize=(12, 6))
        sns.barplot(x=disease_counts.head(15).values, y=disease_counts.head(15).index, palette="viridis")
        plt.title('Top 15 Most Common Diseases')
        plt.xlabel('Number of Patients')
        plt.ylabel('Disease')
        plt.tight_layout()
        plot_path = os.path.join(os.path.dirname(__file__), 'disease_distribution.png')
        plt.savefig(plot_path)
        print(f"\nSaved disease distribution plot to {plot_path}")
    else:
        print("Could not find a column named 'Disease'. Here are the available columns:")
        print(df.columns.tolist())

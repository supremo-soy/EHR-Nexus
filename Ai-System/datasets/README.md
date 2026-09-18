# EHR Nexus AI - Clinical Datasets & Scientific Bibliography

This repository contains both **authentic real-world hospital datasets** and **statistically modeled multi-modal clinical knowledge bases** supporting the **EHR Nexus AI & Clinical Decision Support System (CDSS)**.

---

## 🏥 Authentic Real-World Clinical Datasets (`datasets/real_world/`)

These datasets consist of **real, de-identified patient records and clinical studies** downloaded directly from peer-reviewed public biomedical repositories:

| Real-World Dataset File | Source / Institution | Sample Size | Description & Key Clinical Fields |
| :--- | :--- | :---: | :--- |
| **[`cleveland_clinic_heart_disease.csv`](file:///d:/EHR%20NEXUS/Ai-System/datasets/real_world/cleveland_clinic_heart_disease.csv)** | *Cleveland Clinic Foundation & Long Beach VA Medical Center (UCI Repository)* | **303 patients** | Real clinical angiographic study records evaluating age, sex, chest pain type (cp), resting BP, serum cholesterol, fasting blood sugar, resting ECG, max heart rate, exercise angina, ST depression, fluoroscopy vessels, thallium stress test, and target coronary diagnosis ($0-4$). |
| **[`niddk_nih_diabetes.csv`](file:///d:/EHR%20NEXUS/Ai-System/datasets/real_world/niddk_nih_diabetes.csv)** | *National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK / NIH)* | **768 patients** | Real clinical diabetes study measuring oral glucose tolerance, diastolic BP, triceps skin fold thickness, 2-hour serum insulin, Body Mass Index (BMI), diabetes pedigree function, age, and binary diabetes onset. |
| **[`columbia_disease_symptom_benchmark.csv`](file:///d:/EHR%20NEXUS/Ai-System/datasets/real_world/columbia_disease_symptom_benchmark.csv)** | *Columbia University Medical Center (Biomedical Informatics) & Kaggle* | **36 conditions** | Clinical symptom-disease relationships across 36 major diseases mapped with ICD-10 diagnostic classifications. |

---

## 📂 Active System Datasets (`ehr_nexus_ai/data/`)

| Dataset File | Records | Primary Clinical Purpose |
| :--- | :---: | :--- |
| **`diagnosis_data.csv`** | 50,000 | Multi-Modal Diagnostic Classifier (SOAP Symptoms + Lab Biomarkers $\to$ ICD-10 Diagnoses). |
| **`symptom_disease_cooccurrence.csv`** | 100+ | PubMed / Columbia University empirical co-occurrence probabilities with SNOMED-CT concept IDs. |
| **`drug_interactions_reference.csv`** | 200+ | Real-time Drug-Drug & Drug-Allergy Interaction matrix with clinical severity tiers (`CRITICAL`, `MODERATE`). |
| **`clinical_vitals_sepsis_bench.csv`** | 5,000 | Vital telemetry trajectories benchmarked against **NEWS2** and **qSOFA** Sepsis early warning scoring. |
| **`longitudinal_renal_glycemic.csv`** | 2,000 | Serial multi-visit encounters tracking kidney eGFR decline velocity ($\Delta \text{eGFR} \ge 30\%$) and HbA1c control. |
| **`symptom_pairs.csv`** | 10,000 | Semantic synonym clusters for fine-tuning clinical sentence transformers and bio-embeddings. |

---

## 📚 Official Scientific Sources & Canonical Citations

All clinical algorithms, risk calculations, and safety rules in EHR Nexus are built upon permanent, peer-reviewed medical literature and official institutional standards:

### 1. Sepsis & Clinical Deterioration (NEWS2 & qSOFA)
* **NEWS2 (National Early Warning Score 2)**:
  * *Organization*: Royal College of Physicians (RCP) London & NHS England.
  * *Citation*: Smith GB, Prytherch DR, Meredith P, et al. *The ability of the National Early Warning Score (NEWS) to discriminate patients at risk of early cardiac arrest, unanticipated intensive care unit admission, and death*. *Resuscitation*. 2013;84(4):465-470.
  * *Permanent DOI*: [https://doi.org/10.1016/j.resuscitation.2012.12.016](https://doi.org/10.1016/j.resuscitation.2012.12.016)
  * *NHS Policy Link*: [NHS England National Early Warning Score](https://www.england.nhs.uk/ourwork/clinical-policy/sepsis/nationalearlywarningscore/)
* **qSOFA & Sepsis-3 International Consensus**:
  * *Citation*: Singer M, Deutschman CS, Seymour CW, et al. *The Third International Consensus Definitions for Sepsis and Septic Shock (Sepsis-3)*. *JAMA*. 2016;315(8):801–810.
  * *Permanent DOI*: [https://doi.org/10.1001/jama.2016.0287](https://doi.org/10.1001/jama.2016.0287)
  * *PubMed Open Link*: [JAMA Sepsis-3 Paper](https://jamanetwork.com/journals/jama/fullarticle/2492881)

### 2. 10-Year ASCVD Cardiovascular Risk Equation
* *Organization*: American College of Cardiology (ACC) / American Heart Association (AHA).
* *Citation*: Goff DC Jr, Lloyd-Jones DM, Bennett G, et al. *2013 ACC/AHA guideline on the assessment of cardiovascular risk*. *Circulation*. 2014;129(25 Suppl 2):S49-S73.
* *Permanent DOI*: [https://doi.org/10.1161/01.cir.0000437741.48606.98](https://doi.org/10.1161/01.cir.0000437741.48606.98)
* *Interactive Clinical Tool*: [ACC ASCVD Risk Estimator Plus](https://tools.acc.org/ascvd-risk-estimator-plus/)

### 3. Clinical Pharmacology & Drug Interactions
* **FDA Adverse Event Reporting System (FAERS)**:
  * *Organization*: U.S. Food and Drug Administration.
  * *Public Portal*: [FDA FAERS Public Dashboard](https://fis.fda.gov/sense/app/d10be6bb-494e-4cd2-82e4-0135608ddc13/)
* **DrugBank 5.0 Database**:
  * *Citation*: Wishart DS, Feunang YD, Guo AC, et al. *DrugBank 5.0: a major update to the DrugBank database for 2018*. *Nucleic Acids Res*. 2018;46(D1):D1074-D1082.
  * *Permanent DOI*: [https://doi.org/10.1093/nar/gkx1037](https://doi.org/10.1093/nar/gkx1037)
  * *Portal Link*: [DrugBank Online](https://go.drugbank.com/)

### 4. Disease-Symptom Co-occurrence Mining
* **Columbia University Biomedical Informatics Knowledge Base**:
  * *Citation*: Wang X, Chused A, Elhadad N, Friedman C, Markatou M. *Automated knowledge extraction from clinical notes: extraction of disease-symptom relationships*. *AMIA Annu Symp Proc*. 2008;2008:778-782.
  * *NCBI Open Access PMC*: [PMC2655977](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC2655977/)
* **World Health Organization (WHO) ICD-10 Classification**:
  * *Official Portal*: [WHO ICD-10 Browser](https://icd.who.int/browse10/2019/en)

### 5. Chronic Kidney Disease & Glycemic Standards
* **KDIGO CKD Evaluation & Management Guidelines**:
  * *Organization*: Kidney Disease: Improving Global Outcomes.
  * *Guidelines Resource*: [KDIGO Clinical Practice Guidelines](https://kdigo.org/guidelines/ckd-evaluation-and-management/)
* **ADA Estimated Average Glucose (eAG) Formula**:
  * *Organization*: American Diabetes Association.
  * *Citation*: Nathan DM, Kuenen J, Borg R, et al. *Translating the A1C assay into estimated average glucose values*. *Diabetes Care*. 2008;31(8):1473-1478.
  * *Permanent DOI*: [https://doi.org/10.2337/dc08-0545](https://doi.org/10.2337/dc08-0545)

### 6. External Hospital EHR Databases (For Benchmarking)
* **MIMIC-IV v2.2 (MIT / PhysioNet)**:
  * *Citation*: Johnson A, Bulgarelli L, Pollard T, et al. *MIMIC-IV (version 2.2)*. PhysioNet (2023).
  * *Permanent DOI*: [https://doi.org/10.13026/6mm1-ek67](https://doi.org/10.13026/6mm1-ek67)
  * *Direct PhysioNet Access*: [PhysioNet MIMIC-IV Database](https://physionet.org/content/mimiciv/2.2/)
* **Harvard PrimeKG (Precision Medicine Knowledge Graph)**:
  * *Citation*: Chandak P, Huang K, Zitnik M. *Building a knowledge graph to enable precision medicine*. *Nature Scientific Data* 10, 67 (2023).
  * *Permanent DOI*: [https://doi.org/10.1038/s41597-023-01960-3](https://doi.org/10.1038/s41597-023-01960-3)
  * *Open GitHub Repo*: [Harvard PrimeKG Repository](https://github.com/mims-harvard/PrimeKG)

---

## 🔄 Dataset Generation & Retraining

To re-download real-world datasets or regenerate extended clinical datasets:
```bash
# Download authentic real-world datasets from UCI & NIH
node Ai-System/download_real_world_datasets.js

# Generate all 4 extended clinical datasets
node Ai-System/generate_clinical_datasets.js
```

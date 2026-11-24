# Source datasets for the diagnostic engine

Downloaded on 17 November 2026 into `datasets/sources/` (git-ignored, about 190 MB).
Re-create them with `python Ai-System/datasets/fetch_sources.py`.

| Folder | Source | Licence / terms | Contents | Notes |
| --- | --- | --- | --- | --- |
| `ddxplus/` | DDXPlus Dataset (English), Mila / Dialogue Health, NeurIPS 2022. figshare article 22687585 | CC BY 4.0 (credit the authors) | `release_conditions.json`, `release_evidences.json`, train / validate / test patient zips (~1.3 million simulated patients, 49 conditions) | Patients are simulated from a physician-built knowledge base, not real records. No laboratory values. MD5-verified on download |
| `columbia/` | Disease-Symptom Knowledge Database, Columbia University DBMI | No licence stated; cite the source | `page.html` (original) and `columbia_disease_symptom.csv` (133 diseases, 1,865 ranked disease-symptom pairs with UMLS CUIs and synonyms) | Derived from 2004 New York-Presbyterian discharge summaries (US inpatients) |
| `icd10/` | WHO ICD-10 2019 (English) | WHO terms; internal use, reproduction needs WHO permission | ClaML XML and metadata text files (chapters, groups, codes) | Code system PhilHealth uses |
| `ph-guidelines/` | See table below | Publisher terms | PDFs | Rules are written from these by hand and require physician review |

## Philippine guideline documents

| File | Document | Host |
| --- | --- | --- |
| `dengue_cpg_2023_pcp.pdf` | CPG on Diagnosis, Management and Prevention of Dengue in Primary Care, May 2023 (PCP) | UP Manila learning portal |
| `philhealth_pc2026-0009_dengue.pdf` | PhilHealth Circular 2026-0009 (dengue, refers to the revised guideline) | philhealth.gov.ph |
| `hypertension_cpg_2020_exec_summary.pdf` | Executive summary, 2020 Philippine CPG for hypertension (PHA / PSH), J Clin Hypertens 2021 | PubMed Central copy |
| `philhealth_circ2016-003_cap.pdf` | PhilHealth Circular 2016-003 adopting the 2016 Philippine CAP guideline | philhealth.gov.ph |
| `ntp_mop_2014_5th_ed_philhealth.pdf` | National TB Control Program Manual of Procedures, 5th edition (2014) | philhealth.gov.ph |
| `philhealth_leptospirosis_policy_statements.pdf` | PhilHealth policy recommendations from the PH Leptospirosis CPG 2010 (case definition, admission criteria) | philhealth.gov.ph |
| `../criteria/ichd3_pocket_version.pdf` | ICHD-3 pocket version (migraine and tension-type headache criteria) | ihs-headache.org |

Not yet obtained from an official host: the full 2016 Philippine CAP guideline, the TB Manual of
Procedures 6th edition (2020) and the PSMID 2017 typhoid CPG. Copies found online were unofficial (Scribd and similar) and were not used.

## Requires personal registration (not fetched)

- **LOINC** (lab test names): free account at loinc.org; the user must accept the terms.
- **UMLS** (synonyms): free licence from the US National Library of Medicine (UTS).
- **MIMIC-IV** (real hospital records for testing): PhysioNet credentialing and data use agreement. Its terms forbid sending records to online AI services; analysis must run locally.

## Existing files in this folder that must not be used as clinical evidence

- `real_world/columbia_disease_symptom_benchmark.csv` is **not** the Columbia database. It is a 35-row
  Kaggle teaching set ("Fungal infection: itching, nodal_skin_eruptions"). Use `sources/columbia/` instead.
- `../ehr_nexus_ai/data/diagnosis_data.csv` (50,000 rows) and the other files in that folder are
  script-generated, not patient data.
- `real_world/cleveland_clinic_heart_disease.csv` (303 rows) and `real_world/niddk_nih_diabetes.csv`
  (768 rows) are the genuine public datasets, suitable only for small rule checks.

Other research-based profiles cite published criteria by name (IDSA 2014 SSTI, ACR/EULAR 2015 gout, ACR osteoarthritis,
ACP 2017 low back pain, ACG dyspepsia and peptic ulcer, Tokyo Guidelines 2018, AAO-HNSF otitis externa and BPPV, IACS 2020
scabies, PHQ-9, GAD-7, WHO mhGAP, ADA). They are not stored here.

## Outside test cases (added 24 November 2026)

Used only to test the diagnosis engine, never to set a weight. Downloaded into `sources/external/` (git-ignored); the case
texts are never committed. `Ai-System/knowledge/external_cases.py` reads them and fixes which part may be read while building
the engine (development) and which part may not (sealed).

| File | Source | Licence | Use |
| --- | --- | --- | --- |
| `avey_vignettes.jsonl` | 400 primary-care vignettes, each approved by at least 5 of 7 physicians (Hammoud M et al., JMIR AI 2024;3:e46875); copy in medaks/medask-benchmarks | CC0 (data), MIT (repository) | Development and sealed |
| `semigran_vignettes.jsonl` | 45 standardized vignettes of the BMJ symptom-checker audit (Semigran HL et al., BMJ 2015;351:h3480); copy in medaks/medask-benchmarks | Published supplement; MIT (repository) | Sealed |
| `medqa_train.jsonl`, `medqa_test.jsonl` | MedQA, US licensing-exam questions (Jin D et al., 2020), GBaker/MedQA-USMLE-4-options | CC BY 4.0 | Questions asking for the most likely diagnosis; development and sealed |
| `agentclinic_medqa_extended.jsonl` | AgentClinic OSCE-style cases built from MedQA (Schmidgall S et al., 2024) | MIT | Development |

Results: `Ai-System/knowledge/derived/external_evaluation.json` (totals only).

## Prescribing safety sources (added 18 November 2026)

| Folder | Source | Licence / terms | Use |
| --- | --- | --- | --- |
| `ddinter/` | DDInter 2.0 (Xiong G. et al., Nucleic Acids Res. 2025;53(D1):D1356), downloadable files for ATC groups A, B, D, H, L, P, R, V | **CC BY-NC-SA 4.0: non-commercial use only, share alike, credit the authors** | 123,589 Major/Moderate drug-drug interaction pairs |
| `pnf/` | Philippine National Formulary Essential Medicines List, 8th edition (PhilHealth copy, 2 Nov 2022) | Government publication | Local generic names; 285 of 333 extracted ingredients are recognized |

Known gap: the downloadable DDInter files omit pairs where both drugs are cardiovascular, nervous-system, anti-infective or
musculoskeletal (for example sertraline + tramadol, sildenafil + nitroglycerin, digoxin + amiodarone). The most dangerous of
those are curated rules in `Ai-System/knowledge/drug_rules.py`, together with the ONC high-priority list (Phansalkar et al.,
JAMIA 2012) and patient, pregnancy, kidney and dose rules from FDA labels and guidelines. EHR Nexus is a school/thesis project
(owner decision, 18 November 2026); DDInter must be removed if the system is ever used commercially.

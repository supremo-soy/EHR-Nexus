"""Published patient cases for testing the diagnosis engine from outside the project.

  python Ai-System/datasets/fetch_sources.py        # downloads them (git-ignored)

Sets (all public; texts are never committed)
  avey   400 primary-care vignettes, each approved by at least 5 of 7 physicians (Hammoud et al., JMIR AI 2024; CC0)
  bmj    45 standardized vignettes used in the BMJ 2015 symptom-checker audit (Semigran et al.)
  medqa  US licensing-exam questions asking for the most likely diagnosis (Jin et al. 2020; CC BY 4.0)
  osce   215 structured exam cases built from MedQA (AgentClinic, Schmidgall et al.; MIT)

Two parts, fixed by a hash so they cannot drift:
  development  read while building engine v5 (old-library Avey cases, half of the other Avey cases, 60% of
               MedQA training questions, osce)
  sealed       held out, not used to set the weights (two, avey-0 and bmj-2, were displayed when first downloaded): all bmj, the other half of the Avey cases, MedQA test questions and
               40% of its training questions; osce cases built from a sealed question are dropped. Only its
               totals were looked at, a few times, to check that changes generalize

Only adults (16 or older) are used. Reference diagnoses are matched to library names by DIAGNOSIS_MAP, which was
written from the diagnosis names alone.
"""
import hashlib
import json
import re
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / 'datasets' / 'sources' / 'external'

# (pattern on the reference diagnosis, library name). The first match wins; None means "not a library condition".
DIAGNOSIS_MAP = [
    (r'group d strep|sickle cell trait|type b adverse|virus antibodies|triad of cirrhosis|biliary cirrhosis|constrictive pericarditis|inflammatory bowel syndrome|cns lymphoma|cerebral lymphoma|paraneoplastic|c5-c6|non-bacterial prostatitis|cardiac sarcoidosis|high-output heart', None),
    (r'toxic (multi)?nodular goiter', 'Hyperthyroidism'), (r'subacute thyroiditis|de quervain.{0,3} thyroiditis', 'Subacute Thyroiditis'), (r'chronic pancreatitis', 'Chronic Pancreatitis'), (r'oral (thrush|candid)', 'Oral Thrush'),
    (r'emphysematous bleb', 'Spontaneous pneumothorax'), (r'gallstone ileus', 'Bowel Obstruction'), (r'perforated (gastric |duodenal )?(peptic )?ulcer', 'Peritonitis or Perforated Viscus'),
    (r'^(acute )?bronchitis|acute bronchitis', 'Bronchitis'), (r'laryngitis', 'Acute laryngitis'),
    (r'(?<!sclerosing )(?<!biliary )cholangitis(?!.*(primary|sclerosing|biliary))', 'Acute Cholangitis'),
    (r'cholecystitis|cholelithiasis|gallstone(?! pancreatitis)|biliary colic', 'Gallstone Disease or Cholecystitis'),
    (r'allergic rhinitis|non allergic rhinitis|acute rhinitis', 'Allergic sinusitis'), (r'\basthma\b', 'Bronchospasm / acute asthma exacerbation'),
    (r'conjunctivitis', 'Conjunctivitis'), (r'benign paroxysmal positional vertigo|\bbppv\b|^vertigo$', 'Benign Paroxysmal Positional Vertigo'),
    (r'^bronchiectasis', 'Bronchiectasis'), (r'cellulitis|^erysipelas', 'Cellulitis or Skin Abscess'),
    (r'^(cerebral |ischemic |acute )?stroke|^stroke|cerebral infarct|cerebrovascular accident', 'Stroke'),
    (r'chronic kidney (disease|failure)|chronic renal failure|diabetic nephropathy', 'Chronic Kidney Disease'),
    (r'chronic obstructive pulmonary|\bcopd\b|emphysema|chronic bronchitis', 'Acute COPD exacerbation / infection'),
    (r'chronic sinusitis|chronic rhinosinusitis', 'Chronic rhinosinusitis'), (r'acute sinusitis|^sinusitis|rhinosinusitis', 'Acute rhinosinusitis'), (r'cluster headache', 'Cluster headache'),
    (r'common cold|viral upper respiratory|upper respiratory (tract )?infection', 'URTI'),
    (r'heart failure|dilated cardiomyopathy|^cardiomyopathy|left ventricular failure', 'Heart Failure'),
    (r'^(acute |uncomplicated )?cystitis|^urinary tract infection|^uti\b', 'Urinary Tract Infection (cystitis)'),
    (r'^dengue', 'Dengue'), (r'^diabetes mellitus|type 2 diabetes|^diabetes$', 'Type 2 Diabetes Mellitus'), (r'diabetic ketoacidosis', 'Diabetic Ketoacidosis'),
    (r"gastroenteritis|food poisoning|bacillus cereus|norovirus|^salmonella|travell?er.?s diarrhea", 'Acute Gastroenteritis'), (r'^cholera', 'Cholera'),
    (r'epiglottitis', 'Epiglottitis'), (r'functional dyspepsia|^gastritis|acute gastritis', 'Gastritis or Dyspepsia'), (r'pseudogout|calcium pyrophosphate', 'Pseudogout'), (r'^(acute )?gout', 'Gout'),
    (r'^hiv\b|hiv infection|human immunodeficiency|acute retroviral', 'HIV (initial infection)'), (r'^(primary |essential )?hypertension$|hypertensive (emergency|urgency|crisis)', 'Hypertension'),
    (r'hypothyroid|hashimoto|myxedema', 'Hypothyroidism'), (r'hyperthyroid|graves|thyrotoxicosis|thyroid storm|silent thyroiditis|subacute thyroiditis', 'Hyperthyroidism'), (r'inguinal hernia', 'Inguinal hernia'),
    (r'iron deficiency|vitamin b12 deficiency|pernicious anemia|^anemia|sickle cell|thalassemia|folate deficiency|plummer', 'Anemia'),
    (r'lung cancer|apical lung tumor|bronchogenic|small cell (lung )?carcinoma|^pancoast|pulmonary neoplasm', 'Pulmonary neoplasm'), (r'mechanical back pain|^back pain|lumbar strain|low back pain|lumbosacral strain', 'Mechanical Low Back Pain'),
    (r'^migraine', 'Migraine'), (r'myasthenia gravis', 'Myasthenia gravis'), (r'myocardial infarction|^stemi|^nstemi|acute coronary', 'Possible NSTEMI / STEMI'), (r'^myocarditis|viral myocarditis', 'Myocarditis'),
    (r'^osteoarthritis', 'Osteoarthritis'), (r'otitis externa', 'Otitis Externa'), (r'otitis media', 'Acute otitis media'), (r'peptic ulcer|duodenal ulcer|gastric ulcer', 'Peptic Ulcer Disease'), (r'perforated|^peritonitis', 'Peritonitis or Perforated Viscus'),
    (r'tamponade|pericardial effusion', 'Pericardial Effusion or Tamponade'), (r'pericarditis', 'Pericarditis'), (r'pneumonia', 'Pneumonia'), (r'pneumothorax', 'Spontaneous pneumothorax'), (r'pulmonary embol', 'Pulmonary embolism'),
    (r'pyelonephritis', 'Pyelonephritis'), (r'scabies', 'Scabies'), (r'unstable angina|variant angina|prinzmetal', 'Unstable angina'), (r'^(stable )?angina', 'Stable angina'), (r'systemic lupus|^sle\b', 'SLE'), (r'tension(-type)? headache', 'Tension-type Headache'),
    (r'^tinea (pedis|cruris|corporis)|ringworm', 'Tinea (Fungal Skin Infection)'), (r'versicolor', 'Tinea Versicolor'), (r'tubercul', 'Tuberculosis'), (r'(viral|acute) hepatitis|hepatitis [abce]\b', 'Viral Hepatitis'),
    (r'strep|bacterial tons|tonsil+itis|tonsillopharyngitis|bacterial pharyngitis', 'Strep Throat or Tonsillitis'), (r'pharyngitis', 'Viral pharyngitis'), (r'peritonsillar', 'Peritonsillar Abscess'),
    (r'^influenza|^flu\b', 'Influenza'), (r'gastroesophageal reflux|\bgerd\b|reflux esophagitis|^esophagitis', 'GERD'), (r'^anaphyla', 'Anaphylaxis'), (r'atrial fibrillation', 'Atrial fibrillation'), (r'panic (disorder|attack)', 'Panic attack'),
    (r'generali[sz]ed anxiety', 'Generalized Anxiety Disorder'), (r'major depress|^depression', 'Depression'), (r'leptospir', 'Leptospirosis'), (r'typhoid', 'Typhoid Fever'), (r'guillain', 'Guillain-Barré syndrome'), (r'sarcoidosis', 'Sarcoidosis'),
    (r'boerhaave|esophageal rupture', 'Boerhaave'), (r'pancreatic (adeno)?(carcinoma|cancer|adenocarcinoma)', 'Pancreatic neoplasm'), (r'supraventricular tachy|psvt', 'PSVT'), (r'pertussis|whooping', 'Whooping cough'), (r'pulmonary edema', 'Acute pulmonary edema'),
    (r'rib fracture', 'Spontaneous rib fracture'), (r'dystonic reaction|acute dystonia', 'Acute dystonic reactions'), (r'scombroid', 'Scombroid food poisoning'), (r'dyslipid|hyperlipid|hypercholesterol', 'Dyslipidemia'), (r'prediabetes', 'Prediabetes'),
    (r'covid', 'COVID-19'), (r'^malaria', 'Malaria'), (r'^measles|rubeola', 'Measles'), (r'varicella|chicken ?pox', 'Chickenpox (Varicella)'), (r'shingles|herpes zoster(?! keratitis)', 'Shingles (Herpes Zoster)'), (r'^mumps', 'Mumps'),
    (r'mononucleosis', 'Infectious Mononucleosis'), (r'(?<!infantile )meningitis', 'Meningitis'), (r'^impetigo', 'Impetigo'), (r'(?<!atrophic )urethritis|^chlamydia|gonorrh?ea|gonococcal urethritis|cervicitis', 'Urethritis or Cervicitis (Gonorrhea/Chlamydia)'),
    (r'genital herpes', 'Genital Herpes'), (r'syphilis', 'Syphilis'), (r'^tetanus', 'Tetanus'), (r'dysentery|amebi|amoebi|shigell', 'Dysentery (Bacterial or Amoebic)'), (r'chikungunya', 'Chikungunya'), (r'liver abscess', 'Liver Abscess'), (r'endocarditis', 'Infective Endocarditis'),
    (r'appendicitis', 'Acute Appendicitis'), (r'(acute|gallstone) pancreatitis|^pancreatitis', 'Acute Pancreatitis'), (r'bowel obstruction|intestinal obstruction|volvulus', 'Bowel Obstruction'), (r'diverticulitis', 'Diverticulitis'), (r'hemorrhoid', 'Hemorrhoids'),
    (r'anal fissure', 'Anal Fissure'), (r'irritable bowel', 'Irritable Bowel Syndrome'), (r'crohn|ulcerative colitis|inflammatory bowel', 'Inflammatory Bowel Disease'), (r'colon cancer|colorectal|colonic carcinoma|rectal cancer', 'Colorectal Cancer'),
    (r'gastric (adeno)?(cancer|carcinoma)|stomach cancer', 'Gastric Cancer'), (r'cirrhosis', 'Liver Cirrhosis'), (r'upper gastrointestinal bleed|variceal bleed|mallory', 'Upper GI Bleeding'), (r'^constipation', 'Constipation'),
    (r'deep ve(in|nous) thrombosis|\bdvt\b', 'Deep Vein Thrombosis'), (r'aortic dissection', 'Aortic Dissection'), (r'abdominal aortic aneurysm', 'Abdominal Aortic Aneurysm'), (r'peripheral (vascular|arter)', 'Peripheral Artery Disease'),
    (r'chronic venous insuff|varicose', 'Chronic Venous Insufficiency'), (r'superficial thrombophleb', 'Superficial Thrombophlebitis'), (r'vasovagal|situational syncope|neurocardiogenic', 'Vasovagal Syncope'),
    (r'aortic (valve )?stenosis|mitral (valve )?stenosis|mitral regurg|aortic regurg|rheumatic heart', 'Valvular or Rheumatic Heart Disease'), (r'orthostatic hypotension', 'Orthostatic Hypotension'), (r'pleural effusion', 'Pleural Effusion'), (r'sleep apnea', 'Obstructive Sleep Apnea'),
    (r'costochondritis', 'Costochondritis'), (r'nephrolithiasis|kidney stone|ureteric stone|urolithiasis|renal colic|ureterolithiasis', 'Kidney Stones'), (r'benign prostatic', 'Benign Prostatic Hyperplasia'), (r'prostatitis', 'Acute Prostatitis'),
    (r'acute (renal failure|kidney injury|interstitial nephritis|tubular necrosis)', 'Acute Kidney Injury'), (r'nephrotic|minimal change|membranous nephropathy', 'Nephrotic Syndrome'), (r'nephritic|glomerulonephritis', 'Acute Glomerulonephritis'), (r'testicular torsion', 'Testicular Torsion'),
    (r'epididymitis', 'Epididymitis'), (r'urinary incontinence', 'Urinary Incontinence'), (r'bladder cancer|urothelial', 'Bladder Cancer'), (r'hypoglycemia', 'Hypoglycemia'), (r'adrenal insufficiency|addison', 'Adrenal Insufficiency'), (r'cushing', 'Cushing Syndrome'),
    (r'polycystic ovar', 'Polycystic Ovary Syndrome'), (r'^menopause', 'Menopause'), (r'pelvic inflammatory', 'Pelvic Inflammatory Disease'), (r'vaginosis|vaginitis|vulvovaginal|trichomon', 'Vaginitis'), (r'ectopic pregnancy', 'Ectopic Pregnancy'), (r'dysmenorrhea', 'Primary Dysmenorrhea'),
    (r'endometriosis|adenomyosis', 'Endometriosis or Adenomyosis'), (r'fibroids|leiomyoma', 'Uterine Fibroids'), (r'ovarian (cyst|torsion)', 'Ovarian Cyst or Torsion'), (r'mastitis|breast abscess', 'Mastitis or Breast Abscess'), (r'breast cancer|invasive ductal', 'Breast Cancer'), (r'fibroadenoma', 'Fibroadenoma'),
    (r"bell'?s palsy|idiopathic facial paralysis", "Bell's Palsy"), (r'carpal tunnel', 'Carpal Tunnel Syndrome'), (r'sciatica|disc herniation|lumbar radiculopathy|herniated disc', 'Sciatica (Lumbar Radiculopathy)'), (r'subarachnoid hemorrhage', 'Subarachnoid Hemorrhage'),
    (r'transient ischemic', 'Transient Ischemic Attack'), (r'epilepsy|partial seizure|tonic-clonic', 'Epilepsy or Seizure Disorder'), (r'meniere|ménière', "Meniere's Disease"), (r'labyrinthitis|vestibular neuritis', 'Vestibular Neuritis or Labyrinthitis'), (r'parkinson', "Parkinson's Disease"),
    (r'alzheimer|^dementia|vascular dementia', 'Dementia'), (r'diabetic neuropathy|peripheral neuropathy', 'Peripheral Neuropathy'), (r'brain (tumor|abscess)|glioblastoma|meningioma', 'Brain Tumor or Abscess'), (r'trigeminal neuralgia', 'Trigeminal Neuralgia'),
    (r'rheumatoid arthritis', 'Rheumatoid Arthritis'), (r'septic arthritis', 'Septic Arthritis'), (r'adhesive capsulitis|frozen shoulder', 'Frozen Shoulder'), (r'rotator cuff|shoulder bursitis|subacromial|impingement syndrome', 'Rotator Cuff Injury'),
    (r'lateral epicondylitis|tennis elbow', 'Tennis Elbow (Lateral Epicondylitis)'), (r'de quervain', 'De Quervain Tenosynovitis'), (r'plantar fasciitis', 'Plantar Fasciitis'), (r'ankylosing spond', 'Ankylosing Spondylitis'), (r'fibromyalgia', 'Fibromyalgia'),
    (r'vertebral (compression )?fracture', 'Vertebral Compression Fracture'), (r'urticaria', 'Urticaria'), (r'atopic dermatitis|eczema|contact dermatitis', 'Eczema or Contact Dermatitis'), (r'^psoriasis|plaque psoriasis', 'Psoriasis'),
    (r'stevens?-johnson|toxic epidermal|drug (rash|eruption|reaction)', 'Drug Rash (including Stevens-Johnson)'), (r'angle[- ]closure glaucoma', 'Acute Angle-Closure Glaucoma'), (r'^stye|chalazion|hordeolum', 'Stye or Chalazion'), (r'^cataract', 'Cataract'), (r'ear ?wax|cerumen', 'Impacted Earwax'),
    (r'acute (lymphoblastic|myelo\w+) leukemia|^leukemia', 'Acute Leukemia'), (r'lymphoma', 'Lymphoma'),
    (r'^abruptio|placental abruption|placenta pr(a)?evia', 'Placental Abruption or Previa'), (r'hyperemesis', 'Hyperemesis Gravidarum'), (r'pre-?eclampsia|^eclampsia|\bhellp\b', 'Pre-eclampsia'), (r'(spontaneous|threatened|incomplete|inevitable|missed) abortion|miscarriage', 'Miscarriage (Threatened or Incomplete)'),
    (r'preterm labor', 'Labor or Preterm Labor'), (r'^(normal |intrauterine )?pregnancy$', 'Early Pregnancy'), (r'cervical (cancer|carcinoma)', 'Cervical Cancer'), (r'endometrial (cancer|carcinoma|adenocarcinoma|hyperplasia)', 'Endometrial Cancer or Hyperplasia'), (r'ovarian (cancer|carcinoma)', 'Ovarian Cancer'),
    (r'abnormal uterine bleeding|dysfunctional uterine|anovulatory', 'Abnormal Uterine Bleeding (Ovulatory)'), (r'bartholin', 'Bartholin Cyst or Abscess'), (r'genital wart|condyloma acuminat', 'Genital Warts'), (r'prostate (cancer|adenocarcinoma|carcinoma)|prostatic adenocarcinoma', 'Prostate Cancer'),
    (r'varicocele|hydrocele', 'Hydrocele or Varicocele'), (r'testicular (cancer|tumor)|seminoma', 'Testicular Cancer'), (r'renal cell carcinoma', 'Kidney Cancer (Renal Cell Carcinoma)'), (r'polycystic kidney', 'Polycystic Kidney Disease'), (r'^multiple myeloma', 'Multiple Myeloma'),
    (r'polymyalgia|giant cell arteritis|temporal arteritis', 'Giant Cell Arteritis or Polymyalgia Rheumatica'), (r'immune thrombocytopeni|idiopathic thrombocytopenic', 'Immune Thrombocytopenia'), (r'^essential tremor', 'Essential Tremor'), (r'^multiple sclerosis', 'Multiple Sclerosis'), (r'concussion|subdural', 'Head Injury (Concussion or Subdural Hematoma)'),
    (r'^sepsis|septic shock', 'Sepsis'), (r'heat (stroke|exhaustion)|^dehydration|^volume depletion', 'Dehydration or Heat Illness'), (r'corneal (abrasion|ulcer)|keratitis', 'Corneal Abrasion or Keratitis'), (r'uveitis|^iritis', 'Uveitis or Iritis'), (r'dry eye|blepharitis', 'Dry Eye or Blepharitis'), (r'pterygium', 'Pterygium'),
    (r'retinal detachment', 'Retinal Detachment'), (r'diabetic retinopathy|macular degeneration', 'Retinal Disease (Diabetic Retinopathy or Macular Degeneration)'), (r'aphthous', 'Mouth Ulcers (Aphthous Stomatitis)'), (r'temporomandibular', 'Temporomandibular Disorder'), (r'dental (abscess|caries)|tooth abscess|periodont', 'Toothache or Dental Abscess'),
    (r'ankle sprain|sprained ankle', 'Ankle Sprain'), (r'menisc|cruciate ligament|collateral ligament tear', 'Knee Ligament or Meniscus Injury'), (r'cervical radiculopathy|cervical spondylosis|neck strain|whiplash', 'Neck Strain or Cervical Radiculopathy'), (r'trigger finger', 'Trigger Finger'),
    (r'spinal stenosis|degenerative disc', 'Lumbar Spinal Stenosis or Disc Disease'), (r'patellofemoral', 'Patellofemoral Pain'), (r'achilles tend', 'Achilles Tendinopathy'), (r'muscle (strain|contusion)', 'Muscle Strain or Contusion'), (r'(shoulder|hip) dislocation|^(shoulder|hip|femoral neck|humer\w+|wrist|colles|scaphoid|radial|ankle|clavic\w+) fracture', 'Fracture or Dislocation'),
    (r'thyroid (nodule|adenoma)|goiter', 'Thyroid Nodule or Goiter'), (r'thyroid (cancer|carcinoma)', 'Thyroid Cancer'), (r'(?<!secondary )hyperparathyroid', 'High Calcium or Hyperparathyroidism'), (r'pituitary adenoma|prolactinoma|acromegaly', 'Pituitary Adenoma'), (r'^acne', 'Acne'), (r'seborrheic dermatitis', 'Seborrheic Dermatitis'),
    (r'pityriasis rosea', 'Pityriasis Rosea'), (r'molluscum|^warts?$|verruca vulgaris|viral wart', 'Viral Warts or Molluscum'), (r'herpes labialis|cold sore', 'Cold Sores (Herpes Labialis)'), (r'^lipoma|epidermoid cyst|sebaceous cyst|epidermal (inclusion )?cyst', 'Lipoma or Skin Cyst'), (r'onychomycosis', 'Tinea (Fungal Skin Infection)'), (r'^leprosy', 'Leprosy'), (r'^rubella', 'Rubella'),
    (r'^insomnia', 'Insomnia'), (r'schizophreni|schizophreniform|schizoaffective|brief psychotic|delusional disorder|^psychosis', 'Psychosis (including Schizophrenia)'), (r'bipolar', 'Bipolar Disorder'), (r'post-?traumatic stress|acute stress disorder', 'Post-Traumatic Stress Disorder'), (r'ascaria|pinworm|enterobi|helminth|hookworm|strongyl', 'Intestinal Worms'),
    (r'hepatocellular', 'Liver Cancer (Hepatocellular Carcinoma)'), (r'fatty liver|steatohepatitis', 'Fatty Liver Disease'), (r'esophageal (cancer|carcinoma|adenocarcinoma)', 'Esophageal Cancer'), (r'achalasia|esophageal spasm', 'Achalasia or Esophageal Spasm'), (r'lactose intolerance', 'Lactose Intolerance'), (r'^rhabdomyolysis', 'Rhabdomyolysis'),
    (r'pulmonary fibrosis|interstitial lung', 'Interstitial Lung Disease'), (r'heart block|sick sinus', 'Heart Block or Slow Rhythm'), (r'dog bite|rabies', 'Animal Bite (Rabies Exposure)'),
]
_MAP = [(re.compile(pattern, re.I), name) for pattern, name in DIAGNOSIS_MAP]
# The same clinical problem under another library name also counts.
ALSO_ACCEPTED = {'Strep Throat or Tonsillitis': ['Viral pharyngitis'], 'Viral pharyngitis': ['Strep Throat or Tonsillitis'], 'Heart Failure': ['Acute pulmonary edema'], 'Acute pulmonary edema': ['Heart Failure'],
                 'Possible NSTEMI / STEMI': ['Unstable angina'], 'Transient Ischemic Attack': ['Stroke'], 'Stroke': ['Transient Ischemic Attack'], 'Peritonitis or Perforated Viscus': ['Peptic Ulcer Disease'], 'Subacute Thyroiditis': ['Hyperthyroidism'], 'Thyroid Cancer': ['Thyroid Nodule or Goiter'], 'Muscle Strain or Contusion': ['Mechanical Low Back Pain']}
# Avey diagnoses that were in the earlier 77-condition library; those cases were read while checking it.
EARLIER_LIBRARY = {
    'Acute Bronchitis', 'Acute Laryngitis', 'Acute Cholecystitis', 'Cholelithiasis', 'Allergic Rhinitis', 'Asthma', 'Bacterial Conjunctivitis', 'Allergic Conjunctivitis', 'Viral Conjunctivitis', 'Benign Paroxysmal Positional Vertigo', 'Bronchiectasis',
    'Cellulitis', 'Cerebral Stroke', 'Chronic Kidney Disease', 'Chronic Obstructive Pulmonary Disease', 'Chronic Sinusitis', 'Cluster Headache', 'Common Cold', 'Congestive Heart Failure', 'Heart Failure', 'Cystitis', 'Dengue Fever', 'Diabetes Mellitus',
    'Acute Bacterial Gastroenteritis', 'Epiglottitis', 'Functional Dyspepsia', 'Gout', 'Hiv Infection', 'Hypertension', 'Hypothyroidism', 'Inguinal Hernia', 'Iron Deficiency Anemia', 'Lung Cancer', 'Mechanical Back Pain', 'Migraine Headache', 'Myasthenia Gravis',
    'Myocardial Infarction', 'Myocarditis', 'Osteoarthritis', 'Otitis Externa', 'Otitis Media', 'Peptic Ulcer Disease', 'Pericarditis', 'Pneumonia', 'Typical Pneumonia', 'Primary Spontaneous Pneumothorax', 'Secondary Spontaneous Pneumothorax', 'Pulmonary Embolism',
    'Pyelonephritis', 'Scabies', 'Stable Angina', 'Systemic Lupus Erythematosus', 'Tension Headache', 'Tinea Pedis', 'Tuberculosis', 'Unstable Angina', 'Viral Hepatitis', 'Tonsillopharyngitis'}


def library_names(diagnosis):
    text = ' '.join(str(diagnosis).replace('\n', ' ').split())
    for pattern, name in _MAP:
        if pattern.search(text):
            return [name] + ALSO_ACCEPTED.get(name, []) if name else []
    return []


_VITAL = {
    'temp': re.compile(r'temperature\s*(?:is|of|was|:)?\s*(?:about\s*)?(\d{2,3}(?:\.\d)?)\s*(?:°|º|o|deg(?:rees)?)?\s*\.?\s*([CF])', re.I), 'temp2': re.compile(r'\(?T(?:emp)?\s*[:=]?\s*(\d{2,3}(?:\.\d)?)\s*°?\s*([CF])\b'),
    'hr': re.compile(r'(?:pulse|heart rate|HR)\s*(?:rate)?\s*(?:is|of|was|:)?\s*(?:regular at |weak at )?(\d{2,3})\s*(?:/|per|beats|bpm|b)', re.I), 'rr': re.compile(r'(?:respirations?|respiratory rate|RR)\s*(?:rate)?\s*(?:are|is|of|was|were|:)?\s*(\d{1,2})\s*(?:/|per|breaths)', re.I),
    'bp': re.compile(r'(?:blood pressure|BP)\s*(?:is|of|was|:)?\s*(?:measured at\s*)?(\d{2,3})\s*/\s*(\d{2,3})', re.I), 'spo2': re.compile(r'(?:oxygen saturation|SpO2|O2 sat(?:uration)?|pulse oximetry)\D{0,40}?(\d{2,3})\s*%', re.I)}
_LABS = [
    ('Hemoglobin (Hgb)', r'h(?:a)?emoglobin(?! A1c| a1c)(?: concentration| level)?', 'g/dL', (2, 22)), ('White Blood Cell (WBC)', r'(?:leukocyte count|white blood cell count|WBC(?: count)?|leukocytes)', 'x10^9/L', (0.1, 400)), ('Platelets (PLT)', r'platelet(?:s| count)?', 'x10^9/L', (1, 2000)),
    ('Hemoglobin A1c (HbA1c)', r'(?:hemoglobin A1c|HbA1c|A1C)', '%', (3, 20)), ('Sodium (Na+)', r'(?:serum )?(?:Na\+|sodium)', 'mmol/L', (100, 180)), ('Potassium (K+)', r'(?:serum )?(?:K\+|potassium)', 'mmol/L', (1.5, 9)), ('Serum Creatinine', r'creatinine', 'mg/dL', (0.2, 20)),
    ('Glucose', r'(?:serum )?glucose', 'mg/dL', (20, 1200)), ('Uric Acid', r'uric acid', 'mg/dL', (1, 20)), ('Alanine Aminotransferase (ALT)', r'(?:ALT|alanine aminotransferase|alanine transaminase)(?:,? GPT)?', 'U/L', (2, 20000)),
    ('Aspartate Aminotransferase (AST)', r'(?:AST|aspartate aminotransferase|aspartate transaminase)(?:,? GOT)?', 'U/L', (2, 20000)), ('Thyroid Stimulating Hormone (TSH)', r'(?:TSH|thyroid[- ]stimulating hormone)', 'mIU/L', (0.0, 200)), ('Total Cholesterol', r'total cholesterol', 'mg/dL', (80, 700)),
    ('Low-Density Lipoprotein (LDL)', r'LDL(?:[- ]cholesterol)?', 'mg/dL', (20, 500))]
_RANGE = {'Alanine Aminotransferase (ALT)': (None, 50), 'Aspartate Aminotransferase (AST)': (None, 50), 'Thyroid Stimulating Hormone (TSH)': (0.4, 4.5)}


def vitals_in(text):
    """Vital signs written in the case text, as the nurse would have typed them."""
    found = {}
    match = _VITAL['temp'].search(text) or _VITAL['temp2'].search(text)
    if match:
        found['temp'] = f'{match[1]} {match[2].upper()}'
    for key in ('hr', 'rr', 'spo2'):
        match = _VITAL[key].search(text)
        if match:
            found[key] = match[1]
    match = _VITAL['bp'].search(text)
    if match:
        found['bp'] = f'{match[1]}/{match[2]}'
    return found


def labs_in(text):
    """Common laboratory values written in the case text, as verified results."""
    found = []
    for name, pattern, unit, (low, high) in _LABS:
        match = re.search(r'(?<![\w-])' + pattern + r'\s*(?:level|concentration|count|value)?\s*(?:is|of|was|:|=|,)?\s*(?:>|<)?\s*(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(%|/?\s*mm3|/μL|/µL|/mcL|x\s*10\S*|×\s*10\S*|K/\S+|g/dL|g/L|mg/dL|mmol/L|mEq/L|U/L|IU/L|μU/mL|µU/mL|mIU/L|mU/L)?', text, re.I)
        if not match:
            continue
        value, printed = float(match[1].replace(',', '')), (match[2] or '').replace(' ', '')
        if name in ('White Blood Cell (WBC)', 'Platelets (PLT)') and value > 1000:
            value /= 1000
        if name == 'Hemoglobin (Hgb)' and printed.lower() == 'g/l':
            value /= 10
        if not low <= value <= high:
            continue
        status = None
        if name in _RANGE:
            lower, upper = _RANGE[name]
            status = 'high' if value > upper else 'low' if lower is not None and value < lower else 'normal'
        found.append({'name': name, 'value': round(value, 2), 'unit': unit, 'status': status})
    if re.search(r'troponin\w*(?: \w)?(?:\s+\w+){0,4}\s+(?:elevated|raised|increased|positive|high)|(?:elevated|raised|increased|positive)(?:\s+\w+){0,4}\s+troponin', text, re.I):
        found.append({'name': 'Cardiac Troponin I', 'value': 2, 'unit': 'ng/mL', 'status': 'high'})
    return found


def age_and_sex(text):
    head = text[:260]
    years = re.search(r'(\d{1,3})[\s-]*(?:year|yr|y/o|yo)s?[\s-]*(?:old)?', head, re.I)
    young = re.search(r'(\d{1,2})[\s-]*(?:month|week|day|hour)s?[\s-]*old|\b(?:newborn|neonate|infant|toddler)\b', head, re.I)
    age = int(years[1]) if years else 0 if young else None
    if young and (not years or young.start() < years.start()):
        age = 0
    woman = re.search(r'\b(woman|girl|female|lady|mother|gravida|waitress|housewife|G\dP\d)\b', head, re.I)
    man = re.search(r'\b(man|boy|male|gentleman)\b', head, re.I)
    sex = 'female' if woman and (not man or woman.start() < man.start()) else 'male' if man else 'female' if re.search(r'\bshe\b|\bher\b', head, re.I) else 'male'
    return age, sex


def _hash(text):
    return int(hashlib.sha256(text.encode('utf8')).hexdigest()[:8], 16)


def _lines(name):
    with (SOURCE / name).open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]


_ASKS = re.compile(r'(?:most likely (?:underlying )?(?:diagnosis|condition)|diagnosis is most likely|most likely diagnos|most likely explanation for (?:this|these|his|her)|most likely cause of (?:this|these|the|his|her) (?:patient|symptom|condition|presentation|finding))', re.I)


def _flat(value, key=''):
    if isinstance(value, dict):
        return ' '.join(_flat(v, k) for k, v in value.items())
    if isinstance(value, list):
        return ', '.join(_flat(v) for v in value) + '.'
    return f"{key.replace('_', ' ')}: {value}." if key else str(value)


def build_cases():
    cases = []

    def add(group, number, diagnosis, age, sex, subjective, objective, vitals, labs, part):
        cases.append({'set': group, 'id': f'{group}-{number}', 'diagnosis': str(diagnosis).strip(), 'truth': library_names(diagnosis), 'age': age, 'sex': sex, 'subjective': subjective,
                      'objective': objective, 'vitals': vitals, 'labs': labs, 'part': part})
    for number, row in enumerate(_lines('avey_vignettes.jsonl')):
        diagnosis = row['correct_diagnosis'].strip()
        parts = [f"Chief complaint: {row['chief_complaints']}.", row['presentation'].strip()]
        if row['absent_findings'].strip(' -'):
            parts.append(row['absent_findings'].strip().rstrip('.') + '.')
        if row['physical_history'].strip(' -') and row['physical_history'].strip().lower() not in ('none', 'nil', 'no'):
            parts.append(f"Past medical history: {row['physical_history'].strip()}.")
        if row['social_history'].strip(' -'):
            parts.append(f"Social history: {row['social_history'].strip()}.")
        age, _ = age_and_sex(row['demographics'])
        sex = 'female' if re.search(r'female|woman|girl', row['demographics'], re.I) else 'male'
        add('avey', number, diagnosis, age, sex, '\n'.join(parts), '', {}, [], 'development' if diagnosis in EARLIER_LIBRARY or _hash(row['presentation']) % 2 == 0 else 'sealed')
    for number, row in enumerate(_lines('semigran_vignettes.jsonl')):
        text = row['case_description']
        age, sex = age_and_sex(text)
        add('bmj', number, row['correct_diagnosis'], age, sex, text, '', vitals_in(text), labs_in(text), 'sealed')
    sealed_words = []
    for name in ('train', 'test'):
        for number, row in enumerate(_lines(f'medqa_{name}.jsonl')):
            question = row['question'].strip()
            if not _ASKS.search(question[-320:]):
                continue
            cut = max((m.start() for m in re.finditer(r'(?:^|[.?!]\s+)(?=[^.?!]*\?\s*$)', question)), default=len(question))
            text = question[:cut + 1].strip() if cut > 100 else re.sub(r'[^.?!]*\?\s*$', '', question).strip()
            age, sex = age_and_sex(text)
            part = 'sealed' if name == 'test' or _hash(question) % 10 < 4 else 'development'
            add('medqa', f'{name}-{number}', row['answer'], age, sex, text, '', vitals_in(text), labs_in(text), part)
            if part == 'sealed':
                sealed_words.append(set(re.findall(r'[a-z]{4,}', question.lower())))
    for number, row in enumerate(_lines('agentclinic_medqa_extended.jsonl')):
        case = row['OSCE_Examination']
        person, examined, results = case['Patient_Actor'], case.get('Physical_Examination_Findings', {}), case.get('Test_Results', {})
        subjective = (f"{person.get('History', '')}\nSymptoms: {_flat(person.get('Symptoms', {}))}\nPast medical history: {person.get('Past_Medical_History', '')}\n"
                      f"Social history: {person.get('Social_History', '')}\nReview of systems: {person.get('Review_of_Systems', '')}")
        objective = _flat({k: v for k, v in examined.items() if k != 'Vital_Signs'}) + '\n' + _flat(results)
        words = set(re.findall(r'[a-z]{4,}', (subjective + objective).lower()))
        if max((len(words & other) / max(1, len(other)) for other in sealed_words), default=0) > 0.5:
            continue  # built from a sealed question
        age, sex = age_and_sex(str(person.get('Demographics', '')))
        signs = _flat(examined.get('Vital_Signs', {})) if isinstance(examined, dict) else ''
        add('osce', number, case['Correct_Diagnosis'], age, sex, subjective, objective, vitals_in(signs.replace('_', ' ')), labs_in(_flat(results).replace('_', ' ')), 'development')
    return [case for case in cases if case['age'] is None or case['age'] >= 16]

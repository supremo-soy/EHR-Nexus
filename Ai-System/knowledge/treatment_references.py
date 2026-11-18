"""Guideline treatment references shown beside AI suggestions.

These are REFERENCES, not treatment selection: medicine names only (no doses),
each condition citing its guideline. The clinician chooses the drug, dose and
duration; nothing is entered into the prescription automatically, and the full
prescribing safety screen still runs when prescribing. Each option is screened
against the patient's allergies, pregnancy, kidney function and current
medicines. `screen` lists ALTERNATIVES, each screened separately; an alternative
that is a fixed combination or regimen is written as a list of ingredients.

line: first-line | alternative | adjunct | avoid
STATUS: drafted from the cited guidelines; requires physician/pharmacist review.
"""


def option(label, line, screen=(), note=None):
    return {'label': label, 'line': line, 'screen': list(screen), 'note': note}


TREATMENT_REFERENCES = {
    'Pneumonia': {
        'source': 'PH CAP CPG 2016 (PSMID/PCCP/PAFP/PCR), low-risk community-acquired pneumonia',
        'note': 'Assess severity first (CURB-65 or the CPG risk categories); moderate or high risk needs hospital care.',
        'options': [option('Amoxicillin (no comorbidity)', 'first-line', ['amoxicillin']),
                    option('Azithromycin or clarithromycin (macrolide)', 'alternative', ['azithromycin', 'clarithromycin'],
                           'Option for penicillin allergy or suspected atypical pathogens.'),
                    option('Co-amoxiclav or cefuroxime, with or without a macrolide (stable comorbidity)', 'alternative',
                           [['amoxicillin', 'clavulanic acid'], 'cefuroxime'])]},
    'Urinary Tract Infection (cystitis)': {
        'source': 'IDSA/ESCMID 2010 uncomplicated cystitis guideline; PSMID UTI CPG 2015',
        'note': 'Use local resistance data; send a culture if recurrent, complicated or in pregnancy.',
        'options': [option('Nitrofurantoin', 'first-line', ['nitrofurantoin']),
                    option('Fosfomycin', 'alternative', ['fosfomycin']),
                    option('Co-trimoxazole (only where local resistance is low)', 'alternative', [['sulfamethoxazole', 'trimethoprim']]),
                    option('Fluoroquinolones for uncomplicated cystitis', 'avoid', note='Reserve for pyelonephritis or resistant infection.')]},
    'Pyelonephritis': {
        'source': 'IDSA/ESCMID 2010 pyelonephritis guideline',
        'note': 'Send a urine culture. Vomiting, sepsis or pregnancy needs hospital care.',
        'options': [option('Ciprofloxacin or levofloxacin (where resistance is low)', 'first-line', ['ciprofloxacin', 'levofloxacin']),
                    option('Ceftriaxone (initial parenteral dose or hospital care)', 'alternative', ['ceftriaxone'])]},
    'Dengue': {
        'source': 'PH Dengue CPG 2023 (recommendations 4-7) and WHO dengue guidance',
        'note': 'No antiviral treatment exists. Care is supportive with close monitoring of warning signs and CBC.',
        'options': [option('Oral rehydration solution', 'first-line', [], 'Recommended to prevent poor outcomes (rec. 4).'),
                    option('Paracetamol for fever', 'adjunct', ['acetaminophen']),
                    option('NSAIDs and aspirin (ibuprofen, mefenamic acid, aspirin)', 'avoid', note='Bleeding risk.'),
                    option('Acid suppressants to prevent bleeding or abdominal pain', 'avoid', note='Not recommended (recs. 5-6).')]},
    'Leptospirosis': {
        'source': 'PH Leptospirosis CPG 2010',
        'note': 'Any admission criterion (jaundice, oliguria, breathing difficulty, unstable vital signs) needs hospital care.',
        'options': [option('Doxycycline (mild, outpatient)', 'first-line', ['doxycycline']),
                    option('Amoxicillin (mild, outpatient)', 'alternative', ['amoxicillin']),
                    option('Penicillin G or ceftriaxone (moderate to severe, in hospital)', 'alternative', ['ceftriaxone'])]},
    'Typhoid Fever': {
        'source': 'WHO typhoid guidance; PSMID 2017 typhoid CPG (pending physician check)',
        'options': [option('Azithromycin (uncomplicated)', 'first-line', ['azithromycin']),
                    option('Cefixime', 'alternative', ['cefixime']),
                    option('Ciprofloxacin (only if susceptible)', 'alternative', ['ciprofloxacin'])]},
    'Tuberculosis': {
        'source': 'National TB Control Program Manual of Procedures',
        'note': 'Confirm with sputum testing and register with a TB-DOTS facility; treatment follows the program regimen.',
        'options': [option('Program regimen: isoniazid, rifampicin, pyrazinamide, ethambutol', 'first-line',
                           [['isoniazid', 'rifampicin', 'pyrazinamide', 'ethambutol']])]},
    'Influenza': {
        'source': 'WHO clinical practice guidelines for influenza (2024)',
        'options': [option('Supportive care and paracetamol', 'first-line', ['acetaminophen']),
                    option('Oseltamivir (high-risk or severe, ideally within 48 hours)', 'alternative', ['oseltamivir'])]},
    'URTI': {
        'source': 'CDC/ACP adult acute respiratory tract infection guidance',
        'options': [option('Supportive care and paracetamol', 'first-line', ['acetaminophen']),
                    option('Antibiotics', 'avoid', note='Viral illness; antibiotics do not help and drive resistance.')]},
    'Viral pharyngitis': {
        'source': 'IDSA 2012 pharyngitis guideline',
        'options': [option('Supportive care and paracetamol', 'first-line', ['acetaminophen']),
                    option('Antibiotics without a positive strep test', 'avoid')]},
    'Acute Gastroenteritis': {
        'source': 'WHO diarrhoeal disease guidance',
        'options': [option('Oral rehydration salts', 'first-line', []),
                    option('Routine antibiotics', 'avoid', note='Only for suspected cholera, dysentery or other specific indications.'),
                    option('Loperamide with bloody diarrhea or fever', 'avoid')]},
    'Hypertension': {
        'source': '2020 Philippine hypertension CPG (PHA/PSH)',
        'note': 'Most patients need combination therapy; start with lifestyle measures.',
        'options': [option('ACE inhibitor (e.g., enalapril) or ARB (e.g., losartan)', 'first-line', ['enalapril', 'losartan']),
                    option('Calcium channel blocker (e.g., amlodipine)', 'first-line', ['amlodipine']),
                    option('Thiazide or thiazide-like diuretic (e.g., hydrochlorothiazide, indapamide)', 'first-line', ['hydrochlorothiazide'])]},
    'Type 2 Diabetes Mellitus': {
        'source': 'ADA Standards of Care',
        'options': [option('Metformin', 'first-line', ['metformin']),
                    option('SGLT2 inhibitor (e.g., empagliflozin) with heart failure or kidney disease', 'alternative', ['empagliflozin']),
                    option('GLP-1 receptor agonist with cardiovascular disease or obesity', 'alternative', ['liraglutide'])]},
    'Prediabetes': {
        'source': 'ADA Standards of Care',
        'options': [option('Lifestyle program (weight loss, activity)', 'first-line', []),
                    option('Metformin for higher risk', 'alternative', ['metformin'])]},
    'Dyslipidemia': {
        'source': 'ACC/AHA cholesterol guideline; NCEP ATP III',
        'options': [option('Statin (e.g., atorvastatin, rosuvastatin)', 'first-line', ['atorvastatin'])]},
    'Chronic Kidney Disease': {
        'source': 'KDIGO 2024 CKD guideline',
        'options': [option('ACE inhibitor or ARB if albuminuria', 'first-line', ['enalapril', 'losartan']),
                    option('SGLT2 inhibitor (e.g., dapagliflozin)', 'first-line', ['dapagliflozin']),
                    option('NSAIDs', 'avoid', note='Worsen kidney function.')]},
    'Bronchospasm / acute asthma exacerbation': {
        'source': 'GINA 2024',
        'options': [option('Inhaled salbutamol', 'first-line', ['salbutamol']),
                    option('Budesonide-formoterol as reliever and controller (GINA track 1)', 'first-line', [['budesonide', 'formoterol']]),
                    option('Oral prednisone for a moderate or severe exacerbation', 'adjunct', ['prednisone'])]},
    'Acute COPD exacerbation / infection': {
        'source': 'GOLD 2024 report',
        'options': [option('Inhaled salbutamol with or without ipratropium', 'first-line', ['salbutamol', ['salbutamol', 'ipratropium']]),
                    option('Oral prednisone (5 days)', 'adjunct', ['prednisone']),
                    option('Antibiotic if sputum is purulent (e.g., amoxicillin, doxycycline)', 'adjunct', ['amoxicillin', 'doxycycline'])]},
    'GERD': {
        'source': 'ACG 2022 GERD guideline',
        'options': [option('Proton pump inhibitor trial (e.g., omeprazole)', 'first-line', ['omeprazole'])]},
    'Gastritis or Dyspepsia': {
        'source': 'ACG/CAG 2017 dyspepsia guideline',
        'options': [option('Test and treat H. pylori', 'first-line', []),
                    option('Proton pump inhibitor (e.g., omeprazole)', 'first-line', ['omeprazole'])]},
    'Peptic Ulcer Disease': {
        'source': 'ACG 2017 H. pylori guideline',
        'options': [option('Proton pump inhibitor (e.g., omeprazole)', 'first-line', ['omeprazole']),
                    option('H. pylori eradication if positive', 'adjunct', []),
                    option('NSAIDs', 'avoid', note='Stop if possible; they cause and worsen ulcers.')]},
    'Gout': {
        'source': '2020 ACR gout management guideline',
        'options': [option('Low-dose colchicine', 'first-line', ['colchicine']),
                    option('NSAID (e.g., naproxen)', 'first-line', ['naproxen']),
                    option('Oral prednisone', 'alternative', ['prednisone']),
                    option('Allopurinol for long-term urate lowering (not started for the flare alone)', 'adjunct', ['allopurinol'])]},
    'Migraine': {
        'source': 'AHS 2021 acute migraine treatment consensus',
        'options': [option('Paracetamol or an NSAID (e.g., ibuprofen, naproxen)', 'first-line', ['acetaminophen', 'ibuprofen']),
                    option('Triptan (e.g., sumatriptan)', 'alternative', ['sumatriptan']),
                    option('Opioids', 'avoid', note='Increase medication-overuse headache and dependence.')]},
    'Tension-type Headache': {
        'source': 'EFNS tension-type headache guideline',
        'options': [option('Paracetamol or ibuprofen', 'first-line', ['acetaminophen', 'ibuprofen'])]},
    'Allergic sinusitis': {
        'source': 'ARIA guideline (allergic rhinitis)',
        'options': [option('Intranasal corticosteroid (e.g., budesonide, mometasone)', 'first-line', ['budesonide']),
                    option('Non-sedating oral antihistamine (e.g., cetirizine, loratadine)', 'first-line', ['cetirizine'])]},
    'Scabies': {
        'source': 'WHO scabies guidance',
        'options': [option('Permethrin 5% cream for the patient and household contacts', 'first-line', ['permethrin'])]},
    'Tinea (Fungal Skin Infection)': {
        'source': 'AAD tinea guidance',
        'options': [option('Topical azole (e.g., clotrimazole) or terbinafine', 'first-line', ['clotrimazole', 'terbinafine'])]},
    'Cellulitis or Skin Abscess': {
        'source': 'IDSA 2014 skin and soft tissue infection guideline',
        'options': [option('Cephalexin (non-purulent cellulitis)', 'first-line', ['cephalexin']),
                    option('Incision and drainage for an abscess', 'first-line', []),
                    option('Co-trimoxazole or doxycycline when MRSA is suspected', 'alternative', [['sulfamethoxazole', 'trimethoprim'], 'doxycycline'])]},
    'Otitis Externa': {
        'source': 'AAO-HNSF 2014 acute otitis externa guideline',
        'options': [option('Topical antibiotic ear drops (e.g., ofloxacin)', 'first-line', ['ofloxacin']),
                    option('Oral antibiotics for uncomplicated cases', 'avoid')]},
    'Hypothyroidism': {
        'source': 'ATA hypothyroidism guidelines',
        'options': [option('Levothyroxine', 'first-line', ['levothyroxine'])]},
    'Hyperthyroidism': {
        'source': 'ATA hyperthyroidism guidelines',
        'options': [option('Methimazole', 'first-line', ['methimazole']),
                    option('Propranolol for symptoms', 'adjunct', ['propranolol']),
                    option('Propylthiouracil in the first trimester of pregnancy', 'alternative', ['propylthiouracil'])]},
    'Anemia': {
        'source': 'WHO anaemia guidance',
        'note': 'Find the cause first (bleeding, diet, menstruation, chronic disease).',
        'options': [option('Oral iron if iron deficiency is confirmed', 'first-line', ['iron'])]},
    'Mechanical Low Back Pain': {
        'source': 'ACP 2017 low back pain guideline',
        'options': [option('Non-drug care first (heat, activity, exercise)', 'first-line', []),
                    option('NSAID or skeletal muscle relaxant', 'alternative', ['ibuprofen']),
                    option('Opioids', 'avoid')]},
    'Osteoarthritis': {
        'source': '2019 ACR/Arthritis Foundation osteoarthritis guideline',
        'options': [option('Exercise and weight management', 'first-line', []),
                    option('Topical or oral NSAID', 'first-line', ['diclofenac']),
                    option('Paracetamol (limited benefit)', 'alternative', ['acetaminophen'])]},
    'Depression': {
        'source': 'WHO mhGAP Intervention Guide',
        'note': 'Assess suicide risk. Offer psychological treatment; refer for severe depression or suicide risk.',
        'options': [option('SSRI (e.g., sertraline, fluoxetine)', 'first-line', ['sertraline'])]},
    'Generalized Anxiety Disorder': {
        'source': 'WHO mhGAP Intervention Guide',
        'options': [option('Psychological treatment', 'first-line', []),
                    option('SSRI (e.g., sertraline)', 'alternative', ['sertraline']),
                    option('Long-term benzodiazepines', 'avoid', note='Dependence risk.')]},
    'Heart Failure': {
        'source': 'ESC 2021 heart failure guideline',
        'note': 'Specialist-guided therapy; confirm with echocardiography.',
        'options': [option('Loop diuretic for congestion (e.g., furosemide)', 'first-line', ['furosemide']),
                    option('ACE inhibitor/ARB/ARNI, beta-blocker, MRA and SGLT2 inhibitor (reduced ejection fraction)', 'first-line',
                           ['enalapril', 'bisoprolol', 'spironolactone', 'dapagliflozin'])]},
    'Possible NSTEMI / STEMI': {
        'source': 'ESC 2023 acute coronary syndrome guideline',
        'note': 'Emergency: arrange immediate transfer.',
        'options': [option('Aspirin, if no allergy or contraindication', 'first-line', ['acetylsalicylic acid'])]},
    'Stroke': {
        'source': 'AHA/ASA acute ischemic stroke guideline',
        'note': 'Emergency: arrange immediate transfer for brain imaging.',
        'options': [option('Aspirin before brain imaging excludes bleeding', 'avoid')]},
    'Anaphylaxis': {
        'source': 'WAO 2020 anaphylaxis guidance',
        'note': 'Emergency.',
        'options': [option('Intramuscular epinephrine', 'first-line', ['epinephrine'])]},
}

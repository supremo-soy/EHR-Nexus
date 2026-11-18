"""Curated prescribing-safety rules layered on top of DDInter.

DDInter 2.0's downloadable files omit pairs where both drugs are in the
cardiovascular, nervous-system, anti-infective or musculoskeletal groups, so
the most dangerous of those are curated here from public sources. Every rule
names its source. Severity levels:

    CRITICAL  contraindicated combination or patient situation
    MAJOR     avoid or monitor closely; requires an explicit override
    MODERATE  caution shown to the prescriber, not blocking

STATUS: drafted by the engineering team from the cited sources; requires
pharmacist/physician review before clinical release.
"""

# Philippine / international names -> DDInter names. Values may be lists for
# fixed combinations.
ALIASES = {
    'paracetamol': 'acetaminophen', 'aspirin': 'acetylsalicylic acid', 'asa': 'acetylsalicylic acid',
    'glibenclamide': 'glyburide', 'cefalexin': 'cephalexin', 'aciclovir': 'acyclovir', 'ciclosporin': 'cyclosporine',
    'chlorphenamine': 'chlorpheniramine', 'valproate': 'valproic acid', 'sodium valproate': 'valproic acid', 'divalproex': 'valproic acid',
    'isosorbide-5-mononitrate': 'isosorbide mononitrate', 'glyceryl trinitrate': 'nitroglycerin', 'gtn': 'nitroglycerin',
    'anastrazole': 'anastrozole', 'lithium': 'lithium carbonate', 'alendronate': 'alendronic acid', 'butylscopolamine': 'scopolamine',
    'hyoscine': 'scopolamine', 'hyoscine butylbromide': 'scopolamine', 'medroxyprogesterone': 'medroxyprogesterone acetate',
    'methylergonovine': 'methylergometrine', 'ferrous sulfate': 'iron', 'ferrous sulphate': 'iron', 'zinc': 'zinc sulfate',
    'retinol': 'vitamin a', 'albuterol': 'salbutamol', 'hctz': 'hydrochlorothiazide', 'frusemide': 'furosemide',
    'adrenaline': 'epinephrine', 'noradrenaline': 'norepinephrine', 'pethidine': 'meperidine', 'dicycloverine': 'dicyclomine',
    'co-amoxiclav': ['amoxicillin', 'clavulanic acid'], 'coamoxiclav': ['amoxicillin', 'clavulanic acid'],
    'amoxicillin clavulanate': ['amoxicillin', 'clavulanic acid'], 'clavulanate': 'clavulanic acid',
    'co-trimoxazole': ['sulfamethoxazole', 'trimethoprim'], 'cotrimoxazole': ['sulfamethoxazole', 'trimethoprim'],
    'phenoxymethylpenicillin': 'penicillin v potassium', 'phenoxymethyl penicillin': 'penicillin v potassium',
}

# Ingredients absent from DDInter but common in the Philippines: recognized so
# curated and patient rules can still apply (they do not get DDInter pairs).
EXTRA_DRUGS = ['domperidone', 'gliclazide', 'trimetazidine', 'mebeverine', 'eperisone', 'butamirate', 'cinnarizine', 'flunarizine',
               'lagundi', 'sambong', 'oral rehydration salts', 'thiamine', 'pyridoxine', 'cyanocobalamin', 'multivitamins', 'permethrin']

CLASSES = {
    'ssri_snri': ['fluoxetine', 'paroxetine', 'citalopram', 'escitalopram', 'sertraline', 'fluvoxamine', 'duloxetine', 'venlafaxine',
                  'desvenlafaxine', 'milnacipran', 'nefazodone'],
    'maoi': ['tranylcypromine', 'phenelzine', 'isocarboxazid', 'procarbazine', 'selegiline', 'moclobemide', 'linezolid', 'methylene blue'],
    'opioids': ['tramadol', 'codeine', 'morphine', 'oxycodone', 'hydrocodone', 'fentanyl', 'methadone', 'tapentadol', 'meperidine',
                'nalbuphine', 'buprenorphine'],
    'benzodiazepines': ['diazepam', 'alprazolam', 'lorazepam', 'clonazepam', 'midazolam', 'bromazepam', 'chlordiazepoxide'],
    'ace_inhibitors': ['captopril', 'enalapril', 'lisinopril', 'ramipril', 'perindopril', 'benazepril', 'quinapril', 'fosinopril'],
    'arbs': ['losartan', 'valsartan', 'irbesartan', 'telmisartan', 'candesartan', 'olmesartan'],
    'potassium_raising': ['spironolactone', 'eplerenone', 'amiloride', 'triamterene', 'potassium chloride'],
    'nsaids': ['ibuprofen', 'naproxen', 'diclofenac', 'mefenamic acid', 'celecoxib', 'etoricoxib', 'meloxicam', 'ketorolac',
               'indomethacin', 'piroxicam'],
    'diuretics': ['furosemide', 'hydrochlorothiazide', 'chlorthalidone', 'indapamide', 'bumetanide'],
    'pde5': ['sildenafil', 'tadalafil', 'vardenafil'],
    'nitrates': ['nitroglycerin', 'isosorbide mononitrate', 'isosorbide dinitrate'],
    'rate_beta_blockers': ['metoprolol', 'atenolol', 'bisoprolol', 'carvedilol', 'propranolol', 'nebivolol'],
    'nondhp_ccb': ['verapamil', 'diltiazem'],
    'qt_known_risk': ['azithromycin', 'clarithromycin', 'erythromycin', 'levofloxacin', 'moxifloxacin', 'ciprofloxacin', 'haloperidol',
                      'chlorpromazine', 'citalopram', 'escitalopram', 'amiodarone', 'sotalol', 'ondansetron', 'methadone', 'domperidone',
                      'hydroxychloroquine', 'chloroquine', 'fluconazole', 'quinine'],
    'strong_cyp3a4_inhibitors': ['clarithromycin', 'erythromycin', 'ketoconazole', 'itraconazole', 'voriconazole', 'ritonavir',
                                 'atazanavir', 'darunavir', 'lopinavir', 'indinavir', 'saquinavir', 'nelfinavir'],
    'simva_lova': ['simvastatin', 'lovastatin'],
    'statins': ['simvastatin', 'lovastatin', 'atorvastatin', 'rosuvastatin', 'pravastatin'],
    'triptans': ['sumatriptan', 'zolmitriptan', 'rizatriptan'],
    'ergots': ['ergotamine', 'methylergometrine', 'dihydroergotamine', 'ergonovine'],
    'tetracyclines': ['doxycycline', 'tetracycline', 'minocycline'],
    'anticoagulants': ['warfarin', 'heparin', 'enoxaparin', 'apixaban', 'rivaroxaban', 'dabigatran', 'edoxaban'],
    'antiplatelets': ['acetylsalicylic acid', 'clopidogrel', 'ticagrelor', 'prasugrel', 'cilostazol'],
    'fluoroquinolones': ['ciprofloxacin', 'levofloxacin', 'moxifloxacin', 'ofloxacin'],
}

ONC = 'Phansalkar et al., JAMIA 2012;19(5):735-43 (ONC high-priority drug-drug interactions)'

# (id, title, severity, side A, side B, explanation, source). Sides are class
# names or lists of ingredients.
CURATED_PAIRS = [
    # The five rules of the previous screen, kept with their identifiers and titles.
    ('bleeding', 'Severe Bleeding Risk', 'CRITICAL', 'anticoagulants', ['nsaids', 'antiplatelets'],
     'Anticoagulant with an NSAID or antiplatelet greatly increases bleeding risk.', 'FDA labels: warfarin, DOACs (bleeding risk with NSAIDs and antiplatelets)'),
    ('serotonin', 'Serotonin Syndrome Risk', 'CRITICAL', 'ssri_snri', ['tramadol'],
     'Serotonin syndrome and lowered seizure threshold.', 'FDA label: tramadol (warnings, serotonin syndrome)'),
    ('potassium', 'Hyperkalemia Review', 'MAJOR', ['ace_inhibitors', 'arbs'], 'potassium_raising',
     'Risk of dangerous hyperkalemia, especially with kidney impairment; monitor potassium.', 'FDA labels: spironolactone, eplerenone (warnings)'),
    ('dual-ras', 'Duplicate Renin-Angiotensin Therapy', 'MAJOR', 'ace_inhibitors', 'arbs',
     'Hyperkalemia, hypotension and kidney injury without added benefit.', 'KDIGO 2021 blood pressure guideline; ONTARGET trial'),
    ('onc-ssri-maoi', 'Serotonin syndrome: SSRI/SNRI with MAO inhibitor', 'CRITICAL', 'ssri_snri', 'maoi',
     'Contraindicated combination; risk of serotonin syndrome.', ONC),
    ('onc-opioid-maoi', 'Serotonin syndrome or hypertensive crisis: opioid with MAO inhibitor', 'CRITICAL',
     ['meperidine', 'methadone', 'tapentadol', 'fentanyl', 'tramadol', 'dextromethorphan'], 'maoi', 'Contraindicated combination.', ONC),
    ('onc-triptan-maoi', 'Triptan with MAO inhibitor', 'CRITICAL', 'triptans', 'maoi', 'Contraindicated combination.', ONC),
    ('onc-statin-cyp3a4', 'Rhabdomyolysis: simvastatin/lovastatin with strong CYP3A4 inhibitor', 'CRITICAL', 'simva_lova',
     ['clarithromycin', 'erythromycin', 'ketoconazole', 'itraconazole', 'voriconazole', 'ritonavir', 'atazanavir', 'darunavir', 'lopinavir',
      'indinavir', 'saquinavir', 'nelfinavir', 'amiodarone', 'verapamil', 'diltiazem', 'fluconazole', 'nefazodone'],
     'Contraindicated or dose-limited combination; risk of rhabdomyolysis.', ONC),
    ('onc-ergot-cyp3a4', 'Ergotism: ergot alkaloid with strong CYP3A4 inhibitor', 'CRITICAL', 'ergots', 'strong_cyp3a4_inhibitors',
     'Contraindicated combination; risk of severe vasospasm and ischemia.', ONC),
    ('onc-tizanidine-cyp1a2', 'Tizanidine with CYP1A2 inhibitor', 'CRITICAL', ['tizanidine'],
     ['ciprofloxacin', 'fluvoxamine', 'mexiletine', 'propafenone', 'zileuton', 'amiodarone', 'ticlopidine'],
     'Contraindicated; marked rise in tizanidine levels with hypotension and sedation.', ONC),
    ('onc-qt-qt', 'QT prolongation: two drugs with known torsades risk', 'MAJOR', 'qt_known_risk', 'qt_known_risk',
     'Additive QT prolongation and torsades de pointes risk; check ECG, electrolytes and alternatives.', ONC + '; CredibleMeds known-risk drugs'),
    ('onc-atazanavir-ppi', 'Atazanavir with proton pump inhibitor', 'CRITICAL', ['atazanavir'],
     ['omeprazole', 'esomeprazole', 'lansoprazole', 'pantoprazole', 'rabeprazole', 'dexlansoprazole'], 'Markedly reduced atazanavir exposure.', ONC),
    ('onc-febuxostat-thiopurine', 'Febuxostat with azathioprine or mercaptopurine', 'CRITICAL', ['febuxostat'], ['azathioprine', 'mercaptopurine'],
     'Contraindicated; thiopurine toxicity.', ONC),
    ('myopathy', 'Myopathy Interaction Review', 'MAJOR', 'statins', ['gemfibrozil', 'clarithromycin', 'erythromycin'],
     'Increased statin levels and myopathy risk.', 'FDA labels: statins (drug interactions)'),
    ('pde5-nitrate', 'Severe hypotension: PDE5 inhibitor with nitrate', 'CRITICAL', 'pde5', 'nitrates',
     'Contraindicated; profound, potentially fatal hypotension.', 'FDA labels: sildenafil, tadalafil, vardenafil (contraindications)'),
    ('opioid-benzodiazepine', 'Respiratory depression: opioid with benzodiazepine', 'MAJOR', 'opioids', 'benzodiazepines',
     'Profound sedation, respiratory depression, coma and death.', 'FDA boxed warning (2016) on opioids with benzodiazepines'),
    ('digoxin-raise', 'Digoxin toxicity: digoxin with amiodarone, verapamil or macrolide', 'MAJOR', ['digoxin'],
     ['amiodarone', 'verapamil', 'clarithromycin', 'erythromycin', 'quinidine'], 'Raised digoxin levels; reduce dose and monitor.',
     'FDA label: digoxin (drug interactions)'),
    ('bradycardia-bb-ccb', 'Bradycardia or heart block: beta-blocker with verapamil or diltiazem', 'MAJOR', 'rate_beta_blockers', 'nondhp_ccb',
     'Additive slowing of heart rate and AV conduction.', 'FDA labels: verapamil, diltiazem (warnings)'),
    ('colchicine-cyp3a4', 'Colchicine toxicity: colchicine with strong CYP3A4 or P-gp inhibitor', 'MAJOR', ['colchicine'],
     ['clarithromycin', 'erythromycin', 'ketoconazole', 'itraconazole', 'ritonavir', 'cyclosporine', 'verapamil', 'diltiazem'],
     'Fatal colchicine toxicity has occurred; reduce dose or avoid.', 'FDA label: colchicine (drug interactions)'),
    ('lithium-raise', 'Lithium toxicity: lithium with NSAID, ACE inhibitor, ARB or thiazide', 'MAJOR', ['lithium carbonate'],
     ['nsaids', 'ace_inhibitors', 'arbs', 'hydrochlorothiazide', 'chlorthalidone', 'indapamide'],
     'Raised lithium levels; monitor levels or avoid.', 'FDA label: lithium (drug interactions)'),
    ('carbamazepine-macrolide', 'Carbamazepine toxicity: carbamazepine with clarithromycin or erythromycin', 'MAJOR', ['carbamazepine'],
     ['clarithromycin', 'erythromycin'], 'Raised carbamazepine levels.', 'FDA label: carbamazepine (drug interactions)'),
    ('nsaid-ssri-bleeding', 'Bleeding: NSAID with SSRI/SNRI', 'MODERATE', 'nsaids', 'ssri_snri',
     'Increased gastrointestinal bleeding risk; consider gastroprotection.', 'FDA labels: SSRIs (abnormal bleeding)'),
    ('nsaid-raas', 'Kidney injury and raised blood pressure: NSAID with ACE inhibitor or ARB', 'MODERATE', 'nsaids', ['ace_inhibitors', 'arbs'],
     'Reduced antihypertensive effect and kidney injury risk.', 'FDA labels: NSAIDs (drug interactions)'),
    ('nsaid-nsaid', 'Duplicate NSAIDs', 'MAJOR', 'nsaids', 'nsaids', 'Two NSAIDs add bleeding and kidney risk without added benefit.',
     'FDA labels: NSAIDs (avoid concomitant NSAIDs)'),
    ('raas-raas-duplicate', 'Duplicate ACE inhibitors or ARBs', 'MAJOR', 'ace_inhibitors', 'ace_inhibitors',
     'Two drugs of the same class.', 'Duplicate therapy check'),
    ('arb-arb-duplicate', 'Duplicate ARBs', 'MAJOR', 'arbs', 'arbs', 'Two drugs of the same class.', 'Duplicate therapy check'),
    ('statin-statin-duplicate', 'Duplicate statins', 'MAJOR', 'statins', 'statins', 'Two drugs of the same class.', 'Duplicate therapy check'),
]

# The "triple whammy": NSAID + ACE inhibitor/ARB + diuretic together.
TRIPLE_WHAMMY = ('triple-whammy', 'Acute kidney injury: NSAID with ACE inhibitor/ARB and diuretic', 'MAJOR',
                 'Combination associated with acute kidney injury; avoid or monitor kidney function.',
                 'Lapi et al., BMJ 2013;346:e8525')

# Patient situations. kind: pregnancy | egfr_below | potassium_above | age_below.
PATIENT_RULES = [
    ('pregnancy', None, ['ace_inhibitors', 'arbs'], 'CRITICAL', 'Fetal toxicity: ACE inhibitor or ARB in pregnancy',
     'Drugs acting on the renin-angiotensin system cause fetal injury and death.', 'FDA boxed warnings (fetal toxicity)'),
    ('pregnancy', None, ['warfarin', 'isotretinoin', 'methotrexate', 'valproic acid', 'misoprostol', 'mycophenolate mofetil', 'ribavirin',
                         'thalidomide', 'acitretin'], 'CRITICAL', 'Contraindicated in pregnancy',
     'Teratogenic or contraindicated in pregnancy.', 'FDA labels (contraindications / boxed warnings)'),
    ('pregnancy', None, ['statins', 'tetracyclines'], 'MAJOR', 'Avoid in pregnancy',
     'Not recommended in pregnancy.', 'FDA labels (pregnancy)'),
    ('pregnancy', None, ['nsaids'], 'MODERATE', 'NSAID in pregnancy',
     'Avoid from 20 weeks of gestation (fetal kidney dysfunction, oligohydramnios) and in the third trimester.',
     'FDA Drug Safety Communication, October 2020'),
    ('pregnancy', None, ['fluoroquinolones'], 'MODERATE', 'Fluoroquinolone in pregnancy', 'Generally avoided in pregnancy; use alternatives when possible.',
     'FDA labels (pregnancy)'),
    ('egfr_below', 30, ['metformin'], 'CRITICAL', 'Metformin with eGFR below 30', 'Contraindicated (lactic acidosis risk).',
     'FDA label: metformin (contraindications)'),
    ('egfr_below', 45, ['metformin'], 'MODERATE', 'Metformin with eGFR 30-44', 'Do not start; reassess benefit and dose if already taking.',
     'FDA label: metformin (2016 labeling change)'),
    ('egfr_below', 30, ['nsaids'], 'MAJOR', 'NSAID with eGFR below 30', 'Avoid in advanced kidney disease.', 'KDIGO 2024 CKD guideline'),
    ('egfr_below', 60, ['nsaids'], 'MODERATE', 'NSAID with reduced kidney function', 'Use the lowest dose for the shortest time; monitor kidney function.',
     'KDIGO 2024 CKD guideline'),
    ('egfr_below', 30, ['nitrofurantoin'], 'MAJOR', 'Nitrofurantoin with eGFR below 30', 'Ineffective and more toxic in kidney impairment.',
     'FDA label: nitrofurantoin; AGS guidance'),
    ('egfr_below', 30, ['spironolactone', 'eplerenone', 'potassium chloride'], 'MAJOR', 'Potassium-raising drug with eGFR below 30',
     'High risk of hyperkalemia.', 'FDA labels: spironolactone, eplerenone'),
    ('egfr_below', 30, ['colchicine', 'dabigatran'], 'MAJOR', 'Dose-limited drug with eGFR below 30', 'Accumulates in kidney impairment; reduce or avoid.',
     'FDA labels: colchicine, dabigatran'),
    ('egfr_below', 60, ['gabapentin', 'pregabalin', 'allopurinol', 'tramadol', 'enoxaparin', 'rivaroxaban', 'apixaban', 'glyburide',
                        'ciprofloxacin', 'levofloxacin'], 'MODERATE', 'Dose adjustment for kidney function',
     'Renally cleared; adjust the dose for eGFR.', 'FDA labels (dosage in renal impairment)'),
    ('potassium_above', 5.0, ['ace_inhibitors', 'arbs', 'potassium_raising'], 'MAJOR', 'Potassium-raising drug with high potassium',
     'Potassium is already above 5.0 mmol/L.', 'FDA labels (hyperkalemia warnings)'),
    ('age_below', 16, ['acetylsalicylic acid'], 'MAJOR', 'Aspirin in a child or adolescent', 'Risk of Reye syndrome.',
     'FDA / UK MHRA aspirin warnings (Reye syndrome)'),
    ('age_below', 8, ['tetracyclines'], 'MAJOR', 'Tetracycline in a child under 8', 'Permanent tooth discoloration.', 'FDA labels: tetracyclines'),
    ('age_below', 18, ['fluoroquinolones'], 'MODERATE', 'Fluoroquinolone in a child', 'Reserved for specific indications in children.',
     'FDA labels: fluoroquinolones (pediatric use)'),
]

# Adult maximum total daily oral doses (mg). Severity when exceeded.
DOSE_LIMITS = {
    'acetaminophen': (4000, 'MAJOR', 'FDA label: acetaminophen (hepatotoxicity above 4 g/day)'),
    'ibuprofen': (3200, 'MAJOR', 'FDA label: ibuprofen'),
    'mefenamic acid': (1500, 'MAJOR', 'FDA label: mefenamic acid'),
    'naproxen': (1500, 'MAJOR', 'FDA label: naproxen'),
    'diclofenac': (150, 'MAJOR', 'FDA label: diclofenac'),
    'celecoxib': (400, 'MAJOR', 'FDA label: celecoxib'),
    'metformin': (2550, 'MAJOR', 'FDA label: metformin'),
    'amlodipine': (10, 'MAJOR', 'FDA label: amlodipine'),
    'losartan': (100, 'MAJOR', 'FDA label: losartan'),
    'atorvastatin': (80, 'MAJOR', 'FDA label: atorvastatin'),
    'rosuvastatin': (40, 'MAJOR', 'FDA label: rosuvastatin'),
    'simvastatin': (40, 'MAJOR', 'FDA label: simvastatin (80 mg restricted)'),
    'allopurinol': (800, 'MAJOR', 'FDA label: allopurinol'),
    'colchicine': (1.8, 'MAJOR', 'FDA label: colchicine (gout flare)'),
    'tramadol': (400, 'MAJOR', 'FDA label: tramadol'),
    'captopril': (150, 'MAJOR', 'FDA label: captopril'),
    'enalapril': (40, 'MAJOR', 'FDA label: enalapril'),
    'metoprolol': (400, 'MAJOR', 'FDA label: metoprolol'),
    'carvedilol': (50, 'MAJOR', 'FDA label: carvedilol'),
    'glyburide': (20, 'MAJOR', 'FDA label: glyburide'),
    'gliclazide': (320, 'MAJOR', 'Product information: gliclazide'),
    'amoxicillin': (4000, 'MODERATE', 'FDA label: amoxicillin'),
    'cetirizine': (10, 'MODERATE', 'FDA label: cetirizine'),
    'loratadine': (10, 'MODERATE', 'FDA label: loratadine'),
    'salbutamol': (32, 'MODERATE', 'Product information: salbutamol tablets'),
}

# Drugs whose oral dosing is weekly: daily dosing is a known fatal error.
WEEKLY_ONLY = {'methotrexate': ('CRITICAL', 'ISMP: oral methotrexate for non-cancer use is dosed once weekly; daily dosing has caused deaths')}

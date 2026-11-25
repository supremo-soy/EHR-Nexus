"""More laboratory tests and printed names for the document reader (November 2026).

Names follow the way Philippine laboratories print them (FBS, Segmenters, SGPT/ALT, Blood Uric Acid). Two kinds
of entry matter for safety:

* new tests, so their results are read at all; and
* longer names that must not be mistaken for a shorter one inside them ("Non-HDL Cholesterol" is not HDL,
  "Urine Creatinine" is not serum creatinine, "Ionized Calcium" is not total calcium).

Spaces and hyphens inside a name are optional when reading ("HDL-Cholesterol", "BloodUricAcid").
"""

# (name in the chart, printed names)
MORE_PANELS = [
    # --- Blood count -----------------------------------------------------------------------------
    ('Hemoglobin (Hgb)', ['haemoglobin', 'hemoglobin mass concentration', 'hemoglobin mass conc']),
    ('Hematocrit (Hct)', ['erythrocyte volume fraction', 'packed cell volume', 'pcv']),
    ('Red Blood Cell (RBC)', ['erythrocyte number concentration', 'erythrocyte count', 'erythrocytes', 'erythrocyte', 'rbc number concentration', 'total rbc']),
    ('White Blood Cell (WBC)', ['leukocyte number concentration', 'wbc number concentration', 'leucocytes', 'leucocyte count', 'total wbc count']),
    ('Platelets (PLT)', ['thrombocyte number concentration', 'thrombocyte count', 'thrombocytes', 'thrombocyte', 'platelet ct', 'plt count']),
    ('Neutrophils', ['segmenters', 'segmenter', 'segmented neutrophils', 'segmented neutrophil', 'segs', 'polymorphonuclears']),
    ('Stabs', ['stab', 'stab cells', 'band cells', 'bands', 'stabs/bands']),
    ('Red Cell Distribution Width SD (RDW-SD)', ['rdw sd']),
    ('Platelet Distribution Width (PDW)', ['pdw', 'platelet distribution width']),
    ('Plateletcrit (PCT)', ['plateletcrit']),
    ('Absolute Neutrophil Count', ['absolute neutrophil count', 'absolute neutrophils', 'neutrophil absolute', 'neutrophils absolute', 'neutrophil #', 'neutrophils #', 'neut #']),
    ('Absolute Lymphocyte Count', ['absolute lymphocyte count', 'absolute lymphocytes', 'lymphocyte absolute', 'lymphocytes absolute', 'lymphocyte #', 'lymphocytes #', 'lymph #']),
    ('Absolute Monocyte Count', ['absolute monocyte count', 'monocytes absolute', 'monocytes #', 'monocyte #']),
    ('Absolute Eosinophil Count', ['absolute eosinophil count', 'eosinophils absolute', 'eosinophils #', 'eosinophil #']),
    ('Absolute Basophil Count', ['absolute basophil count', 'basophils absolute', 'basophils #', 'basophil #']),
    ('Reticulocyte Count', ['reticulocyte count', 'reticulocytes', 'retic count']),
    ('Erythrocyte Sedimentation Rate (ESR)', ['erythrocyte sedimentation rate', 'sedimentation rate', 'sed rate', 'esr']),
    ('Mean Corpuscular Hemoglobin Concentration (MCHC)', ['mean cell hemoglobin concentration']),
    ('Mean Corpuscular Hemoglobin (MCH)', ['mean cell hemoglobin']), ('Mean Corpuscular Volume (MCV)', ['mean cell volume']),
    # --- Coagulation -----------------------------------------------------------------------------
    ('Prothrombin Time (PT)', ['prothrombin time', 'protime', 'pro time']),
    ('Prothrombin Activity', ['% activity', 'percent activity', 'pt % activity', 'prothrombin activity']),
    ('Activated PTT (aPTT)', ['activated partial thromboplastin time', 'partial thromboplastin time', 'aptt', 'ptt']),
    ('D-Dimer', ['d-dimer']), ('Fibrinogen', ['fibrinogen']),
    # --- Sugar ------------------------------------------------------------------------------------
    ('Fasting Blood Glucose', ['fbs', 'fasting blood sugar', 'glucose fasting', 'glucose, fasting', 'fasting plasma glucose', 'fasting sugar']),
    ('Glucose', ['rbs', 'random blood sugar', 'random blood glucose', 'random glucose', 'glucose random', 'glucose, random']),
    ('2-Hour Glucose', ['2-hour postprandial glucose', '2 hours postprandial', '2 hrs postprandial', '2-hr ppbs', '2hppbs', 'ppbs', 'postprandial blood sugar', '2 hour post glucose']),
    ('Hemoglobin A1c (HbA1c)', ['glycosylated hemoglobin', 'glycohemoglobin', 'hb a1c', 'hgba1c', 'hgb a1c', 'hbalc', 'hbaic']),
    ('Estimated Average Glucose', ['estimated average glucose', 'eag', 'mean blood glucose']), ('Insulin', ['fasting insulin', 'insulin']), ('C-Peptide', ['c-peptide']),
    # --- Kidney -----------------------------------------------------------------------------------
    ('Blood Urea Nitrogen (BUN)', ['blood urea nitrogen']), ('Uric Acid', ['blood uric acid', 'serum uric acid', 'bua']),
    ('Serum Creatinine', ['serum creatinine', 'creatinine serum', 'creatinine, serum', 'blood creatinine']),
    ('BUN/Creatinine Ratio', ['bun/creatinine ratio', 'bun : creatinine ratio']),
    ('Creatinine Clearance', ['creatinine clearance', 'crcl']),
    ('Urine Creatinine', ['urine creatinine', 'creatinine urine', 'creatinine, urine', 'random urine creatinine', '24-hour urine creatinine']),
    ('Urine Albumin', ['urine albumin', 'urine microalbumin', 'microalbumin', 'albumin urine', 'albumin, urine']),
    ('Urine Albumin/Creatinine Ratio', ['urine albumin/creatinine ratio', 'urine albumin creatinine ratio', 'albumin/creatinine ratio', 'albumin creatinine ratio', 'microalbumin/creatinine ratio', 'uacr', 'acr']),
    ('24-Hour Urine Protein', ['24-hour urine protein', '24 hrs urine protein', '24h urine protein', 'urine total protein']),
    ('Urine Sodium', ['urine sodium', 'sodium urine', 'sodium, urine']), ('Urine Potassium', ['urine potassium', 'potassium urine', 'potassium, urine']),
    # --- Fats --------------------------------------------------------------------------------------
    ('VLDL Cholesterol', ['vldl cholesterol', 'vldl chol', 'vldl-c', 'vldl']),
    ('Non-HDL Cholesterol', ['non-hdl cholesterol', 'non-hdl chol', 'non-hdl-c', 'non-hdl']),
    ('High-Density Lipoprotein (HDL)', ['hdl-c', 'hdl chol', 'cholesterol hdl', 'cholesterol, hdl', 'hdl direct', 'direct hdl']),
    ('Low-Density Lipoprotein (LDL)', ['ldl-c', 'ldl chol', 'cholesterol ldl', 'cholesterol, ldl', 'ldl direct', 'direct ldl']),
    ('Total Cholesterol/HDL Ratio', ['total cholesterol/hdl ratio', 'cholesterol/hdl ratio', 'chol/hdl ratio', 'tc/hdl ratio', 'tc/hdl']),
    ('LDL/HDL Ratio', ['ldl/hdl ratio', 'ldl/hdl']),
    ('Total Cholesterol', ['cholesterol total', 'cholesterol, total', 'total chol']), ('Triglycerides', ['triglyceride level', 'trigs']),
    # --- Liver and pancreas -------------------------------------------------------------------------
    ('Alanine Aminotransferase (ALT)', ['alanine transaminase', 'alat']), ('Aspartate Aminotransferase (AST)', ['aspartate transaminase', 'asat']),
    ('Alkaline Phosphatase (ALP)', ['alkaline phosphatase', 'alk phos', 'alk phosphatase', 'alp']),
    ('Gamma-Glutamyl Transferase (GGT)', ['gamma glutamyl transferase', 'gamma-glutamyl transpeptidase', 'gamma gt', 'ggt', 'ggtp']),
    ('Total Bilirubin', ['total bilirubin', 'bilirubin total', 'bilirubin, total', 'tbil', 't. bilirubin']),
    ('Direct Bilirubin', ['direct bilirubin', 'bilirubin direct', 'bilirubin, direct', 'conjugated bilirubin', 'dbil', 'd. bilirubin', 'b1']),
    ('Indirect Bilirubin', ['indirect bilirubin', 'bilirubin indirect', 'bilirubin, indirect', 'unconjugated bilirubin', 'ibil', 'b2']),
    ('Total Protein', ['total protein', 'total proteins', 'protein total', 'protein, total']), ('Albumin', ['serum albumin', 'albumin']), ('Globulin', ['globulin', 'globulins']),
    ('Albumin/Globulin Ratio', ['a/g ratio', 'ag ratio', 'albumin/globulin ratio', 'albumin globulin ratio', 'a/g']),
    ('Lactate Dehydrogenase (LDH)', ['lactate dehydrogenase', 'ldh']), ('Amylase', ['amylase']), ('Lipase', ['lipase']), ('Ammonia', ['ammonia']),
    # --- Electrolytes and minerals ---------------------------------------------------------------------
    ('Sodium (Na+)', ['serum sodium']), ('Potassium (K+)', ['serum potassium']), ('Chloride', ['serum chloride']),
    ('Ionized Calcium', ['ionized calcium', 'ionised calcium', 'calcium ionized', 'ica']), ('Calcium', ['total calcium', 'serum calcium', 'calcium total']),
    ('Corrected Calcium', ['corrected calcium']), ('Magnesium', ['magnesium', 'serum magnesium']),
    ('Phosphorus', ['inorganic phosphorus', 'inorganic phosphate', 'phosphorus', 'phosphate', 'serum phosphorus']),
    ('Bicarbonate', ['bicarbonate', 'total co2', 'co2 content', 'hco3']), ('Lactate', ['lactate', 'lactic acid']),
    ('Iron', ['serum iron']), ('Total Iron Binding Capacity (TIBC)', ['total iron binding capacity', 'tibc']), ('Transferrin Saturation', ['transferrin saturation', '% saturation']),
    ('Ferritin', ['ferritin', 'serum ferritin']),
    # --- Heart -------------------------------------------------------------------------------------------
    ('Cardiac Troponin I', ['high sensitivity troponin i', 'high sensitive troponin i', 'hs troponin i', 'hs-tni', 'trop i', 'cardiac troponin i']),
    ('Cardiac Troponin T', ['high sensitivity troponin t', 'hs troponin t', 'troponin t', 'trop t']),
    ('CK-MB', ['ck-mb', 'ckmb', 'creatine kinase mb', 'ck mb mass']), ('Creatine Kinase (CK)', ['creatine kinase total', 'total ck', 'ck total', 'creatine kinase', 'cpk', 'total cpk']),
    ('NT-proBNP', ['nt-probnp', 'nt pro bnp', 'probnp']), ('BNP', ['bnp', 'b-type natriuretic peptide']),
    # --- Thyroid and hormones --------------------------------------------------------------------------------
    ('Free T4 (FT4)', ['free thyroxine', 'free t4', 'ft4', 'f t4']), ('Free T3 (FT3)', ['free triiodothyronine', 'free t3', 'ft3', 'f t3']),
    ('Total T4', ['total t4', 'thyroxine', 't4']), ('Total T3', ['total t3', 'triiodothyronine', 't3']),
    ('Thyroid Stimulating Hormone (TSH)', ['tsh ultrasensitive', 'ultrasensitive tsh', 'tsh 3rd generation', 'thyrotropin']),
    ('Follicle Stimulating Hormone (FSH)', ['follicle stimulating hormone', 'fsh']), ('Luteinizing Hormone (LH)', ['luteinizing hormone']),
    ('Prolactin', ['prolactin']), ('Estradiol', ['estradiol']), ('Progesterone', ['progesterone']), ('Testosterone', ['total testosterone', 'testosterone']),
    ('Cortisol', ['cortisol']), ('Parathyroid Hormone (PTH)', ['intact parathyroid hormone', 'parathyroid hormone', 'intact pth', 'ipth', 'pth']),
    ('Beta-hCG (quantitative)', ['beta-hcg quantitative', 'quantitative beta hcg', 'beta-hcg', 'b-hcg', 'serum beta hcg']),
    # --- Vitamins -----------------------------------------------------------------------------------------------
    ('Vitamin D (25-OH)', ['25-hydroxy vitamin d', '25-hydroxyvitamin d', '25-oh vitamin d', 'vitamin d 25-oh', 'vitamin d total', 'vitamin d3', 'vitamin d']),
    ('Vitamin B12', ['vitamin b12', 'cobalamin']), ('Folate', ['folate', 'folic acid']),
    # --- Inflammation and immunity --------------------------------------------------------------------------------
    ('C-Reactive Protein (CRP)', ['crp quantitative', 'c reactive protein quantitative']),
    ('High-Sensitivity CRP', ['high sensitivity crp', 'high sensitivity c-reactive protein', 'hs-crp', 'hscrp']),
    ('Procalcitonin', ['procalcitonin']), ('ASO Titer', ['aso titer', 'antistreptolysin o', 'aso']), ('Rheumatoid Factor', ['rheumatoid factor', 'ra factor']),
    ('Antinuclear Antibody (ANA)', ['antinuclear antibody', 'ana titer', 'ana']), ('Complement C3', ['complement c3']), ('Anti-CCP', ['anti-ccp']),
    ('SARS-CoV-2 Antigen', ['sars-cov-2 antigen', 'covid-19 antigen', 'covid-19 ag']), ('H. pylori Antigen', ['h. pylori antigen', 'h pylori antigen', 'h. pylori stool antigen', 'h. pylori ag']),
    ('Anti-HBs', ['hepatitis b surface antibody', 'anti-hbs', 'hbsab']), ('HBeAg', ['hepatitis b e antigen', 'hbeag']), ('Anti-HBe', ['anti-hbe']),
    ('Anti-HBc IgM', ['anti-hbc igm']), ('Anti-HBc', ['anti-hbc total', 'anti-hbc', 'hepatitis b core antibody']), ('Anti-HAV IgM', ['anti-hav igm', 'hepatitis a igm', 'hav igm']),
    # --- Tumor markers ---------------------------------------------------------------------------------------------
    ('Prostate Specific Antigen (PSA)', ['total prostate specific antigen', 'prostate specific antigen', 'prostatic specific antigen', 'total psa', 'psa total', 'psa']), ('Free PSA', ['free psa', 'psa free']),
    ('Carcinoembryonic Antigen (CEA)', ['carcinoembryonic antigen', 'cea']), ('Alpha-Fetoprotein (AFP)', ['alpha-fetoprotein', 'alpha feto protein', 'afp']),
    ('CA-125', ['ca-125', 'cancer antigen 125']), ('CA 19-9', ['ca 19-9', 'cancer antigen 19-9']), ('CA 15-3', ['ca 15-3', 'cancer antigen 15-3']),
]

# Results printed without a unit. A ratio needs none, so a missing unit does not hold it back.
UNITLESS = {'INR', 'Albumin/Globulin Ratio', 'Total Cholesterol/HDL Ratio', 'LDL/HDL Ratio', 'BUN/Creatinine Ratio'}

# Words that mean another specimen in urinalysis. A worded result ("Albumin: Negative") outside a urine section is
# probably a urinalysis row whose heading was not read, so it is held back instead of entered as a blood test.
NUMBER_ONLY = {'Albumin', 'Globulin', 'Total Protein', 'Total Bilirubin', 'Direct Bilirubin', 'Indirect Bilirubin'}

# Names short enough to appear by chance in other text; they count only at the start of a printed line or cell.
SHORT_NAMES = {'b1', 'b2', 't3', 't4', 'a/g', 'acr', 'ana', 'aso', 'alp', 'ica', 'eag', 'psa', 'cea', 'afp', 'bnp', 'pth', 'ptt', 'fsh', 'pcv', 'pdw', 'ldh', 'cpk', 'bands', 'stab', 'segs',
               'rbs', 'fbs', 'bua', 'esr', 'trigs', 'tc/hdl', 'ldl/hdl', 'phosphate', 'lactate', 'insulin', 'albumin', 'globulin', 'hco3', 'thyroxine'}

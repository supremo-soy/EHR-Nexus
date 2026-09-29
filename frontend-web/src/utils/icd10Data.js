/**
 * Curated ICD-10 Clinical Diagnostic Database for Primary Care & Internal Medicine.
 * Includes official ICD-10 codes, descriptions, clinical categories, and standard clinical decision support recommendations.
 */

export const ICD10_CATEGORIES = [
  'All',
  'Cardiovascular',
  'Endocrine & Metabolic',
  'Respiratory',
  'Gastrointestinal',
  'Infectious',
  'Musculoskeletal',
  'Genitourinary',
  'Neurological & Mental',
  'General & Symptoms'
];

export const ICD10_DATABASE = [
  // Cardiovascular
  {
    code: 'I10',
    description: 'Essential (primary) hypertension',
    category: 'Cardiovascular',
    commonMeds: ['Amlodipine 5mg OD', 'Losartan 50mg OD'],
    commonLabs: ['Lipid Profile', 'Serum Creatinine', 'Urinalysis', '12-Lead ECG']
  },
  {
    code: 'I20.9',
    description: 'Angina pectoris, unspecified',
    category: 'Cardiovascular',
    commonMeds: ['Aspirin 80mg OD', 'Nitroglycerin 0.5mg SL prn', 'Atorvastatin 40mg HS'],
    commonLabs: ['Cardiac Troponin I', '12-Lead ECG', 'Echocardiogram', 'Lipid Profile']
  },
  {
    code: 'I25.10',
    description: 'Atherosclerotic heart disease of native coronary artery',
    category: 'Cardiovascular',
    commonMeds: ['Aspirin 80mg OD', 'Clopidogrel 75mg OD', 'Atorvastatin 40mg HS'],
    commonLabs: ['Lipid Profile', 'Hs-CRP', '12-Lead ECG']
  },
  {
    code: 'I50.9',
    description: 'Heart failure, unspecified',
    category: 'Cardiovascular',
    commonMeds: ['Furosemide 20mg OD', 'Carvedilol 6.25mg BID', 'Spironolactone 25mg OD'],
    commonLabs: ['BNP / NT-proBNP', 'Serum Electrolytes', 'BUN / Creatinine', 'Chest X-Ray']
  },
  {
    code: 'I48.91',
    description: 'Unspecified atrial fibrillation',
    category: 'Cardiovascular',
    commonMeds: ['Apixaban 5mg BID', 'Metoprolol Tartrate 50mg BID', 'Digoxin 0.25mg OD'],
    commonLabs: ['12-Lead ECG', 'Echocardiogram', 'PT/INR', 'Thyroid Function (TSH)']
  },

  // Endocrine & Metabolic
  {
    code: 'E11.9',
    description: 'Type 2 diabetes mellitus without complications',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Metformin 500mg BID with meals', 'Glimepiride 2mg OD'],
    commonLabs: ['Fasting Blood Sugar (FBS)', 'HbA1c', 'Lipid Profile', 'Urine Microalbumin']
  },
  {
    code: 'E11.65',
    description: 'Type 2 diabetes mellitus with hyperglycemia',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Metformin 850mg BID', 'Empagliflozin 10mg OD', 'Insulin Glargine'],
    commonLabs: ['HbA1c', 'FBS / 2-hour PPBS', 'Serum Ketones', 'Basic Metabolic Panel']
  },
  {
    code: 'E10.9',
    description: 'Type 1 diabetes mellitus without complications',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Insulin Lispro with meals', 'Insulin Glargine at bedtime'],
    commonLabs: ['HbA1c', 'Comprehensive Metabolic Panel', 'Urinalysis']
  },
  {
    code: 'E78.5',
    description: 'Hyperlipidemia, unspecified (Dyslipidemia)',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Atorvastatin 20mg HS', 'Rosuvastatin 10mg HS', 'Fenofibrate 160mg OD'],
    commonLabs: ['Lipid Profile (TC, HDL, LDL, Triglycerides)', 'ALT/AST (SGPT/SGOT)']
  },
  {
    code: 'E03.9',
    description: 'Hypothyroidism, unspecified',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Levothyroxine 50mcg OD 30 min before breakfast'],
    commonLabs: ['TSH', 'Free T4', 'Free T3']
  },
  {
    code: 'E05.90',
    description: 'Thyrotoxicosis without mentions of crisis (Hyperthyroidism)',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Methimazole 10mg BID', 'Propranolol 20mg TID'],
    commonLabs: ['TSH', 'Free T4', 'CBC', 'Liver Function Panel']
  },
  {
    code: 'E66.9',
    description: 'Obesity, unspecified',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Dietary counseling', 'Orlistat 120mg TID with main meals'],
    commonLabs: ['Fasting Blood Glucose', 'Lipid Panel', 'Liver Ultrasound', 'TSH']
  },
  {
    code: 'E79.0',
    description: 'Hyperuricemia without signs of inflammatory arthritis',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Allopurinol 100mg OD after meals', 'Febuxostat 40mg OD'],
    commonLabs: ['Serum Uric Acid', 'Serum Creatinine', 'Urinalysis']
  },
  {
    code: 'M10.9',
    description: 'Gout, unspecified (Acute Gouty Arthritis)',
    category: 'Endocrine & Metabolic',
    commonMeds: ['Colchicine 0.5mg BID', 'Naproxen 500mg BID with food', 'Allopurinol 100mg OD'],
    commonLabs: ['Serum Uric Acid', 'BUN / Creatinine', 'Joint Fluid Analysis']
  },

  // Respiratory
  {
    code: 'J00',
    description: 'Acute nasopharyngitis (Common Cold)',
    category: 'Respiratory',
    commonMeds: ['Paracetamol 500mg q4-6h prn fever', 'Cetirizine 10mg OD HS', 'Nasal Saline Spray'],
    commonLabs: ['Supportive care - no routine labs needed']
  },
  {
    code: 'J02.9',
    description: 'Acute pharyngitis, unspecified (Sore Throat)',
    category: 'Respiratory',
    commonMeds: ['Amoxicillin 500mg TID x 7d (if bacterial)', 'Throat lozenges', 'Paracetamol 500mg prn'],
    commonLabs: ['Rapid Strep Test', 'Throat Swab Culture', 'CBC']
  },
  {
    code: 'J06.9',
    description: 'Acute upper respiratory infection, unspecified (URI)',
    category: 'Respiratory',
    commonMeds: ['Paracetamol 500mg prn', 'Phenylephrine + Chlorpheniramine', 'Increased oral fluids'],
    commonLabs: ['Complete Blood Count (CBC)', 'Chest X-Ray (if persistent)']
  },
  {
    code: 'J18.9',
    description: 'Pneumonia, unspecified organism (CAP)',
    category: 'Respiratory',
    commonMeds: ['Amoxicillin-Clavulanate 1g BID x 7d', 'Azithromycin 500mg OD x 3d'],
    commonLabs: ['Chest X-Ray PA', 'CBC with Platelet count', 'Sputum Gram Stain & Culture', 'CRP']
  },
  {
    code: 'J20.9',
    description: 'Acute bronchitis, unspecified',
    category: 'Respiratory',
    commonMeds: ['Salbutamol nebulization prn', 'Erdosteine 300mg BID', 'Honey / Warm fluids'],
    commonLabs: ['Chest X-Ray', 'CBC with Differential']
  },
  {
    code: 'J45.909',
    description: 'Unspecified asthma, uncomplicated (Bronchial Asthma)',
    category: 'Respiratory',
    commonMeds: ['Salbutamol Inhaler 2 puffs q4-6h prn', 'Fluticasone/Salmeterol DPI BID', 'Montelukast 10mg OD HS'],
    commonLabs: ['Peak Expiratory Flow (PEF)', 'Spirometry', 'Chest X-Ray']
  },
  {
    code: 'J44.9',
    description: 'Chronic obstructive pulmonary disease, unspecified (COPD)',
    category: 'Respiratory',
    commonMeds: ['Tiotropium 18mcg inhalation OD', 'Ipratropium/Salbutamol MDI', 'Budesonide/Formoterol'],
    commonLabs: ['Spirometry (FEV1/FVC)', 'Chest X-Ray', 'Arterial Blood Gas (ABG)']
  },
  {
    code: 'J30.9',
    description: 'Allergic rhinitis, unspecified',
    category: 'Respiratory',
    commonMeds: ['Fluticasone furoate nasal spray 1 spray/nostril OD', 'Levocetirizine 5mg OD HS'],
    commonLabs: ['Total IgE', 'CBC (Eosinophil count)']
  },

  // Gastrointestinal
  {
    code: 'K21.9',
    description: 'Gastro-esophageal reflux disease without esophagitis (GERD)',
    category: 'Gastrointestinal',
    commonMeds: ['Omeprazole 20mg OD 30 min before breakfast', 'Alginate antacid oral suspension prn'],
    commonLabs: ['Upper GI Endoscopy (EGD) if red flag symptoms', 'H. pylori stool antigen']
  },
  {
    code: 'K29.70',
    description: 'Gastritis, unspecified, without bleeding (Acute/Chronic Gastritis)',
    category: 'Gastrointestinal',
    commonMeds: ['Pantoprazole 40mg OD AC', 'Aluminum/Magnesium Hydroxide oral gel prn'],
    commonLabs: ['H. pylori Antigen Test', 'CBC', 'Stool Occult Blood (FOBT)']
  },
  {
    code: 'K52.9',
    description: 'Noninfective gastroenteritis and colitis, unspecified',
    category: 'Gastrointestinal',
    commonMeds: ['Oral Rehydration Salts (ORS) 1 sachet per loose stool', 'Zinc Sulfate 20mg OD', 'Racecadotril 100mg TID'],
    commonLabs: ['Routine Fecalysis', 'Serum Electrolytes', 'Stool Culture']
  },
  {
    code: 'K58.9',
    description: 'Irritable bowel syndrome without diarrhea (IBS)',
    category: 'Gastrointestinal',
    commonMeds: ['Mebeverine 135mg TID AC', 'Psyllium fiber supplement', 'Probiotic capsules'],
    commonLabs: ['Fecal Calprotectin', 'Complete Blood Count', 'Stool Analysis']
  },
  {
    code: 'K80.20',
    description: 'Calculus of gallbladder without cholecystitis (Cholelithiasis)',
    category: 'Gastrointestinal',
    commonMeds: ['Hyoscine-N-butylbromide 10mg TID prn spasms', 'Low-fat diet advice'],
    commonLabs: ['Whole Abdomen Ultrasound', 'ALT/AST, Alkaline Phosphatase', 'Total Bilirubin']
  },

  // Infectious
  {
    code: 'A09',
    description: 'Infectious gastroenteritis and colitis, unspecified (Acute Gastroenteritis / AGE)',
    category: 'Infectious',
    commonMeds: ['Oral Rehydration Salts (ORS)', 'Zinc Sulfate 20mg OD x 14d', 'Metronidazole 500mg TID (if amoebic)'],
    commonLabs: ['Fecalysis with Occult Blood', 'Stool Culture & Sensitivity', 'Serum Electrolytes']
  },
  {
    code: 'A90',
    description: 'Dengue fever [classical dengue]',
    category: 'Infectious',
    commonMeds: ['Adequate oral fluid replacement', 'Paracetamol 500mg q6h prn (Strictly avoid NSAIDs)'],
    commonLabs: ['Dengue NS1 Antigen', 'Dengue IgM/IgG', 'CBC with Platelet & Hematocrit daily monitoring']
  },
  {
    code: 'U07.1',
    description: 'COVID-19, virus identified',
    category: 'Infectious',
    commonMeds: ['Supportive home isolation', 'Paracetamol 500mg prn', 'Paxlovid (if high risk)'],
    commonLabs: ['COVID-19 RT-PCR / Rapid Antigen', 'Chest X-Ray', 'CBC, CRP, D-Dimer (if severe)']
  },
  {
    code: 'B34.9',
    description: 'Viral infection, unspecified (Viral Syndrome)',
    category: 'Infectious',
    commonMeds: ['Oral hydration', 'Paracetamol 500mg prn fever/headache', 'Ascorbic Acid + Zinc'],
    commonLabs: ['Complete Blood Count (CBC) with differential']
  },

  // Genitourinary
  {
    code: 'N39.0',
    description: 'Urinary tract infection, site not specified (Acute Cystitis / UTI)',
    category: 'Genitourinary',
    commonMeds: ['Cefuroxime 500mg BID x 7d', 'Cotrimoxazole 800/160mg BID x 3d', 'Increased water intake'],
    commonLabs: ['Urinalysis with microscopic examination', 'Urine Culture & Sensitivity']
  },
  {
    code: 'N20.0',
    description: 'Calculus of kidney (Nephrolithiasis / Kidney Stones)',
    category: 'Genitourinary',
    commonMeds: ['Ketorolac 10mg TID prn pain', 'Tamsulosin 0.4mg OD HS (stone expulsion)'],
    commonLabs: ['KUB Ultrasound', 'Urinalysis', 'Serum Creatinine', 'Serum Uric Acid']
  },
  {
    code: 'N18.9',
    description: 'Chronic kidney disease, unspecified (CKD)',
    category: 'Genitourinary',
    commonMeds: ['Losartan 25mg OD', 'Sodium Bicarbonate 650mg TID', 'Ketoanalogues'],
    commonLabs: ['eGFR / Serum Creatinine', 'Urinary Albumin-to-Creatinine Ratio (UACR)', 'Serum Potassium']
  },

  // Musculoskeletal
  {
    code: 'M54.50',
    description: 'Low back pain, unspecified (Lumbago)',
    category: 'Musculoskeletal',
    commonMeds: ['Celecoxib 200mg OD with meals x 5d', 'Eperisone HCl 50mg TID', 'Physical therapy referral'],
    commonLabs: ['Lumbar Spine X-Ray AP/Lateral (if red flags)', 'ESR/CRP']
  },
  {
    code: 'M25.50',
    description: 'Pain in unspecified joint (Arthralgia)',
    category: 'Musculoskeletal',
    commonMeds: ['Paracetamol 1g TID', 'Meloxicam 15mg OD with food', 'Topical Diclofenac Gel'],
    commonLabs: ['X-Ray of affected joint', 'Serum Uric Acid', 'Rheumatoid Factor (RF)']
  },
  {
    code: 'M19.90',
    description: 'Unspecified osteoarthritis, unspecified site (Degenerative Joint Disease)',
    category: 'Musculoskeletal',
    commonMeds: ['Glucosamine sulfate 1500mg OD', 'Celecoxib 200mg OD prn joint pain', 'Low-impact exercise'],
    commonLabs: ['Weight-bearing joint X-Rays', 'ESR']
  },

  // Neurological & Mental
  {
    code: 'G43.909',
    description: 'Migraine, unspecified, not intractable, without status migrainosus',
    category: 'Neurological & Mental',
    commonMeds: ['Sumatriptan 50mg at onset of headache', 'Naproxen 500mg with food', 'Propranolol 40mg OD (prophylaxis)'],
    commonLabs: ['Brain MRI / CT Scan (only if atypical/focal neurological signs)']
  },
  {
    code: 'G44.209',
    description: 'Tension-type headache, unspecified',
    category: 'Neurological & Mental',
    commonMeds: ['Paracetamol 1g PO stat', 'Ibuprofen 400mg with food', 'Stress reduction techniques'],
    commonLabs: ['Fundoscopy', 'Blood Pressure check']
  },
  {
    code: 'R42',
    description: 'Dizziness and giddiness (Benign Paroxysmal Positional Vertigo / BPPV)',
    category: 'Neurological & Mental',
    commonMeds: ['Betahistine 24mg BID', 'Meclizine 25mg prn nausea/dizziness', 'Epley maneuver'],
    commonLabs: ['Dix-Hallpike Test', 'Audiometry (if hearing loss present)']
  },
  {
    code: 'F41.9',
    description: 'Anxiety disorder, unspecified (Generalized Anxiety)',
    category: 'Neurological & Mental',
    commonMeds: ['Escitalopram 10mg OD AM', 'Cognitive behavioral therapy referral'],
    commonLabs: ['TSH', 'FBS', '12-Lead ECG']
  },

  // General & Symptoms
  {
    code: 'R50.9',
    description: 'Fever, unspecified (Pyrexia of unknown origin)',
    category: 'General & Symptoms',
    commonMeds: ['Paracetamol 500mg-1g q4-6h prn temp > 37.8C', 'Oral hydration encouragement'],
    commonLabs: ['CBC with Differential and Platelets', 'Urinalysis', 'Blood Culture', 'Chest X-Ray']
  },
  {
    code: 'R05',
    description: 'Cough, unspecified',
    category: 'General & Symptoms',
    commonMeds: ['Dextromethorphan 15mg TID (dry cough)', 'Guaifenesin 200mg TID (productive cough)'],
    commonLabs: ['Chest X-Ray PA', 'Sputum AFB / GeneXpert']
  },
  {
    code: 'R10.9',
    description: 'Abdominal pain, unspecified',
    category: 'General & Symptoms',
    commonMeds: ['Hyoscine-N-butylbromide 10mg TID prn', 'Diet modification'],
    commonLabs: ['Whole Abdomen Ultrasound', 'Complete Blood Count', 'Amylase/Lipase', 'Urinalysis']
  }
];

/**
 * Searches the ICD-10 database by keyword (code, description, category) and optional category filter.
 * 
 * @param {string} query - The search term (e.g., "E11", "hypertension", "cough", "diabetes")
 * @param {string} [category='All'] - Optional category filter
 * @returns {Array<Object>} List of matching ICD-10 objects
 */
export function searchICD10(query = '', category = 'All') {
  const q = String(query).trim().toLowerCase();
  
  return ICD10_DATABASE.filter(item => {
    // 1. Category filter
    if (category && category !== 'All' && item.category !== category) {
      return false;
    }
    
    // 2. Query match
    if (!q) return true;
    
    const codeMatch = item.code.toLowerCase().includes(q);
    const descMatch = item.description.toLowerCase().includes(q);
    const catMatch = item.category.toLowerCase().includes(q);
    const medsMatch = item.commonMeds?.some(m => m.toLowerCase().includes(q));
    const labsMatch = item.commonLabs?.some(l => l.toLowerCase().includes(q));
    
    return codeMatch || descMatch || catMatch || medsMatch || labsMatch;
  });
}

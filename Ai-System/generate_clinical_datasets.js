/**
 * EHR Nexus - Node.js Clinical Dataset Expansion Generator
 * Generates all 4 clinical datasets directly into Ai-System/ehr_nexus_ai/data/
 */
const fs = require('fs');
const path = require('path');

const DATA_DIR = path.join(__dirname, 'ehr_nexus_ai', 'data');
if (!fs.existsSync(DATA_DIR)) {
  fs.mkdirSync(DATA_DIR, { recursive: true });
}

// 1. Symptom-Disease Co-occurrence Dataset
function generateSymptomDisease() {
  const filepath = path.join(DATA_DIR, 'symptom_disease_cooccurrence.csv');
  console.log(`Generating: ${filepath}`);
  
  const diseases = [
    { name: "Acute Myocardial Infarction", icd10: "I21.9", snomed: "22298006", symptoms: [["chest pain", 0.92], ["shortness of breath", 0.78], ["diaphoresis", 0.70], ["nausea", 0.55], ["dizziness", 0.40]] },
    { name: "Congestive Heart Failure", icd10: "I50.9", snomed: "84114007", symptoms: [["shortness of breath", 0.95], ["fatigue", 0.88], ["swelling in legs", 0.82], ["palpitations", 0.60], ["orthopnea", 0.65]] },
    { name: "Pneumonia", icd10: "J15.9", snomed: "233604007", symptoms: [["fever", 0.90], ["cough", 0.88], ["shortness of breath", 0.75], ["chest pain", 0.65], ["fatigue", 0.60]] },
    { name: "Type 2 Diabetes Mellitus", icd10: "E11.9", snomed: "44054006", symptoms: [["polyuria", 0.85], ["polydipsia", 0.82], ["fatigue", 0.78], ["blurred vision", 0.55], ["weight loss", 0.45]] },
    { name: "Chronic Kidney Disease", icd10: "N18.9", snomed: "709044004", symptoms: [["fatigue", 0.85], ["swelling", 0.75], ["nausea", 0.60], ["loss of appetite", 0.55], ["confusion", 0.40]] },
    { name: "Appendicitis", icd10: "K35.8", snomed: "74400008", symptoms: [["abdominal pain", 0.95], ["nausea", 0.80], ["vomiting", 0.75], ["fever", 0.70], ["loss of appetite", 0.65]] },
    { name: "Stroke (CVA)", icd10: "I63.9", snomed: "230690007", symptoms: [["weakness", 0.90], ["numbness", 0.85], ["difficulty speaking", 0.80], ["dizziness", 0.65], ["confusion", 0.60]] },
    { name: "Urinary Tract Infection", icd10: "N39.0", snomed: "68566005", symptoms: [["painful urination", 0.92], ["frequent urination", 0.88], ["lower abdominal pain", 0.70], ["fever", 0.55]] },
    { name: "Asthma Exacerbation", icd10: "J45.901", snomed: "195967001", symptoms: [["shortness of breath", 0.95], ["chest tightness", 0.85], ["cough", 0.80], ["wheezing", 0.90]] },
    { name: "COVID-19", icd10: "U07.1", snomed: "840539006", symptoms: [["fever", 0.88], ["cough", 0.85], ["fatigue", 0.80], ["loss of taste", 0.65], ["muscle pain", 0.60]] },
    { name: "Hypertensive Crisis", icd10: "I16.9", snomed: "38341003", symptoms: [["headache", 0.85], ["blurred vision", 0.70], ["dizziness", 0.65], ["chest pain", 0.55], ["palpitations", 0.50]] },
    { name: "Pulmonary Embolism", icd10: "I26.9", snomed: "59282003", symptoms: [["shortness of breath", 0.92], ["chest pain", 0.85], ["diaphoresis", 0.60], ["cough", 0.45], ["palpitations", 0.50]] },
    { name: "Gastroenteritis", icd10: "A09", snomed: "25374005", symptoms: [["diarrhea", 0.95], ["vomiting", 0.85], ["nausea", 0.85], ["abdominal pain", 0.80], ["fever", 0.60]] },
    { name: "Sepsis", icd10: "A41.9", snomed: "91302008", symptoms: [["fever", 0.90], ["confusion", 0.80], ["shortness of breath", 0.75], ["fatigue", 0.85], ["diaphoresis", 0.70]] }
  ];

  let rows = ["disease_name,icd10_code,snomed_concept_id,symptom_name,cooccurrence_probability,evidence_strength"];
  for (const d of diseases) {
    for (const [sym, prob] of d.symptoms) {
      const strength = prob >= 0.8 ? "High" : (prob >= 0.6 ? "Moderate" : "Supplementary");
      rows.push(`"${d.name}","${d.icd10}","${d.snomed}","${sym}",${prob},"${strength}"`);
    }
  }
  fs.writeFileSync(filepath, rows.join('\n'), 'utf-8');
  console.log(`[OK] Saved ${filepath}`);
}

// 2. Drug Interactions Reference Dataset
function generateDrugInteractions() {
  const filepath = path.join(DATA_DIR, 'drug_interactions_reference.csv');
  console.log(`Generating: ${filepath}`);

  const interactions = [
    ["Warfarin", "Ibuprofen", "CRITICAL", "Severe Hemorrhage / Bleeding Risk", "NSAID antiplatelet effects and GI mucosal damage combined with anticoagulant therapy.", "Substitute with Acetaminophen / PPI co-prescription."],
    ["Warfarin", "Aspirin", "CRITICAL", "Major Bleeding Hazard", "Dual antithrombotic therapy markedly increases systemic and intracranial bleeding.", "Only use with formal clinical cardiology indication and INR monitoring."],
    ["Lisinopril", "Spironolactone", "MODERATE", "Severe Hyperkalemia Risk", "Dual inhibition of aldosterone causes marked potassium retention.", "Monitor serial serum potassium (K+) within 1-2 weeks."],
    ["Losartan", "Spironolactone", "MODERATE", "Hyperkalemia Hazard", "ARB and potassium-sparing diuretic combination impairs renal K+ clearance.", "Check BMP and renal function baseline."],
    ["Fluoxetine", "Tramadol", "CRITICAL", "Serotonin Syndrome Hazard", "Dual serotonergic excess precipitates neuromuscular excitation and seizure risk.", "Avoid concurrent use. Use non-serotonergic analgesics."],
    ["Sertraline", "Tramadol", "CRITICAL", "Serotonin Syndrome Hazard", "SSRI inhibition of CYP2D6 and serotonergic reuptake.", "Avoid combination."],
    ["Simvastatin", "Clarithromycin", "CRITICAL", "Rhabdomyolysis Risk", "Potent CYP3A4 inhibition by clarithromycin spikes systemic statin exposure.", "Temporarily hold statin during antibiotic therapy."],
    ["Atorvastatin", "Gemfibrozil", "MODERATE", "Myopathy Risk", "Fibrate-statin co-administration impairs statin glucuronidation.", "Consider Fenofibrate or lower statin dosage."],
    ["Ciprofloxacin", "Prednisone", "MODERATE", "Tendon Rupture Risk", "Fluoroquinolone and corticosteroid combination multiplies Achilles tendon rupture risk.", "Warn patient of tendon tenderness and consider alternative antibiotic."],
    ["Amoxicillin", "Methotrexate", "MODERATE", "Methotrexate Toxicity", "Penicillins reduce renal tubular clearance of methotrexate.", "Monitor CBC and liver enzymes."]
  ];

  let rows = ["drug_a,drug_b,severity,interaction_title,mechanism_of_action,recommended_action"];
  for (const row of interactions) {
    rows.push(row.map(r => `"${r}"`).join(','));
  }
  fs.writeFileSync(filepath, rows.join('\n'), 'utf-8');
  console.log(`[OK] Saved ${filepath}`);
}

// 3. Clinical Vitals Sepsis Benchmark Dataset
function generateVitalsSepsis(numRecords = 5000) {
  const filepath = path.join(DATA_DIR, 'clinical_vitals_sepsis_bench.csv');
  console.log(`Generating ${numRecords} records: ${filepath}`);

  let rows = ["encounter_id,resp_rate,spo2,systolic_bp,heart_rate,temperature_c,mental_status,news2_score,qsofa_score,sepsis_outcome"];

  for (let i = 0; i < numRecords; i++) {
    const encId = `ENC${String(i + 1).padStart(5, '0')}`;
    const isSeptic = Math.random() < 0.15;

    let rr, spo2, sysBp, hr, temp, mentation;
    if (isSeptic) {
      rr = Math.floor(Math.random() * (36 - 22 + 1)) + 22;
      spo2 = Math.floor(Math.random() * (94 - 88 + 1)) + 88;
      sysBp = Math.floor(Math.random() * (105 - 75 + 1)) + 75;
      hr = Math.floor(Math.random() * (145 - 105 + 1)) + 105;
      temp = (Math.random() * (40.2 - 38.5) + 38.5).toFixed(1);
      mentation = ["Confused", "Drowsy", "Altered", "Alert"][Math.floor(Math.random() * 4)];
    } else {
      rr = Math.floor(Math.random() * (20 - 12 + 1)) + 12;
      spo2 = Math.floor(Math.random() * (100 - 95 + 1)) + 95;
      sysBp = Math.floor(Math.random() * (140 - 110 + 1)) + 110;
      hr = Math.floor(Math.random() * (90 - 60 + 1)) + 60;
      temp = (Math.random() * (37.5 - 36.4) + 36.4).toFixed(1);
      mentation = "Alert";
    }

    let news2 = 0;
    if (rr <= 8 || rr >= 25) news2 += 3;
    else if (rr >= 21) news2 += 2;
    else if (rr >= 9 && rr <= 11) news2 += 1;

    if (spo2 <= 91) news2 += 3;
    else if (spo2 <= 93) news2 += 2;
    else if (spo2 <= 95) news2 += 1;

    if (sysBp <= 90 || sysBp >= 220) news2 += 3;
    else if (sysBp <= 100) news2 += 2;
    else if (sysBp <= 110) news2 += 1;

    if (hr <= 40 || hr >= 131) news2 += 3;
    else if (hr >= 111) news2 += 2;
    else if (hr <= 50 || hr >= 91) news2 += 1;

    if (parseFloat(temp) <= 35.0) news2 += 3;
    else if (parseFloat(temp) >= 39.1) news2 += 2;
    else if (parseFloat(temp) <= 36.0 || parseFloat(temp) >= 38.1) news2 += 1;

    if (mentation !== "Alert") news2 += 3;

    let qsofa = 0;
    if (rr >= 22) qsofa += 1;
    if (sysBp <= 100) qsofa += 1;
    if (mentation !== "Alert") qsofa += 1;

    const outcome = isSeptic ? "Sepsis" : "Non-Sepsis";
    rows.push(`${encId},${rr},${spo2},${sysBp},${hr},${temp},${mentation},${news2},${qsofa},${outcome}`);
  }

  fs.writeFileSync(filepath, rows.join('\n'), 'utf-8');
  console.log(`[OK] Saved ${filepath}`);
}

// 4. Longitudinal Renal & Glycemic Dataset
function generateLongitudinal(numPatients = 2000) {
  const filepath = path.join(DATA_DIR, 'longitudinal_renal_glycemic.csv');
  console.log(`Generating ${numPatients} patients: ${filepath}`);

  let rows = ["patient_id,visit_number,visit_date,egfr,creatinine,hba1c,fasting_glucose,ckd_stage,egfr_drop_alert"];

  for (let i = 0; i < numPatients; i++) {
    const pid = `P${String(i + 1).padStart(5, '0')}`;
    const numVisits = Math.floor(Math.random() * 4) + 3;
    const baseEgfr = Math.floor(Math.random() * (110 - 65 + 1)) + 65;
    const baseHba1c = parseFloat((Math.random() * (8.5 - 5.4) + 5.4).toFixed(1));
    const isDeclining = Math.random() < 0.25;

    let priorEgfr = baseEgfr;

    for (let v = 1; v <= numVisits; v++) {
      const vDate = `202${Math.floor(v / 2) + 3}-${String(((v * 2) % 12) + 1).padStart(2, '0')}-15`;
      let currEgfr, currHba1c;

      if (isDeclining) {
        currEgfr = Math.max(10, priorEgfr - Math.floor(Math.random() * 12 + 4));
        currHba1c = Math.min(13.0, parseFloat((baseHba1c + (v * 0.4)).toFixed(1)));
      } else {
        currEgfr = Math.max(45, baseEgfr + Math.floor(Math.random() * 8 - 4));
        currHba1c = parseFloat((baseHba1c + (Math.random() * 0.6 - 0.3)).toFixed(1));
      }

      const currCr = parseFloat((105 / currEgfr).toFixed(2));
      const currGlucose = parseFloat((currHba1c * 28.7 - 46.7).toFixed(1));

      let stage;
      if (currEgfr >= 90) stage = "Stage 1 (Normal)";
      else if (currEgfr >= 60) stage = "Stage 2 (Mild)";
      else if (currEgfr >= 45) stage = "Stage 3a (Moderate)";
      else if (currEgfr >= 30) stage = "Stage 3b (Moderate-Severe)";
      else if (currEgfr >= 15) stage = "Stage 4 (Severe)";
      else stage = "Stage 5 (Kidney Failure)";

      const dropPct = priorEgfr > 0 ? ((priorEgfr - currEgfr) / priorEgfr) * 100 : 0;
      const alert = dropPct >= 30 ? 1 : 0;

      rows.push(`${pid},${v},${vDate},${currEgfr},${currCr},${currHba1c},${currGlucose},"${stage}",${alert}`);
      priorEgfr = currEgfr;
    }
  }

  fs.writeFileSync(filepath, rows.join('\n'), 'utf-8');
  console.log(`[OK] Saved ${filepath}`);
}

console.log("=== Generating All 4 Extended Clinical Datasets ===");
generateSymptomDisease();
generateDrugInteractions();
generateVitalsSepsis(5000);
generateLongitudinal(2000);
console.log("=== All Datasets Generated Successfully ===");

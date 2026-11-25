"""Evidence engine v5: results that settle a diagnosis, current versus old results, recorded history,
sex and age, and clinic-style notes."""
import unittest
from datetime import date, timedelta

from clinical_core.correlator import correlate_diagnostics
from clinical_core.evidence_engine import load_knowledge, rank, record_findings, score_conditions, MAXIMUM_RESULTS, MAXIMUM_CANT_MISS
from clinical_core.measured_findings import lab_absences, lab_findings, vital_absences, current_results

PATIENT = {'id': 'p1', 'age': 45, 'sexAtBirth': 'female', 'isPregnant': False}
TODAY = date(2026, 11, 24)


def lab(key, days_ago, name, value, unit=None, status=None):
    return {'id': key, 'state': 'verified', 'patientId': 'p1', 'date': (TODAY - timedelta(days=days_ago)).isoformat(), 'biomarkers': [{'name': name, 'value': value, 'unit': unit, 'status': status}]}


def shown(result, all_of_them=False):
    rows = result['suggestions']
    return [r['name'] for r in rows] if all_of_them else [r['name'] for r in rows[:MAXIMUM_RESULTS] if not r['cantMiss']]


class CurrentResultTests(unittest.TestCase):
    def test_a_newer_normal_result_replaces_an_older_abnormal_one(self):
        labs = [lab('old', 40, 'Hemoglobin (Hgb)', 8.5, 'g/dL'), lab('new', 1, 'Hemoglobin (Hgb)', 13.9, 'g/dL')]
        self.assertEqual(lab_findings(labs, 'female', TODAY), [])
        self.assertIn('low hemoglobin', [f['concept'] for f in lab_absences(labs, 'female', TODAY)])
        self.assertNotIn('Anemia', shown(rank(PATIENT, {'subjective': 'Tired and dizzy for a week.'}, labs, today=TODAY)))

    def test_an_old_result_is_not_evidence_and_is_listed_as_not_used(self):
        labs = [lab('old', 900, 'Platelets (PLT)', 70, 'x10^9/L')]
        self.assertEqual(lab_findings(labs, None, TODAY), [])
        used, skipped = current_results(labs, None, TODAY)
        self.assertEqual(used, [])
        self.assertIn('Older than 14 days', skipped[0]['reason'])

    def test_a_negative_dengue_test_lowers_dengue(self):
        note = {'subjective': 'Fever for 4 days with headache, muscle pain, joint pain, rash and nausea.', 'vitals': {'temp': '38.9'}}
        before = rank(PATIENT, note, [], today=TODAY)
        negative = [lab('n', 0, 'Dengue NS1 Antigen', 'Negative'), lab('i', 0, 'Dengue IgM', 'Negative'), lab('p', 0, 'Platelets (PLT)', 290, 'x10^9/L')]
        after = rank(PATIENT, note, negative, today=TODAY)
        score = lambda result: next(s['evidenceScore'] for s in result['suggestions'] if s['name'] == 'Dengue')
        self.assertEqual(shown(before)[0], 'Dengue')
        self.assertLess(score(after), score(before) - 1)

    def test_a_normal_troponin_lowers_heart_attack(self):
        note = {'subjective': 'Crushing chest pain radiating to the left arm with sweating.'}
        score = lambda labs: next(s['evidenceScore'] for s in rank(PATIENT, note, labs, today=TODAY)['suggestions'] if s['name'] == 'Possible NSTEMI / STEMI')
        self.assertLess(score([lab('t', 0, 'Cardiac Troponin I', 0.01, 'ng/mL', 'normal')]), score([]) - .5)

    def test_more_result_types_count(self):
        for name, value, concept in (('Leptospira IgM', 'Positive', 'leptospirosis test positive'), ('HBsAg', 'Reactive', 'hepatitis test positive'), ('HIV Screening', 'Reactive', 'hiv test positive'),
                                     ('RPR/VDRL', 'Reactive', 'syphilis test positive'), ('Urine Protein', '2+', 'protein in urine'), ('Stool Occult Blood', 'Positive', 'occult blood in stool')):
            with self.subTest(name=name):
                self.assertEqual([f['concept'] for f in lab_findings([lab('x', 0, name, value)], None, TODAY)], [concept])
        self.assertEqual([f['concept'] for f in lab_absences([lab('x', 0, 'Leptospira IgM', 'Negative')], None, TODAY)], ['leptospirosis test positive'])

    def test_normal_vital_signs_are_documented_absences(self):
        self.assertIn('measured fever', [f['concept'] for f in vital_absences({'temp': '36.8', 'bp': '118/76', 'hr': 72})])
        self.assertEqual(vital_absences({'temp': '37.8'}), [])


class ResultsThatSettleADiagnosisTests(unittest.TestCase):
    NOTE = {'subjective': 'Productive cough, fever, chills, shortness of breath and chest pain for 3 days.', 'objective': 'Crackles at the right base.', 'vitals': {'temp': '38.6', 'rr': 26}}

    def test_a_result_that_meets_a_criterion_is_always_shown_after_the_three(self):
        for name, value, unit, status, condition in (('Hemoglobin A1c (HbA1c)', 8.2, '%', None, 'Type 2 Diabetes Mellitus'), ('Thyroid Stimulating Hormone (TSH)', 14, 'mIU/L', 'high', 'Hypothyroidism'),
                                                     ('Hemoglobin (Hgb)', 8.1, 'g/dL', None, 'Anemia'), ('Estimated GFR (eGFR)', 28, 'mL/min/1.73m2', None, 'Chronic Kidney Disease')):
            with self.subTest(condition=condition):
                result = rank(PATIENT, self.NOTE, [lab('r', 1, name, value, unit, status)], today=TODAY)
                self.assertEqual(shown(result)[0], 'Pneumonia')
                row = next(s for s in result['suggestions'] if s['name'] == condition)
                self.assertTrue(row['resultEstablished'])

    def test_the_live_output_marks_it(self):
        labs = [{**lab('r', 1, 'Hemoglobin A1c (HbA1c)', 8.2, '%'), 'date': date.today().isoformat()}]
        output = correlate_diagnostics(PATIENT, [], {**self.NOTE, 'clinicalContext': {'patientIds': ['p1'], 'laboratories': labs}})
        diabetes = next(c for c in output if c['condition'] == 'Consider: Type 2 Diabetes Mellitus')
        self.assertTrue(diabetes['resultEstablished'])
        self.assertIn('Meets a diagnostic criterion', diabetes['summary'])
        self.assertIsNone(diabetes['probability'])
        self.assertEqual(sum(1 for c in output if not c['beyondTop']), MAXIMUM_RESULTS)
        self.assertLessEqual(sum(1 for c in output if c['cantMiss']), MAXIMUM_CANT_MISS)

    def test_a_high_blood_pressure_reading_is_never_hidden(self):
        result = rank(PATIENT, {**self.NOTE, 'vitals': {'temp': '38.6', 'rr': 26, 'bp': '178/104'}}, [], today=TODAY)
        self.assertIn('Hypertension', shown(result, True))


class PatientContextTests(unittest.TestCase):
    def test_recorded_chronic_conditions_count(self):
        patient = {**PATIENT, 'chronicConditions': ['Bronchial asthma', 'Hypertension'], 'medicalHistory': {'notes': 'Known diabetic. No kidney disease.'}}
        concepts = {f['concept'] for f in record_findings(patient)}
        self.assertTrue({'asthma history', 'hypertension history', 'diabetes history'} <= concepts)
        self.assertNotIn('kidney disease history', concepts)
        note = {'subjective': 'Wheezing and shortness of breath since this morning.'}
        score = lambda p: next(s['evidenceScore'] for s in rank(p, note, [], today=TODAY)['suggestions'] if s['name'] == 'Bronchospasm / acute asthma exacerbation')
        self.assertGreater(score(patient), score(PATIENT))

    def test_recorded_history_alone_suggests_nothing(self):
        result = rank({**PATIENT, 'chronicConditions': ['Type 2 diabetes', 'Hypertension', 'Asthma']}, {'subjective': 'Here for medication refill, feels well.'}, [], today=TODAY)
        self.assertEqual(result['suggestions'], [])

    def test_conditions_of_the_other_sex_are_excluded(self):
        note = {'subjective': 'Weak urinary stream, hesitancy and nocturia for a year.'}
        self.assertIn('Benign Prostatic Hyperplasia', shown(rank({**PATIENT, 'age': 67, 'sexAtBirth': 'male'}, note, [], today=TODAY)))
        self.assertNotIn('Benign Prostatic Hyperplasia', shown(rank({**PATIENT, 'age': 67}, note, [], today=TODAY), True))

    def test_age_moves_the_ranking(self):
        note = {'subjective': 'Chest pain with sweating and nausea.'}
        score = lambda age: next((r['score'] for r in score_conditions(rank({**PATIENT, 'age': age}, note, [], today=TODAY)['findings'], load_knowledge(), age, 'female') if r['name'] == 'Possible NSTEMI / STEMI'), -9)
        self.assertGreater(score(60), score(18) + 1)

    def test_a_denied_finding_counts_against(self):
        knowledge = load_knowledge()
        score = lambda text: next(r['evidence'] for r in score_conditions(rank(PATIENT, {'subjective': text}, [], today=TODAY)['findings'], knowledge) if r['name'] == 'Pneumonia')
        self.assertLess(score('Cough and shortness of breath for 3 days. No fever, no phlegm.'), score('Cough and shortness of breath for 3 days.'))


# (expected, age, sex, subjective, objective, vitals, labs) written the way clinic notes are written.
CLINIC_NOTES = [
    ('Dengue', 24, 'male', '4 days PTC, (+) high grade fever, (+) headache, (+) retroorbital pain, (+) myalgia, (+) nausea, (-) cough, (-) colds, (-) dysuria.', '(+) petechiae both arms', {'temp': '38.8'}, [('Platelets (PLT)', 98, 'x10^9/L')]),
    ('URTI', 28, 'female', 'CC: cough and colds. 2 days hx of colds, sore throat and dry cough. (-) fever (-) DOB.', 'Clear breath sounds', {'temp': '36.8'}, []),
    ('Pneumonia', 61, 'male', '5 day history of cough productive of yellowish phlegm, fever, and DOB. Known HPN.', 'Crackles R base', {'temp': '38.4', 'rr': '28', 'spo2': '92'}, []),
    ('Tuberculosis', 45, 'male', 'Cough for 1 month, occasionally blood streaked phlegm, (+) night sweats, (+) weight loss 5 kg, (+) afternoon fever.', '', {'temp': '37.8'}, []),
    ('Urinary Tract Infection (cystitis)', 26, 'female', '2 days PTC dysuria, frequency and urgency, hypogastric pain. No fever, no flank pain.', '', {'temp': '36.7'}, [('Urine Pus Cells', '15-20', '/hpf')]),
    ('Pyelonephritis', 35, 'female', 'Fever with chills x 2 days, R flank pain, dysuria, vomited x 2.', '(+) KPS right', {'temp': '39.1'}, []),
    ('Acute Gastroenteritis', 22, 'male', 'LBM x 8 episodes since last night, watery, with vomiting x 3 and crampy abdominal pain. Ate street food yesterday.', '', {'temp': '37.6'}, []),
    ('Hypertension', 52, 'female', 'Nape pain and dizziness on and off x 1 week. No chest pain.', '', {'bp': '168/102'}, []),
    ('Type 2 Diabetes Mellitus', 48, 'male', 'Polyuria, polydipsia, weight loss x 2 months, blurring of vision.', '', {}, [('Fasting Blood Glucose', 212, 'mg/dL')]),
    ('Bronchospasm / acute asthma exacerbation', 19, 'female', 'Known asthmatic. DOB and wheezing since this morning after cleaning dusty room. (-) fever.', 'Wheezes both lung fields', {'rr': '26', 'spo2': '94'}, []),
    ('Heart Failure', 70, 'female', 'Progressive DOE x 3 weeks, 3-pillow orthopnea, PND, bipedal edema. s/p MI 2020.', '(+) JVD, bibasal crackles', {'spo2': '93'}, []),
    ('Possible NSTEMI / STEMI', 58, 'male', 'Chest heaviness x 1 hour, radiating to left arm, with diaphoresis and DOB. Smoker, HPN, DM.', '', {'bp': '160/100'}, []),
    ('Stroke', 66, 'male', 'Sudden onset slurring of speech and left sided weakness 3 hours PTC.', 'Left facial droop', {'bp': '190/110'}, []),
    ('GERD', 38, 'female', 'Heartburn and sour taste after meals x 2 months, worse when lying down. No weight loss, no melena.', 'Soft nontender abdomen', {}, []),
    ('Peptic Ulcer Disease', 50, 'male', 'Epigastric pain x 1 month relieved by food, awakened at night by pain. Takes mefenamic acid for knee pain.', 'Epigastric tenderness', {}, []),
    ('Gallstone Disease or Cholecystitis', 44, 'female', 'RUQ pain after eating lechon, radiating to back, with vomiting x 2.', '(+) Murphy sign', {'temp': '38.1'}, []),
    ('Acute Appendicitis', 23, 'male', '1 day hx of periumbilical pain which later localized at RLQ, with anorexia and vomiting x 1.', 'Rebound tenderness RLQ', {'temp': '37.9'}, []),
    ('Kidney Stones', 36, 'male', 'Sudden severe colicky left flank pain radiating to the groin x 5 hours, nausea.', 'Writhing in pain', {}, [('Urine RBC', '40-50', '/hpf')]),
    ('Gout', 47, 'male', 'Sudden severe pain and swelling of R big toe since 3 AM after drinking beer. Similar attacks last year.', 'Erythematous warm tender R 1st MTP', {}, []),
    ('Rheumatoid Arthritis', 42, 'female', 'Pain and swelling of both hands and wrists x 4 months, morning stiffness more than 1 hour.', 'Swollen MCPs and PIPs bilateral', {}, []),
    ('Migraine', 27, 'female', 'Recurrent throbbing left sided headache x 1 year, with nausea, vomiting and photophobia.', 'Normal neuro exam', {}, []),
    ('Benign Paroxysmal Positional Vertigo', 55, 'female', 'Episodes of spinning sensation lasting seconds when turning in bed x 3 days. No tinnitus, no hearing loss.', '(+) Dix-Hallpike right', {}, []),
    ('Leptospirosis', 33, 'male', 'Fever x 5 days, severe calf pain, headache. Waded in flood 10 days ago.', 'Conjunctival suffusion, calf tenderness', {'temp': '38.9'}, []),
    ('Viral Hepatitis', 30, 'male', 'Yellowish discoloration of eyes and tea-colored urine x 4 days, anorexia, nausea.', 'Icteric sclerae', {}, []),
    ('Scabies', 20, 'male', 'Pruritic rash x 3 weeks, worse at night. Roommate with same itch.', 'Papules and burrows on finger webs', {}, []),
    ('Shingles (Herpes Zoster)', 62, 'male', 'Painful vesicular rash on right chest x 3 days, burning.', 'Grouped vesicles, T4 dermatome right', {}, []),
    ('Conjunctivitis', 26, 'female', 'Red eye with yellowish discharge x 2 days, crusting in the morning.', 'Conjunctival injection both eyes', {}, []),
    ('Strep Throat or Tonsillitis', 19, 'female', 'Sore throat x 3 days with fever and painful swallowing. No cough, no colds.', 'Enlarged tonsils with exudates, tender cervical lymph nodes', {'temp': '38.7'}, []),
    ('Deep Vein Thrombosis', 57, 'female', 'Left leg swelling and calf pain x 3 days. Bedridden after hip surgery 2 weeks ago.', 'Left calf larger than right', {}, []),
    ('Meningitis', 30, 'male', 'Fever and severe headache x 2 days, vomiting, photophobia, drowsy today.', '(+) nuchal rigidity', {'temp': '39.4'}, []),
    ('Pelvic Inflammatory Disease', 24, 'female', 'Lower abdominal pain x 4 days with foul vaginal discharge and fever. New sexual partner.', 'Cervical motion tenderness', {'temp': '38.5'}, []),
    ('Benign Prostatic Hyperplasia', 67, 'male', 'Weak stream, hesitancy, nocturia x 4, incomplete emptying x 1 year.', 'Enlarged smooth prostate', {}, []),
    ("Bell's Palsy", 36, 'female', 'Woke up with right facial asymmetry, unable to close right eye. No limb weakness.', 'Cannot wrinkle forehead', {}, []),
    ('Carpal Tunnel Syndrome', 45, 'female', 'Numbness of right thumb, index and middle finger x 3 months, worse at night.', '(+) Tinel, (+) Phalen', {}, []),
    ('COVID-19', 32, 'male', 'Fever, dry cough, loss of smell and taste x 3 days. Officemate tested positive for COVID.', '', {'temp': '38.0'}, []),
    ('Inguinal hernia', 50, 'male', 'Right groin mass x 6 months, enlarges on lifting and coughing, reduces when lying down.', 'Reducible right inguinal mass', {}, []),
    ('Animal Bite (Rabies Exposure)', 24, 'male', 'Bitten by a stray dog on the right leg this morning.', 'Punctured wound right leg', {}, []),
    ('Toothache or Dental Abscess', 31, 'female', 'Toothache, right lower molar x 3 days, with swelling of the gum.', '', {}, []),
    ('Ankle Sprain', 22, 'male', 'Twisted right ankle playing basketball yesterday, with pain and swelling.', 'Swollen tender right ankle', {}, []),
    ('Neck Strain or Cervical Radiculopathy', 47, 'male', 'Neck pain x 3 weeks radiating to right arm, worse on turning the head.', '', {}, []),
    ('Head Injury (Concussion or Subdural Hematoma)', 34, 'male', 'Fell from motorcycle and hit his head 2 hours ago. Headache, dizziness, vomited x 2.', '', {}, []),
    ('Early Pregnancy', 25, 'female', 'Missed period x 3 weeks, nausea in the morning, (+) pregnancy test.', '', {}, []),
    ('Miscarriage (Threatened or Incomplete)', 28, 'female', '9 weeks pregnant with vaginal bleeding and hypogastric cramps since last night.', '', {}, []),
    ('Pre-eclampsia', 30, 'female', '34 weeks AOG with headache, blurring of vision and edema of the legs and face.', '', {'bp': '160/110'}, [('Urine Protein', '3+', None)]),
    ('Thyroid Nodule or Goiter', 44, 'female', 'Anterior neck mass x 2 years, moves with swallowing, no other complaint.', 'Enlarged thyroid, nodular', {}, []),
    ('Prostate Cancer', 70, 'male', 'Weak stream and nocturia x 1 year, low back bone pain, weight loss.', 'Hard nodular prostate', {}, []),
    ('Liver Cancer (Hepatocellular Carcinoma)', 57, 'male', 'Known hepatitis B, weight loss and RUQ pain x 2 months.', 'Enlarged liver; ultrasound: liver mass', {}, []),
    ('Insomnia', 45, 'female', 'Trouble falling asleep and staying asleep x 1 year, tired during the day.', '', {}, []),
    ('Psychosis (including Schizophrenia)', 23, 'male', 'Hearing voices x 8 months, believes neighbors are plotting against him, talks to himself.', '', {}, []),
    ('Acne', 18, 'male', 'Pimples on the face and back x 2 years.', 'Comedones and papules on face', {}, []),
    ('Corneal Abrasion or Keratitis', 29, 'male', 'Metal dust hit left eye while grinding. Red, painful, watery eye, photophobia.', '', {}, []),
    ('Mouth Ulcers (Aphthous Stomatitis)', 21, 'female', 'Painful mouth sores x 4 days, recurrent when stressed.', '', {}, []),
]


class ClinicNoteTests(unittest.TestCase):
    def test_clinic_style_notes_have_the_condition_among_the_three(self):
        for expected, age, sex, subjective, objective, vitals, labs in CLINIC_NOTES:
            with self.subTest(condition=expected):
                results = [{'id': 'l', 'biomarkers': [{'name': n, 'value': v, 'unit': u}]} for n, v, u in labs]
                result = rank({'id': 'p1', 'age': age, 'sexAtBirth': sex}, {'subjective': subjective, 'objective': objective, 'vitals': vitals}, results)
                self.assertIn(expected, shown(result))

    def test_minus_signs_are_denials(self):
        result = rank(PATIENT, {'subjective': '(-) fever, (-) cough, (-) colds, (-) sore throat. (+) dysuria, (+) frequency.'}, [], today=TODAY)
        self.assertEqual(shown(result)[0], 'Urinary Tract Infection (cystitis)')
        self.assertNotIn('URTI', shown(result, True))


class RankingRuleTests(unittest.TestCase):
    def test_an_unusual_course_lowers_but_does_not_remove_a_condition(self):
        self.assertIn('Fibroadenoma', shown(rank({**PATIENT, 'age': 24}, {'subjective': 'Breast mass noticed 2 days ago.'}, [], today=TODAY)))

    def test_a_common_complaint_alone_suggests_nothing(self):
        self.assertEqual(shown(rank(PATIENT, {'subjective': 'Cough.'}, [], today=TODAY)), [])
        self.assertIn('URTI', shown(rank(PATIENT, {'subjective': 'Cough and colds for 2 days.'}, [], today=TODAY)))

    def test_long_standing_pain_in_three_regions_is_widespread(self):
        concepts = {f['concept'] for f in rank(PATIENT, {'subjective': 'Pain over the neck, back and shoulders for one year.'}, [], today=TODAY)['findings']}
        self.assertIn('widespread pain', concepts)
        concepts = {f['concept'] for f in rank(PATIENT, {'subjective': 'Pain over the neck, back and shoulders since yesterday.'}, [], today=TODAY)['findings']}
        self.assertNotIn('widespread pain', concepts)


class KnowledgeTests(unittest.TestCase):
    def test_dangerous_outpatient_conditions_are_in_the_library(self):
        conditions = load_knowledge()['conditions']
        for name in ('Meningitis', 'Acute Appendicitis', 'Aortic Dissection', 'Deep Vein Thrombosis', 'Acute Pancreatitis', 'Diabetic Ketoacidosis', 'Ectopic Pregnancy', 'Testicular Torsion', 'Subarachnoid Hemorrhage', 'Pre-eclampsia', 'Sepsis', 'Head Injury (Concussion or Subdural Hematoma)', 'Retinal Detachment', 'Animal Bite (Rabies Exposure)', 'Septic Arthritis'):
            self.assertLessEqual(conditions[name]['severity'], 2, name)

    def test_every_condition_is_complete_and_unreviewed_status_is_kept(self):
        knowledge = load_knowledge()
        self.assertEqual(knowledge['status'], 'draft-pending-physician-review')
        for name, condition in knowledge['conditions'].items():
            with self.subTest(condition=name):
                self.assertRegex(condition['icd10'] or '', r'^[A-Za-z]\d{2}')
                self.assertTrue(condition['sources'])
                self.assertTrue(condition['requires_any'])
                self.assertIn(condition['prevalence'], knowledge['parameters']['priorLog'])
                self.assertTrue(set(condition['weights']) <= set(knowledge['findings']))
                self.assertTrue(set(condition.get('warning_signs', [])) <= set(knowledge['findings']))
                self.assertEqual(bool(condition.get('warning_signs')), bool(condition.get('warning_note')))
                if condition['severity'] == 1:
                    self.assertTrue(condition.get('warning_signs'), 'the most dangerous conditions need warning signs')

    def test_emergency_warning_signs_are_reported(self):
        for condition, subjective, sign in (
                ('Stroke', 'Sudden weakness of the right side of the body with slurred speech since this morning.', 'speaking'),
                ('Possible NSTEMI / STEMI', 'Crushing chest pain radiating to the left arm with sweating for 1 hour.', 'left arm'),
                ('Anaphylaxis', 'Hives and swelling of the lips minutes after eating shrimp, with wheezing.', 'swelling')):
            with self.subTest(condition=condition):
                row = next(s for s in rank(PATIENT, {'subjective': subjective}, [], today=TODAY)['suggestions'] if s['name'] == condition)
                self.assertTrue(any(sign in label.lower() for label in row['warningSigns']), row['warningSigns'])
                self.assertTrue(row['warningNote'])

    def test_a_warning_needs_its_sign(self):
        result = rank(PATIENT, {'subjective': 'Muscle pain after extreme exertion at the gym yesterday.'}, [], today=TODAY)
        row = next(s for s in result['suggestions'] if s['name'] == 'Rhabdomyolysis')
        self.assertEqual(row['warningSigns'], [])
        self.assertIsNone(row['warningNote'])


if __name__ == '__main__':
    unittest.main()

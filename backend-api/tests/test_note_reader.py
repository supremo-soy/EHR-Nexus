"""How the note reader interprets clinic wording: timing, denials, (+)/(-) signs, relatives and history."""
import unittest

from clinical_core.nlp import extract_findings, illness_course
from clinical_core.evidence_engine import note_findings, counts_as_present, load_knowledge

WORDS = {'fever': ['fever', 'febrile'], 'cough': ['cough'], 'runny nose': ['colds', 'runny nose'], 'headache': ['headache', 'headaches'], 'rash': ['rash'], 'chest pain': ['chest pain'],
         'dizziness': ['dizziness', 'vertigo'], 'chills': ['chills'], 'diabetes': ['diabetes'], 'productive': ['productive'], 'vomiting': ['vomiting'], 'asthma': ['asthma'],
         'hypertension': ['hypertension'], 'sob': ['dyspnea', 'shortness of breath'], 'nausea': ['nausea'], 'sore throat': ['sore throat'], 'dysuria': ['dysuria'], 'jaundice': ['jaundice'], 'pain': ['pain']}
YES, NO, PAST, FAMILY, MAYBE = 'affirmed', 'negated', 'affirmed/historical', 'affirmed/family', 'uncertain'


def read(text):
    return {f['concept']: f['assertion'] + ('/historical' if f['temporality'] == 'historical' else '') + ('/family' if f['experiencer'] == 'family' else '')
            for f in extract_findings(text, WORDS)}


CASES = [
    ('3-day history of fever, headache and rash.', dict(fever=YES, headache=YES, rash=YES)),
    ('Presents with a 2-day history of productive cough and fever.', dict(productive=YES, cough=YES, fever=YES)),
    ('Fever since yesterday with headache and chills.', dict(fever=YES, headache=YES, chills=YES)),
    ('Yesterday started with fever, headache and chills.', dict(fever=YES, headache=YES, chills=YES)),
    ('History of fever for 5 days.', dict(fever=YES)),
    ('Fever of 3 days duration.', dict(fever=YES)),
    ('1 week PTC, patient had fever and cough.', dict(fever=YES, cough=YES)),
    ('Previously well until 2 days ago when he had fever and vomiting.', dict(fever=YES, vomiting=YES)),
    ('Prior to consult, had fever and vomiting for 2 days.', dict(fever=YES, vomiting=YES)),
    ('Last week started having fever and cough, until now.', dict(fever=YES, cough=YES)),
    ('History of asthma and hypertension, presents with dyspnea.', dict(asthma=PAST, hypertension=PAST, sob=YES)),
    ('History of asthma, now with cough.', dict(asthma=PAST, cough=YES)),
    ('Previously cough and fever.', dict(cough=PAST, fever=PAST)),
    ('Fever resolved but still with cough.', dict(fever=PAST, cough=YES)),
    ('She has had chest pain in the past. Now has dizziness.', {'chest pain': PAST, 'dizziness': YES}),
    ('Had asthma as a child.', dict(asthma=PAST)),
    ('PMH: hypertension, diabetes, asthma.', dict(hypertension=PAST, diabetes=PAST, asthma=PAST)),
    ('(+) fever, (+) headache, (-) cough, (-) colds.', {'fever': YES, 'headache': YES, 'cough': NO, 'runny nose': NO}),
    ('(-) fever (-) cough (-) dyspnea', dict(fever=NO, cough=NO, sob=NO)),
    ('(-) fever, cough, colds; (+) dysuria', {'fever': NO, 'cough': NO, 'runny nose': NO, 'dysuria': YES}),
    ('Fever +, cough -, colds -.', {'fever': YES, 'cough': NO, 'runny nose': NO}),
    ('No fever, with cough and colds.', {'fever': NO, 'cough': YES, 'runny nose': YES}),
    ('No fever, but with cough and colds.', {'fever': NO, 'cough': YES, 'runny nose': YES}),
    ('No chest pain, (+) dizziness.', {'chest pain': NO, 'dizziness': YES}),
    ('Denies chest pain, complains of dizziness.', {'chest pain': NO, 'dizziness': YES}),
    ('Non-productive cough.', dict(productive=NO, cough=YES)),
    ('Cough x 3 days, colds x 2 days, no fever.', {'cough': YES, 'runny nose': YES, 'fever': NO}),
    ('Patient with no known allergies presents with fever and rash.', dict(fever=YES, rash=YES)),
    ('Not in distress, with fever and chills.', dict(fever=YES, chills=YES)),
    ('Denies fever, cough, chills, or headache.', dict(fever=NO, cough=NO, chills=NO, headache=NO)),
    ('Fever, chills and vomiting without headache or rash.', dict(fever=YES, chills=YES, vomiting=YES, headache=NO, rash=NO)),
    ('Review of systems: negative except for cough.', dict(cough=YES)),
    ('He does not have chest pain or dyspnea.', {'chest pain': NO, 'sob': NO}),
    ('Cough not associated with fever.', dict(cough=YES, fever=NO)),
    ('He has never had similar symptoms before and has no chest pain or dyspnea.', {'chest pain': NO, 'sob': NO}),
    ('The pain did not improve with rest. Fever present.', dict(pain=YES, fever=YES)),
    ('Headache not relieved by paracetamol, with nausea.', dict(headache=YES, nausea=YES)),
    ('Fever: none. Cough: yes.', dict(fever=NO, cough=YES)),
    ('Mother has cough and fever.', dict(cough=FAMILY, fever=FAMILY)),
    ('Mother noticed fever and rash.', dict(fever=YES, rash=YES)),
    ('Her mother is diabetic and her father is a known asthmatic with hypertension.', dict(hypertension=FAMILY)),
    ('Brought by his parents because of fever and headache.', dict(fever=YES, headache=YES)),
    ('She is a mother of two with fever.', dict(fever=YES)),
    ('Family history: diabetes, hypertension.', dict(diabetes=FAMILY, hypertension=FAMILY)),
    ('Family history is significant for diabetes. Fever today.', dict(diabetes=FAMILY, fever=YES)),
    ('Past medical history is noncontributory. Fever and cough for 2 days.', dict(fever=YES, cough=YES)),
    ('Possible cough and fever.', dict(cough=MAYBE, fever=MAYBE)),
    ('Cannot rule out jaundice.', dict(jaundice=MAYBE)),
    ('She is concerned about the rash.', dict(rash=YES)),
    ('Allergies: penicillin (rash). Fever today.', dict(fever=YES, rash=None)),
    ('Fever and cough in the past few days.', dict(fever=YES, cough=YES)),
    ('No fever.Cough for 3 days', dict(fever=NO, cough=YES)),
    ('Advised to return if with fever, vomiting or rash.', dict(fever=MAYBE, vomiting=MAYBE, rash=MAYBE)),
    ('Vaccinated against flu. Told to watch out for dyspnea.', dict(sob=MAYBE)),
    ('No pain until today.', dict(pain=NO)),
    ('He cannot climb stairs without shortness of breath.', dict(sob=YES)),
]

# Normal findings as Philippine clinics write them. None of these lines may produce a present finding.
NORMAL_EXAM = '''Awake, alert, coherent, not in cardiorespiratory distress.
Pink palpebral conjunctivae, anicteric sclerae.
PPC, AS, no NAD, no TPC, no CLAD.
Pinkish palpebral conjunctiva, anicteric sclera, pupils equal and reactive to light.
No nasoaural discharge, moist lips and oral mucosa, no tonsillopharyngeal congestion, no cervical lymphadenopathies.
Supple neck, no neck vein engorgement, thyroid not enlarged, trachea midline.
Symmetrical chest expansion, no retractions, clear breath sounds, no crackles, no wheezes.
SCWE, CBS, no rales, no wheezes, equal tactile and vocal fremitus, resonant on percussion.
Adynamic precordium, normal rate, regular rhythm, distinct heart sounds, no murmurs.
AP, NRRR, (-) murmur, (-) heaves, (-) thrills.
Flat abdomen, normoactive bowel sounds, soft, non-tender, no organomegaly, no masses.
Abdomen: globular, NABS, soft, NT, tympanitic on all quadrants, no guarding, no rebound, (-) Murphy's sign, (-) CVA tenderness.
Full and equal pulses, no edema, no cyanosis, no clubbing, CRT less than 2 seconds.
Skin: warm, dry, good skin turgor, no active dermatoses, no rashes, no jaundice, no pallor.
Warm to touch, good turgor, no lesions.
DRE: good sphincter tone, smooth rectal mucosa, no masses, no tenderness, no blood on examining finger.
Cranial nerves intact, motor 5/5 on all extremities, no sensory deficit, no Babinski, negative Kernig and Brudzinski.
Pelvic exam: cervix closed, no bleeding, no cervical motion tenderness, no adnexal mass or tenderness.
Ears: intact tympanic membrane, no discharge, no tragal tenderness. Throat: no exudates.
Non-hypertensive, non-diabetic, non-asthmatic. No known allergies. No previous surgeries or hospitalizations.
Nonsmoker, nonalcoholic beverage drinker, denies illicit drug use.
Good appetite, good sleep, regular bowel movement, normal urination, no weight loss.
Regular menses, every 28 days, 3-5 days duration, 2-3 pads per day, no dysmenorrhea. LMP: last week. Not pregnant.
Family history: (+) hypertension - father, (+) diabetes - mother, (-) cancer, (-) asthma.
Vaccinated against COVID-19, flu and pneumonia. Dengue NS1 negative. HBsAg nonreactive.
Advised to return if with fever, vomiting, abdominal pain or bleeding.'''


class WordingTests(unittest.TestCase):
    def test_clinic_wording(self):
        for text, expected in CASES:
            with self.subTest(text=text):
                found = read(text)
                self.assertEqual({k: found.get(k) for k in expected}, expected)

    def test_course_of_the_illness(self):
        for text, expected in (('Fever for 3 days.', 'acute'), ('3-week history of cough.', 'subacute'), ('Cough for 2 months. Smoker for 35 years.', 'subacute'), ('A man with knee pain for 5 years.', 'chronic'),
                               ('He has smoked for 30 years. Chest pain since this morning.', 'acute'), ('Hypertension for 10 years. Headache x 2 days.', 'acute'), ('Diagnosed with diabetes 5 years ago. No complaints.', None)):
            with self.subTest(text=text):
                course = illness_course(text)
                self.assertEqual(course[0] if course else None, expected)


class FindingTests(unittest.TestCase):
    def present(self, text, objective=''):
        knowledge = load_knowledge()
        return {f['concept'] for f in note_findings({'subjective': text, 'objective': objective}) if counts_as_present(f, knowledge)}

    def test_word_order_does_not_matter(self):
        for text, concept in (('Pain in the right upper quadrant.', 'right upper abdominal pain'), ('RUQ pain.', 'right upper abdominal pain'), ('Burning sensation with urination.', 'painful urination'),
                              ('Redness of both eyes.', 'red eyes'), ('Cough productive of yellowish phlegm.', 'productive cough'), ('Pain worsens with deep inspiration.', 'pleuritic pain'),
                              ('Pain improves with sitting forward.', 'pain relieved leaning forward'), ('He lost 5 kg.', 'weight loss'), ('Woke up with difficulty closing the right eye.', 'unable to close one eye'),
                              ('Smoked a pack a day for 35 years.', 'smoker'), ('Known case of HPN and DM.', 'hypertension history')):
            with self.subTest(text=text):
                self.assertIn(concept, self.present(text))

    def test_a_specific_finding_counts_as_its_general_one_only_when_present(self):
        self.assertTrue({'right lower abdominal pain', 'abdominal pain'} <= self.present('RLQ pain.'))
        self.assertNotIn('abdominal pain', self.present('No RLQ pain.'))
        self.assertNotIn('joint swelling', self.present('Leg swelling.'))

    def test_soft_nontender_abdomen_does_not_cancel_reported_pain(self):
        self.assertIn('abdominal pain', self.present('Abdominal pain for 2 days.', 'Abdomen soft, non-tender.'))
        self.assertIn('flank pain', self.present('Left flank pain.', 'No CVA tenderness.'))

    def test_denied_then_stated_stays_a_conflict(self):
        found = [f for f in note_findings({'subjective': 'No fever.', 'objective': 'Febrile today.'}) if f['concept'] == 'fever']
        self.assertTrue(all(f['conflicting'] for f in found))

    def test_long_cough_is_recognized_from_the_stated_duration(self):
        self.assertIn('cough 2 weeks or more', self.present('Cough for 1 month with night sweats.'))
        self.assertNotIn('cough 2 weeks or more', self.present('Cough for 3 days.'))

    def test_a_normal_exam_produces_no_present_finding(self):
        for line in NORMAL_EXAM.splitlines():
            with self.subTest(line=line):
                self.assertEqual(self.present('', line), set())

    def test_a_denial_does_not_reach_across_list_items(self):
        self.assertIn('chest pain', self.present('Sudden chest pain. No recent trauma to the chest, No bruises, No abdominal pain.'))
        self.assertIn('diarrhea', self.present('Watery diarrhea since yesterday. No blood in diarrhea.'))
        self.assertIn('chest pain', self.present('Chest pain for an hour. No radiation of chest pain.'))
        self.assertIn('diabetes history', self.present('Known non-insulin-dependent diabetes mellitus.'))
        self.assertIn('shortness of breath', self.present('Unable to climb stairs without experiencing shortness of breath.'))

    def test_a_denial_in_other_words_is_not_a_conflict(self):
        self.assertIn('frequent urination', self.present('Urinary frequency for 2 days. No dysuria, no urgency.'))
        self.assertIn('chest pain', self.present('Chest discomfort since this morning. No chest pain.'))
        self.assertIn('fever', self.present('CC: fever. HPI: low-grade fever for 3 days with headache. ROS: no fever.'))

    def test_modifiers_are_denied_by_no_change(self):
        self.assertNotIn('pleuritic pain', self.present('There is no change in the pain with respiration or position.'))
        self.assertIn('pleuritic pain', self.present('Pain increases with deep breathing.'))

    def test_a_trigger_is_not_a_symptom(self):
        found = self.present('Leaks urine when coughing, laughing or sneezing.')
        self.assertTrue({'urine leakage', 'worse on coughing or straining'} <= found)
        self.assertFalse({'cough', 'itchy eyes or nose'} & found)
        self.assertIn('cough', self.present('Fever with cough for 3 days, chest pain on coughing.'))

    def test_word_starts_do_not_match_unrelated_words(self):
        for text, concept in (('A number of episodes.', 'numbness'), ('Pulse 88, headache.', 'throbbing headache'), ('The pain came back after two days.', 'back pain'), ('Pain at the back of the knee.', 'back pain'),
                              ('Range of motion within normal limits, arm.', 'limited shoulder movement'), ('Painless lump.', 'joint pain'), ('Trouble falling asleep.', 'daytime sleepiness'), ('Large menstrual blood clots.', 'past blood clot'), ('Mother is diabetic.', 'diabetes history'), ('Throbbing toothache.', 'headache'), ('Red bumps on the shins and swollen glands.', 'leg swelling'), ('Twisted veins.', 'after a fall or injury'), ('Coughing pink frothy sputum.', 'foamy urine'), ('She falls asleep easily.', 'unsteady walking'),
                              ('Rusty sputum.', 'wound'), ('Mitral regurgitation.', 'heartburn'), ('Rigidity of the neck.', 'slowness or stiffness of movement'), ('Acute kidney injury.', 'after a fall or injury'),
                              
                              ('Regular periods every 4 weeks.', 'irregular periods'), ('Urine and blood cultures are pending.', 'blood in urine')):
            with self.subTest(text=text):
                self.assertNotIn(concept, self.present(text))

    def test_joined_hyphenated_and_split_words_are_the_same(self):
        for text in ('Light headed since morning.', 'Lightheaded since morning.', 'Light-headed since morning.'):
            self.assertIn('dizziness', self.present(text))

    def test_exam_words_for_measured_findings_count(self):
        found = self.present('', 'Tachycardic and tachypneic, not hypotensive. CBC: platelets low, leukopenia. Creatinine elevated.')
        self.assertTrue({'fast heart rate', 'fast breathing', 'low platelets', 'low white cell count', 'raised creatinine'} <= found)
        self.assertNotIn('low blood pressure', found)

    def test_afebrile_and_anicteric_are_denials(self):
        found = {f['concept']: f['assertion'] for f in note_findings({'subjective': '', 'objective': 'Afebrile, anicteric sclerae.'})}
        self.assertEqual((found['fever'], found['jaundice']), ('negated', 'negated'))

    def test_html_notes_are_read_as_text(self):
        self.assertIn('fever', self.present('<p><strong>Fever</strong> for 3 days</p>'))


if __name__ == '__main__':
    unittest.main()

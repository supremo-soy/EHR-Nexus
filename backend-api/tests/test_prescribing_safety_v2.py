"""Prescribing safety screen: interaction layers, patient situations, doses and tiers."""
import unittest

from clinical_core.safety import medication_review, ingredients, ckd_epi_2021


def review(new, current=(), allergies=(), patient=None, labs=None):
    return medication_review([{'name': n} if isinstance(n, str) else n for n in new],
                             [{'name': n} for n in current], list(allergies), patient, labs)


def titles(report, key='conflicts'):
    return [item['title'] for item in report[key]]


def egfr_lab(value):
    return [{'id': 'L1', 'state': 'verified', 'biomarkers': [{'name': 'Estimated GFR (eGFR)', 'value': value, 'unit': 'mL/min/1.73m2'}]}]


class NameTests(unittest.TestCase):
    def test_philippine_names_combinations_and_salts(self):
        self.assertEqual(ingredients({'name': 'Paracetamol 500mg tab'}), ['acetaminophen'])
        self.assertEqual(ingredients({'name': 'Co-amoxiclav 625 mg'}), ['amoxicillin', 'clavulanic acid'])
        self.assertEqual(ingredients({'name': 'Losartan + HCTZ 50/12.5'}), ['hydrochlorothiazide', 'losartan'])
        self.assertEqual(ingredients({'name': 'Amlodipine besilate 10mg'}), ['amlodipine'])
        self.assertEqual(ingredients({'name': 'Potassium chloride 600mg'}), ['potassium chloride'])

    def test_unknown_brand_is_reported_not_guessed(self):
        self.assertIn('zyxoraquin', review(['Zyxoraquin'])['unsupportedIngredients'])
        self.assertIn('yes', review(['yes'])['unsupportedIngredients'])

    def test_philippine_brands_are_read_as_ingredients_and_disclosed(self):
        self.assertEqual(ingredients({'name': 'Biogesic 500mg'}), ['acetaminophen'])
        self.assertEqual(ingredients({'name': 'Bioflu'}), ['acetaminophen', 'chlorpheniramine', 'phenylephrine'])
        self.assertEqual(ingredients({'name': 'Augmentin 625 mg'}), ['amoxicillin', 'clavulanic acid'])
        report = review(['Bioflu'])
        self.assertEqual(report['unsupportedIngredients'], [])
        self.assertEqual(report['interpretedNames'], [{'entered': 'Bioflu', 'readAs': ['acetaminophen', 'chlorpheniramine', 'phenylephrine'], 'kind': 'brand'}])
        self.assertIn('Duplicate Active Therapy', titles(review(['Biogesic 500mg'], ['Paracetamol 500mg'])))

    def test_clear_misspellings_are_corrected_and_still_screened(self):
        self.assertEqual(ingredients({'name': 'amoxcicilin 500mg'}), ['amoxicillin'])
        self.assertEqual(ingredients({'name': 'parecetamol'}), ['acetaminophen'])
        self.assertEqual(ingredients({'name': 'paracetamol1'}), ['acetaminophen'])
        self.assertEqual(review(['parecetamol'])['interpretedNames'][0]['kind'], 'spelling')
        self.assertIn('Direct Allergy Conflict', titles(review(['amoxcicilin 500mg'], allergies=['penicillin'])))
        # Exact names are never "corrected" into a look-alike drug.
        self.assertEqual(ingredients({'name': 'hydroxyzine'}), ['hydroxyzine'])
        self.assertEqual(ingredients({'name': 'hydralazine'}), ['hydralazine'])
        self.assertEqual(review(['hydralazine'])['interpretedNames'], [])


class InteractionTests(unittest.TestCase):
    def test_onc_and_curated_pairs_block(self):
        self.assertIn('Severe hypotension: PDE5 inhibitor with nitrate', titles(review(['Sildenafil 50 mg'], ['Isosorbide mononitrate 30mg'])))
        self.assertTrue(any('Rhabdomyolysis' in t for t in titles(review(['Clarithromycin 500mg'], ['Simvastatin 40mg']))))
        self.assertIn('Respiratory depression: opioid with benzodiazepine', titles(review(['Tramadol 50mg'], ['Diazepam 5mg'])))

    def test_original_rules_keep_their_identifiers(self):
        report = review(['Ibuprofen 400mg'], ['Warfarin 5mg'])
        self.assertIn('bleeding', {c['ruleId'] for c in report['conflicts']})
        self.assertIn('Serotonin Syndrome Risk', titles(review(['Tramadol 50mg'], ['Sertraline 50mg'])))

    def test_ddinter_major_pair_blocks_with_source(self):
        conflict = next(c for c in review(['Clopidogrel 75mg'], ['Omeprazole 20mg'])['conflicts'] if c['ruleId'] == 'ddinter')
        self.assertEqual(conflict['severity'], 'MAJOR')
        self.assertIn('DDInter', conflict['source'])

    def test_moderate_findings_are_cautions_not_blocks(self):
        report = review(['Ibuprofen 400mg'], ['Sertraline 50mg'])
        self.assertIn('Bleeding: NSAID with SSRI/SNRI', titles(report, 'cautions'))
        self.assertNotIn('Bleeding: NSAID with SSRI/SNRI', titles(report))

    def test_triple_whammy(self):
        self.assertTrue(any('Acute kidney injury' in t for t in titles(review(['Ibuprofen 400mg'], ['Losartan 50mg', 'Furosemide 40mg']))))

    def test_common_safe_combination_is_quiet(self):
        self.assertEqual(review(['Atorvastatin 20mg'], ['Amlodipine 5mg'])['conflicts'], [])

    def test_existing_medicines_alone_are_not_rescreened(self):
        self.assertEqual(medication_review([], [{'name': 'Warfarin 5mg'}, {'name': 'Ibuprofen 400mg'}], [])['conflicts'], [])


class PatientTests(unittest.TestCase):
    def test_pregnancy(self):
        pregnant = {'age': 28, 'sexAtBirth': 'female', 'isPregnant': True}
        self.assertEqual(review(['Losartan 50mg'], patient=pregnant)['conflicts'][0]['severity'], 'CRITICAL')
        self.assertEqual(review(['Losartan 50mg'], patient={**pregnant, 'isPregnant': False})['conflicts'], [])

    def test_kidney_function_reported_or_calculated(self):
        self.assertEqual(review(['Metformin 500mg'], patient={'age': 60}, labs=egfr_lab(25))['conflicts'][0]['severity'], 'CRITICAL')
        self.assertEqual(titles(review(['Metformin 500mg'], patient={'age': 60}, labs=egfr_lab(40)), 'cautions'), ['Metformin with eGFR 30-44'])
        creatinine = [{'id': 'L2', 'state': 'verified', 'biomarkers': [{'name': 'Creatinine', 'value': 3.0, 'unit': 'mg/dL'}]}]
        report = review(['Metformin 500mg'], patient={'age': 70, 'sexAtBirth': 'male'}, labs=creatinine)
        self.assertIn('CKD-EPI 2021', report['patientContext']['egfrSource'])
        self.assertEqual(report['conflicts'][0]['severity'], 'CRITICAL')

    def test_unverified_labs_are_ignored(self):
        labs = [{'id': 'L3', 'state': 'submitted', 'biomarkers': [{'name': 'Estimated GFR (eGFR)', 'value': 20, 'unit': 'mL/min/1.73m2'}]}]
        self.assertIsNone(review(['Metformin 500mg'], patient={'age': 60}, labs=labs)['patientContext']['egfr'])

    def test_ckd_epi_reference_value(self):
        # 50-year-old woman with creatinine 0.8 mg/dL: about 89 mL/min/1.73m2 with CKD-EPI 2021.
        self.assertAlmostEqual(ckd_epi_2021(0.8, 50, True), 89, delta=1)

    def test_potassium_and_age(self):
        labs = [{'id': 'L4', 'state': 'verified', 'biomarkers': [{'name': 'Potassium (K+)', 'value': 5.6, 'unit': 'mmol/L'}]}]
        self.assertTrue(review(['Spironolactone 25mg'], patient={'age': 60}, labs=labs)['conflicts'])
        self.assertTrue(any('Reye' in c['description'] for c in review(['Aspirin 300mg'], patient={'age': 10})['conflicts']))


class DoseTests(unittest.TestCase):
    def test_daily_maximum(self):
        report = review([{'name': 'Paracetamol 500 mg', 'dosage': '1 g', 'frequency': 'every 4 hours'}])
        self.assertIn('6000 mg/day', report['conflicts'][0]['description'])
        self.assertEqual(review([{'name': 'Paracetamol 500 mg', 'dosage': '500 mg', 'frequency': 'TID'}])['conflicts'], [])

    def test_tablet_count_uses_named_strength(self):
        report = review([{'name': 'Mefenamic acid 500 mg', 'dosage': '2 tabs', 'frequency': 'TID'}])
        self.assertIn('3000 mg/day', report['conflicts'][0]['description'])

    def test_methotrexate_daily_is_critical_weekly_is_not(self):
        daily = review([{'name': 'Methotrexate 2.5 mg', 'dosage': '7.5 mg', 'frequency': 'once daily'}])
        self.assertEqual(daily['conflicts'][0]['severity'], 'CRITICAL')
        weekly = review([{'name': 'Methotrexate 2.5 mg', 'dosage': '7.5 mg', 'frequency': 'once weekly'}])
        self.assertEqual(weekly['conflicts'], [])

    def test_unparsed_doses_are_not_guessed(self):
        self.assertEqual(review([{'name': 'Paracetamol', 'dosage': 'as directed', 'frequency': 'PRN'}])['conflicts'], [])



class CourseLengthTests(unittest.TestCase):
    def test_finished_fixed_courses_leave_the_active_list(self):
        from datetime import date
        from services.prescribing import course_finished
        today = date(2026, 11, 20)
        self.assertTrue(course_finished({'duration': '7 days', 'startDate': '2026-11-10'}, today))
        self.assertFalse(course_finished({'duration': '7 days', 'startDate': '2026-11-14'}, today))
        self.assertFalse(course_finished({'duration': '1 week', 'startDate': '2026-11-14'}, today))
        self.assertTrue(course_finished({'duration': '1 month', 'startDate': '2026-09-01'}, today))
        # Unreadable or open-ended durations stay active so they are still screened.
        self.assertFalse(course_finished({'duration': 'maintenance', 'startDate': '2020-01-01'}, today))
        self.assertFalse(course_finished({'duration': '7 days'}, today))

if __name__ == '__main__':
    unittest.main()

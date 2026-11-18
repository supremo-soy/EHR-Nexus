"""Guideline treatment references: names only, screened per alternative, never prescribed."""
import unittest

from clinical_core.correlator import correlate_diagnostics

PNEUMONIA = {'subjective': 'Productive cough with yellow sputum, fever and chills.', 'objective': 'Crackles at the right base.',
             'vitals': {'temp': '38.6', 'rr': 24}}


def suggestion(patient, current, name, medications=()):
    current = {**current, 'clinicalContext': {'patientIds': [patient['id']], 'laboratories': [], 'activeMedications': list(medications)}}
    return next(c for c in correlate_diagnostics(patient, [], current) if c['condition'] == f'Consider: {name}')


def alternatives(reference):
    return {alt['drug']: alt for option in reference['options'] for alt in option['screening']['alternatives']}


class TreatmentReferenceTests(unittest.TestCase):
    def setUp(self):
        self.patient = {'id': 'p1', 'age': 40, 'sexAtBirth': 'female', 'isPregnant': False}

    def test_reference_cites_source_and_never_fills_recommended_meds(self):
        item = suggestion(self.patient, PNEUMONIA, 'Pneumonia')
        self.assertEqual(item['recommendedMeds'], [])
        self.assertIn('PH CAP CPG 2016', item['treatmentReference']['source'])
        self.assertIn('not a treatment decision', item['treatmentReference']['disclaimer'])
        self.assertNotRegex(str(item['treatmentReference']), r'\d+\s*mg')

    def test_allergy_and_current_medicine_are_screened_per_alternative(self):
        patient = {**self.patient, 'allergies': ['Penicillin']}
        found = alternatives(suggestion(patient, PNEUMONIA, 'Pneumonia', [{'name': 'Simvastatin 40mg'}])['treatmentReference'])
        self.assertEqual(found['amoxicillin']['status'], 'conflict')
        self.assertEqual(found['clarithromycin']['status'], 'conflict')
        self.assertNotEqual(found['azithromycin']['status'], 'conflict')
        # Alternatives are screened separately, never as if taken together.
        self.assertFalse(any('two drugs' in f['title'] for f in found['azithromycin']['findings']))

    def test_no_conflicts_for_a_patient_without_risks(self):
        found = alternatives(suggestion(self.patient, PNEUMONIA, 'Pneumonia')['treatmentReference'])
        self.assertEqual(found['amoxicillin']['status'], 'no-listed-conflict')

    def test_pregnancy_flags_ace_inhibitor_and_arb_options(self):
        # Diagnosis suggestions abstain in pregnancy, so the screening function is checked directly.
        from clinical_core.evidence_engine import load_knowledge, treatment_reference
        pregnant = {**self.patient, 'isPregnant': True}
        reference = treatment_reference(load_knowledge()['conditions']['Hypertension'], pregnant, [], [])
        found = alternatives(reference)
        self.assertEqual(found['losartan']['status'], 'conflict')
        self.assertEqual(found['amlodipine']['status'], 'no-listed-conflict')

    def test_avoid_lines_are_listed_but_not_screened(self):
        current = {'subjective': 'Fever for 3 days with pain behind the eyes, joint pains and rash.', 'vitals': {'temp': '38.8'}}
        reference = suggestion(self.patient, current, 'Dengue')['treatmentReference']
        avoid = [o for o in reference['options'] if o['line'] == 'avoid']
        self.assertTrue(any('NSAIDs' in o['label'] for o in avoid))
        self.assertTrue(all(o['screening']['status'] == 'not-screened' for o in avoid))

    def test_combination_regimen_is_screened_as_one(self):
        current = {'subjective': 'Cough for 3 weeks with blood-streaked sputum, night sweats and weight loss.'}
        found = alternatives(suggestion(self.patient, current, 'Tuberculosis')['treatmentReference'])
        self.assertIn('isoniazid + rifampicin + pyrazinamide + ethambutol', found)


if __name__ == '__main__':
    unittest.main()

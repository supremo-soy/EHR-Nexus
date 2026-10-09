import importlib.util
import pathlib
import unittest

source = pathlib.Path(__file__).resolve().parents[1] / 'scripts' / 'phase2_migration.py'
spec = importlib.util.spec_from_file_location('offline_phase2_migration', source)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)

class OfflineMigrationTests(unittest.TestCase):
    def test_proposal_retains_records_units_and_flags_duplicates_for_review(self):
        export = {'patients': {'a': {'name': 'Synthetic patient', 'birthdate': '2000-01-01', 'contact': '123'},
                               'b': {'name': 'Synthetic patient', 'dob': '2000-01-01'}},
                  'laboratories': {'lab': {'patient_id': 'a', 'biomarkers': [{'name': 'Synthetic', 'value': 3, 'units': 'mmol/L', 'ref': '2–4'}]}},
                  'users': {'uid': {'role': 'Patient'}}}
        plan = migration.propose(export)
        self.assertEqual(plan['mode'], 'proposal-only')
        self.assertEqual(plan['changes'][0]['patch']['dob'], '2000-01-01')
        self.assertEqual(plan['changes'][0]['patch']['contactNumber'], '123')
        self.assertEqual(len(plan['duplicateCandidates']), 1)
        lab = next(change['create'] for change in plan['changes'] if 'create' in change)
        self.assertEqual(lab['patientId'], 'a')
        self.assertEqual(lab['state'], 'unreviewed-legacy')
        self.assertEqual(lab['biomarkers'][0]['unit'], 'mmol/L')
        self.assertEqual(lab['biomarkers'][0]['referenceRange'], '2–4')
        self.assertNotIn('dob', export['patients']['a'])
        self.assertTrue(plan['warnings'])

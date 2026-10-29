"""Read-only inventory reports references, never clinical values or repairs."""
import copy
import importlib.util
from pathlib import Path
import unittest
import test_phase1_access as fixture

spec = importlib.util.spec_from_file_location('wide_inventory', Path(__file__).resolve().parents[1] / 'scripts/inventory_wide_audit.py')
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


class WideAcceptanceTests(unittest.TestCase):
    def test_inventory_keeps_clinical_truth_and_original_records_unchanged(self):
        data = {'patients': {'source': {'vitals': {'sexAtBirth': 'PRIVATE_FACT'}, 'sexAtBirth': 'male', 'mergedInto': 'target'}, 'target': {'sexAtBirth': 'female'}}, 'consultations': {'signed': {'clinicalSnapshot': {'vitals': {'cardiovascularInputs': {'private': 'PRIVATE_FACT'}}}}}, 'document_jobs': {'issued': {'prescription': {'medications': [{'name': 'Synthetic', 'sig': {'private': 'PRIVATE_FACT'}}]}}}}
        before = copy.deepcopy(data)
        report = inventory.inventory_rows(data, {name: {'complete': True} for name in inventory.COLLECTIONS})
        self.assertEqual(data, before)
        self.assertEqual(report['databaseWrites'], 0)
        self.assertEqual(report['counts']['misplaced-clinical-facts'], 2)
        self.assertEqual(report['counts']['malformed-frozen-prescription'], 1)
        self.assertTrue(report['completeWithinDeclaredScope'])
        self.assertNotIn('PRIVATE_FACT', str(report))
        self.assertIn('retained-merge-facts-need-review', report['counts'])

    def test_partial_inventory_cannot_certify_zero_or_a_missing_target(self):
        report = inventory.inventory_rows({'patients': {'source': {'mergedInto': 'unscanned'}}}, {'patients': {'complete': False}})
        self.assertFalse(report['completeWithinDeclaredScope'])
        self.assertEqual(report['counts']['merge-target-not-in-inventory'], 1)
        self.assertIn('not assume', report['reviewReferences'][0]['action'])


if __name__ == '__main__':
    unittest.main()

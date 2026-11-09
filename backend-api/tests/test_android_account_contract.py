"""Native fixture validation against the existing authoritative settings rules."""
import json
from pathlib import Path
import unittest
from services.account_settings import account_view, preferences
from services.doctor_settings import changes as doctor_changes, doctor_view
from services.patient_settings import settings_changes, settings_view
from services.clinical_contract import ClinicalError

class AndroidAccountContractTests(unittest.TestCase):
    def test_shared_native_fixture_matches_account_view_and_accepted_preferences(self):
        fixture=json.loads((Path(__file__).resolve().parents[2]/'security-tests/fixtures/android-account-contract.json').read_text())
        row={**fixture['account'], 'settingsRevision': 7}
        expected_preferences = {**fixture['account']['preferences'], 'screenTimeoutMinutes': 15}
        self.assertEqual(account_view(row), {**fixture['account'], 'preferences': expected_preferences})
        self.assertEqual(preferences(fixture['save']['preferences']), expected_preferences)

    def test_professional_version_blocks_stale_native_signature_and_details(self):
        row={'specialty':'Internal Medicine','affiliations':[]}
        current=doctor_view(row)
        self.assertEqual(doctor_changes({'expectedVersion':current['version'],'specialty':'General Medicine'},row),{'specialty':'General Medicine'})
        with self.assertRaises(ClinicalError):doctor_changes({'expectedVersion':'stale','signatureUrl':''},row)

    def test_patient_native_details_are_own_editable_subset_with_version(self):
        row={'name':'Synthetic Patient','dob':None,'sexAtBirth':'unknown','address':''}
        current=settings_view(row)
        patch=settings_changes({'expectedVersion':current['version'],'sexAtBirth':'female','address':'Synthetic address'},row)
        self.assertEqual(patch['sexAtBirth'],'female')
        with self.assertRaises(ClinicalError):settings_changes({'expectedVersion':current['version'],'allergies':['invented']},row)
        with self.assertRaises(ClinicalError):settings_changes({'expectedVersion':'stale','address':'replacement'},row)

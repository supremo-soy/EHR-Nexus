"""Fixes from the system bug check: archive audit trail and a resilient patient profile."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(__file__))
import test_phase1_access as access  # noqa: E402
from services.clinical_contract import ClinicalError  # noqa: E402


class ReviewFixTests(unittest.TestCase):
    call = access.Phase1AccessTests.call

    def setUp(self):
        access.Phase1AccessTests.setUp(self)

    def test_archiving_a_patient_is_recorded_in_the_audit_log(self):
        before = len(self.db.data.get('auditLogs', {}))
        response = self.call('admin', 'delete', '/patients/record-a')
        self.assertEqual(response.status_code, 200, response.get_json(silent=True))
        self.assertTrue(self.db.data['patients']['record-a']['isDeleted'])
        entries = [row for row in self.db.data.get('auditLogs', {}).values() if row.get('action') == 'PATIENT_ARCHIVE']
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]['resources'], ['patients/record-a'])
        self.assertEqual(entries[0]['actorId'], 'admin')
        self.assertGreater(len(self.db.data['auditLogs']), before)

    def test_patient_profile_lists_the_registered_clinic(self):
        self.db.data['patients']['record-a']['clinic'] = 'Synthetic Clinic'
        response = self.call('patient-a', 'get', '/profile')
        self.assertEqual(response.status_code, 200, response.get_json(silent=True))
        self.assertEqual(response.json['clinicRecords'], [{'id': 'record-a', 'clinic': 'Synthetic Clinic'}])

    def test_an_unreadable_patient_record_does_not_break_the_portal(self):
        with patch('services.clinical_contract.canonical_patient_id',
                   side_effect=ClinicalError('Patient merge mapping is invalid', 409)):
            response = self.call('patient-a', 'get', '/profile')
        self.assertEqual(response.status_code, 200, response.get_json(silent=True))
        self.assertEqual(response.json['clinicRecords'], [])


if __name__ == '__main__':
    unittest.main()

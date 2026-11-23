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

    def test_a_body_that_is_not_an_object_is_refused_not_a_server_error(self):
        routes = [('doctor-a', '/ai/alerts'), ('doctor-a', '/ai/correlate'), ('doctor-a', '/ai/medication-check'),
                  ('doctor-a', '/ai/suggest'), ('doctor-a', '/ai/summarize'), ('doctor-a', '/ai/feedback'),
                  ('doctor-a', '/cds-services/patient-view'), ('doctor-a', '/orders/prescription-draft.pdf'),
                  ('patient-a', '/ai/summarize'), ('secretary', '/ai/summarize')]
        for user, url in routes:
            for body in ('"text"', '5'):
                with self.subTest(user=user, url=url, body=body):
                    response = self.call(user, 'post', url, data=body, content_type='application/json')
                    self.assertEqual(response.status_code, 400, response.get_json(silent=True))

    def test_summary_and_feedback_without_a_body_are_answered_not_crashed(self):
        self.assertEqual(self.call('patient-a', 'post', '/ai/summarize').status_code, 400)
        self.assertEqual(self.call('doctor-a', 'post', '/ai/feedback').status_code, 400)

    def test_a_fee_quote_with_a_list_as_patient_is_refused(self):
        response = self.call('patient-a', 'post', '/payments/quotes', json={'patientId': [{'a': 1}]})
        self.assertEqual(response.status_code, 403, response.get_json(silent=True))

    def test_a_secretary_without_a_clinic_sees_the_reason_on_the_dashboard(self):
        self.db.data['clinics'] = {'clinic-1': {'name': 'Synthetic Clinic'}}  # multi-clinic setup
        response = self.call('secretary', 'get', '/dashboard/')
        self.assertEqual(response.status_code, 403, response.get_json(silent=True))
        self.assertIn('clinic assignment', response.json['message'])


if __name__ == '__main__':
    unittest.main()

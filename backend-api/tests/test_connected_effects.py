"""Connected-feature checks for today's changes: older records stay editable, and a request
that names its record goes through every later step (start, generate, sign, release, download)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import test_phase1_access as access  # noqa: E402
import test_request_extras as extras  # noqa: E402
from test_request_source_choice import verified_lab  # noqa: E402


class ConnectedEffectsTests(unittest.TestCase):
    setUp = access.Phase1AccessTests.setUp
    call = access.Phase1AccessTests.call
    source = extras.RequestExtrasTests.source

    def version(self, pid='record-a'):
        return self.call('admin', 'get', '/patients/' + pid).json['version']

    # --- patient validation and the screens that save patients ---
    def test_an_older_record_with_a_nonstandard_phone_and_email_can_still_be_edited(self):
        self.db.data['patients']['record-a'].update(contactNumber='N/A', email='none', name='Synthetic A')
        # The secretary edit form sends every field back, unchanged ones included.
        form = {'name': 'Synthetic A', 'contactNumber': 'N/A', 'email': 'none', 'status': 'Inactive'}
        response = self.call('secretary', 'put', '/patients/record-a', json={**form, 'expectedVersion': self.version()})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['patients']['record-a']['status'], 'Inactive')
        # A changed value must still be valid.
        response = self.call('secretary', 'put', '/patients/record-a', json={**form, 'contactNumber': 'call me', 'expectedVersion': self.version()})
        self.assertEqual(response.status_code, 400)
        response = self.call('secretary', 'put', '/patients/record-a', json={**form, 'contactNumber': '0917 000 0001', 'expectedVersion': self.version()})
        self.assertEqual(response.status_code, 200, response.json)

    def test_an_older_phone_stored_under_a_legacy_field_counts_as_unchanged(self):
        self.db.data['patients']['record-a'].update(phone='none', name='Synthetic A')
        response = self.call('secretary', 'put', '/patients/record-a', json={'contactNumber': 'none', 'status': 'Active', 'expectedVersion': self.version()})
        self.assertEqual(response.status_code, 200, response.json)

    def test_record_merge_compares_older_clinical_text_without_rejecting_it(self):
        from services.clinical_contract import patient_input
        stored = {'allergies': ['a' * 300], 'medicalHistory': {'notes': 'x' * 25000}}
        self.assertEqual(patient_input(stored, stored)['allergies'], ['a' * 300])
        with self.assertRaises(Exception):
            patient_input(stored)  # a new save of the same text is still limited

    def test_patient_settings_and_account_phone_follow_the_same_rules(self):
        bad = self.call('patient-a', 'put', '/account', json={'phone': 'abc', 'expectedRevision': 0})
        self.assertEqual(bad.status_code, 400, bad.json)

    def test_a_patient_upload_dated_in_the_future_is_refused_with_a_clear_message(self):
        response = self.call('patient-a', 'post', '/laboratory/submissions', json={
            'fileUrl': '/api/v1/upload/synthetic.pdf', 'filename': 'synthetic.pdf', 'reportedAt': '2099-01-01'})
        self.assertEqual(response.status_code, 400, response.json)
        self.assertIn('future', response.json['message'])

    # --- a request that names its record, through every later step ---
    def run_request(self, kind, source_id, generate):
        created = self.call('patient-a', 'post', '/requests/', json={'type': kind, 'reason': 'Synthetic', 'sourceId': source_id, 'idempotencyKey': kind})
        self.assertEqual(created.status_code, 201, created.json)
        self.key = created.json['request']['id']; self.path = '/requests/' + self.key
        listed = self.call('secretary', 'get', self.path + '/sources').json['sources']
        self.assertEqual((listed[0]['id'], listed[0]['requested']), (source_id, True))
        self.assertEqual(extras.RequestExtrasTests.action(self, 'start').status_code, 200)
        draft = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1, 'sourceId': listed[0]['id'], 'sourceType': listed[0]['type'], **generate})
        self.assertEqual(draft.status_code, 200, draft.json)
        return draft.json['request']

    def finish(self):
        self.assertEqual(extras.RequestExtrasTests.action(self, 'release').status_code, 200)
        mine = next(row for row in self.call('patient-a', 'get', '/requests/').json if row['id'] == self.key)
        self.assertEqual(mine['status'], 'Released')
        self.assertIn('requestedSource', mine)
        download = self.call('patient-a', 'get', self.path + '/released-document')
        self.assertEqual(download.status_code, 200, download.get_json(silent=True))
        self.assertTrue(download.data.startswith(b'%PDF'))

    def test_lab_report_copy_from_the_chosen_result_is_released_and_downloadable(self):
        self.source()  # gives the doctor a saved signature
        self.db.data['laboratory'] = {'cbc': verified_lab(), 'lipids': verified_lab(tests=('HDL',), day='2026-10-02')}
        row = self.run_request('Lab Report', 'lipids', {'doctorId': 'doctor-a'})
        self.assertEqual(row['status'], 'Awaiting Doctor Approval')
        self.assertEqual(row['draftSource']['id'], 'lipids')
        self.assertEqual(extras.RequestExtrasTests.action(self, 'release').status_code, 409)
        signed = self.call('doctor-a', 'post', self.path + '/finalize-draft', json={'expectedRevision': 2, 'signedAcknowledged': True})
        self.assertEqual(signed.status_code, 200, signed.json)
        self.finish()

    def test_certificate_from_the_chosen_visit_is_signed_by_the_doctor_then_released(self):
        self.source()
        row = self.run_request('Medical Certificate', 'signed', {'doctorId': 'doctor-a'})
        self.assertEqual(row['status'], 'Awaiting Doctor Approval')
        signed = self.call('doctor-a', 'post', self.path + '/finalize-draft', json={'expectedRevision': 2, 'statement': 'Synthetic statement.', 'signedAcknowledged': True})
        self.assertEqual(signed.status_code, 200, signed.json)
        self.finish()


if __name__ == '__main__':
    unittest.main()

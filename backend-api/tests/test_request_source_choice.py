"""Record requests can name the exact record; the front desk sees records it can tell apart."""
import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
import test_phase1_access as access  # noqa: E402
import test_request_extras as extras  # noqa: E402


def verified_lab(patient='record-a', tests=('Hemoglobin', 'WBC'), uploader='Patient', day='2026-11-18'):
    return {'patientId': patient, 'state': 'verified', 'test': 'Laboratory report', 'date': day,
            'biomarkers': [{'name': name, 'value': 1} for name in tests], 'reviewedBy': 'doctor-a',
            'reviewedAt': datetime(2026, 11, 19, tzinfo=timezone.utc), 'uploaderRole': uploader, 'revision': 1,
            'fileUrl': '/api/v1/upload/synthetic-cbc.pdf', 'filename': 'synthetic-cbc.pdf',
            'attachment': {'originalFilename': 'my cbc.pdf'}}


class RequestSourceChoiceTests(unittest.TestCase):
    setUp = access.Phase1AccessTests.setUp
    call = access.Phase1AccessTests.call
    source = extras.RequestExtrasTests.source

    def labs(self):
        self.db.data['users']['doctor-a']['name'] = 'Synthetic Doctor'
        self.db.data['laboratory'] = {
            'cbc': verified_lab(),
            'lipids': verified_lab(tests=('Total cholesterol', 'HDL'), uploader='Secretary', day='2026-10-02'),
            'unverified': {**verified_lab(), 'state': 'submitted'},
            'other-patient': verified_lab(patient='record-b'),
        }

    def options(self, user='patient-a', kind='Lab Report', **query):
        return self.call(user, 'get', '/requests/source-options', query_string={'type': kind, **query})

    def test_patient_sees_only_their_verified_reports_with_test_names(self):
        self.labs()
        response = self.options()
        self.assertEqual(response.status_code, 200, response.json)
        rows = response.json['sources']
        self.assertEqual([row['id'] for row in rows], ['cbc', 'lipids'])
        self.assertEqual(rows[0]['tests'], ['Hemoglobin', 'WBC'])
        self.assertEqual(rows[0]['verifiedBy'], 'Synthetic Doctor')
        self.assertEqual(rows[0]['verifiedAt'], '2026-11-19')
        for hidden in ('fileUrl', 'fileName', 'doctorId', 'uploadedBy'):
            self.assertNotIn(hidden, rows[0])

    def test_the_chosen_record_is_saved_and_listed_first_for_the_front_desk(self):
        self.labs()
        created = self.call('patient-a', 'post', '/requests/', json={'type': 'Lab Report', 'reason': 'Synthetic', 'sourceId': 'lipids', 'idempotencyKey': 'choice'})
        self.assertEqual(created.status_code, 201, created.json)
        key = created.json['request']['id']
        self.assertEqual(self.db.data['requests'][key]['requestedSource'], {'type': 'lab', 'id': 'lipids', 'date': '2026-10-02'})
        rows = self.call('secretary', 'get', f'/requests/{key}/sources').json['sources']
        self.assertEqual(rows[0]['id'], 'lipids')
        self.assertTrue(rows[0]['requested'])
        self.assertFalse(rows[1]['requested'])
        self.assertEqual(rows[0]['uploadedBy'], 'Clinic')
        self.assertEqual(rows[1]['uploadedBy'], 'Patient')
        self.assertEqual(rows[1]['fileName'], 'my cbc.pdf')
        self.assertEqual(rows[1]['fileUrl'], '/api/v1/upload/synthetic-cbc.pdf')

    def test_a_record_that_is_not_theirs_or_not_verified_cannot_be_chosen(self):
        self.labs()
        for source_id, status in (('other-patient', 403), ('unverified', 400), ('missing', 404)):
            with self.subTest(source=source_id):
                response = self.call('patient-a', 'post', '/requests/', json={'type': 'Lab Report', 'reason': 'Synthetic', 'sourceId': source_id, 'idempotencyKey': source_id})
                self.assertEqual(response.status_code, status, response.json)

    def test_choosing_is_optional_and_old_style_requests_still_work(self):
        self.labs()
        response = self.call('patient-a', 'post', '/requests/', json={'type': 'Lab Report', 'reason': 'Synthetic', 'idempotencyKey': 'none'})
        self.assertEqual(response.status_code, 201, response.json)
        key = response.json['request']['id']
        self.assertNotIn('requestedSource', self.db.data['requests'][key])
        self.assertFalse(any(row['requested'] for row in self.call('secretary', 'get', f'/requests/{key}/sources').json['sources']))

    def test_certificate_choices_are_finalized_visits_with_the_doctor_named(self):
        self.source()
        rows = self.options(kind='Medical Certificate').json['sources']
        self.assertEqual(rows, [{'id': 'signed', 'type': 'consultation', 'date': '2026-10-13', 'label': 'Finalized consultation', 'doctorName': 'Synthetic Doctor'}])

    def test_front_desk_lists_options_for_a_named_patient(self):
        self.labs()
        self.assertEqual(self.options('secretary').status_code, 400)
        response = self.options('secretary', patientId='record-a')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertIn('fileUrl', response.json['sources'][0])
        self.assertEqual(self.options('doctor-a').status_code, 403)
        self.assertEqual(self.options(kind='Unknown').status_code, 400)


    def test_an_older_upload_without_a_recorded_role_is_not_labelled_as_the_clinic(self):
        self.labs()
        self.db.data['laboratory']['cbc'].pop('uploaderRole')
        created = self.call('patient-a', 'post', '/requests/', json={'type': 'Lab Report', 'reason': 'Synthetic', 'idempotencyKey': 'older'})
        rows = self.call('secretary', 'get', '/requests/' + created.json['request']['id'] + '/sources').json['sources']
        self.assertIsNone(next(row for row in rows if row['id'] == 'cbc')['uploadedBy'])

if __name__ == '__main__':
    unittest.main()

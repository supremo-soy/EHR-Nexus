import unittest
from datetime import datetime, timezone
import test_phase1_access as fixtures
from services.dashboard_metrics import metrics, clinic_day

class Phase4EndpointTests(unittest.TestCase):
    setUp = fixtures.Phase1AccessTests.setUp
    call = fixtures.Phase1AccessTests.call

    def test_stale_tab_cannot_overwrite_or_clear_newer_draft(self):
        path = '/patients/record-a/draft'
        first = self.call('doctor-a', 'put', path, json={'formData': {'subjective': 'First'}, 'expectedRevision': 0})
        self.assertEqual(first.json['revision'], 1)
        stale = self.call('doctor-a', 'put', path, json={'formData': {'subjective': 'Stale'}, 'expectedRevision': 0})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.call('doctor-a', 'delete', path + '?expectedRevision=0').status_code, 409)
        self.assertEqual(self.call('doctor-a', 'get', path).json['draft']['formData']['subjective'], 'First')
        self.assertEqual(self.call('doctor-a', 'get', path).json['revision'], 1)

    def test_cleared_draft_retains_revision_and_blocks_resurrection(self):
        path = '/patients/record-a/draft'
        self.call('doctor-a', 'put', path, json={'formData': {'subjective': 'First'}})
        cleared = self.call('doctor-a', 'delete', path + '?expectedRevision=1')
        self.assertEqual(cleared.json['revision'], 2)
        restored = self.call('doctor-a', 'get', path).json
        self.assertIsNone(restored['draft'])
        self.assertEqual(restored['revision'], 2)
        self.assertEqual(self.call('doctor-a', 'put', path, json={'formData': {}, 'expectedRevision': 1}).status_code, 409)
        self.assertEqual(self.call('doctor-a', 'put', path, json={'formData': {'subjective': 'New'}, 'expectedRevision': 2}).json['revision'], 3)

    def test_revision_validation_and_read_scoping(self):
        path = '/patients/record-a/draft'
        for revision in (True, -1, '1', None):
            self.assertEqual(self.call('doctor-a', 'put', path, json={'formData': {}, 'expectedRevision': revision}).status_code, 400)
        self.assertEqual(self.call('doctor-a', 'delete', path).status_code, 400)
        self.call('doctor-a', 'put', path, json={'formData': {'subjective': 'Private'}})
        self.assertEqual(self.call('doctor-b', 'get', path).json, {'draft': None, 'revision': 0})

    def test_archived_rows_do_not_shorten_pages_or_break_cursor(self):
        self.db.data['patients'] = {'a': {'name': 'A', 'isDeleted': True}, 'b': {'name': 'B'},
                                    'c': {'name': 'C', 'status': 'Archived'}, 'd': {'name': 'D'},
                                    'e': {'name': 'E', 'mergedInto': 'd'}}
        page = self.call('doctor-a', 'get', '/patients/?paginate=true&pageSize=1').json
        self.assertEqual([row['id'] for row in page['patients']], ['b'])
        self.assertTrue(page['hasMore'])
        second = self.call('doctor-a', 'get', '/patients/?paginate=true&pageSize=1&startAfter=b').json
        self.assertEqual([row['id'] for row in second['patients']], ['d'])
        self.assertFalse(second['hasMore'])

    def test_directory_filters_are_applied_before_pagination(self):
        self.db.data['patients'] = {'a': {'name': 'Alpha', 'gender': 'male'}, 'b': {'name': 'Beta', 'gender': 'female'},
                                    'c': {'name': 'Beta inactive', 'gender': 'female', 'status': 'Inactive'}}
        female = self.call('doctor-a', 'get', '/patients/?gender=female&search=bet&paginate=true&pageSize=1').json
        self.assertEqual([row['id'] for row in female['patients']], ['b'])
        self.assertFalse(female['hasMore'])
        inactive = self.call('doctor-a', 'get', '/patients/?status=Inactive').json
        self.assertEqual([row['id'] for row in inactive], ['c'])

    def test_dashboard_returns_unavailable_instead_of_zero_counts(self):
        from unittest.mock import patch
        with patch('routes.dashboard.metrics', side_effect=RuntimeError('Synthetic outage')):
            result = self.call('doctor-a', 'get', '/dashboard/')
        self.assertEqual(result.status_code, 503)
        self.assertNotIn('stats', result.json)

class Phase4MetricsTests(unittest.TestCase):
    def test_actual_dates_clinic_scope_archives_and_signed_patient_counts(self):
        now = datetime(2026, 10, 7, 16, 30, tzinfo=timezone.utc) # October 8 in Manila
        patients = [{'id': 'p', 'name': 'P', 'clinicId': 'a'}, {'id': 'q', 'name': 'Q', 'clinicId': 'a'},
                    {'id': 'gone', 'name': 'Gone', 'clinicId': 'a', 'isDeleted': True}, {'id': 'other', 'name': 'Other', 'clinicId': 'b'}]
        appts = [{'id': 'a', 'patientId': 'p', 'doctorId': 'doctor-a', 'clinicId': 'a', 'date': '2026-10-08', 'time': '09:00', 'status': 'confirmed'},
                 {'id': 'b', 'patientId': 'p', 'doctorId': 'doctor-a', 'clinicId': 'a', 'date': '2026-10-07', 'time': '08:00', 'status': 'confirmed'},
                 {'id': 'c', 'patientId': 'q', 'doctorId': 'doctor-b', 'clinicId': 'a', 'date': '2026-10-08', 'status': 'confirmed'},
                 {'id': 'd', 'patientId': 'gone', 'doctorId': 'doctor-a', 'clinicId': 'a', 'date': '2026-10-08', 'status': 'confirmed'}]
        signed = [{'id': 'signed-'+str(i), 'patientId': 'p', 'clinicId': 'a', 'doctorId': 'doctor-a', 'status': 'Finalized', 'finalizedAt': now} for i in range(2)]
        signed += [{'id': 'draft', 'patientId': 'p', 'clinicId': 'a', 'doctorId': 'doctor-a', 'status': 'Draft'}]
        labs = [{'id': 'lab', 'patientId': 'p', 'clinicId': 'a', 'state': 'submitted'}, {'id': 'verified', 'patientId': 'p', 'clinicId': 'a', 'state': 'verified'}]
        result = metrics(patients, appts, signed, labs, [], {'uid': 'doctor-a', 'role': 'Doctor'}, 'a', now)
        self.assertEqual(result['clinicDate'], '2026-10-08')
        self.assertEqual({key: value['value'] for key, value in result['stats'].items()}, {'appointments': '1', 'consultations': '1', 'labResults': '1', 'activePatients': '1'})
        self.assertEqual(result['chartData'][-1]['patients'], 1) # Unique patients, not number of documents
        self.assertEqual(result['upNext'][0]['appointmentId'], 'a')
        self.assertEqual(result['recentPatients'][0]['id'], 'p')
        self.assertTrue(all(row['trend'] is None for row in result['stats'].values()))
        staff = metrics(patients, appts, signed, labs, [], {'uid': 'admin', 'role': 'Administrator'}, 'a', now)
        self.assertEqual(staff['stats']['activePatients']['value'], '2')
        self.assertEqual(staff['stats']['appointments']['value'], '2')
        self.assertEqual(clinic_day('2026-10-07T16:01:00Z'), '2026-10-08')
        self.assertIsNone(clinic_day('invalid'))

if __name__ == '__main__': unittest.main()

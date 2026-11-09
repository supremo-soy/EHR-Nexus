"""History read cost, date filtering and per-encounter access regression tests."""
from datetime import datetime, timezone
from unittest.mock import patch
import unittest
import test_phase1_access as fixtures


class ConsultationHistoryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.db.data['consultations'] = {
            f'c-{i:03}': {'doctorId': 'doctor-a', 'patientId': 'record-a',
                         'date': f'2026-10-{i + 1:02}', 'soap': {'subjective': 'Synthetic note'},
                         'status': 'Finalized', 'revision': 1}
            for i in range(24)
        }

    def get(self, path='/consultations/history', actor='doctor-a'):
        return self.fixture.call(actor, 'get', path)

    def test_admin_history_is_read_only_oversight_across_doctor_assignments(self):
        result=self.get(actor='admin')
        self.assertEqual(result.status_code,200,result.json)
        self.assertEqual(result.json['total'],24)
        self.assertEqual(self.fixture.call('admin','post','/consultations/',json={}).status_code,403)

    def test_list_batches_patients_without_per_note_addenda_or_orders_reads(self):
        queried = []
        original = fixtures.Query.stream
        def capture(query, *args, **kwargs):
            queried.append(query.name)
            if query.name == 'consultations':
                self.assertEqual(set(query.fields), {'patientId', 'doctorId', 'date', 'status', 'finalDiagnosis',
                                                     'finalizedAt', 'updated_at', 'created_at'})
            return original(query, *args, **kwargs)
        with patch.object(fixtures.Query, 'stream', capture), patch.object(self.db, 'get_all', wraps=self.db.get_all) as batch:
            response = self.get()
        self.assertEqual(response.status_code, 200, response.json)
        rows = response.json['consultations']
        self.assertEqual(len(rows), 10)
        self.assertEqual(response.json['total'], 24)
        self.assertTrue(response.json['hasMore'])
        self.assertEqual(rows[0]['id'], 'c-023')
        self.assertEqual(rows[0]['patient']['name'], 'Synthetic A')
        self.assertNotIn('soap', rows[0])
        self.assertNotIn('addenda', rows[0])
        self.assertEqual(queried.count('consultations'), 1)
        self.assertFalse(any('/addenda' in name or name == 'orders' for name in queried))
        batch.assert_called_once()
        self.assertEqual(len(batch.call_args.args[0]), 1)
        second = self.get('/consultations/history?page=2').json
        self.assertEqual(second['consultations'][0]['id'], 'c-013')
        self.assertFalse(set(row['id'] for row in rows) & set(row['id'] for row in second['consultations']))

    def test_mixed_dates_manila_boundary_and_inclusive_filters_before_enrichment(self):
        self.db.data['consultations']['timestamp'] = {'doctorId': 'doctor-a', 'patientId': 'record-b',
            'date': datetime(2026, 10, 24, 17, 0, tzinfo=timezone.utc)}
        self.db.data['consultations']['http-date'] = {'doctorId': 'doctor-a', 'date': 'Mon, 26 Oct 2026 00:00:00 GMT'}
        self.db.data['consultations']['undated'] = {'doctorId': 'doctor-a', 'date': 'not a date'}
        with patch.object(self.db, 'get_all', wraps=self.db.get_all) as batch:
            response = self.get('/consultations/history?startDate=2026-10-25&endDate=2026-10-25')
        self.assertEqual([row['id'] for row in response.json['consultations']], ['timestamp'])
        self.assertEqual([ref.id for ref in batch.call_args.args[0]], ['record-b'])
        self.assertEqual(self.get().json['consultations'][0]['id'], 'http-date')

    def test_visibility_and_role_limits_match_history_and_detail(self):
        self.db.data['consultations']['other'] = {'doctorId': 'doctor-b', 'patientId': 'record-b', 'date': '2026-11-01'}
        self.db.data['consultations']['unassigned'] = {'patientId': 'record-a', 'date': '2026-11-02'}
        rows = self.get().json['consultations']
        self.assertEqual(rows[0]['id'], 'unassigned')
        self.assertNotIn('other', [row['id'] for row in rows])
        self.assertEqual(self.get('/consultations/record/other').status_code, 403)
        self.assertEqual(self.get('/consultations/record/unassigned').status_code, 200)
        self.assertEqual(self.get('/consultations/record/missing').status_code, 404)
        for actor in ('patient-a', 'secretary'):
            self.assertEqual(self.get(actor=actor).status_code, 403)
            self.assertEqual(self.get('/consultations/record/c-001', actor).status_code, 403)

    def test_details_retain_soap_addenda_revision_and_strict_order_relationships(self):
        self.db.data['consultations/c-001/addenda'] = {'a': {'text': 'Synthetic addendum'}}
        self.db.data['orders'] = {
            'linked': {'consultationId': 'c-001', 'patientId': 'record-a', 'doctorId': 'doctor-a'},
            'legacy': {'patientId': 'record-a', 'date': '2026-10-02'},
            'other-encounter': {'consultationId': 'c-000', 'patientId': 'record-a', 'date': '2026-10-02'},
            'other-doctor': {'doctorId': 'doctor-b', 'patientId': 'record-a', 'date': '2026-10-02'},
            'wrong-patient': {'consultationId': 'c-001', 'patientId': 'record-b'},
            'wrong-day': {'patientId': 'record-a', 'date': '2026-10-01'},
        }
        response = self.get('/consultations/record/c-001')
        self.assertEqual(response.status_code, 200, response.json)
        row = response.json['consultation']
        self.assertEqual(row['soap']['subjective'], 'Synthetic note')
        self.assertEqual(row['addenda'][0]['text'], 'Synthetic addendum')
        self.assertEqual(row['revision'], 1)
        self.assertEqual({o['id'] for o in response.json['orders']}, {'linked', 'legacy'})

    def test_invalid_filters_pagination_and_explicit_read_cap(self):
        for params in ('startDate=bad', 'startDate=2026-10-30&endDate=2026-10-01', 'page=0', 'pageSize=51'):
            self.assertEqual(self.get('/consultations/history?' + params).status_code, 400)
        with patch.dict('os.environ', LEGACY_QUERY_LIMIT='10'):
            response = self.get()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('consultations', response.json)
        self.assertEqual(self.get('/consultations/history?page=999').json['page'], 3)

    def test_same_day_legacy_orders_are_not_attached_to_two_visits(self):
        self.db.data['consultations']['second-same-day'] = {**self.db.data['consultations']['c-001']}
        self.db.data['orders'] = {'legacy':{'patientId':'record-a','date':'2026-10-02'},
                                 'explicit':{'patientId':'record-a','consultationId':'c-001'}}
        first = self.get('/consultations/record/c-001').json
        second = self.get('/consultations/record/second-same-day').json
        self.assertEqual([row['id'] for row in first['orders']],['explicit'])
        self.assertEqual(second['orders'],[])
        self.assertTrue(first['unresolvedLegacyOrders'])
        self.assertTrue(second['unresolvedLegacyOrders'])

    def test_historical_preview_reads_frozen_document_job_without_modifying_record(self):
        self.db.data['orders'] = {'rx':{'type':'Prescription','doctorId':'doctor-a','patientId':'record-a','consultationId':'c-001'}}
        self.db.data['document_jobs'] = {'rx':{'patientId':'record-a','doctorId':'doctor-a','prescription':{'consultationId':'c-001'},
            'doctor':{'name':'Original signer','signatureUrl':'data:image/png;base64,c3ludGhldGlj','email':'private@example.test'},
            'patient':{'name':'Original patient name','age':18,'allergies':['Not copied']}}}
        result = self.get('/consultations/record/c-001')
        self.assertEqual(result.status_code,200,result.json)
        frozen = result.json['orders'][0]['prescriptionSnapshot']
        self.assertEqual(frozen['doctor']['name'],'Original signer')
        self.assertEqual(frozen['patient']['age'],18)
        self.assertNotIn('email',frozen['doctor'])
        self.assertNotIn('allergies',frozen['patient'])
        self.assertNotIn('prescriptionSnapshot',self.db.data['orders']['rx'])

    def test_only_signing_doctor_can_preview_their_updated_signature(self):
        original = 'data:image/png;base64,b3JpZ2luYWw='
        updated = 'data:image/png;base64,dXBkYXRlZA=='
        self.db.data['users']['doctor-a']['signatureUrl'] = updated
        order = {'type': 'Prescription', 'doctorId': 'doctor-a', 'patientId': 'record-a',
                 'consultationId': 'c-001', 'pdfUrl': '/api/v1/upload/original.pdf',
                 'prescriptionSnapshot': {'doctor': {'signatureUrl': original}}}
        self.db.data['orders'] = {'rx': order}
        path = '/consultations/record/c-001'
        self.assertNotIn('previewSignatureUrl', self.get(path).json['orders'][0])
        preview = self.get(path + '?signaturePreview=current').json['orders'][0]
        self.assertEqual(preview['previewSignatureUrl'], updated)
        self.assertEqual(preview['prescriptionSnapshot']['doctor']['signatureUrl'], original)
        self.assertEqual(preview['pdfUrl'], order['pdfUrl'])
        self.assertNotIn('previewSignatureUrl', self.db.data['orders']['rx'])
        self.assertEqual(self.get(path + '?signaturePreview=current', 'doctor-b').status_code, 403)
        self.db.data['users']['doctor-a']['signatureUrl'] = ''
        self.assertNotIn('previewSignatureUrl', self.get(path + '?signaturePreview=current').json['orders'][0])


if __name__ == '__main__':
    unittest.main()

from datetime import datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import base64
import unittest
import fitz
from PIL import Image
import test_phase1_access as fixture
from services.clinical_contract import CLINIC_TZ
from services.request_tracking import default_due, tracking

class RequestExtrasTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call
    def create(self, kind='Medical Certificate'):
        response = self.call('patient-a', 'post', '/requests/', json={'type': kind, 'reason': 'Synthetic', 'idempotencyKey': 'extras'})
        self.assertEqual(response.status_code, 201, response.json)
        self.key = response.json['request']['id']; self.path = '/requests/' + self.key
        return response.json['request']
    def action(self, name, actor='secretary', **fields):
        revision = self.db.data['requests'][self.key]['revision']
        return self.call(actor, 'post', self.path + '/actions', json={'action': name, 'expectedRevision': revision, **fields})
    def source(self):
        self.db.data['consultations']['signed'] = {'patientId': 'record-a', 'doctorId': 'doctor-a', 'status': 'Finalized', 'finalizedBy': 'doctor-a', 'finalizedAt': datetime.now(CLINIC_TZ), 'date': '2026-10-13', 'revision': 1, 'finalDiagnosis': 'Synthetic documented assessment', 'soap': {'plan': 'Synthetic recorded plan'}}
        stream = BytesIO(); Image.new('RGB', (30, 10), 'white').save(stream, format='PNG')
        self.db.data['users']['doctor-a'].update(name='Synthetic Doctor', prcNumber='TEST-LICENSE', signatureUrl='data:image/png;base64,' + base64.b64encode(stream.getvalue()).decode())
    def draft(self):
        self.create(); self.source(); self.assertEqual(self.action('start').status_code, 200)
        response = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1, 'sourceType': 'consultation', 'sourceId': 'signed', 'doctorId': 'doctor-a'})
        self.assertEqual(response.status_code, 200, response.json)
        return response.json['request']
    def test_preview_preserves_full_source_and_only_signs_reviewed_edits(self):
        self.create(); self.source()
        history = 'Long history. ' * 450 + 'Original ending.'
        self.db.data['consultations']['signed']['soap']['subjective'] = history
        self.action('start')
        draft = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1,
                          'sourceType': 'consultation', 'sourceId': 'signed', 'doctorId': 'doctor-a'})
        self.assertEqual(draft.status_code, 200, draft.json)
        path = self.path + '/preview-draft'
        data = {'expectedRevision': 2, 'statement': 'Reviewed.'}
        files = set(Path(self.directory.name).iterdir())
        for actor in ('secretary', 'patient-a', 'doctor-b'):
            self.assertIn(self.call(actor, 'post', path, json=data).status_code, (401, 403))
        full = self.call('doctor-a', 'post', path, json=data)
        self.assertEqual(full.status_code, 200, full.json)
        self.assertEqual(full.json['fields']['complaints'], history)
        self.assertEqual(full.json['layout'], 'overflow')
        self.assertIsNone(full.json['pdf'])
        self.assertEqual(self.call('doctor-a', 'post', self.path + '/finalize-draft',
                                   json={**data, 'signedAcknowledged': True}).status_code, 422)
        data['letterEdits'] = {'complaints': 'Short summary.', 'diagnosis': 'Edited assessment.'}
        preview = self.call('doctor-a', 'post', path, json=data)
        self.assertEqual(preview.json['layout'], 'fits')
        self.assertIn('no-store', preview.headers['Cache-Control'])
        with fitz.open(stream=base64.b64decode(preview.json['pdf']), filetype='pdf') as pdf:
            self.assertEqual(len(pdf), 1)
            self.assertIn('UNSIGNED PREVIEW', pdf[0].get_text())
            self.assertFalse(pdf[0].get_images())
        self.assertEqual(files, set(Path(self.directory.name).iterdir()))
        data.update(previewKey=preview.json['previewKey'], signedAcknowledged=True)
        final = self.path + '/finalize-draft'
        self.assertEqual(self.call('doctor-a', 'post', final, json={**data, 'statement': 'Changed.'}).status_code, 409)
        response = self.call('doctor-a', 'post', final, json=data)
        self.assertEqual(response.status_code, 200, response.json)
        with fitz.open(Path(self.directory.name) / response.json['request']['finalFileUrl'].split('/')[-1]) as pdf:
            self.assertEqual(len(pdf), 1)
            self.assertIn('Short summary.', pdf[0].get_text())
            self.assertIn('Edited assessment.', pdf[0].get_text())
            self.assertTrue(pdf[0].get_images())
        self.assertEqual(self.db.data['consultations']['signed']['soap']['subjective'], history)

    def test_blank_letter_fields_cannot_be_previewed_or_signed(self):
        self.draft()
        for changes, label in [({'statement': ' \t\n '}, 'Recommendation'),
                               ({'letterEdits': {'diagnosis': '\u00a0 '}}, 'Diagnosis')]:
            data = {'expectedRevision': 2, 'statement': 'Ready', **changes}
            preview = self.call('doctor-a', 'post', self.path + '/preview-draft', json=data)
            self.assertEqual(preview.json['layout'], 'incomplete')
            self.assertIn(label, preview.json['message'])
            self.assertIn('diagnosis', preview.json['fields'])
            self.assertNotIn('previewKey', preview.json)
            final = self.call('doctor-a', 'post', self.path + '/finalize-draft',
                              json={**data, 'signedAcknowledged': True})
            self.assertEqual(final.status_code, 400)
            self.assertEqual(final.json['message'], preview.json['message'])

    def test_referral_blank_specialty_and_reason(self):
        self.create('Referral Letter'); self.source()
        self.db.data['consultations']['signed']['soap']['subjective'] = 'Original history'
        self.action('start')
        self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1,
                  'sourceType': 'consultation', 'sourceId': 'signed', 'doctorId': 'doctor-a'})
        for changes, label in [({'referredSpecialty': '  '}, 'Referred specialty'),
                               ({'letterEdits': {'complaints': '\n '}}, 'Reason for referral')]:
            data = {'expectedRevision': 2, 'referredSpecialty': 'Example', **changes}
            preview = self.call('doctor-a', 'post', self.path + '/preview-draft', json=data)
            self.assertEqual(preview.json['layout'], 'incomplete')
            self.assertIn(label, preview.json['message'])
            final = self.call('doctor-a', 'post', self.path + '/finalize-draft',
                              json={**data, 'signedAcknowledged': True})
            self.assertEqual(final.status_code, 400)
            self.assertEqual(final.json['message'], preview.json['message'])

    def test_verified_lab_preview_and_signed_pages_match(self):
        from test_request_source_choice import verified_lab
        from copy import deepcopy
        self.create('Lab Report')
        self.source()
        lab = verified_lab()
        self.db.data['clinics'] = {'a'*64: {'name': 'Example Clinic', 'address': 'Example Street', 'phone': '09123456789'}}
        self.db.data['users']['doctor-a'].update(managedClinicIds=['a'*64], affiliations=[{'id': 'a'*64, 'name': 'Example Clinic'}])
        self.db.data['users']['secretary'].update(clinic='Example Clinic', clinicId='a'*64)
        self.db.data['patients']['record-a'].update(clinic='Example Clinic', clinicId='a'*64)
        rows = [{'name': 'Hemoglobin test%03d' % n, 'value': n, 'unit': '\u00d710\u2079/L',
                 'referenceRange': '10-30'} for n in range(65)]
        rows.append({'name': 'Urine test065', 'value': 1, 'unit': '\u00b5g', 'referenceRange': '\u2264 2'})
        rows.append({'name': 'Chemistry test066', 'value': 0, 'unit': 'mmol/L', 'referenceRange': '\u2265 1'})
        lab['biomarkers'] = deepcopy(rows)
        self.db.data['laboratory'] = {'panel': lab}
        self.action('start')
        draft = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1,
                          'sourceType': 'lab', 'sourceId': 'panel', 'doctorId': 'doctor-a'})
        self.assertEqual(draft.status_code, 200, draft.json)
        preview_path = self.path + '/preview-draft'
        data = {'expectedRevision': 2, 'statement': 'Reviewed the verified report.'}
        denied = self.call('doctor-a', 'post', preview_path, json={**data, 'letterEdits': {'value': 9}})
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(self.call('secretary', 'post', preview_path, json=data).status_code, 403)
        preview = self.call('doctor-a', 'post', preview_path, json=data)
        self.assertEqual(preview.status_code, 200, preview.json.get('message'))
        self.assertEqual(preview.json['layout'], 'multiple')
        self.assertGreater(preview.json['pageCount'], 1)
        self.assertEqual(preview.json['fields'], {})
        data.update(previewKey=preview.json['previewKey'], signedAcknowledged=True)
        final = self.path + '/finalize-draft'
        self.assertEqual(self.call('doctor-a', 'post', final, json={**data, 'statement': 'Changed'}).status_code, 409)
        response = self.call('doctor-a', 'post', final, json=data)
        self.assertEqual(response.status_code, 200, response.json)
        signed = Path(self.directory.name) / response.json['request']['finalFileUrl'].split('/')[-1]
        for is_signed, raw in [(False, base64.b64decode(preview.json['pdf'])), (True, signed.read_bytes())]:
            with fitz.open(stream=raw, filetype='pdf') as pdf:
                self.assertEqual(len(pdf), preview.json['pageCount'])
                content = ''
                for n, page in enumerate(pdf, 1):
                    words = page.get_text()
                    content += words
                    self.assertIn('Page %d of %d' % (n, len(pdf)), words)
                    self.assertIn('Date of test:', words)
                    self.assertIn('Example Clinic', words)
                    self.assertIn('Example Street', words)
                    self.assertIn('09123456789', words)
                    self.assertIn('Synthetic A', words)
                    self.assertIn('Synthetic Doctor', words)
                    self.assertIn("Physician's Signature", words)
                    self.assertEqual(bool(page.get_images()), is_signed)
                    self.assertEqual('UNSIGNED PREVIEW' in words, not is_signed)
                    if 'test0' in words:
                        self.assertIn('Reference range', words)
                    for block in page.get_text('blocks'):
                        self.assertTrue(page.rect.contains(fitz.Rect(block[:4])))
                for number in range(len(rows)):
                    self.assertEqual(content.count('test%03d' % number), 1)
                for expected in ('\u00d710\u2079/L', '\u00b5g', '\u2264 2', '\u2265 1', '\nH\n', '\nL\n', data['statement']):
                    self.assertIn(expected, content)
        self.assertEqual(lab['biomarkers'], rows)

    def test_notifications_are_scoped_atomic_and_replays_do_not_duplicate(self):
        self.create()
        first_count = len(self.db.data['notifications'])
        self.assertGreater(first_count, 0)
        self.assertTrue(self.call('patient-a', 'get', '/notifications').json)
        self.assertEqual(self.call('patient-b', 'get', '/notifications').json, [])
        self.call('patient-a', 'post', '/requests/', json={'type': 'Medical Certificate', 'reason': 'Synthetic', 'idempotencyKey': 'extras'})
        self.assertEqual(len(self.db.data['notifications']), first_count)
        self.assertEqual(self.call('patient-a', 'put', '/notifications/read-all').status_code, 200)
        self.assertTrue(all(row['read'] for row in self.call('patient-a', 'get', '/notifications').json))
        before = len(self.db.data['notifications'])
        self.assertEqual(self.action('decline').status_code, 400)
        self.assertEqual(len(self.db.data['notifications']), before)
        self.assertEqual(self.action('decline', reason='Synthetic decline').status_code, 200)
        self.assertGreater(len(self.db.data['notifications']), before)
    def test_deadlines_use_weekdays_and_tracking_preserves_unknown_legacy_times(self):
        self.assertEqual(default_due(datetime(2026, 10, 9, 10, tzinfo=CLINIC_TZ)), '2026-10-14')
        self.assertEqual(tracking({'status': 'Released'}, datetime(2026, 10, 13, tzinfo=CLINIC_TZ))['turnaroundHours'], None)
        result = tracking({'status': 'Processing', 'created_at': '2026-10-10T12:00:00+08:00', 'dueDate': '2026-10-12'}, datetime(2026, 10, 13, 12, tzinfo=CLINIC_TZ))
        self.assertTrue(result['overdue']); self.assertEqual(result['elapsedHours'], 72)
        self.create()
        self.assertEqual(self.action('due', dueDate='2026-12-01').status_code, 400)
        self.assertEqual(self.action('due', 'doctor-a', dueDate='2026-12-01', reason='Synthetic extension').status_code, 403)
        response = self.action('due', dueDate='2026-12-01', reason='Synthetic extension')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['request']['history'][-1]['event'], 'Target date changed')
    def test_generated_draft_and_signed_final_are_bound_to_record_and_profile(self):
        row = self.draft()
        self.assertEqual(row['status'], 'Awaiting Doctor Approval')
        self.assertTrue(row['draftSource']['fingerprint'])
        self.assertEqual(self.call('patient-a', 'get', row['draftFileUrl'].replace('/api/v1', '')).status_code, 403)
        response = self.call('doctor-a', 'post', self.path + '/finalize-draft', json={'expectedRevision': 2, 'statement': 'Synthetic clinician-confirmed statement.', 'signedAcknowledged': True})
        self.assertEqual(response.status_code, 200, response.json)
        final = response.json['request']
        self.assertEqual(final['status'], 'Approved')
        self.assertEqual(final['approval']['clinicianStatement'], 'Synthetic clinician-confirmed statement.')
        name = final['finalFileUrl'].split('/')[-1]
        self.assertTrue((Path(self.directory.name) / name).read_bytes().startswith(b'%PDF'))
        self.assertNotIn(self.key, name)
        self.assertEqual(self.action('release').status_code, 200)
        patient = self.call('patient-a', 'get', '/requests/').json[0]
        self.assertEqual(patient['fileUrl'], final['finalFileUrl'])
        self.assertNotIn('draftSource', patient)
        self.assertGreater(len(self.db.data['notifications']), 3)
    def test_wrong_patient_unfinalized_or_changed_sources_are_rejected(self):
        self.create(); self.source(); self.action('start')
        self.db.data['consultations']['signed']['status'] = 'Draft'
        payload = {'expectedRevision': 1, 'sourceType': 'consultation', 'sourceId': 'signed', 'doctorId': 'doctor-a'}
        self.assertEqual(self.call('secretary', 'post', self.path + '/draft', json=payload).status_code, 400)
        self.db.data['consultations']['signed'].update(status='Finalized', patientId='record-b')
        self.assertEqual(self.call('secretary', 'post', self.path + '/draft', json=payload).status_code, 403)
        self.db.data['consultations']['signed']['patientId'] = 'record-a'
        self.assertEqual(self.call('secretary', 'post', self.path + '/draft', json=payload).status_code, 200)
        self.db.data['consultations']['signed']['finalDiagnosis'] = 'Synthetic amended record'
        response = self.call('doctor-a', 'post', self.path + '/finalize-draft', json={'expectedRevision': 2, 'statement': 'Reviewed', 'signedAcknowledged': True})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.db.data['requests'][self.key]['status'], 'Awaiting Doctor Approval')
    def test_generation_failure_does_not_change_request_or_enqueue_notifications(self):
        self.create(); self.source(); self.action('start')
        count = len(self.db.data['notifications'])
        with patch('services.request_drafts.render_pdf', side_effect=RuntimeError('Synthetic render outage')):
            response = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1, 'sourceType': 'consultation', 'sourceId': 'signed', 'doctorId': 'doctor-a'})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.db.data['requests'][self.key]['status'], 'Processing')
        self.assertEqual(len(self.db.data['notifications']), count)
    def test_verified_lab_copy_uses_only_reviewed_patient_observations(self):
        self.create('Lab Report'); self.action('start')
        self.db.data['laboratory'] = {'verified': {'patientId': 'record-a', 'state': 'verified', 'reviewedBy': 'doctor-a', 'reviewedAt': datetime.now(CLINIC_TZ), 'date': '2026-10-13', 'biomarkers': [{'name': 'Synthetic observation', 'value': 4, 'unit': 'mg/L', 'referenceRange': '1-5'}]}}
        response = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1, 'sourceType': 'lab', 'sourceId': 'verified', 'doctorId': 'doctor-a'})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['request']['status'], 'Awaiting Doctor Approval')
        self.assertEqual(self.action('release').status_code, 409)

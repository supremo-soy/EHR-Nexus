import unittest
import test_phase1_access as fixtures


class PatientDocumentTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.db.data['uploaded_files'] = {}
        self.db.data['orders'] = {'imaging-a': {'patientId': 'record-a', 'type': 'Imaging', 'status': 'pending'},
                                  'lab-a': {'patientId': 'record-a', 'type': 'Laboratory Request', 'status': 'pending'},
                                  'lab-b': {'patientId': 'record-b', 'type': 'Laboratory Request', 'status': 'pending'}}

    def call(self, actor, method, path, **kwargs):
        return self.fixture.call(actor, method, path, **kwargs)

    def upload(self, name='report.pdf', owner='patient-a'):
        self.db.data['uploaded_files'][name] = {'ownerId': owner, 'originalFilename': name, 'state': 'unattached'}
        return {'filename': name, 'fileUrl': '/api/v1/upload/' + name, 'documentCategory': 'laboratory'}

    def submit(self, body=None, actor='patient-a'):
        return self.call(actor, 'post', '/laboratory/submissions', json=self.upload() if body is None else body)

    def action(self, key, action, revision=1, actor='doctor-a', reason=''):
        return self.call(actor, 'post', f'/laboratory/{key}/document-review',
                         json={'action': action, 'expectedRevision': revision, 'reason': reason})

    def test_standalone_identity_and_idempotency(self):
        body = self.upload()
        response = self.submit(body)
        self.assertEqual(response.status_code, 201, response.json)
        row = response.json['lab']
        self.assertEqual(row['patientId'], 'record-a')
        self.assertEqual(row['processingState'], 'queued')
        self.assertEqual(row['documentReviewState'], 'awaiting-review')
        self.assertEqual(row['observationVerificationState'], 'unverified')
        self.assertEqual(self.submit(body).json['lab']['id'], row['id'])
        self.assertEqual(len(self.db.data['laboratory']), 1)

    def test_patient_cannot_control_identity_or_clinical_fields(self):
        for extra in ({'patientId': 'record-b'}, {'biomarkers': []}, {'state': 'verified'},
                      {'processingState': 'extracted'}, {'ocrProvenance': {}}, {'consultationId': 'b'}):
            self.assertIn(self.submit({**self.upload(), **extra}).status_code, (400, 403))
        self.assertFalse(self.db.data.get('laboratory'))

    def test_unlinked_patient_blocked(self):
        self.assertEqual(self.submit(self.upload(owner='patient-b'), 'patient-b').status_code, 403)

    def test_order_link_and_cross_patient_order(self):
        self.assertEqual(self.submit({**self.upload(), 'orderId': 'lab-b'}).status_code, 403)
        response = self.submit({**self.upload(), 'orderId': 'lab-a'})
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(self.db.data['orders']['lab-a']['resultId'], response.json['lab']['id'])

    def test_secretaries_do_not_upload_and_cannot_review(self):
        # Doctors and patients upload documents; the front desk only checks intake.
        response = self.submit({**self.upload(owner='secretary'), 'patientId': 'record-a'}, 'secretary')
        self.assertEqual(response.status_code, 403, response.json)
        key = self.submit({**self.upload(), 'orderId': 'lab-a'}).json['lab']['id']
        self.assertEqual(self.call('secretary', 'post', f'/laboratory/{key}/review',
                                  json={'expectedRevision': 1, 'state': 'verified'}).status_code, 403)
        self.assertEqual(self.action(key, 'reviewed', actor='secretary').status_code, 403)
        self.assertEqual(self.action(key, 'reviewed', actor='patient-a').status_code, 403)

    def test_an_imaging_report_completes_its_imaging_order_when_reviewed(self):
        lab_report = self.submit({**self.upload(), 'orderId': 'imaging-a'})
        self.assertEqual(lab_report.status_code, 400)  # an imaging order takes an imaging report, not a lab report
        response = self.submit({**self.upload(), 'orderId': 'imaging-a', 'documentCategory': 'imaging'})
        self.assertEqual(response.status_code, 201, response.json)
        key = response.json['lab']['id']
        self.assertEqual(self.db.data['laboratory'][key]['processingState'], 'not-applicable')  # no lab reader for images
        self.assertEqual(self.action(key, 'reviewed').status_code, 200)
        self.assertEqual(self.db.data['orders']['imaging-a']['status'], 'completed')

    def test_only_the_doctor_reopens_a_completed_imaging_order(self):
        key = self.submit({**self.upload(), 'orderId': 'imaging-a', 'documentCategory': 'imaging'}).json['lab']['id']
        self.assertEqual(self.action(key, 'reviewed').status_code, 200)
        self.assertEqual(self.action(key, 'replacement-requested', revision=2, actor='secretary', reason='Blurred').status_code, 200)
        self.assertEqual(self.db.data['orders']['imaging-a']['status'], 'completed')  # the doctor's sign-off stays

    def test_an_order_whose_patient_is_gone_does_not_block_the_review(self):
        key = self.submit({**self.upload(), 'orderId': 'imaging-a', 'documentCategory': 'imaging'}).json['lab']['id']
        self.db.data['orders']['imaging-a']['patientId'] = 'missing-record'
        self.assertEqual(self.action(key, 'reviewed').status_code, 200)
        self.assertNotEqual(self.db.data['orders']['imaging-a']['status'], 'completed')

    def test_a_requested_replacement_can_be_uploaded_after_the_order_was_completed(self):
        key = self.submit({**self.upload(), 'orderId': 'imaging-a', 'documentCategory': 'imaging'}).json['lab']['id']
        self.assertEqual(self.action(key, 'reviewed').status_code, 200)
        self.assertEqual(self.action(key, 'replacement-requested', revision=2, actor='secretary', reason='Blurred').status_code, 200)
        self.assertEqual(self.db.data['orders']['imaging-a']['status'], 'completed')
        replacement = self.submit({**self.upload(name='replacement.pdf'), 'orderId': 'imaging-a', 'documentCategory': 'imaging',
                                   'replacesId': key, 'expectedReplacementRevision': 3})
        self.assertEqual(replacement.status_code, 201, replacement.json)
        self.assertEqual(self.db.data['orders']['imaging-a']['status'], 'submitted')  # the doctor reviews the new file

    def test_a_replacement_request_reopens_a_completed_imaging_order(self):
        key = self.submit({**self.upload(), 'orderId': 'imaging-a', 'documentCategory': 'imaging'}).json['lab']['id']
        self.assertEqual(self.action(key, 'reviewed').status_code, 200)
        self.assertEqual(self.db.data['orders']['imaging-a']['status'], 'completed')
        self.assertEqual(self.action(key, 'replacement-requested', revision=2, reason='Blurred film').status_code, 200)
        self.assertEqual(self.db.data['orders']['imaging-a']['status'], 'submitted')

    def test_reviewing_a_report_no_longer_linked_to_its_order_leaves_the_order_alone(self):
        key = self.submit({**self.upload(), 'orderId': 'imaging-a', 'documentCategory': 'imaging'}).json['lab']['id']
        self.db.data['orders']['imaging-a']['resultId'] = 'another-report'
        self.assertEqual(self.action(key, 'reviewed').status_code, 200)
        self.assertEqual(self.db.data['orders']['imaging-a']['status'], 'submitted')

    def test_document_review_does_not_verify_or_complete_order(self):
        key = self.submit({**self.upload(), 'orderId': 'lab-a'}).json['lab']['id']
        response = self.action(key, 'reviewed')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['lab']['state'], 'submitted')
        self.assertEqual(response.json['lab']['observationVerificationState'], 'unverified')
        self.assertEqual(self.db.data['orders']['lab-a']['status'], 'submitted')

    def test_replacement_retains_original_updates_order_and_retries(self):
        key = self.submit({**self.upload(), 'orderId': 'lab-a'}).json['lab']['id']
        self.assertEqual(self.action(key, 'replacement-requested', actor='secretary', reason='Clearer photo needed').status_code, 200)
        body = {**self.upload('new.pdf'), 'orderId': 'lab-a', 'replacesId': key, 'expectedReplacementRevision': 2}
        response = self.submit(body)
        self.assertEqual(response.status_code, 201, response.json)
        new = response.json['lab']
        self.assertEqual(new['replacesId'], key)
        self.assertEqual(self.db.data['laboratory'][key]['replacedBy'], new['id'])
        self.assertEqual(self.db.data['orders']['lab-a']['resultId'], new['id'])
        self.assertEqual(len(self.db.data['laboratory']), 2)
        self.assertEqual(self.submit(body).json['lab']['id'], new['id'])

    def test_replacement_requires_request_revision_and_same_patient(self):
        key = self.submit().json['lab']['id']
        body = {**self.upload('new.pdf'), 'replacesId': key, 'expectedReplacementRevision': 1}
        self.assertEqual(self.submit(body).status_code, 409)
        self.action(key, 'replacement-requested', reason='Unreadable')
        self.assertEqual(self.submit(body).status_code, 409)
        self.db.data['laboratory'][key]['patientId'] = 'record-b'
        self.assertEqual(self.submit({**body, 'expectedReplacementRevision': 2}).status_code, 403)

    def test_draft_values_hidden_but_original_available(self):
        key = self.submit().json['lab']['id']
        self.db.data['laboratory'][key].update(biomarkers=[{'name': 'Draft', 'value': 99}],
                                               ocrProvenance={'text': 'draft'}, state='extracted')
        row = self.call('patient-a', 'get', f'/laboratory/{key}').json['lab']
        self.assertEqual(row['biomarkers'], [])
        self.assertNotIn('ocrProvenance', row)
        self.assertTrue(row['fileUrl'])
        self.assertEqual(self.call('patient-b', 'get', f'/laboratory/{key}').status_code, 403)
        self.assertEqual(len(self.call('doctor-a', 'get', f'/laboratory/{key}').json['lab']['biomarkers']), 1)

    def test_revision_reason_and_upload_ownership(self):
        self.assertEqual(self.submit(self.upload(owner='patient-b')).status_code, 403)
        key = self.submit().json['lab']['id']
        self.assertEqual(self.action(key, 'reviewed', revision=0).status_code, 409)
        self.assertEqual(self.action(key, 'reviewed', revision=True).status_code, 409)
        self.assertEqual(self.action(key, 'replacement-requested').status_code, 400)

    def test_invalid_category_date_and_file_type(self):
        for body in ({**self.upload(), 'documentCategory': 'wrong'}, {**self.upload(), 'reportedAt': 'bad'},
                     self.upload('unsupported.docx')):
            self.assertEqual(self.submit(body).status_code, 400)

    def test_existing_status_is_preserved_and_invalid_versions_are_blocked(self):
        key = self.submit().json['lab']['id']
        self.db.data['laboratory'][key]['revision'] = None
        self.assertEqual(self.action(key, 'reviewed', revision=0).status_code, 200)
        self.db.data['laboratory'][key]['revision'] = True
        self.assertEqual(self.action(key, 'reviewed', revision=1).status_code, 409)
        self.db.data['laboratory'][key].update(state='verified', revision=2, biomarkers=[{'name': 'Verified', 'value': 8}])
        row = self.call('patient-a', 'get', f'/laboratory/{key}').json['lab']
        self.assertEqual(row['state'], 'verified')
        self.assertEqual(self.action(key, 'replacement-requested', revision=2, reason='New file').status_code, 409)

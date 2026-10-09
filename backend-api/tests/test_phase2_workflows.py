"""Endpoint regressions with synthetic records. Concurrency uses the real emulator."""
import unittest
from unittest.mock import patch
from datetime import date
import test_phase1_access as access
from services.clinical_contract import age_at, patient_input, patient_view, ClinicalError
from services.ai.risk_scores import calculate_news2_score, calculate_qsofa_score, calculate_ascvd_risk

class Phase2WorkflowTests(unittest.TestCase):
    call = access.Phase1AccessTests.call
    def setUp(self):
        access.Phase1AccessTests.setUp(self)
        self.db.data['appointments']['a'].update(doctorId='doctor-a', date='2026-11-02')
        self.soap = {k: 'Synthetic completed section' for k in ('subjective', 'objective', 'assessment', 'plan')}
        self.command = {'patientId': 'record-a', 'appointmentId': 'a', 'idempotencyKey': 'synthetic-command',
                        'soap': self.soap, 'finalDiagnosis': 'Synthetic diagnosis',
                        'medications': [{'name': 'Synthetic medication', 'dosage': '1 mg', 'frequency': 'daily', 'duration': '1 day'}],
                        'labs': [{'name': 'Synthetic panel'}]}
        review = self.call('doctor-a', 'post', '/ai/medication-check', json={'patientId': 'record-a', 'new_medications': self.command['medications']}).json
        self.command['medicationReview'] = {'fingerprint': review['fingerprint'], 'coverageAcknowledged': True,
            'unknownAllergiesAcknowledged': True, 'overrideConflictIds': [], 'reason': 'Synthetic regimen reviewed for this test'}


    def test_patient_fields_roundtrip_and_unknowns(self):
        payload = {'f_name': 'Synthetic', 'l_name': 'Test', 'dob': '2000-10-09', 'gender': 'other',
                   'email': 'synthetic@example.test', 'address': 'Synthetic street', 'insuranceProvider': 'Test',
                   'policyNumber': 'TEST-1', 'allergies': ['Synthetic allergy'], 'activeProblems': ['Test problem']}
        response = self.call('secretary', 'post', '/patients/', json=payload)
        self.assertEqual(response.status_code, 201, response.json)
        pid = response.json['patient']['id']
        loaded = self.call('secretary', 'get', f'/patients/{pid}').json
        for field, value in payload.items():
            self.assertEqual(loaded[field], value)
        self.assertEqual(loaded['age'], age_at('2000-10-09'))
        self.assertEqual(age_at('2000-10-09', date(2026, 10, 8)), 25)
        self.assertEqual(age_at('2000-10-09', date(2026, 10, 9)), 26)
        self.assertEqual(self.call('secretary', 'put', f'/patients/{pid}', json={'contactNumber': '123', 'chronicDiseases': ['Test chronic']}).status_code, 200)
        self.assertEqual(self.db.data['patients'][pid]['chronicConditions'], ['Test chronic'])
        self.assertEqual(self.db.data['patients'][pid]['contactNumber'], '123')

    def test_patient_rejects_unsupported_invalid_and_future_values(self):
        for values in ({'uid': 'spoof'}, {'dob': '2099-01-01'}, {'dob': '1800-01-01'}, {'age': '30'}, {'activeProblems': [1]}, {'gender': 1}):
            self.assertEqual(self.call('secretary', 'put', '/patients/record-a', json=values).status_code, 400)
        self.assertEqual(self.call('patient-a', 'get', '/patients/record-a').json['age'], None)
        self.assertNotIn('age', self.db.data['patients']['record-a'])
        for dob in ('2099-01-01', '1800-01-01'):
            legacy = patient_view({'dob': dob}, 'legacy', date(2026, 10, 8))
            self.assertIsNone(legacy['age'])
            self.assertEqual(legacy['ageProvenance'], 'invalid-dob')

    def test_profile_uses_protected_canonical_link(self):
        response = self.call('patient-a', 'post', '/profile', json={'birthdate': '2000-01-01', 'mobileNumber': '456'})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['patients']['record-a']['dob'], '2000-01-01')
        self.assertNotIn('patient-a', self.db.data['patients'])
        before = self.db.data['users']['patient-a'].copy()
        self.assertEqual(self.call('patient-a', 'post', '/profile', json={'birthdate': 'invalid'}).status_code, 400)
        self.assertEqual(self.db.data['users']['patient-a'], before)

    def test_general_writes_cannot_finalize_and_drafts_have_no_completion_effects(self):
        response = self.call('doctor-a', 'post', '/consultations/', json={**self.command, 'status': 'Finalized'})
        self.assertEqual(response.status_code, 400)
        response = self.call('doctor-a', 'post', '/consultations/', json={'patientId': 'record-a', 'appointmentId': 'a', 'soap': self.soap})
        self.assertEqual(response.status_code, 201, response.json)
        row = response.json['consultation']
        self.assertEqual(self.db.data['appointments']['a']['status'], 'pending')
        self.assertNotIn('lastVisit', self.db.data['patients']['record-a'])
        self.assertEqual(self.call('doctor-a', 'put', f"/consultations/{row['id']}", json={'status': 'Finalized', 'expectedRevision': 1}).status_code, 400)
        self.assertEqual(self.call('doctor-a', 'put', f"/consultations/{row['id']}", json={'soap': self.soap, 'expectedRevision': 0}).status_code, 409)

    def test_completion_is_atomic_repeatable_and_signed_content_immutable(self):
        response = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(response.status_code, 200, response.json)
        outcome = response.json['completion']
        self.assertEqual(self.db.data['appointments']['a']['status'], 'completed')
        self.assertEqual(len(self.db.data['orders']), 2)
        self.assertEqual(len(self.db.data['medications']), 1)
        self.assertEqual(len(self.db.data['document_jobs']), 1)
        row = self.db.data['consultations'][outcome['consultationId']]
        self.assertEqual(row['finalizedBy'], 'doctor-a')
        self.assertIsNone(row['encounterAge'])
        repeated = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(repeated.json['completion'], outcome)
        self.assertEqual(len(self.db.data['orders']), 2)
        self.assertEqual(self.call('doctor-a', 'post', '/consultations/complete', json={**self.command, 'finalDiagnosis': 'Changed'}).status_code, 409)
        self.assertEqual(self.call('doctor-a', 'put', f"/consultations/{row['completion']['consultationId']}", json={'soap': self.soap, 'expectedRevision': row['revision']}).status_code, 409)

    def test_incomplete_or_cross_encounter_signing_leaves_no_partial_records(self):
        for change in ({'soap': {**self.soap, 'plan': '<p>&nbsp;</p>'}}, {'appointmentId': 'missing'}, {'labs': [{'name': ''}]}):
            response = self.call('doctor-a', 'post', '/consultations/complete', json={**self.command, **change})
            self.assertIn(response.status_code, (400, 409), response.json)
            self.assertNotIn('orders', self.db.data)
            self.assertNotIn('encounter_commands', self.db.data)
            self.assertEqual(self.db.data['appointments']['a']['status'], 'pending')
        self.assertEqual(self.call('doctor-b', 'post', '/consultations/complete', json=self.command).status_code, 409)

    def test_followup_collision_aborts_entire_completion(self):
        self.db.data['appointments']['busy'] = {'patientId': 'record-b', 'doctorId': 'doctor-a', 'date': '2026-11-03', 'time': '9:00 AM', 'status': 'approved'}
        response = self.call('doctor-a', 'post', '/consultations/complete', json={**self.command, 'followUp': {'date': '2026-11-03', 'time': '09:15'}})
        self.assertEqual(response.status_code, 409, response.json)
        self.assertNotIn('orders', self.db.data)
        self.assertEqual(self.db.data['appointments']['a']['status'], 'pending')

    def test_addenda_are_separate_and_retryable(self):
        outcome = self.call('doctor-a', 'post', '/consultations/complete', json=self.command).json['completion']
        pid = outcome['consultationId']
        content = {'text': 'Synthetic correction', 'idempotencyKey': 'addendum-1'}
        self.assertEqual(self.call('doctor-a', 'post', f'/consultations/{pid}/addenda', json=content).status_code, 201)
        self.assertEqual(self.call('doctor-a', 'post', f'/consultations/{pid}/addenda', json=content).status_code, 201)
        self.assertEqual(len(self.db.data[f'consultations/{pid}/addenda']), 1)
        self.assertEqual(self.db.data['consultations'][pid]['soap'], self.soap)
        self.assertEqual(self.call('doctor-b', 'post', f'/consultations/{pid}/addenda', json=content).status_code, 403)

    def test_booking_normalizes_overlap_cancel_reschedule_and_blocks(self):
        row = {'patientId': 'record-a', 'patientName': 'Spoofed', 'doctorId': 'doctor-a', 'date': '2026-11-03', 'time': '9:00 AM', 'durationMinutes': 60, 'type': 'Consultation'}
        response = self.call('patient-a', 'post', '/appointments/', json=row)
        self.assertEqual(response.status_code, 201, response.json)
        appt = response.json['appointment']
        self.assertEqual(appt['time'], '09:00')
        self.assertEqual(appt['patientName'], 'Synthetic A')
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json={**row, 'time': '09:30'}).status_code, 409)
        self.assertEqual(self.call('patient-a', 'put', f"/appointments/{appt['id']}", json={'status': 'cancelled'}).status_code, 200)
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=row).status_code, 201)
        self.db.data['users']['doctor-a']['availability'] = {'blockedDates': ['2026-11-04']}
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json={**row, 'date': '2026-11-04'}).status_code, 409)
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json={**row, 'time': '18:00'}).status_code, 409)

    def test_patient_portal_request_preserves_reason_and_reschedule_returns_to_pending(self):
        payload = {'patientId': 'record-a', 'patientName': 'Synthetic A',
                   'patientEmail': 'synthetic@example.test', 'doctorId': 'doctor-a',
                   'doctor': 'Demo clinician', 'date': '2026-11-03', 'time': '9:00 AM',
                   'type': 'Online', 'reason': 'Synthetic follow-up reason', 'status': 'pending'}
        response = self.call('patient-a', 'post', '/appointments/', json=payload)
        self.assertEqual(response.status_code, 201, response.json)
        appointment = response.json['appointment']
        self.assertEqual(appointment['reason'], payload['reason'])
        self.assertEqual(appointment['patientId'], 'record-a')
        self.db.data['appointments'][appointment['id']]['status'] = 'confirmed'
        response = self.call('patient-a', 'put', f"/appointments/{appointment['id']}",
                             json={'date': '2026-11-05', 'time': '10:00 AM', 'expectedRevision': 1})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['appointment']['status'], 'pending')
        self.assertEqual(response.json['appointment']['revision'], 2)
        self.assertEqual(response.json['appointment']['reason'], payload['reason'])

    def test_booking_rejects_display_metadata_and_patient_status_changes(self):
        payload = {'patientId': 'record-a', 'doctorId': 'doctor-a',
                   'date': '2026-11-03', 'time': '9:00 AM', 'clinic': 'Demo', 'specialty': 'Demo'}
        response = self.call('patient-a', 'post', '/appointments/', json=payload)
        self.assertEqual(response.status_code, 400, response.json)
        self.assertIn('Unsupported fields: clinic, specialty', response.json['message'])
        response = self.call('patient-a', 'put', '/appointments/a', json={'status': 'pending'})
        self.assertEqual(response.status_code, 403, response.json)

    def test_lab_link_and_review_preserve_units_provenance_and_notes(self):
        self.db.data['orders'] = {'lab': {'patientId': 'record-a', 'type': 'Laboratory Request', 'status': 'pending'}}
        self.db.data['uploaded_files'] = {'synthetic.pdf': {'ownerId': 'patient-a', 'ownerRole': 'Patient'}}
        payload = {'fileUrl': '/api/v1/upload/synthetic.pdf', 'notes': 'Synthetic note'}
        response = self.call('patient-a', 'post', '/orders/lab/results', json=payload)
        self.assertEqual(response.status_code, 201, response.json)
        result = response.json['lab']
        self.assertEqual(result['state'], 'submitted')
        self.assertEqual(self.db.data['orders']['lab']['resultNotes'], 'Synthetic note')
        self.assertEqual(self.db.data['uploaded_files']['synthetic.pdf']['patientId'], 'record-a')
        self.assertEqual(self.call('patient-b', 'post', '/orders/lab/results', json=payload).status_code, 403)
        bm = {'name': 'Synthetic value', 'value': 4.5, 'unit': 'mmol/L', 'referenceRange': '3–6', 'status': 'Normal'}
        review = {'expectedRevision': 1, 'state': 'extracted', 'biomarkers': [bm], 'ocrProvenance': {'engine': 'synthetic', 'version': 'test'}}
        self.assertEqual(self.call('patient-a', 'post', f"/laboratory/{result['id']}/review", json=review).status_code, 403)
        self.assertEqual(self.call('hcw', 'post', f"/laboratory/{result['id']}/review", json=review).status_code, 200)
        self.assertEqual(self.call('doctor-a', 'post', f"/laboratory/{result['id']}/review", json={'expectedRevision': 2}).status_code, 200)
        loaded = self.call('patient-a', 'get', '/laboratory').json[0]
        self.assertEqual(loaded['biomarkers'][0]['unit'], 'mmol/L')
        self.assertEqual(loaded['biomarkers'][0]['referenceRange'], '3–6')
        self.assertEqual(loaded['state'], 'verified')
        self.assertEqual(self.db.data['orders']['lab']['status'], 'completed')
        self.assertEqual(self.call('hcw', 'post', f"/laboratory/{result['id']}/review", json={'expectedRevision': 3}).status_code, 409)

    def test_identity_links_and_merge_preserve_history_access(self):
        self.assertEqual(self.call('patient-a', 'post', '/patients/record-b/identity-link', json={'accountId': 'patient-a'}).status_code, 403)
        self.assertEqual(self.call('admin', 'post', '/patients/record-b/identity-link', json={'accountId': 'patient-a'}).status_code, 409)
        response = self.call('admin', 'post', '/patients/record-a/merge/record-b', json={'reason': 'Synthetic reviewed duplicate', 'reviewedPatient': {'contactNumber': '789'}})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['users']['patient-a']['patientId'], 'record-b')
        self.assertEqual(self.db.data['consultations']['a']['patientId'], 'record-a')
        self.assertEqual(len(self.call('patient-a', 'get', '/consultations/record-b').json), 2)
        self.assertEqual(self.call('patient-b', 'get', '/patients/record-b').status_code, 403)

    def test_missing_inputs_never_produce_patient_estimates(self):
        self.assertIsNone(calculate_news2_score({})['score'])
        self.assertIsNone(calculate_qsofa_score({})['score'])
        self.assertIsNone(calculate_ascvd_risk(None, None, None, None, None)[0])
        self.assertIsNone(calculate_ascvd_risk(50, 'male', 120, 200, 50)[0])
        with self.assertRaises(ClinicalError):
            patient_input({'dob': 'invalid'})
        with self.assertRaises(ClinicalError):
            patient_input({'allergyStatus': 'none-known'}, {'allergies': ['Synthetic allergy']})
        self.assertIsNone(patient_input({'dob': None}, {'dob': '2000-01-01', 'age': 26})['age'])

    def test_pdf_failure_is_retryable_without_duplicating_clinical_records(self):
        result = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        order_id = result.json['completion']['orderIds'][0]
        with patch('routes.pdf_generator.generate_prescription_pdf', side_effect=RuntimeError('Synthetic document failure')):
            failed = self.call('doctor-a', 'post', f'/orders/{order_id}/document')
        self.assertEqual(failed.status_code, 503, failed.json)
        self.assertEqual(self.db.data['orders'][order_id]['documentStatus'], 'failed')
        self.assertEqual(self.db.data['appointments']['a']['status'], 'completed')
        with patch('routes.pdf_generator.generate_prescription_pdf', return_value='ignored') as generator:
            success = self.call('doctor-a', 'post', f'/orders/{order_id}/document')
            retry = self.call('doctor-a', 'post', f'/orders/{order_id}/document')
        self.assertEqual(success.status_code, 200, success.json)
        self.assertEqual(success.json, retry.json)
        self.assertEqual(generator.call_count, 1)
        self.assertEqual(len(self.db.data['orders']), 2)
        self.assertEqual(self.call('doctor-b', 'post', f'/orders/{order_id}/document').status_code, 403)

    def test_orphan_cleanup_refuses_linked_uploads(self):
        self.db.data['uploaded_files'] = {'one.pdf': {'ownerId': 'patient-a', 'state': 'unattached'},
                                         'linked.pdf': {'ownerId': 'patient-a', 'state': 'linked', 'resultId': 'lab'}}
        self.assertEqual(self.call('patient-b', 'delete', '/upload/one.pdf').status_code, 403)
        self.assertEqual(self.call('patient-a', 'delete', '/upload/linked.pdf').status_code, 409)
        self.assertEqual(self.call('patient-a', 'delete', '/upload/one.pdf').status_code, 200)
        self.assertNotIn('one.pdf', self.db.data['uploaded_files'])

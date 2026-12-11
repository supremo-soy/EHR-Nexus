"""Endpoint regressions with synthetic records. Concurrency uses the real emulator."""
import unittest
import copy
from unittest.mock import patch
from datetime import date
import test_phase1_access as access
from services.clinical_contract import age_at, patient_input, patient_view, ClinicalError
from services.ai.risk_scores import calculate_news2_score, calculate_qsofa_score, calculate_ascvd_risk

class Phase2WorkflowTests(unittest.TestCase):
    call = access.Phase1AccessTests.call
    quoted_booking = access.Phase1AccessTests.quoted_booking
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
        payload = {'f_name': 'Synthetic', 'l_name': 'Test', 'dob': '2000-10-09', 'gender': 'other', 'contactNumber': '0917 000 0002',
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
        self.assertEqual(self.call('secretary', 'put', f'/patients/{pid}', json={'chronicDiseases': ['Test chronic'], 'expectedVersion': loaded['version']}).status_code, 403)
        self.assertEqual(self.call('doctor-a', 'put', f'/patients/{pid}', json={'contactNumber': '0917 000 0123', 'chronicDiseases': ['Test chronic'], 'expectedVersion': loaded['version']}).status_code, 200)
        self.assertEqual(self.db.data['patients'][pid]['chronicConditions'], ['Test chronic'])
        self.assertEqual(self.db.data['patients'][pid]['contactNumber'], '0917 000 0123')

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
        version = self.call('patient-a','get','/profile/patient-details').json['version']
        response = self.call('patient-a', 'put', '/profile/patient-details', json={'dob': '2000-01-01', 'expectedVersion':version})
        self.assertEqual(response.status_code, 200, response.json)
        account = self.call('patient-a','get','/account').json
        self.assertEqual(self.call('patient-a','put','/account',json={'phone':'0917 000 0456','expectedRevision':account['revision']}).status_code,200)
        self.assertEqual(self.db.data['patients']['record-a']['dob'], '2000-01-01')
        self.assertEqual(self.db.data['patients']['record-a']['contactNumber'], '0917 000 0456')
        self.assertNotIn('patient-a', self.db.data['patients'])
        before = self.db.data['users']['patient-a'].copy()
        version = self.call('patient-a','get','/profile/patient-details').json['version']
        self.assertEqual(self.call('patient-a', 'put', '/profile/patient-details', json={'dob': 'invalid','expectedVersion':version}).status_code, 400)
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
        self.db.data['users']['doctor-a']['name'] = 'Sample Clinician'
        response = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(response.status_code, 200, response.json)
        outcome = response.json['completion']
        self.assertEqual(self.db.data['appointments']['a']['status'], 'completed')
        self.assertEqual(len(self.db.data['orders']), 2)
        self.assertEqual(len(self.db.data['medications']), 1)
        self.assertEqual(len(self.db.data['document_jobs']), 1)
        row = self.db.data['consultations'][outcome['consultationId']]
        self.assertEqual(row['finalizedBy'], 'doctor-a')
        self.assertEqual(row['doctorName'], 'Sample Clinician')
        portal = self.call('patient-a', 'get', '/consultations/patient-a')
        self.assertEqual(portal.status_code, 200, portal.json)
        published = next(item for item in portal.json if item['id'] == outcome['consultationId'])
        self.assertEqual(published['finalDiagnosis'], 'Synthetic diagnosis')
        self.assertEqual(published['doctorName'], 'Sample Clinician')
        self.assertEqual(published['status'], 'Finalized')
        self.assertIsNone(row['encounterAge'])
        repeated = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(repeated.json['completion'], outcome)
        self.assertEqual(len(self.db.data['orders']), 2)
        self.assertEqual(self.call('doctor-a', 'post', '/consultations/complete', json={**self.command, 'finalDiagnosis': 'Changed'}).status_code, 409)
        self.assertEqual(self.call('doctor-a', 'put', f"/consultations/{row['completion']['consultationId']}", json={'soap': self.soap, 'expectedRevision': row['revision']}).status_code, 409)

    def test_signed_medications_publish_to_patient_and_reconciliation_preserves_prescription(self):
        self.db.data['users']['doctor-a']['name'] = 'Sample Prescriber'
        self.command['medications'][0].update(sig='Synthetic recorded instructions', quantity=3)
        review = self.call('doctor-a', 'post', '/ai/medication-check', json={'patientId': 'record-a', 'new_medications': self.command['medications']}).json
        self.command['medicationReview']['fingerprint'] = review['fingerprint']
        signed = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(signed.status_code, 200, signed.json)
        listing = self.call('patient-a', 'get', '/medications/patient-a')
        self.assertEqual(listing.status_code, 200, listing.json)
        self.assertEqual(len(listing.json), 1)
        medication = listing.json[0]
        self.assertEqual(medication['prescribedBy'], 'Sample Prescriber')
        self.assertEqual(medication['dosage'], '1 mg')
        self.assertEqual(medication['frequency'], 'daily')
        self.assertEqual(medication['duration'], '1 day')
        self.assertEqual(medication['sig'], 'Synthetic recorded instructions')
        self.assertEqual(medication['quantity'], 3)
        self.assertEqual(medication['status'], 'Active')
        self.assertEqual(self.call('patient-b', 'get', '/medications/record-a').status_code, 403)
        self.assertEqual(self.call('patient-a', 'put', f"/medications/{medication['id']}", json={'status': 'Completed', 'reason': 'Synthetic reconciliation'}).status_code, 403)
        result = self.call('doctor-a', 'put', f"/medications/{medication['id']}", json={'status': 'Completed', 'reason': 'Synthetic reconciliation', 'expectedRevision': medication['revision']})
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.call('patient-a', 'get', '/medications/patient-a').json[0]['status'], 'Completed')
        self.assertEqual(self.db.data['orders'][medication['orderId']]['medications'][0]['duration'], '1 day')

    def test_signing_keeps_paid_booking_status_consistent_without_changing_payment(self):
        self.db.data['appointments']['a'].update(paymentVersion=1, paymentStatus='paid', bookingStatus='confirmed')
        response = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(response.status_code, 200, response.json)
        booking = self.db.data['appointments']['a']
        self.assertEqual(booking['status'], 'completed')
        self.assertEqual(booking['bookingStatus'], 'completed')
        self.assertEqual(booking['paymentStatus'], 'paid')
        replay = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(replay.json['completion'], response.json['completion'])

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

    def test_current_vitals_preserve_other_recorded_fields_without_copying_them_into_visit(self):
        self.db.data['patients']['record-a']['vitals'] = {'bp': '130/80', 'weight': '150 lbs', 'hr': 74}
        command = {**self.command, 'patientUpdate': {'vitals': {'bp': '118/76'}, 'activeProblems': ['Synthetic updated problem']}}
        result = self.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.assertEqual(result.status_code, 200, result.json)
        signed = self.db.data['consultations'][result.json['completion']['consultationId']]
        self.assertEqual(self.db.data['patients']['record-a']['vitals'], {'bp': '118/76', 'weight': '150 lbs', 'hr': 74})
        self.assertEqual(signed['clinicalSnapshot']['vitals'], {'bp': '118/76'})
        self.assertEqual(signed['clinicalSnapshot']['activeProblems'], ['Synthetic updated problem'])
        self.assertEqual(signed['vitalSnapshotSource'], 'current-encounter-entry')

    def test_signing_without_new_measurements_does_not_create_current_vitals_from_history(self):
        self.db.data['patients']['record-a']['vitals'] = {'hr': 74, 'weight': '150 lbs'}
        result = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(result.status_code, 200, result.json)
        signed = self.db.data['consultations'][result.json['completion']['consultationId']]
        self.assertEqual(signed['clinicalSnapshot']['vitals'], {})
        self.assertEqual(self.db.data['patients']['record-a']['vitals'], {'hr': 74, 'weight': '150 lbs'})

    def test_unit_selection_without_temperature_does_not_relabel_an_old_measurement(self):
        self.db.data['patients']['record-a']['vitals'] = {'temp': 98.6, 'temperatureUnit': 'F'}
        result = self.call('doctor-a', 'post', '/consultations/complete', json={**self.command, 'patientUpdate': {'vitals': {'temperatureUnit': 'C'}}})
        self.assertEqual(result.status_code, 200, result.json)
        signed = self.db.data['consultations'][result.json['completion']['consultationId']]
        self.assertEqual(signed['clinicalSnapshot']['vitals'], {})
        self.assertEqual(self.db.data['patients']['record-a']['vitals'], {'temp': 98.6, 'temperatureUnit': 'F'})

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
        row = {'patientId': 'record-a', 'patientName': 'Spoofed', 'doctorId': 'doctor-a', 'date': access.future_booking_day(), 'time': '9:00 AM', 'durationMinutes': 60, 'type': 'Consultation'}
        response = self.call('patient-a', 'post', '/appointments/', json=self.quoted_booking(row))
        self.assertEqual(response.status_code, 201, response.json)
        appt = response.json['appointment']
        self.assertEqual(appt['time'], '09:00')
        self.assertEqual(appt['patientName'], 'Synthetic A')
        # Unpaid pay-first requests do not hold the time: the first verified payment confirms it.
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=self.quoted_booking({**row, 'time': '09:30'})).status_code, 201)
        self.assertEqual(self.call('patient-a', 'put', f"/appointments/{appt['id']}", json={'status': 'cancelled', 'expectedRevision': appt['revision']}).status_code, 200)
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=self.quoted_booking(row)).status_code, 201)
        blocked_date = access.future_booking_day(1)
        self.db.data['users']['doctor-a']['availability'] = {'blockedDates': [blocked_date]}
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=self.quoted_booking({**row, 'date': blocked_date})).status_code, 409)
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=self.quoted_booking({**row, 'time': '18:00'})).status_code, 409)

    def test_patient_portal_request_preserves_reason_and_reschedule_returns_to_pending(self):
        payload = {'patientId': 'record-a', 'patientName': 'Synthetic A',
                   'patientEmail': 'synthetic@example.test', 'doctorId': 'doctor-a',
                   'doctor': 'Demo clinician', 'date': access.future_booking_day(), 'time': '9:00 AM',
                   'type': 'Online', 'reason': 'Synthetic follow-up reason', 'status': 'pending'}
        response = self.call('patient-a', 'post', '/appointments/', json=self.quoted_booking(payload))
        self.assertEqual(response.status_code, 201, response.json)
        appointment = response.json['appointment']
        self.assertEqual(appointment['reason'], payload['reason'])
        self.assertEqual(appointment['patientId'], 'record-a')
        self.db.data['appointments'][appointment['id']]['status'] = 'confirmed'
        response = self.call('patient-a', 'put', f"/appointments/{appointment['id']}",
                             json={'date': access.future_booking_day(2), 'time': '10:00 AM', 'expectedRevision': appointment['revision']})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['appointment']['status'], 'pending')
        self.assertEqual(response.json['appointment']['revision'], 2)
        self.assertEqual(response.json['appointment']['reason'], payload['reason'])

    def test_booking_rejects_display_metadata_and_patient_status_changes(self):
        payload = {'patientId': 'record-a', 'doctorId': 'doctor-a',
                   'date': '2026-11-03', 'time': '9:00 AM', 'clinic': 'Demo', 'specialty': 'Demo'}
        response = self.call('patient-a', 'post', '/appointments/', json=payload)
        self.assertEqual(response.status_code, 400, response.json)
        self.assertEqual('Request contains unsupported fields', response.json['message'])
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
        self.assertEqual(self.call('doctor-a', 'post', f"/laboratory/{result['id']}/review", json=review).status_code, 200)
        self.assertEqual(self.call('doctor-a', 'post', f"/laboratory/{result['id']}/review", json={'expectedRevision': 2,'sourceCompared': True}).status_code, 200)
        loaded = self.call('patient-a', 'get', '/laboratory').json[0]
        self.assertEqual(loaded['biomarkers'][0]['unit'], 'mmol/L')
        self.assertEqual(loaded['biomarkers'][0]['referenceRange'], '3–6')
        self.assertEqual(loaded['state'], 'verified')
        self.assertEqual(self.db.data['orders']['lab']['status'], 'completed')
        self.assertEqual(self.call('hcw', 'post', f"/laboratory/{result['id']}/review", json={'expectedRevision': 3}).status_code, 403)

    def test_identity_links_and_merge_preserve_history_access(self):
        self.assertEqual(self.call('patient-a', 'post', '/patients/record-b/identity-link', json={'accountId': 'patient-a'}).status_code, 403)
        self.assertEqual(self.call('admin', 'post', '/patients/record-b/identity-link', json={'accountId': 'patient-a'}).status_code, 409)
        response = self.call('admin', 'post', '/patients/record-a/merge/record-b', json={'reason': 'Synthetic reviewed duplicate', 'expectedSourceVersion': self.call('admin','get','/patients/record-a').json['version'], 'expectedTargetVersion': self.call('admin','get','/patients/record-b').json['version'], 'reviewedPatient': {'contactNumber': '0917 000 0789'}})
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

    def test_lab_request_pdf_lists_the_visit_tests_for_its_doctor_and_patient_only(self):
        from services.lab_request_pdf import preparation
        command = {**self.command, 'labs': [{'name': 'Fasting blood sugar'}, {'name': 'Urinalysis', 'priority': 'Urgent'}]}
        signed = self.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.assertEqual(signed.status_code, 200, signed.json)
        ids = signed.json['completion']['orderIds']
        lab_id = next(key for key in ids if '-lab-' in key)
        rx_id = next(key for key in ids if key.endswith('-rx'))
        for user in ('doctor-a', 'patient-a'):
            response = self.call(user, 'get', f'/orders/{lab_id}/lab-request.pdf')
            self.assertEqual(response.status_code, 200, (user, response.get_json(silent=True)))
            self.assertEqual(response.mimetype, 'application/pdf')
            self.assertTrue(response.data.startswith(b'%PDF'))
        for user in ('doctor-b', 'patient-b'):
            self.assertEqual(self.call(user, 'get', f'/orders/{lab_id}/lab-request.pdf').status_code, 403, user)
        self.assertEqual(self.call('doctor-a', 'get', f'/orders/{rx_id}/lab-request.pdf').status_code, 404)
        self.assertEqual(preparation('FBS'), '8 to 10 hours fasting required')
        self.assertIn('fasting', preparation('Lipid Profile (Total Cholesterol, HDL, LDL)'))
        self.assertEqual(preparation('Complete Blood Count'), '')

    def lab_request_text(self, user, labs, diagnosis='Dengue fever without warning signs [ICD-10: A90]'):
        import fitz
        signed = self.call('doctor-a', 'post', '/consultations/complete', json={**self.command, 'finalDiagnosis': diagnosis, 'labs': labs})
        self.assertEqual(signed.status_code, 200, signed.json)
        lab_id = next(key for key in signed.json['completion']['orderIds'] if '-lab-' in key)
        response = self.call(user, 'get', f'/orders/{lab_id}/lab-request.pdf')
        self.assertEqual(response.status_code, 200, response.get_json(silent=True))
        return '\n'.join(page.get_text() for page in fitz.open(stream=response.data, filetype='pdf'))

    def test_an_imaging_order_prints_its_own_request_and_takes_an_imaging_report(self):
        import fitz
        signed = self.call('doctor-a', 'post', '/consultations/complete', json={**self.command, 'labs': [{'name': 'Complete Blood Count'}]})
        self.assertEqual(signed.status_code, 200, signed.json)
        lab_id = next(key for key in signed.json['completion']['orderIds'] if '-lab-' in key)
        self.db.data['orders']['imaging-1'] = {**self.db.data['orders'][lab_id], 'type': 'Imaging', 'details': 'Chest X-ray PA view'}
        response = self.call('patient-a', 'get', '/orders/imaging-1/lab-request.pdf')
        self.assertEqual(response.status_code, 200, response.get_json(silent=True))
        text = chr(10).join(page.get_text() for page in fitz.open(stream=response.data, filetype='pdf'))
        self.assertIn('IMAGING REQUEST', text); self.assertIn('Chest X-ray PA view', text)
        self.assertNotIn('Complete Blood Count', text)  # only the imaging study, not the visit's lab tests
        self.assertIn('imaging center', text)
        self.assertEqual(self.call('doctor-b', 'get', '/orders/imaging-1/lab-request.pdf').status_code, 403)

    def test_order_reports_must_match_the_order_kind(self):
        from services.lab_results import submit_result
        from services.clinical_contract import ClinicalError
        self.db.data.setdefault('orders', {})['imaging-2'] = {'type': 'Imaging', 'patientId': 'record-a', 'doctorId': 'doctor-a', 'status': 'pending'}
        user = {'uid': 'doctor-a', 'role': 'Doctor'}
        with patch('services.lab_results.atomic', side_effect=access.memory_atomic):
            with self.assertRaisesRegex(ClinicalError, 'imaging report'):
                submit_result(self.db, user, {'documentCategory': 'laboratory', 'biomarkers': [{'name': 'x', 'value': 1}]}, 'imaging-2')

    def test_lab_request_groups_tests_and_hides_impression_and_results_unless_chosen(self):
        self.db.data.setdefault('laboratory', {})['old-cbc'] = {'patientId': 'record-a', 'state': 'verified', 'reportedAt': '2026-11-01',
            'biomarkers': [{'name': 'Platelet count', 'value': 95, 'unit': 'x10^9/L', 'referenceRange': '150-400'}]}
        text = self.lab_request_text('doctor-a', [{'name': 'Complete Blood Count', 'priority': 'Urgent'}, {'name': 'Fasting blood sugar'},
                                                  {'name': 'Lipid profile'}, {'name': 'Urinalysis'}])
        for words in ('LABORATORY REQUEST', 'Request No. LR-', 'BIRTH DATE', 'HEMATOLOGY', 'CLINICAL CHEMISTRY',
                      'CLINICAL MICROSCOPY', 'URGENT', 'Patient preparation', 'Fast 10 to 12 hours'):
            self.assertIn(words, text)
        self.assertEqual(text.count('fasting required'), 0)  # one merged fasting line, not one per test
        self.assertNotIn('Clinical impression', text)
        self.assertNotIn('RECENT RESULTS', text)

    def test_lab_request_prints_impression_and_flagged_verified_results_when_the_doctor_chooses(self):
        labs = self.db.data.setdefault('laboratory', {})
        labs['old-cbc'] = {'patientId': 'record-a', 'state': 'verified', 'reportedAt': '2026-11-01',
                           'biomarkers': [{'name': 'Platelet count', 'value': 95, 'unit': 'x10^9/L', 'referenceRange': '150-400'},
                                          {'name': 'Hemoglobin', 'value': 13.2, 'unit': 'g/dL', 'referenceRange': '12.0-16.0'}]}
        labs['unverified'] = {'patientId': 'record-a', 'state': 'extracted', 'reportedAt': '2026-11-05',
                              'biomarkers': [{'name': 'Platelet count', 'value': 61.7, 'unit': 'x10^9/L'}]}
        labs['other-patient'] = {'patientId': 'record-b', 'state': 'verified', 'reportedAt': '2026-11-06',
                                 'biomarkers': [{'name': 'Platelet count', 'value': 48.3, 'unit': 'x10^9/L'}]}
        choice = {'printImpression': True, 'printRecentResults': True}
        for user in ('doctor-a', 'patient-a'):
            text = self.lab_request_text(user, [{'name': 'Complete Blood Count', **choice}])
            self.assertIn('Clinical impression', text)
            self.assertIn('Dengue fever without warning signs (ICD-10 A90)', text)
            self.assertIn('RECENT RESULTS', text)
            self.assertRegex(text, r'Platelet count\s+95\s+x10\^9/L\s+150-400\s+L\b')
            self.assertRegex(text, r'Hemoglobin\s+13\.2\s+g/dL\s+12\.0-16\.0\s+November')
            self.assertNotIn('61.7', text)  # only doctor-verified results
            self.assertNotIn('48.3', text)  # only this patient's results

    def test_lab_request_print_choices_must_be_true_or_false(self):
        command = {**self.command, 'labs': [{'name': 'Complete Blood Count', 'printRecentResults': 'yes'}]}
        response = self.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.assertEqual(response.status_code, 400, response.json)

    def test_unsigned_prescription_preview_uses_the_pdf_layout_and_stores_nothing(self):
        body = {'patientId': 'record-a', 'medications': [{'name': 'Synthetic medicine', 'dosage': '500mg', 'frequency': 'Once daily', 'duration': '7 days'}]}
        before = len(self.db.data.get('orders', {}))
        response = self.call('doctor-a', 'post', '/orders/prescription-draft.pdf', json=body)
        self.assertEqual(response.status_code, 200, response.get_json(silent=True))
        self.assertTrue(response.data.startswith(b'%PDF'))
        self.assertEqual(len(self.db.data.get('orders', {})), before)
        # Another doctor gets the same access as the patient record itself.
        same = self.call('doctor-b', 'get', '/patients/record-a').status_code == 200
        self.assertEqual(self.call('doctor-b', 'post', '/orders/prescription-draft.pdf', json=body).status_code, 200 if same else 403)
        self.assertEqual(self.call('patient-a', 'post', '/orders/prescription-draft.pdf', json=body).status_code, 403)
        self.assertEqual(self.call('doctor-a', 'post', '/orders/prescription-draft.pdf', json={'patientId': 'record-a', 'medications': []}).status_code, 400)

    def test_signing_prepares_the_prescription_pdf_automatically(self):
        def synthetic_pdf(*args,**kwargs):
            from pathlib import Path
            (Path(kwargs['upload_dir'])/kwargs['filename']).write_bytes(b'%PDF synthetic generated document')
        with patch('routes.pdf_generator.generate_prescription_pdf', side_effect=synthetic_pdf) as generator:
            result = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(result.json['prescriptionPdf'], 'ready')
        # The stored signing outcome is unchanged so exact replays still match.
        self.assertEqual(result.json['completion']['documentStatus'], 'pending')
        order_id = result.json['completion']['orderIds'][0]
        self.assertEqual(self.db.data['orders'][order_id]['documentStatus'], 'ready')
        self.assertTrue(self.db.data['orders'][order_id]['pdfUrl'].startswith('/api/v1/upload/prescription_'))
        self.assertEqual(generator.call_count, 1)

    def test_pdf_failure_is_retryable_without_duplicating_clinical_records(self):
        # The automatic PDF after signing also fails; the signature must still stand.
        with patch('routes.pdf_generator.generate_prescription_pdf', side_effect=RuntimeError('synthetic')):
            result = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(result.json['prescriptionPdf'], 'pending')
        order_id = result.json['completion']['orderIds'][0]
        sentinel='PRIVATE_EXPORT_SENTINEL sk_test_fixture_only C:\\private\\patient.txt'
        with patch('routes.pdf_generator.generate_prescription_pdf', side_effect=RuntimeError(sentinel)), self.assertLogs('operations',level='INFO') as captured:
            failed = self.call('doctor-a', 'post', f'/orders/{order_id}/document')
        self.assertNotIn('PRIVATE_EXPORT_SENTINEL',failed.get_data(as_text=True)+repr(captured.output))
        self.assertEqual(failed.status_code, 503, failed.json)
        self.assertEqual(self.db.data['orders'][order_id]['documentStatus'], 'failed')
        self.assertEqual(self.db.data['appointments']['a']['status'], 'completed')
        def synthetic_pdf(*args,**kwargs):
            from pathlib import Path
            (Path(kwargs['upload_dir'])/kwargs['filename']).write_bytes(b'%PDF synthetic generated document')
        with patch('routes.pdf_generator.generate_prescription_pdf', side_effect=synthetic_pdf) as generator:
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

    def test_followup_booking_notice_is_atomic_and_not_repeated_on_signing_replay(self):
        command = {**self.command,'followUp':{'date':'2026-11-04','time':'09:00'}}
        response = self.call('doctor-a','post','/consultations/complete',json=command)
        self.assertEqual(response.status_code,200,response.json)
        follow_id = response.json['completion']['followUpId']
        notices = [notice for notice in self.db.data.get('notifications',{}).values() if notice.get('appointmentId') == follow_id]
        self.assertTrue(any(notice['recipientId']=='patient-a' for notice in notices))
        before = copy.deepcopy(self.db.data['notifications'])
        repeated = self.call('doctor-a','post','/consultations/complete',json=command)
        self.assertEqual(repeated.status_code,200,repeated.json)
        self.assertEqual(before,self.db.data['notifications'])

    def test_signing_freezes_prescription_details_for_later_preview_and_generation(self):
        from unittest.mock import patch
        from test_phase1_access import server
        profile = self.db.data['users']['doctor-a']
        profile.update(name='Signing Doctor', specialty='Recorded specialty', prcNumber='PRC-1', signatureUrl='original-signature')
        profile['signatureUrl'] = 'updated-before-signing'
        clinic={'name':'Signing Clinic','address':'Recorded address','contact':'Recorded phone'}
        with patch.dict(server.app.config,CLINIC_DOCUMENT_INFO=clinic):
            response=self.call('doctor-a','post','/consultations/complete',json=self.command)
        self.assertEqual(response.status_code,200,response.json)
        order=next(row for row in self.db.data['orders'].values() if row['type']=='Prescription')
        self.assertEqual(order['prescriptionSnapshot']['doctor']['prcNumber'],'PRC-1')
        self.assertEqual(order['prescriptionSnapshot']['clinic'],clinic)
        job=next(iter(self.db.data['document_jobs'].values()))
        profile['signatureUrl'] = 'updated-after-signing'
        self.assertEqual(order['prescriptionSnapshot']['doctor']['signatureUrl'], 'updated-before-signing')
        self.assertEqual(job['doctor']['signatureUrl'], 'updated-before-signing')
        self.assertEqual(job['clinic'],clinic)
        self.assertEqual(job['patient'],order['prescriptionSnapshot']['patient'])

    def test_prescription_uses_the_booked_clinic_without_borrowing_another_address(self):
        from unittest.mock import patch
        from test_phase1_access import server
        self.db.data['appointments'][self.command['appointmentId']]['clinicName'] = 'Booked Clinic'
        other_clinic = {'name': 'Other Clinic', 'address': 'Other address', 'contact': 'Other phone'}
        with patch.dict(server.app.config, CLINIC_DOCUMENT_INFO=other_clinic):
            response = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(response.status_code, 200, response.json)
        order = next(row for row in self.db.data['orders'].values() if row['type'] == 'Prescription')
        expected = {'name': 'Booked Clinic', 'address': '', 'contact': ''}
        self.assertEqual(order['prescriptionSnapshot']['clinic'], expected)
        self.assertEqual(next(iter(self.db.data['document_jobs'].values()))['clinic'], expected)

    def test_prescription_freezes_the_registered_booking_clinic(self):
        key = 'a' * 64
        self.db.data['clinics'] = {key: {'name': 'Booked Clinic', 'address': 'Registered address', 'contact': 'Registered contact'}}
        self.db.data['users']['doctor-a'].update(managedClinicIds=[key], affiliations=[{'id': key, 'name': 'Booked Clinic'}])
        self.db.data['appointments'][self.command['appointmentId']]['clinicName'] = 'Booked Clinic'
        self.db.data['patients'][self.command['patientId']]['clinic'] = 'Booked Clinic'
        response = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(response.status_code, 200, response.json)
        order = next(row for row in self.db.data['orders'].values() if row['type'] == 'Prescription')
        self.assertEqual(order['prescriptionSnapshot']['clinic'], {'name': 'Booked Clinic', 'address': 'Registered address', 'contact': 'Registered contact'})

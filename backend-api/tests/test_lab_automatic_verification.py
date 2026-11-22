"""Automatic lab verification: two-reading agreement, identity match and publishing."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import test_phase1_access as fixtures
from clinical_core.ocr import (accept_agreeing_readings, accept_readings, accept_single_reading, canonical_unit,
                               parse_and_extract_lab_document)
from clinical_core.document_identity import labels_match_patient, patient_name_labels
from services.task_queue import DurableTaskQueue


def parsed(text):
    return parse_and_extract_lab_document('--- Page 1 ---\n' + text)


class AgreementTests(unittest.TestCase):
    def test_agreeing_rows_are_accepted_and_disagreeing_values_are_held(self):
        first = parsed('WBC\t8.2\tK/uL\t4.5-11.0\nHemoglobin\t15.7\tg/dL\t12.0-16.0')
        second = parsed('WBC\t8.7\tK/uL\t4.5-11.0\nHemoglobin\t15.7\tg/dL\t12.0-16.0')
        accepted, held = accept_agreeing_readings(first, second)
        self.assertEqual([(r['name'], r['value']) for r in accepted], [('Hemoglobin (Hgb)', 15.7)])
        self.assertEqual(held[0]['name'], 'White Blood Cell (WBC)')
        self.assertIn('disagree on the value', held[0]['reason'])

    def test_one_garbled_unit_uses_the_recognized_spelling(self):
        accepted, held = accept_agreeing_readings(parsed('MCH\t31.0\tPg\t27-33'), parsed('MCH\t31.0\tbd\t27-33'))
        self.assertEqual(held, [])
        self.assertEqual(accepted[0]['unit'], 'pg')

    def test_conflicting_known_units_are_held(self):
        accepted, held = accept_agreeing_readings(parsed('Hemoglobin\t15.7\tg/dL\t12.0-16.0'),
                                                  parsed('Hemoglobin\t15.7\tg/L\t12.0-16.0'))
        self.assertEqual(accepted, [])
        self.assertIn('unit', held[0]['reason'])

    def test_row_found_by_only_one_reading_is_held(self):
        accepted, held = accept_agreeing_readings(parsed('WBC\t8.2\tK/uL\t4.5-11.0'), parsed('Nothing readable'))
        self.assertEqual(accepted, [])
        self.assertIn('Only one', held[0]['reason'])

    def test_possible_decimal_error_is_held_even_when_readings_agree(self):
        text = 'Potassium\t45\tmmol/L\t3.5-5.1'
        accepted, held = accept_agreeing_readings(parsed(text), parsed(text))
        self.assertEqual(accepted, [])
        self.assertIn('decimal', held[0]['reason'])

    def test_flag_that_contradicts_the_value_is_held(self):
        text = 'Sodium\t140\tH\tmmol/L\t135-145'
        accepted, held = accept_agreeing_readings(parsed(text), parsed(text))
        self.assertEqual(accepted, [])
        self.assertIn('flag', held[0]['reason'])

    def test_missing_reference_range_is_held(self):
        text = 'WBC\t8.2\tK/uL'
        accepted, held = accept_agreeing_readings(parsed(text), parsed(text))
        self.assertEqual(accepted, [])
        self.assertIn('Reference range', held[0]['reason'])

    def test_text_layer_rows_need_complete_fields_only(self):
        accepted, held = accept_single_reading(parsed('WBC\t8.2\tK/uL\t4.5-11.0\nRBC\t4.8\tturtles\t4.2-5.4'))
        self.assertEqual([r['name'] for r in accepted], ['White Blood Cell (WBC)'])
        self.assertEqual(accepted[0]['acceptance'], 'text-layer')
        self.assertEqual(len(held), 1)

    def test_unit_case_is_fixed_but_printed_spacing_is_kept(self):
        self.assertEqual(canonical_unit('Pg'), 'pg')
        self.assertEqual(canonical_unit('MMOL/L'), 'mmol/L')
        self.assertEqual(canonical_unit('x 10^12/L'), 'x 10^12/L')


class ThreeReadingTests(unittest.TestCase):
    def test_row_skipped_by_one_reading_is_confirmed_by_the_other_two(self):
        row = 'WBC	8.2	K/uL	4.5-11.0'
        accepted, held = accept_readings([parsed(row), parsed('blurred line'), parsed(row)], ['tesseract', 'rapidocr', 'rapidocr'])
        self.assertEqual(held, [])
        self.assertEqual(accepted[0]['value'], 8.2)
        self.assertEqual(accepted[0]['agreeingReadings'], 2)

    def test_two_readings_from_the_same_engine_are_not_enough(self):
        row = 'Eosinophils\t%\t1-4\t9'
        header = 'TEST\tUNIT\tREFERENCE RANGE\tRESULT\n'
        accepted, held = accept_readings([parsed('blurred line'), parsed(header + row), parsed(header + row)],
                                         ['tesseract', 'rapidocr', 'rapidocr'])
        self.assertEqual(accepted, [])
        self.assertIn('Only one OCR engine', held[0]['reason'])

    def test_any_reading_with_a_different_value_blocks_the_row(self):
        accepted, held = accept_readings([parsed('WBC	8.2	K/uL	4.5-11.0'), parsed('WBC	8.2	K/uL	4.5-11.0'),
                                          parsed('WBC	3.2	K/uL	4.5-11.0')])
        self.assertEqual(accepted, [])
        self.assertIn('disagree on the value', held[0]['reason'])

    def test_majority_reference_range_wins_over_one_garbled_range(self):
        accepted, held = accept_readings([parsed('MCH	31.0	pg	27-33'), parsed('MCH	31.0	pg	21-33'),
                                          parsed('MCH	31.0	pg	27-33')])
        self.assertEqual(held, [])
        self.assertEqual(accepted[0]['referenceRange'], '27-33')

    def test_two_readings_with_split_ranges_are_held(self):
        accepted, held = accept_readings([parsed('MCH	31.0	pg	27-33'), parsed('MCH	31.0	pg	21-33')])
        self.assertEqual(accepted, [])
        self.assertIn('reference range', held[0]['reason'])


class IdentityTests(unittest.TestCase):
    def test_printed_name_must_contain_first_and_last_name(self):
        labels = patient_name_labels('Patient: DELA CRUZ, Juan Miguel\tAge: 34')
        self.assertEqual(labels, ['DELA CRUZ, Juan Miguel'])
        self.assertTrue(labels_match_patient(labels, {'f_name': 'Juan', 'l_name': 'Dela Cruz'}))
        self.assertFalse(labels_match_patient(labels, {'f_name': 'Juan', 'l_name': 'Santos'}))
        self.assertFalse(labels_match_patient([], {'f_name': 'Juan', 'l_name': 'Dela Cruz'}))

    def test_single_word_record_name_never_matches(self):
        self.assertFalse(labels_match_patient(['Synthetic'], {'name': 'Synthetic'}))


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.db.data['patients']['record-a'].update(f_name='Ana', l_name='Reyes')
        self.db.data['uploaded_files'] = {'sample.pdf': {'ownerId': 'patient-a', 'state': 'unattached', 'originalFilename': 'sample.pdf'}}
        self.db.data['orders'] = {'own': {'patientId': 'record-a', 'type': 'Laboratory Request', 'status': 'pending'}}
        self.patch = patch('services.document_processing.atomic', side_effect=fixtures.memory_atomic)
        self.patch.start(); self.addCleanup(self.patch.stop)
        self.now = datetime.now(timezone.utc) + timedelta(seconds=1)
        self.queue = DurableTaskQueue(self.db)

    def submit(self):
        response = self.fixture.call('patient-a', 'post', '/laboratory/submissions',
                                     json={'filename': 'sample.pdf', 'fileUrl': '/api/v1/upload/sample.pdf',
                                           'documentCategory': 'laboratory', 'orderId': 'own'})
        self.assertEqual(response.status_code, 201, response.json)
        key = response.json['lab']['id']
        return key, self.db.data['laboratory'][key]

    def output(self, labels, eligible=True):
        row = {'name': 'White Blood Cell (WBC)', 'value': 8.2, 'unit': 'K/uL', 'referenceRange': '4.5-11.0',
               'status': 'uninterpreted', 'sourceText': 'WBC 8.2 K/uL 4.5-11.0', 'source': 'Page 1, line 5'}
        held = [{'name': 'Platelets (PLT)', 'page': 1, 'line': 6, 'sourceText': 'Platelet Count 2?0',
                 'reason': 'The two readings disagree on the value.'}]
        return {'biomarkers': [row], 'processingState': 'partially-extracted',
                'automaticAcceptance': {'eligible': eligible, 'rows': [row], 'heldBack': held,
                                        'patientNameLabels': labels, 'method': 'two-reading-agreement', 'version': '1.0.0'},
                'ocrProvenance': {'engine': 'synthetic-local', 'parserVersion': '2.5.0',
                                  'verification': 'pending-clinical-verification'}}

    def finish(self, output):
        key, row = self.submit()
        job = self.queue.claim(row['processingTaskId'], self.now)
        self.assertTrue(self.queue.finish(job, output, now=self.now + timedelta(seconds=1)))
        return key, self.db.data['laboratory'][key]

    def test_matching_patient_name_prefills_rows_but_waits_for_the_doctor(self):
        key, row = self.finish(self.output(['REYES, Ana M.']))
        # Human in the loop: nothing enters the chart until a doctor verifies.
        self.assertEqual(row['state'], 'extracted')
        self.assertEqual(row['observationVerificationState'], 'unverified')
        self.assertNotIn('verificationMethod', row)
        self.assertIsNone(row['reviewedBy'])
        self.assertEqual(row['automaticVerification']['status'], 'ready')
        self.assertEqual(row['automaticVerification']['acceptedCount'], 1)
        self.assertEqual(row['automaticVerification']['heldBack'][0]['name'], 'Platelets (PLT)')
        self.assertEqual([b['name'] for b in row['biomarkers']], ['White Blood Cell (WBC)'])  # pre-filled for one click
        self.assertNotEqual(self.db.data['orders']['own']['status'], 'completed')
        self.assertNotIn('patientNameLabels', str(row))
        patient_view = self.fixture.call('patient-a', 'get', f'/laboratory/{key}').json['lab']
        self.assertEqual(patient_view['biomarkers'], [])
        verified = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/review',
                                     json={'expectedRevision': row['revision'], 'sourceCompared': True})
        self.assertEqual(verified.status_code, 200, verified.json)
        stored = self.db.data['laboratory'][key]
        self.assertEqual(stored['state'], 'verified')
        self.assertNotEqual(stored.get('verificationMethod'), 'automatic')
        self.assertEqual(stored['biomarkers'][0]['value'], 8.2)

    def legacy_automatic(self):
        """A report verified automatically before doctors had to confirm every reading."""
        key, row = self.finish(self.output(['Reyes, Ana']))
        row.update(state='verified', status='verified', observationVerificationState='verified', documentReviewState='reviewed',
                   verificationMethod='automatic', reviewedBy='system:document-reader',
                   automaticVerification={**row['automaticVerification'], 'status': 'verified'})
        return key, row

    def notices(self):
        return [n for n in self.db.data.get('notifications', {}).values() if n.get('kind') == 'uploaded-document' and n.get('event') == 'verified']

    def test_patient_sees_results_and_is_notified_only_after_doctor_shares(self):
        key, row = self.legacy_automatic()
        self.assertEqual(self.notices(), [])
        denied = self.fixture.call('patient-a', 'post', f'/laboratory/{key}/share-with-patient', json={'expectedRevision': row['revision']})
        self.assertEqual(denied.status_code, 403)
        stale = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/share-with-patient', json={'expectedRevision': row['revision'] - 1})
        self.assertEqual(stale.status_code, 409)
        shared = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/share-with-patient', json={'expectedRevision': row['revision']})
        self.assertEqual(shared.status_code, 200, shared.json)
        self.assertEqual(shared.json['lab']['doctorSeenBy'], 'doctor-a')
        patient_view = self.fixture.call('patient-a', 'get', f'/laboratory/{key}').json['lab']
        self.assertEqual(len(patient_view['biomarkers']), 1)
        self.assertNotIn('awaitingDoctorRelease', patient_view)
        self.assertTrue(any(n.get('recipientId') == 'patient-a' for n in self.notices()))
        again = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/share-with-patient', json={'expectedRevision': shared.json['lab']['revision']})
        self.assertEqual(again.status_code, 409)

    def test_doctor_corrects_a_value_with_reason_and_history(self):
        key, row = self.legacy_automatic()
        missing = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/corrections', json={'expectedRevision': row['revision'], 'index': 0, 'value': 8.7})
        self.assertEqual(missing.status_code, 400)
        response = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/corrections',
                                     json={'expectedRevision': row['revision'], 'index': 0, 'value': 8.7, 'reason': 'Original shows 8.7'})
        self.assertEqual(response.status_code, 200, response.json)
        lab = response.json['lab']
        self.assertEqual(lab['biomarkers'][0]['value'], 8.7)
        entry = lab['corrections'][0]
        self.assertEqual((entry['action'], entry['previous']['value'], entry['corrected']['value'], entry['correctedBy']),
                         ('correct', 8.2, 8.7, 'doctor-a'))
        self.assertEqual(entry['reason'], 'Original shows 8.7')
        unchanged = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/corrections',
                                      json={'expectedRevision': lab['revision'], 'index': 0, 'value': 8.7, 'reason': 'Same'})
        self.assertEqual(unchanged.status_code, 400)

    def test_doctor_adds_a_held_back_row(self):
        key, row = self.legacy_automatic()
        response = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/corrections',
                                     json={'expectedRevision': row['revision'], 'name': 'Platelets (PLT)', 'value': 250,
                                           'unit': 'K/uL', 'referenceRange': '150-450', 'reason': 'Read from the original'})
        self.assertEqual(response.status_code, 200, response.json)
        lab = response.json['lab']
        self.assertEqual([b['name'] for b in lab['biomarkers']], ['White Blood Cell (WBC)', 'Platelets (PLT)'])
        self.assertEqual(lab['corrections'][0]['action'], 'add')
        self.assertIsNone(lab['corrections'][0]['previous'])

    def test_corrections_and_sharing_only_apply_to_automatic_reports(self):
        key, row = self.finish(self.output(['Santos, Ana']))
        for path, body in (('corrections', {'index': 0, 'value': 1, 'reason': 'x'}), ('share-with-patient', {})):
            response = self.fixture.call('doctor-a', 'post', f'/laboratory/{key}/{path}', json={'expectedRevision': row['revision'], **body})
            self.assertEqual(response.status_code, 409, path)

    def test_name_mismatch_keeps_the_report_for_doctor_review(self):
        _, row = self.finish(self.output(['Santos, Ana']))
        self.assertEqual(row['state'], 'extracted')
        self.assertEqual(row['observationVerificationState'], 'unverified')
        self.assertEqual(row['automaticVerification']['status'], 'not-applied')
        self.assertIn('does not match', row['automaticVerification']['reason'])
        self.assertNotEqual(self.db.data['orders']['own']['status'], 'completed')

    def test_missing_name_or_ineligible_reading_is_not_verified(self):
        _, row = self.finish(self.output([]))
        self.assertEqual(row['state'], 'extracted')
        self.assertIn('No patient name', row['automaticVerification']['reason'])

    def test_ineligible_reading_is_not_verified(self):
        _, row = self.finish(self.output(['Reyes, Ana'], eligible=False))
        self.assertEqual(row['state'], 'extracted')
        self.assertEqual(row['automaticVerification']['status'], 'not-applied')


if __name__ == '__main__':
    unittest.main()


class ImportPathTests(unittest.TestCase):
    def test_reader_imports_in_a_fresh_worker_process(self):
        """The worker imports the reader without the repository root on sys.path."""
        import os, subprocess, sys
        from pathlib import Path
        backend = Path(__file__).resolve().parents[1]
        env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
        result = subprocess.run([sys.executable, '-c', 'import services.document_processing'],
                                cwd=backend, env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])

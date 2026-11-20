"""Clinical payload and issued-prescription boundaries from the wide audit."""
import copy
import unittest
from unittest.mock import patch
import test_phase2_workflows as fixture


class WideClinicalContractTests(unittest.TestCase):
    def setUp(self):
        self.flow = fixture.Phase2WorkflowTests()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)
        self.db = self.flow.db

    def test_misplaced_facts_are_rejected_before_signing(self):
        for field, value in (('sexAtBirth', 'female'), ('cardiovascularInputs', {'isSmoker': True}), ('isPregnant', False), ('unknown', 5)):
            with self.subTest(field=field):
                command = {**self.flow.command, 'patientUpdate': {'vitals': {field: value}}}
                before = copy.deepcopy(self.db.data)
                response = self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
                self.assertEqual(response.status_code, 400, response.json)
                for collection in ('consultations', 'orders', 'medications', 'document_jobs', 'encounter_commands', 'patients'):
                    self.assertEqual(self.db.data.get(collection), before.get(collection))

    def test_correct_native_shape_preserves_facts_false_and_unmeasured_values(self):
        self.db.data['patients']['record-a'].update(sexAtBirth='male', vitals={'height': 175})
        update = {'sexAtBirth': 'female', 'cardiovascularInputs': {'isSmoker': False}, 'isPregnant': False,
                  'vitals': {'bp': '120/80', 'supplementalOxygen': False, 'spo2Scale': 1}}
        command = {**self.flow.command, 'patientUpdate': update, 'medications': []}
        result = self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.assertEqual(result.status_code, 200, result.json)
        patient = self.db.data['patients']['record-a']
        self.assertEqual(patient['sexAtBirth'], 'female')
        self.assertIs(patient['cardiovascularInputs']['isSmoker'], False)
        self.assertIs(patient['isPregnant'], False)
        self.assertEqual(patient['vitals']['height'], 175)
        signed = next(row for row in self.db.data['consultations'].values() if row.get('status') == 'Finalized')
        self.assertEqual(signed['clinicalSnapshot']['sexAtBirth'], 'female')
        self.assertNotIn('height', signed['clinicalSnapshot']['vitals'])
        replay = self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.assertEqual(replay.json, result.json)

    def test_invalid_optional_metadata_fails_review_and_signing_without_writes(self):
        for fields in ({'sig': {}}, {'sig': 12}, {'quantity': -5}, {'quantity': 0}, {'quantity': True},
                       {'quantity': '3'}, {'quantity': float('nan')}, {'quantity': float('inf')}):
            with self.subTest(fields=fields):
                command = copy.deepcopy(self.flow.command)
                command['medications'][0].update(fields)
                review = self.flow.call('doctor-a', 'post', '/ai/medication-check', json={'patientId': 'record-a', 'new_medications': command['medications']})
                self.assertEqual(review.status_code, 400, review.json)
                before = copy.deepcopy(self.db.data)
                signed = self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
                self.assertEqual(signed.status_code, 400, signed.json)
                for collection in ('consultations', 'orders', 'medications', 'document_jobs', 'encounter_commands'):
                    self.assertEqual(self.db.data.get(collection), before.get(collection))

    def test_optional_metadata_normalization_is_identical_for_review_and_signing(self):
        command = copy.deepcopy(self.flow.command)
        command['medications'][0].update(name='  Synthetic medicine  ', sig='  With recorded instructions  ', quantity=.5)
        report = self.flow.call('doctor-a', 'post', '/ai/medication-check', json={'patientId': 'record-a', 'new_medications': command['medications']}).json
        command['medicationReview']['fingerprint'] = report['fingerprint']
        signed = self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.assertEqual(signed.status_code, 200, signed.json)
        order_id = next(key for key, row in self.db.data['orders'].items() if row['type'] == 'Prescription')
        row = self.db.data['orders'][order_id]['medications'][0]
        self.assertEqual(row['quantity'], .5)
        self.assertEqual(row['sig'], 'With recorded instructions')
        document = self.flow.call('doctor-a', 'post', '/orders/' + order_id + '/document')
        self.assertEqual(document.status_code, 200, document.json)

    def test_legacy_invalid_frozen_snapshot_requires_review_and_is_never_rewritten(self):
        with patch('routes.pdf_generator.generate_prescription_pdf', side_effect=RuntimeError('synthetic')):
            signed = self.flow.call('doctor-a', 'post', '/consultations/complete', json=self.flow.command)
        self.assertEqual(signed.status_code, 200, signed.json)
        order_id = next(key for key, row in self.db.data['orders'].items() if row['type'] == 'Prescription')
        self.db.data['document_jobs'][order_id]['prescription']['medications'][0]['sig'] = {'legacy': 'invalid'}
        frozen = copy.deepcopy(self.db.data['document_jobs'][order_id]['prescription'])
        with patch('routes.pdf_generator.generate_prescription_pdf') as renderer:
            for _ in range(2):
                result = self.flow.call('doctor-a', 'post', '/orders/' + order_id + '/document')
                self.assertEqual(result.status_code, 409, result.json)
                self.assertIn('review', result.json['message'])
            renderer.assert_not_called()
        self.assertEqual(self.db.data['document_jobs'][order_id]['prescription'], frozen)
        self.assertEqual(self.db.data['document_jobs'][order_id]['status'], 'requires-review')


if __name__ == '__main__':
    unittest.main()

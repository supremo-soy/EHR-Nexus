"""Amendments remain immutable, bounded and visible to context consumers."""
import copy
import unittest
import test_phase1_access as fixture
from services.clinical_context import assemble_context
from services.clinical_contract import ClinicalError
from clinical_core.correlator import correlate_diagnostics


class WideAmendmentTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call

    def test_signed_addendum_changes_context_and_excludes_unadjudicated_history(self):
        self.db.data['consultations']['a'].update(status='Finalized', doctorId='doctor-a', soap={'subjective': 'cough and fever', 'objective': 'fatigue'})
        original = copy.deepcopy(self.db.data['consultations']['a'])
        before = assemble_context(self.db, 'record-a', {'subjective': 'cough and fever', 'objective': 'fatigue'})
        result = self.call('doctor-a', 'post', '/consultations/a/addenda', json={'text': 'Correction: prior cough was entered in error.', 'idempotencyKey': 'synthetic-amendment'})
        self.assertEqual(result.status_code, 201, result.json)
        after = assemble_context(self.db, 'record-a', {'subjective': 'cough and fever', 'objective': 'fatigue'})
        self.assertNotEqual(before, after)
        self.assertEqual(self.db.data['consultations']['a'], original)
        self.assertEqual([row['id'] for row in after[1]], ['a'])
        amendment = after[1][0]['addenda'][0]
        self.assertEqual(amendment['authorId'], 'doctor-a')
        self.assertTrue(amendment['signedAt'])
        self.assertIn('entered in error', amendment['text'])
        old, new = correlate_diagnostics(*before)[0], correlate_diagnostics(*after)[0]
        self.assertNotEqual(old['contextHash'], new['contextHash'])
        self.assertNotEqual(old['predictionId'], new['predictionId'])
        self.assertTrue(old['historicalFindingEvidence'])
        self.assertEqual(new['historicalFindingEvidence'], [])
        self.assertTrue(new['coverage']['historicalAmendmentReviewRequired'])
        self.assertIn('Signed amendments require clinician review', new['summary'])
        self.assertEqual(self.call('doctor-b', 'post', '/consultations/a/addenda', json={'text': 'unauthorized', 'idempotencyKey': 'other'}).status_code, 403)

    def test_real_ai_submission_binds_amendment_to_new_task_payload(self):
        self.db.data['consultations']['a'].update(status='Finalized', doctorId='doctor-a', soap={'subjective': 'cough'})
        body = {'patient': {'id': 'record-a'}, 'current': {'subjective': 'cough and fever'}, 'analysisRequestId': 'wide-amendment-request-001'}
        before = self.call('doctor-a', 'post', '/ai/correlate', json=body)
        self.assertEqual(before.status_code, 202, before.json)
        first = self.db.data['tasks'][before.json['taskId']]
        self.assertEqual(self.call('doctor-a', 'post', '/consultations/a/addenda', json={'text': 'Correction recorded', 'idempotencyKey': 'task-correction'}).status_code, 201)
        stale = self.call('doctor-a', 'post', '/ai/correlate', json=body)
        self.assertEqual(stale.status_code, 409, stale.json)
        body['analysisRequestId'] = 'wide-amendment-request-002'
        after = self.call('doctor-a', 'post', '/ai/correlate', json=body)
        self.assertEqual(after.status_code, 202, after.json)
        second = self.db.data['tasks'][after.json['taskId']]
        self.assertNotEqual(first['inputFingerprint'], second['inputFingerprint'])
        args = self.db.data['task_payloads'][after.json['taskId']]['args']
        self.assertEqual(args['1'][0]['addenda'][0]['text'], 'Correction recorded')
        # Existing shared-core parity tests exercise transport; this assertion
        # verifies the actual authorized task carries the same complete facts.
        self.assertEqual(args['1'][0]['soap']['subjective'], 'cough')

    def test_amendment_budget_fails_without_partial_context(self):
        self.db.data['consultations']['a']['status'] = 'Finalized'
        self.db.data['consultations/a/addenda'] = {str(i): {'text': 'synthetic', 'authorId': 'doctor-a'} for i in range(101)}
        with self.assertRaises(ClinicalError) as error:
            assemble_context(self.db, 'record-a', {})
        self.assertEqual(error.exception.status, 503)

    def test_unsigned_and_unrelated_amendments_never_enter_context(self):
        self.db.data['consultations/a/addenda'] = {'x': {'text': 'Unsigned private note'}}
        self.db.data['consultations/b/addenda'] = {'x': {'text': 'Other patient'}}
        self.assertEqual(assemble_context(self.db, 'record-a', {})[1], [])


if __name__ == '__main__':
    unittest.main()

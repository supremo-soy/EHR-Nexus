"""Missing-index recovery must retain doctor scope and truthful errors."""
from datetime import datetime, timezone
from unittest.mock import patch
import unittest
from google.api_core.exceptions import FailedPrecondition, PermissionDenied
import test_phase1_access as fixtures


class FeedbackHistoryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups); self.db = self.fixture.db
        self.db.data['ai_feedback_logs'] = {
            'older': {'doctorId': 'doctor-a', 'timestamp': datetime(2026, 10, 1, tzinfo=timezone.utc)},
            'newer': {'doctorId': 'doctor-a', 'timestamp': datetime(2026, 10, 12, tzinfo=timezone.utc)},
            'tie': {'doctorId': 'doctor-a', 'timestamp': '2026-10-12T00:00:00Z'},
            'foreign': {'doctorId': 'doctor-b', 'timestamp': datetime(2026, 10, 13, tzinfo=timezone.utc)},
        }

    def get(self, actor='doctor-a', suffix=''):
        return self.fixture.call(actor, 'get', '/ai/feedback' + suffix)

    def missing_index(self):
        return patch.object(fixtures.Query, 'order_by', side_effect=FailedPrecondition('The query requires an index.'))

    def test_missing_index_fallback_is_scoped_sorted_and_limited(self):
        with self.missing_index():
            response = self.get(suffix='?limit=2')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['queryMode'], 'bounded-fallback')
        self.assertEqual([row['id'] for row in response.json['feedback']], ['tie', 'newer'])
        self.assertEqual(response.json['count'], 2)
        self.assertEqual({row['doctorId'] for row in response.json['feedback']}, {'doctor-a'})

    def test_fallback_cap_applies_to_owner_not_whole_clinic(self):
        with self.missing_index(), patch.dict('os.environ', LEGACY_QUERY_LIMIT='3'):
            self.assertEqual(self.get().status_code, 200)
            self.assertEqual(self.get('admin').status_code, 503)
        with self.missing_index(), patch.dict('os.environ', LEGACY_QUERY_LIMIT='2'):
            response = self.get()
        self.assertEqual(response.status_code, 503)
        self.assertIn('configured feedback index', response.json['message'])
        self.assertNotIn('feedback', response.json)

    def test_other_database_errors_are_not_swallowed_and_empty_scope_is_valid(self):
        for error in (FailedPrecondition('Synthetic unrelated failure'), PermissionDenied('Synthetic denied')):
            with patch.object(fixtures.Query, 'order_by', side_effect=error):
                response = self.get()
            self.assertEqual(response.status_code, 500)
            self.assertNotIn('feedback', response.json)
        self.db.data['ai_feedback_logs'].pop('foreign')
        with self.missing_index():
            empty = self.get('doctor-b')
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.json['feedback'], [])

    def test_indexed_path_and_role_limits_remain_intact(self):
        self.assertEqual(self.get().json['queryMode'], 'indexed')
        self.assertEqual(self.get('admin').json['count'], 4)
        self.assertEqual(self.get('patient-a').status_code, 403)
        self.assertEqual(self.get('secretary').status_code, 403)
        self.assertEqual(self.get(suffix='?limit=bad').status_code, 400)

    def test_outcome_review_retains_clinician_roles_and_never_enables_training(self):
        row = {'doctorId': 'doctor-a', 'patientId': 'record-a', 'predictionLinked': True,
               'reviewStatus': 'pending-clinician-review', 'trainingEligible': False}
        body = {'outcome': 'Synthetic reviewed outcome', 'reason': 'Synthetic chart reviewed for this test',
                'expectedReviewStatus': 'pending-clinician-review'}
        self.db.data['ai_feedback_logs']['linked'] = dict(row)
        denied = self.fixture.call('hcw', 'post', '/ai/feedback/linked/review', json=body)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(self.db.data['ai_feedback_logs']['linked'], row)
        self.assertEqual(self.fixture.call('admin', 'post', '/ai/feedback/linked/review', json=body).status_code, 403)
        for actor in ('doctor-a', 'doctor-b'):
            self.db.data['ai_feedback_logs']['linked'] = dict(row)
            result = self.fixture.call(actor, 'post', '/ai/feedback/linked/review', json=body)
            self.assertEqual(result.status_code, 200, result.json)
            self.assertFalse(self.db.data['ai_feedback_logs']['linked']['trainingEligible'])
            self.assertEqual(self.db.data['ai_feedback_logs']['linked']['reviewedBy'], actor)

    def test_patient_names_are_batched_from_authorized_rows_with_only_name_field(self):
        for key in ('older', 'newer', 'tie'):
            self.db.data['ai_feedback_logs'][key].update(patientId='record-a', patientName='Spoofed name')
        self.db.data['ai_feedback_logs']['foreign']['patientId'] = 'record-b'
        with self.missing_index(), patch.object(self.db, 'get_all', wraps=self.db.get_all) as batch:
            result = self.get()
        self.assertEqual(result.status_code, 200)
        self.assertEqual({row['patientName'] for row in result.json['feedback']}, {'Synthetic A'})
        batch.assert_called_once()
        self.assertEqual([ref.id for ref in batch.call_args.args[0]], ['record-a'])
        self.assertEqual(batch.call_args.kwargs['field_paths'], ['name'])
        self.db.data['ai_feedback_logs']['older']['patientId'] = 'missing'
        self.assertIsNone(next(row for row in self.get().json['feedback'] if row['id'] == 'older')['patientName'])


if __name__ == '__main__': unittest.main()

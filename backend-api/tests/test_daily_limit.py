"""When Firestore's free daily quota runs out, every page gets one plain message (HTTP 429)."""
import unittest
from unittest.mock import patch

from google.api_core.exceptions import ResourceExhausted

import test_phase1_access as fixtures
from services import daily_limit
from services.clinical_contract import ClinicalError


class DailyLimitTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def get(self, url):
        return self.fixture.client.get('/api/v1' + url, headers={'Authorization': 'Bearer doctor-a'})

    def test_the_quota_error_is_found_behind_a_generic_error(self):
        try:
            try:
                raise ResourceExhausted('Quota exceeded.')
            except ResourceExhausted:
                raise ClinicalError('Notifications could not be loaded. Please retry.', 503)
        except ClinicalError as error:
            self.assertTrue(daily_limit.exhausted(error))
        self.assertFalse(daily_limit.exhausted(ClinicalError('Other failure', 503)))
        self.assertFalse(daily_limit.exhausted(None))

    def test_a_page_whose_read_hits_the_limit_answers_429_with_the_plain_message(self):
        with patch('routes.notifications.db.collection', side_effect=ResourceExhausted('Quota exceeded.')):
            response = self.get('/notifications')
        self.assertEqual(response.status_code, 429, response.json)
        self.assertEqual(response.json['code'], 'DAILY_LIMIT')
        self.assertIn('4:00 PM', response.json['message'])

    def test_the_sign_in_check_hitting_the_limit_answers_429(self):
        import utils.auth as auth
        with patch.object(auth.db, 'collection', side_effect=ResourceExhausted('Quota exceeded.')):
            response = self.get('/notifications')
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json['code'], 'DAILY_LIMIT')

    def test_other_database_failures_keep_their_own_answer(self):
        with patch('routes.notifications.db.collection', side_effect=RuntimeError('offline')):
            response = self.get('/notifications')
        self.assertEqual(response.status_code, 503)
        self.assertNotEqual(response.json.get('code'), 'DAILY_LIMIT')


if __name__ == '__main__':
    unittest.main()

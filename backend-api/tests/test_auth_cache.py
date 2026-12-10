"""Read-only page loads may reuse the account and session documents briefly (Firestore read quota);
every access check still runs, and any change clears the copies."""
import os
import unittest
from unittest.mock import patch

import test_phase1_access as fixtures
from services import application_sessions as sessions
from services import auth_cache


class AuthCacheTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db; self.uid = 'doctor-a'
        auth_cache.clear(); self.addCleanup(auth_cache.clear)

    def call(self, method, url, uid=None, **kwargs):
        return getattr(self.fixture.client, method)('/api/v1' + url, headers={'Authorization': f'Bearer {uid or self.uid}'}, **kwargs)

    def test_off_by_default_so_every_request_rereads_the_account(self):
        with patch.dict(os.environ, {'AUTH_CACHE_SECONDS': ''}):
            self.assertEqual(self.call('get', '/notifications').status_code, 200)
            self.db.data['users'][self.uid]['isActive'] = False
            self.assertEqual(self.call('get', '/notifications').status_code, 403)

    def test_a_read_reuses_the_copy_and_a_change_request_clears_it(self):
        with patch.dict(os.environ, {'AUTH_CACHE_SECONDS': '60'}):
            self.assertEqual(self.call('get', '/notifications').status_code, 200)
            self.db.data['users'][self.uid]['isActive'] = False   # changed directly, as another server process would
            self.assertEqual(self.call('get', '/notifications').status_code, 200)  # within the reuse window
            self.call('put', '/notifications/missing-id/read', uid='patient-a')  # any change request clears every copy
            self.assertEqual(self.call('get', '/notifications').status_code, 403)

    def test_session_expiry_is_still_checked_on_a_reused_copy(self):
        with patch.dict(os.environ, {'AUTH_CACHE_SECONDS': '60'}):
            self.assertEqual(self.call('get', '/notifications').status_code, 200)
            with patch.object(sessions.time, 'time', return_value=self.fixture.auth_time + 400 * 86400):
                self.assertEqual(self.call('get', '/notifications').status_code, 401)

    def test_account_endpoints_and_changes_are_never_served_from_a_copy(self):
        with patch.dict(os.environ, {'AUTH_CACHE_SECONDS': '60'}):
            self.assertFalse(auth_cache.cacheable('GET', 'account.get_account'))
            self.assertFalse(auth_cache.cacheable('PUT', 'notifications.mark_read'))
            self.assertTrue(auth_cache.cacheable('GET', 'notifications.get_notifications'))
        with patch.dict(os.environ, {'AUTH_CACHE_SECONDS': '9999'}):
            self.assertFalse(auth_cache.cacheable('GET', 'notifications.get_notifications'))  # above 300 s is refused

    def test_a_caller_cannot_change_the_shared_copy(self):
        with patch.dict(os.environ, {'AUTH_CACHE_SECONDS': '60'}):
            auth_cache.put('u', 'k', {'role': 'Doctor'}, {'revoked': False})
            profile, _ = auth_cache.get('u', 'k'); profile['role'] = 'Administrator'
            self.assertEqual(auth_cache.get('u', 'k')[0]['role'], 'Doctor')


if __name__ == '__main__':
    unittest.main()

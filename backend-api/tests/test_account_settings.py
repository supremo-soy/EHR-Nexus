import io
import time
import uuid
import unittest
from unittest.mock import patch
from PIL import Image
from test_phase1_access import Phase1AccessTests, auth
from services.account_settings import session_digest

class AccountSettingsTests(unittest.TestCase):
    setUp = Phase1AccessTests.setUp
    call = Phase1AccessTests.call
    seed_session = Phase1AccessTests.seed_session

    def register(self, user, auth_time=None, key=None):
        key = key or str(uuid.uuid4())
        with patch.object(auth, 'verify_token', return_value={'uid': user, 'auth_time': auth_time or self.auth_time, 'email': 'sample@example.test'}):
            response = self.call(user, 'post', '/account/sessions', json={'sessionKey': key})
        return response, key

    def test_all_roles_have_self_service_preferences_without_permission_changes(self):
        for user in ('doctor-a', 'patient-a', 'secretary', 'admin'):
            result = self.call(user, 'get', '/account')
            self.assertEqual(result.status_code, 200)
            response = self.call(user, 'put', '/account', json={'preferences': {'theme': 'dark', 'documents': False}, 'expectedRevision': 0})
            self.assertEqual(response.status_code, 200, response.json)
            self.assertEqual(response.json['account']['revision'], 1)
            self.assertFalse(response.json['account']['preferences']['documents'])
            self.assertEqual(self.db.data['users'][user]['role'], {'doctor-a': 'Doctor', 'patient-a': 'Patient', 'secretary': 'Secretary', 'admin': 'Administrator'}[user])
        self.assertEqual(self.call('patient-a', 'put', '/account', json={'role': 'Administrator', 'expectedRevision': 1}).status_code, 400)

    def test_screen_timeout_preference_is_persistent_and_does_not_change_session_policy(self):
        from services.application_sessions import IDLE_SECONDS, ABSOLUTE_SECONDS
        for user in ('doctor-a', 'patient-a', 'secretary', 'admin'):
            self.assertEqual(self.call(user, 'get', '/account').json['preferences']['screenTimeoutMinutes'], 15)
            for revision, minutes in enumerate((5, 10, 15, 0)):
                response = self.call(user, 'put', '/account', json={'preferences': {'screenTimeoutMinutes': minutes}, 'expectedRevision': revision})
                self.assertEqual(response.status_code, 200, response.json)
                self.assertEqual(self.call(user, 'get', '/account').json['preferences']['screenTimeoutMinutes'], minutes)
                self.assertEqual(self.call(user, 'get', '/profile').json['preferences']['screenTimeoutMinutes'], minutes)
        self.assertEqual((IDLE_SECONDS, ABSOLUTE_SECONDS), (900, 28800))

    def test_screen_timeout_rejects_unsupported_values_and_stale_writes(self):
        for value in (30, 60, -1, '5', True, None, 5.0):
            response = self.call('patient-a', 'put', '/account', json={'preferences': {'screenTimeoutMinutes': value}, 'expectedRevision': 0})
            self.assertEqual(response.status_code, 400, response.json)
        self.call('patient-a', 'put', '/account', json={'preferences': {'screenTimeoutMinutes': 5}, 'expectedRevision': 0})
        self.assertEqual(self.call('patient-a', 'put', '/account', json={'preferences': {'screenTimeoutMinutes': 10}, 'expectedRevision': 0}).status_code, 409)
        self.assertEqual(self.call('patient-a', 'get', '/account').json['preferences']['screenTimeoutMinutes'], 5)

    def test_invalid_preferences_and_stale_writes_are_rejected(self):
        for prefs in ({'documents': 'false'}, {'theme': 'invalid'}, {'density': 'crowded'}, {'twoFactor': True}):
            self.assertEqual(self.call('patient-a', 'put', '/account', json={'preferences': prefs, 'expectedRevision': 0}).status_code, 400)
        self.call('patient-a', 'put', '/account', json={'name': 'Account display', 'expectedRevision': 0})
        self.assertEqual(self.call('patient-a', 'put', '/account', json={'name': 'Stale', 'expectedRevision': 0}).status_code, 409)
        self.assertEqual(self.db.data['users']['patient-a']['name'], 'Account display')

    def test_patient_contact_is_synced_without_changing_clinical_identity_or_other_patient(self):
        response = self.call('patient-a', 'put', '/account', json={'name': 'Display name', 'phone': '0123456789', 'expectedRevision': 0})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['patients']['record-a']['name'], 'Synthetic A')
        self.assertEqual(self.db.data['patients']['record-a']['contactNumber'], '0123456789')
        self.assertNotIn('contactNumber', self.db.data['patients']['record-b'])

    def test_profile_photo_is_validated_reencoded_and_scoped_to_owner(self):
        image = io.BytesIO(); Image.new('RGB', (400, 300), 'blue').save(image, 'PNG')
        response = self.call('secretary', 'post', '/account/photo', data={'file': (io.BytesIO(image.getvalue()), 'sample.png'), 'expectedRevision': '0'})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertTrue(response.json['account']['photoDataUrl'].startswith('data:image/jpeg;base64,'))
        self.assertNotIn('photoDataUrl', self.db.data['users']['doctor-a'])
        self.assertEqual(self.call('patient-a', 'post', '/account/photo', data={'file': (io.BytesIO(b'not an image'), 'bad.png'), 'expectedRevision': '0'}).status_code, 400)

    def test_sessions_are_scoped_and_do_not_return_private_tokens(self):
        response, key = self.register('patient-a')
        self.assertEqual(response.status_code, 200, response.json)
        self.register('patient-b')
        digest = session_digest('patient-a', key)
        response = self.call('patient-a', 'get', '/account/sessions')
        self.assertEqual({row['id'] for row in response.json['sessions']}, {digest,session_digest('patient-a',self.session_key)})
        self.assertNotIn(key, str(response.json))
        self.assertEqual(self.call('patient-b', 'delete', f'/account/sessions/{digest}').status_code, 404)

    def test_revoked_token_cannot_bypass_logout_by_registering_a_new_session_key(self):
        auth_time = int(time.time()) - 100
        response, key = self.register('patient-a', auth_time)
        self.assertEqual(response.status_code, 200)
        with patch.object(auth, 'verify_token', return_value={'uid': 'patient-a', 'auth_time': auth_time}):
            digest = session_digest('patient-a', key)
            self.assertEqual(self.client.delete(f'/api/v1/account/sessions/{digest}',headers={'Authorization':'Bearer patient-a','X-Web-Session':key}).status_code, 200)
            self.assertEqual(self.call('patient-a', 'get', '/account').status_code, 401)
            self.assertEqual(self.call('patient-a', 'post', '/account/sessions', json={'sessionKey': str(uuid.uuid4())}).status_code, 401)
        self.assertEqual(self.register('patient-a', auth_time + 10)[0].status_code, 200)

    def test_invalid_or_expired_session_header_blocks_access(self):
        response, key = self.register('patient-a')
        with patch.object(auth, 'verify_token', return_value={'uid': 'patient-a', 'auth_time': self.auth_time}):
            self.assertEqual(self.client.get('/api/v1/account', headers={'Authorization': 'Bearer patient-a', 'X-Web-Session': 'bad'}).status_code, 401)
            self.assertEqual(self.client.get('/api/v1/account', headers={'Authorization': 'Bearer patient-a', 'X-Web-Session': key}).status_code, 200)
            self.db.data['users']['patient-a']['activeWebSessions'][session_digest('patient-a', key)] = 0
            self.assertEqual(self.client.get('/api/v1/account', headers={'Authorization': 'Bearer patient-a', 'X-Web-Session': key}).status_code, 401)

    def test_issue_submission_is_available_to_all_and_review_is_admin_only(self):
        for user in ('doctor-a', 'patient-a', 'secretary', 'admin'):
            response = self.call(user, 'post', '/account/issues', json={'category': 'Interface', 'description': 'Synthetic UI problem', 'version': '0.0.0'})
            self.assertEqual(response.status_code, 201, response.json)
            if user != 'admin': self.assertEqual(self.call(user, 'get', '/account/issues').status_code, 403)
        response = self.call('admin', 'get', '/account/issues'); self.assertEqual(len(response.json['issues']), 4)
        self.assertNotIn('ownerId', str(response.json))
        key = response.json['issues'][0]['id']
        self.assertEqual(self.call('patient-a', 'put', f'/account/issues/{key}', json={'status': 'Resolved'}).status_code, 403)
        self.assertEqual(self.call('admin', 'put', f'/account/issues/{key}', json={'status': 'Resolved'}).status_code, 200)

    def test_profile_does_not_expose_session_internal_metadata(self):
        self.register('doctor-a')
        result = self.call('doctor-a', 'get', '/profile').json
        self.assertNotIn('activeWebSessions', result)
        self.assertNotIn('revokedWebAuthTimes', result)

if __name__ == '__main__': unittest.main()

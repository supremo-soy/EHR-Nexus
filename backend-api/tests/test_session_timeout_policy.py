"""Synthetic per-account timeout policy changes; authentication remains required."""
import copy
import unittest
import uuid
from unittest.mock import patch
import test_phase1_access as fixtures
from services import application_sessions as sessions
from services.account_settings import session_digest


class SessionTimeoutPolicyTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db; self.stamp = self.fixture.auth_time
        self.uid = 'doctor-a'; self.key = self.fixture.session_key

    def call(self, uid, method, url, **kwargs):
        headers = {'Authorization': f'Bearer {uid}', **kwargs.pop('headers', {})}
        return getattr(self.fixture.client, method)('/api/v1' + url, headers=headers, **kwargs)

    def save(self, minutes, revision=0, uid=None):
        return self.call(uid or self.uid, 'put', '/account', json={'preferences':{'screenTimeoutMinutes':minutes},'expectedRevision':revision})

    def register(self, key=None):
        return self.call(self.uid, 'post', '/account/sessions', json={'sessionKey':key or self.key})

    def test_disabled_policy_has_no_idle_or_absolute_expiry_for_all_roles(self):
        for uid in ('doctor-a','patient-a','secretary','admin'):
            response = self.save(0, uid=uid)
            self.assertEqual(response.status_code,200,response.json)
            self.assertEqual(response.json['sessionPolicy']['timeoutsDisabled'],True)
            self.assertIsNone(response.json['sessionPolicy']['expiresAt'])
            self.assertIsNone(response.json['sessionPolicy']['absoluteExpiresAt'])
            with patch.object(sessions.time,'time',return_value=self.stamp+30*86400):
                self.assertEqual(self.call(uid,'get','/profile').status_code,200)
                renewal = self.call(uid,'post','/account/sessions',json={'sessionKey':self.key})
                self.assertEqual(renewal.status_code,200,renewal.json)
                self.assertTrue(renewal.json['timeoutsDisabled']); self.assertIsNone(renewal.json['idleSeconds'])
                self.assertEqual(renewal.json['authTime'],self.stamp)
                listed = self.call(uid,'get','/account/sessions')
                self.assertEqual(listed.status_code,200,listed.json)
                self.assertTrue(any(row['current'] for row in listed.json['sessions']))

    def test_disabled_setting_does_not_change_other_accounts_or_revive_expired_sessions(self):
        other_key = str(uuid.uuid4()); self.assertEqual(self.register(other_key).status_code,200)
        digest = session_digest(self.uid,other_key)
        self.db.data['accountSessions'][digest]['expiresAt'] = self.stamp-1
        self.db.data['users'][self.uid]['activeWebSessions'][digest] = self.stamp-1
        self.assertEqual(self.save(0).status_code,200)
        with patch.object(sessions.time,'time',return_value=self.stamp+86400):
            self.assertEqual(self.call(self.uid,'get','/profile').status_code,200)
            self.assertEqual(self.call('patient-a','get','/profile').status_code,401)
            self.assertEqual(self.call(self.uid,'get','/profile',headers={'X-Web-Session':other_key}).status_code,401)
            self.assertEqual(self.register(other_key).status_code,401)

    def test_disabling_updates_other_live_tabs_atomically(self):
        other_key = str(uuid.uuid4()); self.assertEqual(self.register(other_key).status_code,200)
        self.assertEqual(self.save(0).status_code,200)
        for key in (self.key,other_key):
            digest = session_digest(self.uid,key)
            self.assertIsNone(self.db.data['users'][self.uid]['activeWebSessions'][digest])
            self.assertTrue(self.db.data['accountSessions'][digest]['timeoutsDisabled'])
        with patch.object(sessions.time,'time',return_value=self.stamp+86400):
            self.assertEqual(self.call(self.uid,'get','/profile',headers={'X-Web-Session':other_key}).status_code,200)

    def test_revocation_account_disable_role_changes_and_bad_tokens_still_deny_access(self):
        self.save(0); digest=session_digest(self.uid,self.key)
        stored=copy.deepcopy(self.db.data['accountSessions'][digest])
        for fields in ({'revoked':True},{'ownerId':'patient-a'},{'role':'Patient'},{'accessRevision':99},{'authTime':self.stamp-1}):
            self.db.data['accountSessions'][digest]={**stored,**fields}
            self.assertEqual(self.call(self.uid,'get','/profile').status_code,401,fields)
        self.db.data['accountSessions'][digest]=stored
        self.db.data['users'][self.uid]['isActive']=False
        self.assertEqual(self.call(self.uid,'get','/profile').status_code,403)
        self.db.data['users'][self.uid]['isActive']=True
        with patch.object(fixtures.auth,'verify_token',return_value=None):
            self.assertEqual(self.call(self.uid,'get','/profile').status_code,401)
        self.db.data['users'][self.uid]['activeWebSessions'].pop(digest)
        self.assertEqual(self.call(self.uid,'get','/profile').status_code,401)

    def test_explicit_sign_out_still_revokes_a_nonexpiring_session(self):
        self.save(0)
        with patch.object(sessions.time,'time',return_value=self.stamp+86400):
            self.assertEqual(self.call(self.uid,'delete','/account/sessions/current').status_code,200)
            self.assertEqual(self.call(self.uid,'get','/profile').status_code,401)
            self.assertEqual(self.register(str(uuid.uuid4())).status_code,401)

    def test_reenabling_restores_server_limits_and_original_absolute_deadline(self):
        self.save(0)
        with patch.object(sessions.time,'time',return_value=self.stamp+3600):
            response=self.save(5,revision=1)
            self.assertEqual(response.status_code,200,response.json)
            policy=response.json['sessionPolicy']
            self.assertFalse(policy['timeoutsDisabled'])
            self.assertEqual(policy['expiresAt'],self.stamp+3600+900)
            self.assertEqual(policy['absoluteExpiresAt'],self.stamp+28800)
        with patch.object(sessions.time,'time',return_value=self.stamp+4501):
            self.assertEqual(self.call(self.uid,'get','/profile').status_code,401)

    def test_reenabling_after_eight_hours_requires_a_new_sign_in(self):
        self.save(0)
        with patch.object(sessions.time,'time',return_value=self.stamp+86400):
            response=self.save(15,revision=1)
            self.assertEqual(response.status_code,200,response.json)
            self.assertFalse(response.json['sessionPolicy']['timeoutsDisabled'])
            self.assertEqual(self.call(self.uid,'get','/profile').status_code,401)
            self.assertEqual(self.register().status_code,401)

    def test_client_cannot_disable_timeout_by_spoofing_registration_fields_or_null_deadlines(self):
        response=self.call(self.uid,'post','/account/sessions',json={'sessionKey':self.key,'timeoutsDisabled':True})
        self.assertEqual(response.status_code,400)
        digest=session_digest(self.uid,self.key)
        self.db.data['accountSessions'][digest].update(timeoutsDisabled=True,expiresAt=None,absoluteExpiresAt=None)
        self.db.data['users'][self.uid]['activeWebSessions'][digest]=None
        self.assertEqual(self.call(self.uid,'get','/profile').status_code,401)

    def test_nonexpiring_sessions_keep_twenty_session_limit_and_fresh_bootstrap_rules(self):
        self.save(0)
        for _ in range(19): self.assertEqual(self.register(str(uuid.uuid4())).status_code,200)
        # The 21st sign-in succeeds by signing out the oldest session; the limit stays 20.
        self.assertEqual(self.register(str(uuid.uuid4())).status_code,200)
        self.assertEqual(len(self.db.data['users'][self.uid]['activeWebSessions']),20)
        self.assertEqual(sum(1 for row in self.db.data['accountSessions'].values() if row.get('revokedReason')=='session-limit'),1)
        with patch.object(sessions.time,'time',return_value=self.stamp+86400):
            self.assertEqual(self.register(str(uuid.uuid4())).status_code,401)

    def test_disabled_timeout_does_not_bypass_recent_auth_for_sensitive_actions(self):
        self.assertEqual(self.save(0,uid='secretary').status_code,200)
        with patch.object(sessions.time,'time',return_value=self.stamp+3600):
            response=self.call('secretary','post','/payments/refunds',json={})
            self.assertEqual(response.status_code,428,response.json)
            self.assertEqual(response.json['code'],'RECENT_AUTH_REQUIRED')

    def test_stale_nonexpiring_generations_do_not_permanently_fill_session_slots(self):
        self.save(0)
        for _ in range(19): self.assertEqual(self.register(str(uuid.uuid4())).status_code,200)
        self.db.data['users'][self.uid]['accessRevision']=1
        self.assertEqual(self.register(str(uuid.uuid4())).status_code,200)
        self.assertEqual(len(self.db.data['users'][self.uid]['activeWebSessions']),1)

    def test_existing_saved_disabled_preference_adopts_new_policy_only_for_live_sessions(self):
        self.db.data['users'][self.uid]['preferences']={'screenTimeoutMinutes':0}
        response=self.save(0)
        self.assertEqual(response.status_code,200,response.json)
        self.assertTrue(response.json['sessionPolicy']['timeoutsDisabled'])
        with patch.object(sessions.time,'time',return_value=self.stamp+86400):
            self.assertEqual(self.call(self.uid,'get','/profile').status_code,200)

if __name__=='__main__': unittest.main()

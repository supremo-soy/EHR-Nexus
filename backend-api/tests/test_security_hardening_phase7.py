"""Required session/bootstrap/lease/generation boundaries with inert fixtures."""
import copy
import time
import unittest
import uuid
from unittest.mock import patch
import test_phase1_access as fixtures
from services import application_sessions as sessions
from services.account_settings import session_digest

class ApplicationSessionTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.client=self.fixture.client;self.db=self.fixture.db;self.stamp=self.fixture.auth_time
        self.client.environ_base.pop('HTTP_X_WEB_SESSION',None)
    def call(self,path='/profile',key=None,uid='doctor-a',method='get',stamp=None,body=None):
        headers={'Authorization':'Bearer synthetic','Origin':'http://localhost:5173'}
        if key is not None:headers['X-Web-Session']=key
        with patch.object(fixtures.auth,'verify_token',return_value={'uid':uid,'auth_time':self.stamp if stamp is None else stamp}):
            return getattr(self.client,method)('/api/v1'+path,headers=headers,json=body)
    def register(self,key=None,**options):
        key=key or str(uuid.uuid4())
        result=self.call('/account/sessions',method='post',body={'sessionKey':key},**options)
        self.assertEqual(result.status_code,200,result.json)
        return key

    def test_only_session_registration_bootstraps_and_profile_requires_a_session(self):
        for key in (None,'','bad',str(uuid.uuid4())):
            result=self.call(key=key)
            self.assertEqual(result.status_code,401,result.json)
            self.assertTrue(result.json['code'].startswith('SESSION_'))
            self.assertEqual(result.headers['Access-Control-Allow-Origin'],'http://localhost:5173')
        key=self.register();self.assertEqual(self.call(key=key).status_code,200)

    def test_missing_header_cannot_bypass_expiry_and_cross_account_keys_fail(self):
        key=self.register();digest=session_digest('doctor-a',key)
        self.assertEqual(self.call(key=key,uid='patient-a').status_code,401)
        self.db.data['accountSessions'][digest]['expiresAt']=0
        self.assertEqual(self.call(key=key).status_code,401);self.assertEqual(self.call().status_code,401)

    def test_authoritative_record_is_checked_even_with_valid_profile_expiry(self):
        for change in ({'ownerId':'patient-a'},{'revoked':True},{'authTime':self.stamp-1},{'accessRevision':5},{'role':'Administrator'},{'absoluteExpiresAt':0}):
            key=self.register();self.db.data['accountSessions'][session_digest('doctor-a',key)].update(change)
            self.assertEqual(self.call(key=key).status_code,401,change)

    def test_old_sign_in_cannot_create_fresh_keys_or_renew_past_absolute_limit(self):
        key=self.register()
        with patch.object(sessions.time,'time',return_value=self.stamp+301):
            self.assertEqual(self.call('/account/sessions',method='post',body={'sessionKey':str(uuid.uuid4())}).status_code,401)
            self.assertEqual(self.call('/account/sessions',method='post',body={'sessionKey':key}).status_code,200)
            self.db.data['accountSessions'][session_digest('doctor-a',key)]['absoluteExpiresAt']=0
            self.assertEqual(self.call('/account/sessions',method='post',body={'sessionKey':key}).status_code,401)
        with patch.object(sessions.time,'time',return_value=self.stamp+sessions.ABSOLUTE_SECONDS):
            self.assertEqual(self.call('/account/sessions',method='post',body={'sessionKey':key}).status_code,401)
            self.assertEqual(self.call(key=key).status_code,401)

    def test_idle_expiry_needs_fresh_confirmation_and_renewal_keeps_absolute_deadline(self):
        key=self.register()
        with patch.object(sessions.time,'time',return_value=self.stamp+600):
            response=self.call('/account/sessions',method='post',body={'sessionKey':key})
            self.assertEqual(response.status_code,200,response.json)
            self.assertEqual(response.json['absoluteExpiresAt'],self.stamp+28800)
        with patch.object(sessions.time,'time',return_value=self.stamp+1501):
            self.assertEqual(self.call('/account/sessions',method='post',body={'sessionKey':key}).status_code,401)

    def test_revoked_same_second_sign_in_cannot_register_any_replacement(self):
        key=self.register();digest=session_digest('doctor-a',key)
        self.assertEqual(self.call('/account/sessions/'+digest,key=key,method='delete').status_code,200)
        self.assertEqual(self.call('/account/sessions',method='post',body={'sessionKey':str(uuid.uuid4())}).status_code,401)
        next_key=self.register(stamp=self.stamp+1)
        self.assertEqual(self.call(key=next_key,stamp=self.stamp+1).status_code,200)
        self.assertEqual(self.call(key=next_key).status_code,401)

    def test_generation_upgrade_cannot_be_downgraded_and_role_change_requires_new_sign_in(self):
        key=self.register()
        self.assertEqual(self.call('/account/sessions',method='post',stamp=self.stamp+1,body={'sessionKey':key}).status_code,200)
        self.assertEqual(self.call(key=key).status_code,401)
        self.assertEqual(self.call('/account/sessions',method='post',body={'sessionKey':key}).status_code,401)
        self.db.data['users']['doctor-a']['sessionAuthAfter']=self.stamp
        self.assertEqual(self.call('/account/sessions',method='post',body={'sessionKey':str(uuid.uuid4())}).status_code,401)

    def test_old_future_and_malformed_stamps_fail_bootstrap_without_mutation(self):
        before=copy.deepcopy(self.db.data)
        for stamp in (True,'fresh',self.stamp+60,self.stamp-28801):
            result=self.call('/account/sessions',method='post',stamp=stamp,body={'sessionKey':str(uuid.uuid4())})
            self.assertEqual(result.status_code,401,result.json)
            self.assertEqual(before,self.db.data)

    def test_legacy_sessions_cut_over_atomically_without_a_twenty_slot_lockout(self):
        profile=self.db.data['users']['doctor-a'];profile.pop('applicationSessionVersion')
        profile['activeWebSessions']={str(i):self.stamp+7200 for i in range(20)}
        self.assertEqual(self.call(key=self.fixture.session_key).status_code,401)
        key=self.register()
        self.assertEqual(self.call(key=key).status_code,200)
        self.assertEqual(profile['applicationSessionVersion'],1)
        self.assertEqual(len(profile['activeWebSessions']),1)

    def test_recent_auth_confirmation_must_rebind_session_before_sensitive_retry(self):
        key=str(uuid.uuid4());old=self.stamp-600
        self.fixture.seed_session('admin',old,key,force=True)
        refused=self.call('/patients/record-b',uid='admin',key=key,stamp=old,method='delete')
        self.assertEqual(refused.status_code,428,refused.json)
        self.assertEqual(self.call('/patients/record-b',uid='admin',key=key,method='delete').status_code,401)
        self.assertFalse(self.db.data['patients']['record-b'].get('isDeleted'))
        self.register(key,uid='admin')
        self.assertEqual(self.call('/patients/record-b',uid='admin',key=key,method='delete').status_code,200)

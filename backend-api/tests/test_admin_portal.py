"""Administrator workflow contracts with synthetic data and mocked Auth."""
import unittest
from unittest.mock import patch, MagicMock
from google.api_core.exceptions import FailedPrecondition
import test_phase1_access as fixtures
import routes.admin as admin

class AdminPortalTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups); self.db=self.fixture.db
        for method in ('get_user', 'set_custom_user_claims', 'revoke_refresh_tokens', 'delete_user'):
            item=patch.object(admin.firebase_auth, method, return_value=MagicMock(custom_claims={}))
            item.start();self.addCleanup(item.stop)
    def call(self, actor, method, path, **kwargs): return self.fixture.call(actor, method, path, **kwargs)
    def create(self, **fields):
        return self.call('admin','post','/admin/users',json={'email':'sample@example.test','password':'synthetic-password','f_name':'Alex','l_name':'Rivera','role':'Administrator',**fields})
    def test_account_directory_never_exposes_private_profile_fields(self):
        self.db.data['users']['doctor-a'].update(name='Sample Doctor',activeWebSessions={'private':'secret'},revokedWebAuthTimes=[123],preferences={'private':True})
        response=self.call('admin','get','/admin/users'); self.assertEqual(response.status_code,200)
        row=next(row for row in response.json['data'] if row['id']=='doctor-a')
        self.assertEqual(row['accessRevision'],0)
        self.assertFalse({'activeWebSessions','revokedWebAuthTimes','signatureUrl','preferences'}&set(row))
    def test_non_admin_roles_cannot_manage_accounts_or_read_audit_logs(self):
        for actor in ('doctor-a','secretary','patient-a','hcw'):
            for path in ('/admin/users','/admin/audit-logs'):
                self.assertEqual(self.call(actor,'get',path).status_code,403)
    def test_invalid_account_inputs_are_rejected_before_creating_auth_users(self):
        with patch.object(admin.firebase_auth,'create_user') as create:
            for fields in ({'password':'short'},{'email':'invalid'},{'f_name':' '},{'role':'Healthcare Worker'},{'l_name':3},{'unexpected':'data'}):
                self.assertEqual(self.create(**fields).status_code,400,fields)
            create.assert_not_called()
    def test_auth_account_is_compensated_when_claim_assignment_fails(self):
        with patch.object(admin.firebase_auth,'create_user',return_value=MagicMock(uid='new-user')),patch.object(admin.firebase_auth,'set_custom_user_claims',side_effect=RuntimeError('private error')),patch.object(admin.firebase_auth,'delete_user') as cleanup:
            response=self.create()
        self.assertEqual(response.status_code,503);self.assertEqual(cleanup.call_count,1)
        self.assertEqual(cleanup.call_args.args[0],next(iter(self.db.data['account_operations'].values()))['uid'])
        self.assertNotIn('private error',response.get_data(as_text=True))
    def test_duplicate_email_has_actionable_conflict(self):
        with patch.object(admin.firebase_auth,'create_user',side_effect=admin.firebase_auth.EmailAlreadyExistsError('private',None,None)):
            response=self.create()
        self.assertEqual(response.status_code,409);self.assertIn('already uses',response.json['message'])
    def test_admin_cannot_disable_or_demote_self(self):
        with patch.object(admin.firebase_auth,'update_user') as update,patch.object(admin.firebase_auth,'set_custom_user_claims') as claims:
            for body in ({'isActive':False},{'role':'Patient'}):
                self.assertEqual(self.call('admin','patch','/admin/users/admin',json=body).status_code,409)
            update.assert_not_called();claims.assert_not_called()
    def test_access_change_returns_updated_revision_and_rejects_stale_replay(self):
        with patch.object(admin.firebase_auth,'update_user') as update,patch.object(admin.firebase_auth,'revoke_refresh_tokens') as revoke:
            first=self.call('admin','patch','/admin/users/doctor-a',json={'isActive':False,'expectedRevision':0})
            self.assertEqual(first.status_code,200,first.json);self.assertEqual(first.json['data']['accessRevision'],1)
            self.assertFalse(first.json['data']['isActive'])
            self.assertEqual(self.call('admin','patch','/admin/users/doctor-a',json={'isActive':True,'expectedRevision':0}).status_code,409)
            self.assertEqual([call.kwargs for call in update.call_args_list],[{'disabled':True},{'disabled':True}]);revoke.assert_called_once_with('doctor-a')
    def test_missing_revision_cannot_reenable_a_newly_disabled_account(self):
        with patch.object(admin.firebase_auth,'update_user') as update:
            response=self.call('admin','patch','/admin/users/doctor-a',json={'isActive':False,'expectedRevision':0})
            self.assertEqual(response.status_code,200,response.json)
            before=len(update.call_args_list)
            for body in ({'isActive':True},{'role':'Secretary'}):
                response=self.call('admin','patch','/admin/users/doctor-a',json=body)
                self.assertEqual(response.status_code,409,response.json)
            self.assertEqual(len(update.call_args_list),before)
            self.assertFalse(self.db.data['users']['doctor-a']['isActive'])
            self.assertEqual(self.db.data['users']['doctor-a']['accessRevision'],1)
            self.assertEqual(self.call('admin','patch','/admin/users/doctor-a',json={'isActive':True,'expectedRevision':0}).status_code,409)
            response=self.call('admin','patch','/admin/users/doctor-a',json={'isActive':True,'expectedRevision':1})
            self.assertEqual(response.status_code,200,response.json)

    def test_failed_database_commit_restores_auth_to_authoritative_profile(self):
        with patch.object(admin.firebase_auth,'update_user') as update,patch.object(admin,'atomic',side_effect=RuntimeError('private outage')):
            result=self.call('admin','patch','/admin/users/doctor-a',json={'isActive':False,'expectedRevision':0})
        self.assertEqual(result.status_code,503);self.assertEqual(update.call_args_list[0].kwargs,{'disabled':True});self.assertEqual(update.call_args_list[-1].kwargs,{'disabled':False});self.assertNotIn('isActive',self.db.data['users']['doctor-a'])
    def test_permission_change_during_request_cannot_disable_another_admin(self):
        self.db.data['users']['other-admin']={'role':'Administrator','isActive':True}
        def change_actor(*args,**kwargs):self.db.data['users']['admin']['isActive']=False
        with patch.object(admin.firebase_auth,'update_user',side_effect=change_actor):
            result=self.call('admin','patch','/admin/users/other-admin',json={'isActive':False,'expectedRevision':0})
        self.assertEqual(result.status_code,403);self.assertTrue(self.db.data['users']['other-admin']['isActive'])
    def test_retired_accounts_cannot_be_reactivated_without_supported_role(self):
        self.assertEqual(self.call('admin','patch','/admin/users/hcw',json={'isActive':True}).status_code,409)
    def test_audit_invalid_limit_is_a_validation_error(self):
        for value in ('bad','0','101','-1'):
            self.assertEqual(self.call('admin','get','/admin/audit-logs?limit='+value).status_code,400)
    def test_audit_missing_index_has_bounded_fallback(self):
        self.db.data['auditLogs']={'a':{'action':'SAMPLE','timestamp':'2026-10-15T00:00:00Z'},'b':{'action':'SAMPLE','timestamp':'2026-10-16T00:00:00Z'}}
        with patch.object(fixtures.Query,'order_by',side_effect=FailedPrecondition('The query requires an index')):
            response=self.call('admin','get','/admin/audit-logs?action=SAMPLE&limit=1')
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['data'][0]['id'],'b')
    def test_audit_failures_are_not_empty_success_or_internal_error_details(self):
        with patch.object(fixtures.Query,'order_by',side_effect=RuntimeError('private path')):
            response=self.call('admin','get','/admin/audit-logs')
        self.assertEqual(response.status_code,503);self.assertNotIn('private path',response.get_data(as_text=True))


class AdminPatientClinicTests(unittest.TestCase):
    def setUp(self):
        self.portal=AdminPortalTests();self.portal.setUp();self.addCleanup(self.portal.doCleanups);self.db=self.portal.db
    def test_admin_created_patient_is_registered_to_the_chosen_clinic(self):
        from services.clinic_registration import clinic_key
        key=clinic_key({'name':'Synthetic Clinic'})
        self.db.data.setdefault('clinics',{})[key]={'name':'Synthetic Clinic','address':'1 Sample St','contact':'000'}
        with patch.object(admin.firebase_auth,'create_user'),patch.object(admin.firebase_auth,'update_user'):
            response=self.portal.create(role='Patient',clinic=key,email='patient@example.test')
        self.assertEqual(response.status_code,201,response.json)
        uid=response.json['data']['id']
        self.assertEqual(self.db.data['patients'][uid]['clinic'],'Synthetic Clinic')
        self.assertEqual(self.db.data['patients'][uid]['clinicId'],key)
    def test_unknown_clinic_is_rejected(self):
        with patch.object(admin.firebase_auth,'create_user'),patch.object(admin.firebase_auth,'update_user'):
            response=self.portal.create(role='Patient',clinic='0'*64,email='patient@example.test')
        self.assertIn(response.status_code,(400,404,503))

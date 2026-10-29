"""Recent-auth refusal before IO and authoritative transaction checks."""
import copy
import time
import unittest
from unittest.mock import Mock,patch
from flask import request
import test_phase1_access as fixtures
from services import audit_events,secretary_invitations
from services.clinical_contract import ClinicalError

class Phase6SecurityTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db;self.app=fixtures.server.app

    def identity(self,uid,stamp):
        if type(stamp) is int:self.fixture.seed_session(uid,stamp,force=True)
        return patch.object(fixtures.auth,'verify_token',return_value={'uid':uid,'auth_time':stamp})

    def commands(self):
        return [('admin','delete','/patients/record-b',{}),
            ('admin','post','/patients/record-b/identity-link',{'accountId':'patient-b'}),
            ('admin','post','/patients/record-b/merge/record-a',{'reason':'Synthetic review'}),
            ('doctor-a','post','/doctors/secretary-invitations/'+'a'*64+'/actions',{'action':'revoke','expectedRevision':0}),
            ('admin','post','/doctors/secretary-invitations/'+'a'*64+'/actions',{'action':'resend','expectedRevision':0})]

    def test_every_new_boundary_refuses_stale_missing_malformed_future_stamps_before_io(self):
        for stamp in (None,True,'fresh',time.time(),int(time.time())-301,int(time.time())+60):
            for actor,method,path,body in self.commands():
                with self.subTest(stamp=stamp,path=path),self.identity(actor,stamp),patch.object(secretary_invitations,'manage') as manage,patch.object(secretary_invitations.auth,'get_user') as provider:
                    original=copy.deepcopy(self.db.data)
                    response=self.fixture.call(actor,method,path,json=body)
                    malformed=type(stamp) is not int or stamp>time.time()+10
                    self.assertEqual(response.status_code,401 if malformed else 428,response.json)
                    if not malformed:self.assertEqual(response.json['code'],'RECENT_AUTH_REQUIRED')
                    manage.assert_not_called();provider.assert_not_called()
                    self.assertEqual(self.db.data,original)

    def test_unprivileged_roles_are_denied_without_a_confirmation_upgrade(self):
        for actor in ('patient-a','secretary','doctor-a'):
            with self.identity(actor,int(time.time())-1000):
                response=self.fixture.call(actor,'delete','/patients/record-b')
                self.assertEqual(response.status_code,403,response.json)
        with self.identity('secretary',int(time.time())-1000):
            self.assertEqual(self.fixture.call('secretary','post','/doctors/secretary-invitations/'+'a'*64+'/actions',json={'action':'revoke'}).status_code,403)

    def test_fresh_archive_and_identity_link_keep_their_original_permissions(self):
        response=self.fixture.call('admin','delete','/patients/record-b')
        self.assertEqual(response.status_code,200,response.json)
        self.assertTrue(self.db.data['patients']['record-b']['isDeleted'])
        response=self.fixture.call('admin','post','/patients/record-a/identity-link',json={'accountId':'patient-a'})
        self.assertEqual(response.status_code,200,response.json)

    def test_fresh_doctor_retains_invitation_cancellation_and_recovery(self):
        with patch.object(secretary_invitations,'manage',return_value={'state':'revoked'}) as manage:
            for action in ('revoke','resend'):
                response=self.fixture.call('doctor-a','post','/doctors/secretary-invitations/'+'a'*64+'/actions',json={'action':action,'expectedRevision':0})
                self.assertEqual(response.status_code,200,response.json)
            self.assertEqual(manage.call_count,2)

    def test_authoritative_role_disable_revision_and_revocation_changes_block_before_writes(self):
        changes=({'role':'Secretary'},{'isActive':False},{'accessRevision':1},{'revokedWebAuthTimes':[123]},{'pendingInvitationId':'pending'})
        for fields in changes:
            with self.subTest(fields=fields),self.app.test_request_context('/api/v1/patients/record-b',method='DELETE'):
                request.user={'uid':'admin','role':'Administrator','auth_time':123};request.account_profile={'role':'Administrator'}
                self.db.data['users']['admin']={'role':'Administrator',**fields}
                operation=Mock()
                with self.assertRaises(ClinicalError) as error:
                    audit_events.audited_operation(self.db,operation)(fixtures.BufferedTransaction())
                self.assertEqual(error.exception.status,403);operation.assert_not_called()

    def test_unchanged_actor_is_read_in_transaction_and_operation_executes_once(self):
        with self.app.test_request_context('/api/v1/patients/record-b',method='DELETE'):
            request.user={'uid':'admin','role':'Administrator','auth_time':123};request.account_profile={'role':'Administrator'}
            operation=Mock(return_value='confirmed')
            result=audit_events.audited_operation(self.db,operation)(fixtures.BufferedTransaction())
            self.assertEqual(result,'confirmed');operation.assert_called_once()

    def test_invitation_actor_role_change_is_rejected_even_between_privileged_roles(self):
        self.db.data['users']['doctor-a']['role']='Administrator'
        with self.assertRaises(ClinicalError) as error:
            secretary_invitations.actor_profile(self.db,{'uid':'doctor-a','role':'Doctor'})
        self.assertEqual(error.exception.status,403)

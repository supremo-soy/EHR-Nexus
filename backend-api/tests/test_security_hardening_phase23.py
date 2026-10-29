"""Doctor permissions and invitations using synthetic accounts and captured mail."""
import copy
import json
import time
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import test_phase1_access as fixtures
from services import secretary_invitations as invitations
from services.clinical_contract import ClinicalError

class SecurityPhase23Tests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db; self.records={}; self.links=[]
        def get(uid):
            if uid not in self.records: raise invitations.auth.UserNotFoundError('synthetic absent')
            return self.records[uid]
        def create(**data):
            self.assertNotIn('password',data)
            if any(r.email==data['email'] for r in self.records.values()):
                raise invitations.auth.EmailAlreadyExistsError('synthetic duplicate',None,None)
            record=SimpleNamespace(uid=data['uid'],email=data['email'],disabled=data.get('disabled',False))
            self.records[record.uid]=record
            return record
        def link(email,settings):
            self.links.append((email,settings.url))
            return 'https://synthetic.example.test/private-setup-marker'
        patches=[patch.object(invitations,'atomic',side_effect=fixtures.memory_atomic),
            patch.object(invitations.auth,'get_user',side_effect=get),patch.object(invitations.auth,'create_user',side_effect=create),
            patch.object(invitations.auth,'generate_password_reset_link',side_effect=link),
            patch.object(invitations.invitation_mail,'configuration',return_value={'origin':'https://clinic.example.test'}),
            patch.object(invitations.invitation_mail,'send_invitation')]
        self.mocks=[p.start() for p in patches]
        for p in patches:self.addCleanup(p.stop)
        self.actor={'uid':'doctor-a','role':'Doctor'}
        self.body={'f_name':'Sample','m_name':'','l_name':'Secretary','email':'staff@example.test','clinic':'General Clinic','idempotencyKey':'synthetic-command-12345'}

    def create(self,actor='doctor-a',**overrides):
        return self.fixture.call(actor,'post','/doctors/create-secretary',json={**self.body,**overrides})

    def proof(self):
        params=parse_qs(urlsplit(self.links[-1][1]).fragment)
        key=params['invitation'][0];row=self.db.data['secretary_invitations'][key]
        return {'invitationId':key,'token':params['token'][0]}, {'uid':row['uid'],'email':row['email'],'auth_time':int(time.time()),'firebase':{'sign_in_provider':'password'}}

    def activation(self,body,decoded):
        with patch('firebase_config.verify_token',return_value=decoded):
            return self.fixture.client.post('/api/v1/doctors/secretary-invitations/activate',headers={'Authorization':'Bearer synthetic'},json=body)

    def test_doctor_invites_without_password_or_public_link_and_pending_cannot_enter(self):
        result=self.create();self.assertEqual(result.status_code,201,result.json)
        self.assertEqual(result.json['data']['deliveryState'],'sent')
        proof,decoded=self.proof();profile=self.db.data['users'][decoded['uid']]
        self.assertFalse(profile['isActive']);self.assertEqual(profile['role'],'Secretary')
        self.assertNotIn(proof['token'],json.dumps(result.json));self.assertNotIn('private-setup-marker',repr(self.db.data))
        self.assertNotIn(proof['token'],repr(self.db.data))
        self.assertEqual(self.fixture.call(decoded['uid'],'get','/profile').status_code,403)
        self.assertEqual(self.create().json['data']['id'],proof['invitationId'])
        self.assertEqual(len(self.records),1);self.assertEqual(self.mocks[-1].call_count,1)

    def test_activation_then_replay_confirms_once_and_cannot_select_role(self):
        self.create();proof,decoded=self.proof()
        result=self.activation(proof,decoded);self.assertEqual(result.status_code,200,result.json)
        profile=copy.deepcopy(self.db.data['users'][decoded['uid']])
        self.assertEqual(profile['role'],'Secretary');self.assertTrue(profile['isActive'])
        self.assertEqual(self.activation(proof,decoded).status_code,200)
        self.assertEqual(self.db.data['users'][decoded['uid']],profile)
        self.assertEqual(self.activation({**proof,'role':'Administrator'},decoded).status_code,400)
        self.assertEqual(self.fixture.call(decoded['uid'],'get','/account').status_code,200)

    def test_expired_revoked_and_wrong_proof_never_activate(self):
        self.create();proof,decoded=self.proof();row=self.db.data['secretary_invitations'][proof['invitationId']]
        for change in ({'token':'z'*43},{'invitationId':'f'*64}):
            self.assertEqual(self.activation({**proof,**change},decoded).status_code,403)
        row['expiresAt']=invitations.now()-timedelta(seconds=1)
        self.assertEqual(self.activation(proof,decoded).status_code,403)
        row['expiresAt']=invitations.now()+timedelta(days=1)
        result=self.fixture.call('doctor-a','post',f"/doctors/secretary-invitations/{proof['invitationId']}/actions",json={'action':'revoke','expectedRevision':row['revision']})
        self.assertEqual(result.status_code,200,result.json)
        self.assertEqual(self.activation(proof,decoded).status_code,403)

    def test_resend_invalidates_old_invitation_and_enforces_cooldown_revision(self):
        self.create();old,decoded=self.proof();row=self.db.data['secretary_invitations'][old['invitationId']]
        path=f"/doctors/secretary-invitations/{old['invitationId']}/actions"
        result=self.fixture.call('doctor-a','post',path,json={'action':'resend','expectedRevision':row['revision']})
        self.assertEqual(result.status_code,429)
        row['lastDeliveryAt']-=timedelta(minutes=2)
        revision=row['revision']
        result=self.fixture.call('doctor-a','post',path,json={'action':'resend','expectedRevision':revision})
        self.assertEqual(result.status_code,200,result.json)
        proof,decoded=self.proof();self.assertNotEqual(old['token'],proof['token'])
        self.assertEqual(self.activation(old,decoded).status_code,403)
        self.assertEqual(self.fixture.call('doctor-a','post',path,json={'action':'revoke','expectedRevision':revision}).status_code,409)
        self.assertEqual(self.activation(proof,decoded).status_code,200)

    def test_wrong_account_provider_old_signin_and_changed_email_are_rejected(self):
        self.create();proof,decoded=self.proof()
        for change in ({'auth_time':int(time.time())-600},{'firebase':{'sign_in_provider':'custom'}},{'email':'other@example.test'}):
            self.assertIn(self.activation(proof,{**decoded,**change}).status_code,(401,403))
        self.records['other']=SimpleNamespace(uid='other',email=decoded['email'],disabled=False)
        self.assertEqual(self.activation(proof,{**decoded,'uid':'other'}).status_code,403)

    def test_no_mail_configuration_means_no_account_or_reservation(self):
        with patch.object(invitations.invitation_mail,'configuration',side_effect=ClinicalError('Not configured',503)):
            self.assertEqual(self.create().status_code,503)
        self.assertFalse(self.records);self.assertFalse(self.db.data.get('secretary_invitations'))

    def test_existing_email_never_adopted_deleted_or_elevated(self):
        self.records['existing']=SimpleNamespace(uid='existing',email=self.body['email'],disabled=False)
        with patch.object(invitations.auth,'delete_user') as delete:
            result=self.create()
        self.assertEqual(result.status_code,409,result.json);delete.assert_not_called()
        self.assertEqual(len(self.records),1);self.assertNotIn('existing',self.db.data['users'])

    def test_delivery_uncertainty_is_durable_not_automatic_replay(self):
        self.mocks[-1].side_effect=RuntimeError('private message body marker')
        result=self.create();self.assertEqual(result.status_code,201,result.json)
        self.assertEqual(result.json['data']['deliveryState'],'unconfirmed')
        self.assertNotIn('private message',repr(self.db.data));self.create()
        self.assertEqual(self.mocks[-1].call_count,1)

    def test_recovery_after_account_create_ack_lost_reuses_reserved_uid(self):
        original=self.mocks[2].side_effect
        def uncertain(**kwargs):original(**kwargs);raise RuntimeError('lost acknowledgement')
        self.mocks[2].side_effect=uncertain
        self.assertEqual(self.create().status_code,503)
        key=next(iter(self.db.data['secretary_invitations']));row=self.db.data['secretary_invitations'][key]
        self.mocks[2].side_effect=original
        result=self.fixture.call('doctor-a','post',f'/doctors/secretary-invitations/{key}/actions',json={'action':'resend','expectedRevision':row['revision']})
        self.assertEqual(result.status_code,200,result.json);self.assertEqual(len(self.records),1)

    def test_actor_ownership_and_clinic_checks_and_password_rejection(self):
        self.assertEqual(self.create(password='must-not-be-accepted').status_code,400)
        self.assertEqual(self.create(clinic='Unrelated clinic').status_code,400)
        for actor in ('patient-a','secretary','hcw'):
            self.assertEqual(self.create(actor=actor).status_code,403)
        self.create();proof,_=self.proof();row=self.db.data['secretary_invitations'][proof['invitationId']]
        self.assertEqual(self.fixture.call('doctor-b','post',f"/doctors/secretary-invitations/{proof['invitationId']}/actions",json={'action':'revoke','expectedRevision':row['revision']}).status_code,403)
        self.assertEqual(self.fixture.call('doctor-b','get','/doctors/secretary-invitations').json['data'],[])

    def test_pending_account_cannot_be_activated_by_admin_profile_or_direct_api(self):
        self.create();proof,decoded=self.proof();profile=self.db.data['users'][decoded['uid']]
        profile['isActive']=True
        self.assertEqual(self.fixture.call(decoded['uid'],'get','/profile').status_code,403)
        self.assertEqual(self.fixture.call('admin','patch',f"/admin/users/{decoded['uid']}",json={'isActive':True}).status_code,409)
        self.assertEqual(self.activation(proof,decoded).status_code,403)

    def test_admin_uses_invitation_not_temporary_password_for_secretary(self):
        result=self.fixture.call('admin','post','/admin/users',json={**self.body,'role':'Secretary'})
        self.assertEqual(result.status_code,201,result.json)
        self.assertFalse(next(v for k,v in self.db.data['users'].items() if k.startswith('invite-'))['isActive'])

    def test_admin_clinical_writes_denied_but_oversight_and_doctor_staff_access_preserved(self):
        for method,path in [('put','/patients/record-a/draft'),('post','/orders'),('put','/orders/a'),('put','/medications/a'),('post','/laboratory'),('post','/laboratory/a/review'),('post','/ai/feedback'),('post','/ai/feedback/a/review'),('post','/ai/correlate'),('post','/ai/suggest')]:
            self.assertEqual(self.fixture.call('admin',method,path,json={}).status_code,403,path)
        self.assertEqual(self.fixture.call('admin','get','/ai/feedback').status_code,200)
        self.assertTrue(any(row.get('action')=='READ_CLINICAL_OVERSIGHT' for row in self.db.data['auditLogs'].values()))
        self.assertEqual(self.fixture.call('doctor-a','get','/doctors/secretary-invitations').status_code,200)

    def test_admin_cannot_mark_document_reviewed_or_submit_clinical_values(self):
        from services.lab_results import document_review,submit_result
        with self.assertRaises(ClinicalError) as denied:document_review(self.db,{'uid':'admin','role':'Administrator'},'a',{'action':'reviewed','expectedRevision':0})
        self.assertEqual(denied.exception.status,403)
        with self.assertRaises(ClinicalError) as denied:submit_result(self.db,{'uid':'admin','role':'Administrator'},{'patientId':'record-a','biomarkers':[{'name':'Synthetic','value':1}]})
        self.assertEqual(denied.exception.status,403)

    def test_inviter_deactivation_or_clinic_change_prevents_activation(self):
        self.create();proof,decoded=self.proof()
        self.db.data['users']['doctor-a']['isActive']=False
        self.assertEqual(self.activation(proof,decoded).status_code,403)
        self.db.data['users']['doctor-a'].update(isActive=True,clinic='Different clinic')
        self.assertEqual(self.activation(proof,decoded).status_code,403)

    def test_live_doctor_permission_check_rejects_demoted_actor(self):
        from services.clinical_permissions import assert_current_doctor
        self.db.data['users']['doctor-a']['role']='Administrator'
        with self.assertRaises(ClinicalError):assert_current_doctor(self.db,self.actor,fixtures.BufferedTransaction())

    def test_delivery_cannot_restore_a_cancelled_invitation_and_audits_have_no_proof(self):
        def cancel_during_delivery(*args):
            proof,_=self.proof();row=self.db.data['secretary_invitations'][proof['invitationId']]
            invitations.manage(self.db,self.actor,proof['invitationId'],{'action':'revoke','expectedRevision':row['revision']})
        self.mocks[-1].side_effect=cancel_during_delivery
        result=self.create();self.assertEqual(result.status_code,201,result.json)
        self.assertEqual(result.json['data']['state'],'revoked')
        proof,decoded=self.proof();self.assertEqual(self.activation(proof,decoded).status_code,403)
        events=list(self.db.data['auditLogs'].values())
        self.assertTrue(any(e['action']=='SECRETARY_INVITATION_REVOKE' for e in events))
        self.assertNotIn(proof['token'],repr(events));self.assertNotIn('staff@example.test',repr(events))

    def test_invitation_budget_limits_new_accounts_but_not_idempotent_retry(self):
        for n in range(10):
            self.assertEqual(self.create(email=f'staff{n}@example.test',idempotencyKey=f'synthetic-command-{n:05}').status_code,201)
        self.assertEqual(self.create().status_code,429)
        self.assertEqual(self.create(email='staff0@example.test',idempotencyKey='synthetic-command-00000').status_code,201)
        self.assertEqual(len(self.records),10)

class InvitationMailTests(unittest.TestCase):
    config={'STAFF_INVITATIONS_ENABLED':'true','STAFF_INVITATION_ORIGIN':'https://clinic.example.test','INVITATION_SMTP_HOST':'smtp.example.test','INVITATION_MAIL_FROM':'clinic@example.test','INVITATION_SMTP_PORT':'465','APP_ENV':'production'}

    def test_configuration_rejects_unsafe_return_origins_and_cleartext_smtp(self):
        from services import invitation_mail as mail
        import os
        for override in ({'STAFF_INVITATION_ORIGIN':'http://clinic.example.test'},{'STAFF_INVITATION_ORIGIN':'https://clinic.example.test/path'},{'INVITATION_SMTP_PORT':'25'},{'STAFF_INVITATIONS_ENABLED':'false'},{'STAFF_INVITATION_ORIGIN':'https://name:password@clinic.example.test'},{'INVITATION_SMTP_USER':'synthetic-user'},{'INVITATION_SMTP_USER':'synthetic-user','INVITATION_SMTP_PASSWORD_FILE':'/synthetic/nonexistent/password'}):
            with self.subTest(override=override),patch.dict(os.environ,{**self.config,**override},clear=True),self.assertRaises(ClinicalError):mail.configuration()

    def test_mail_uses_verified_tls_and_sends_links_only_to_recipient(self):
        from services import invitation_mail as mail
        import os
        for port in ('465','587'):
            with self.subTest(port=port),patch.dict(os.environ,{**self.config,'INVITATION_SMTP_PORT':port},clear=True),patch.object(mail.smtplib,'SMTP_SSL') as secure,patch.object(mail.smtplib,'SMTP') as smtp:
                connection=secure if port=='465' else smtp
                client=connection.return_value.__enter__.return_value;client.send_message.return_value={}
                mail.send_invitation('invited@example.test','https://synthetic.test/setup','https://synthetic.test/activate')
                message=client.send_message.call_args.args[0]
                self.assertEqual(message['To'],'invited@example.test');self.assertNotIn('Bcc',message)
                self.assertIn('https://synthetic.test/setup',message.get_body(preferencelist=('plain',)).get_content())
                html=message.get_body(preferencelist=('html',)).get_content()
                self.assertIn('Set my password',html)
                self.assertIn('Activate my account',html)
                self.assertIn('href="https://synthetic.test/setup"',html)
                self.assertNotIn('Local testing',html)
                if port=='587':client.starttls.assert_called_once();self.assertTrue(client.starttls.call_args.kwargs['context'].check_hostname)
                else:self.assertTrue(connection.call_args.kwargs['context'].check_hostname)

if __name__=='__main__':unittest.main()

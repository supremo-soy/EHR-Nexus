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


def _signature():
    import base64, io
    from PIL import Image, ImageDraw
    image = Image.new('RGBA', (300, 100), (255, 255, 255, 0))
    ImageDraw.Draw(image).line((40, 60, 260, 40), fill=(20, 20, 20, 255), width=4)
    out = io.BytesIO(); image.save(out, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(out.getvalue()).decode()


SIGNATURE = _signature()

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
            return 'https://synthetic.example.test/private-setup-marker?oobCode=synthetic-code'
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
        body={'phone':'0917 000 0005',**body}  # secretaries give a mobile number at activation
        with patch('firebase_config.verify_token',return_value=decoded):
            return self.fixture.client.post('/api/v1/doctors/secretary-invitations/activate',headers={'Authorization':'Bearer synthetic'},json=body)

    def test_activation_requires_a_mobile_number_and_saves_it(self):
        self.create();proof,decoded=self.proof()
        for phone in ('', '123', 'not a number', None):
            result=self.activation({**proof,'phone':phone},decoded)
            self.assertEqual(result.status_code,400,(phone,result.json))
            self.assertFalse(self.db.data['users'][decoded['uid']]['isActive'])
        result=self.activation({**proof,'phone':' +63 917 123 4567 '},decoded);self.assertEqual(result.status_code,200,result.json)
        self.assertEqual(self.db.data['users'][decoded['uid']]['phone'],'+63 917 123 4567')
        listed=self.fixture.call('doctor-a','get','/doctors/secretaries').json['data']
        self.assertEqual([(row['phone'],row['position']) for row in listed if row['email']=='staff@example.test'],[('+63 917 123 4567','secretary')])

    def test_position_is_a_label_set_at_invitation_and_changed_later(self):
        result=self.create(position='nurse');self.assertEqual(result.status_code,201,result.json)
        self.assertEqual(result.json['data']['position'],'nurse')
        proof,decoded=self.proof()
        self.assertEqual(self.db.data['users'][decoded['uid']]['position'],'nurse')
        self.assertEqual(self.db.data['users'][decoded['uid']]['role'],'Secretary')
        self.assertEqual(self.create(idempotencyKey='synthetic-command-99999',email='other@example.test',position='surgeon').status_code,400)
        revision=self.db.data['secretary_invitations'][proof['invitationId']]['revision']
        changed=self.fixture.call('doctor-a','post',f"/doctors/secretary-invitations/{proof['invitationId']}/actions",
                                  json={'action':'set-position','expectedRevision':revision,'position':'receptionist'})
        self.assertEqual(changed.status_code,200,changed.json);self.assertEqual(changed.json['data']['position'],'receptionist')
        self.assertEqual(self.db.data['users'][decoded['uid']]['position'],'receptionist')
        self.assertEqual(self.db.data['users'][decoded['uid']]['role'],'Secretary')
        stale=self.fixture.call('doctor-a','post',f"/doctors/secretary-invitations/{proof['invitationId']}/actions",
                                json={'action':'set-position','expectedRevision':revision,'position':'nurse'})
        self.assertEqual(stale.status_code,409)
        other=self.fixture.call('doctor-b','post',f"/doctors/secretary-invitations/{proof['invitationId']}/actions",
                                json={'action':'set-position','expectedRevision':revision+1,'position':'nurse'})
        self.assertIn(other.status_code,(403,404))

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

    def test_admin_cannot_create_or_invite_secretaries(self):
        before=dict(self.db.data.get('users',{}))
        result=self.fixture.call('admin','post','/admin/users',json={**self.body,'role':'Secretary'})
        self.assertEqual(result.status_code,400,result.json)
        self.assertIn('Staff',result.json['message'])
        self.assertEqual(self.db.data.get('users',{}),before)
        self.assertNotIn('secretary_invitations',{k for k,v in self.db.data.items() if v})

    def test_solo_practice_activation_takes_separate_phone_and_email(self):
        body = {k: v for k, v in self.body.items() if k != 'clinic'} | {'soloPractice': True}
        call = self.fixture.call
        with patch('services.clinic_registration.atomic', side_effect=fixtures.memory_atomic):
            result = call('admin', 'post', '/admin/doctor-invitations', json=body)
            self.assertEqual(result.status_code, 201, result.json)
            key = result.json['data']['id']
            row = self.db.data['doctor_invitations'][key]
            params = parse_qs(urlsplit(self.links[-1][1]).fragment)
            decoded = {'uid': row['uid'], 'email': row['email'], 'auth_time': int(time.time()), 'firebase': {'sign_in_provider': 'password'}}

            def activate(practice):
                with patch('firebase_config.verify_token', return_value=decoded):
                    return self.fixture.client.post('/api/v1/doctors/doctor-invitations/activate',
                        headers={'Authorization': 'Bearer synthetic'},
                        json={'invitationId': key, 'token': params['token'][0], 'specialty': 'Internal Medicine',
                              'prcNumber': 'SYN-123', 'ptrNumber': 'SYN-PTR-123', 'phone': '0917 222 3333', 'signatureUrl': SIGNATURE, 'newClinic': {'name': 'Synthetic Solo Practice', 'address': 'Synthetic address', **practice}})
            for missing in ('ptrNumber', 'phone', 'signatureUrl'):  # PTR, a mobile number and the signature are required
                with patch('firebase_config.verify_token', return_value=decoded):
                    body = {'invitationId': key, 'token': params['token'][0], 'specialty': 'Internal Medicine', 'prcNumber': 'SYN-123',
                            'ptrNumber': 'SYN-PTR-123', 'phone': '0917 222 3333', 'signatureUrl': SIGNATURE,
                            'newClinic': {'name': 'Synthetic Solo Practice', 'address': 'Synthetic address', 'phone': '0917 000 0000'}}
                    body.pop(missing)
                    refused = self.fixture.client.post('/api/v1/doctors/doctor-invitations/activate', headers={'Authorization': 'Bearer synthetic'}, json=body)
                self.assertEqual(refused.status_code, 400, (missing, refused.json))
            self.assertEqual(activate({'phone': '', 'email': ''}).status_code, 400)  # the same phone-or-email rule as the other clinic forms
            self.assertEqual(activate({'phone': '0917 000 0000', 'email': 'not-an-email'}).status_code, 400)
            submitted = activate({'phone': '0917 000 0000', 'email': ''})
            self.assertEqual(submitted.json['data']['state'], 'awaiting-approval', submitted.json)
            pending = call('admin', 'get', '/admin/doctor-invitations').json['data'][0]
            approved = call('admin', 'post', f'/admin/doctor-invitations/{key}/actions', json={'action': 'approve', 'expectedRevision': pending['revision']})
            self.assertEqual(approved.status_code, 200, approved.json)
            clinic = next(iter(self.db.data['clinics'].values()))
            self.assertEqual((clinic['phone'], clinic['email'], clinic['contact']), ('0917 000 0000', '', '0917 000 0000'))
            doctor = self.db.data['users'][row['uid']]
            self.assertEqual((doctor['ptrNumber'], doctor['phone']), ('SYN-PTR-123', '0917 222 3333'))
            self.assertTrue(doctor['signatureUrl'].startswith('data:image/png;base64,'))  # ready to sign once approved
            self.assertEqual((pending['ptrNumber'], pending['phone'], pending['signatureProvided']), ('SYN-PTR-123', '0917 222 3333', True))

    def test_doctor_solo_registration_requires_review_and_supports_a_second_clinic(self):
        clinic = {'name': 'Synthetic Solo Clinic', 'address': 'Synthetic address', 'contact': 'synthetic@example.test'}
        body = {k: v for k, v in self.body.items() if k != 'clinic'} | {'soloPractice': True}
        call = self.fixture.call
        self.assertEqual(call('doctor-a', 'post', '/admin/doctor-invitations', json=body).status_code, 403)
        with patch('services.clinic_registration.atomic', side_effect=fixtures.memory_atomic):
            result = call('admin', 'post', '/admin/doctor-invitations', json=body)
            self.assertEqual(result.status_code, 201, result.json)
            key = result.json['data']['id']
            self.assertEqual(call('admin', 'get', '/admin/clinics').json['data'], [])
            action_path = f'/admin/doctor-invitations/{key}/actions'
            approve = {'action': 'approve', 'expectedRevision': result.json['data']['revision']}
            self.assertEqual(call('admin', 'post', action_path, json=approve).status_code, 409)
            row = self.db.data['doctor_invitations'][key]
            uid = row['uid']
            params = parse_qs(urlsplit(self.links[-1][1]).fragment)
            decoded = {'uid': uid, 'email': row['email'], 'auth_time': int(time.time()), 'firebase': {'sign_in_provider': 'password'}}
            with patch('firebase_config.verify_token', return_value=decoded):
                submitted = self.fixture.client.post('/api/v1/doctors/doctor-invitations/activate',
                    headers={'Authorization': 'Bearer synthetic'},
                    json={'invitationId': key, 'token': params['token'][0], 'specialty': 'Internal Medicine',
                          'prcNumber': 'SYN-123', 'ptrNumber': 'SYN-PTR-123', 'phone': '0917 222 3333', 'signatureUrl': SIGNATURE, 'newClinic': clinic})
            self.assertEqual(submitted.json['data']['state'], 'awaiting-approval', submitted.json)
            self.assertEqual(call('admin', 'get', '/admin/clinics').json['data'], [])
            self.assertEqual(call(uid, 'get', '/account').status_code, 403)
            pending = call('admin', 'get', '/admin/doctor-invitations').json['data'][0]
            approve['expectedRevision'] = pending['revision']
            approved = call('admin', 'post', action_path, json=approve)
            self.assertEqual(approved.status_code, 200, approved.json)
            self.fixture.seed_session(uid, force=True)
            self.assertEqual(call(uid, 'get', '/account').status_code, 200)
            first = call('admin', 'get', '/admin/clinics').json['data'][0]
            self.assertEqual(self.db.data['clinics'][first['id']]['administratorDoctorId'], uid)
            second = call('admin', 'post', '/admin/clinics', json={**clinic, 'name': 'Synthetic Second Clinic'}).json['data']
            for _ in range(2):
                added = call('admin', 'post', f'/admin/doctors/{uid}/clinics', json={'clinicId': second['id']})
                self.assertEqual(added.status_code, 200, added.json)
            self.assertEqual(self.db.data['users'][uid]['managedClinicIds'], [first['id'], second['id']])

    def test_admin_registers_clinic_with_separate_phone_and_email(self):
        call = self.fixture.call
        with patch('services.clinic_registration.atomic', side_effect=fixtures.memory_atomic):
            created = call('admin', 'post', '/admin/clinics', json={'name': 'Phone Email Clinic', 'address': 'Address', 'phone': '0917 000 0000', 'email': 'clinic@example.test'})
            self.assertEqual(created.status_code, 201, created.json)
            row = self.db.data['clinics'][created.json['data']['id']]
            self.assertEqual((row['phone'], row['email'], row['contact']), ('0917 000 0000', 'clinic@example.test', '0917 000 0000 / clinic@example.test'))
            self.assertEqual(call('admin', 'post', '/admin/clinics', json={'name': 'No Contact Clinic', 'address': 'Address', 'phone': '', 'email': ''}).status_code, 400)
            self.assertEqual(call('admin', 'post', '/admin/clinics', json={'name': 'Bad Email Clinic', 'address': 'Address', 'email': 'not-an-email'}).status_code, 400)

    def test_first_invitation_is_reserved_for_new_clinic_admin(self):
        call = self.fixture.call
        with patch('services.clinic_registration.atomic', side_effect=fixtures.memory_atomic):
            created = call('admin', 'post', '/admin/clinics', json={'name': 'New Clinic', 'address': 'Address', 'contact': 'Contact'})
            self.assertEqual(created.status_code, 201, created.json)
            key = created.json['data']['id']
            body = {k: v for k, v in self.body.items() if k != 'clinic'} | {'clinicId': key}
            first = call('admin', 'post', '/admin/doctor-invitations', json=body)
            self.assertEqual(first.status_code, 201, first.json)
            second = call('admin', 'post', '/admin/doctor-invitations', json={**body, 'email': 'second@example.test', 'idempotencyKey': 'second-invitation-12345'})
            self.assertEqual(second.status_code, 201, second.json)
            self.assertEqual(self.db.data['clinics'][key]['firstDoctorInvitationId'], first.json['data']['id'])

    def test_doctor_setup_link_checks_invitation_before_password_setup(self):
        body = {k: v for k, v in self.body.items() if k != 'clinic'} | {'soloPractice': True}
        result = self.fixture.call('admin', 'post', '/admin/doctor-invitations', json=body)
        self.assertEqual(result.status_code, 201, result.json)
        args, kwargs = self.mocks[-1].call_args
        self.assertEqual(kwargs['account_kind'], 'doctor')
        params = parse_qs(urlsplit(args[2]).fragment)
        self.assertEqual(params['oobCode'], ['synthetic-code'])
        proof = {'invitationId': params['invitation'][0], 'token': params['token'][0]}
        check = lambda data: self.fixture.client.post('/api/v1/doctors/doctor-invitations/check-setup', json=data)
        self.assertEqual(check(proof).status_code, 200)
        self.assertEqual(check({**proof, 'token': 'z'*43}).status_code, 403)
        row = self.db.data['doctor_invitations'][proof['invitationId']]
        row['expiresAt'] = invitations.now() - timedelta(seconds=1)
        self.assertEqual(check(proof).status_code, 403)
        row['expiresAt'] = invitations.now() + timedelta(days=1)
        row['state'] = 'revoked'
        self.assertEqual(check(proof).status_code, 403)

    def test_secretary_setup_link_checks_pending_invitation(self):
        self.assertEqual(self.create().status_code, 201)
        args = self.mocks[-1].call_args.args
        params = parse_qs(urlsplit(args[2]).fragment)
        self.assertEqual(params['oobCode'], ['synthetic-code'])
        proof = {'invitationId': params['invitation'][0], 'token': params['token'][0]}
        check = lambda data: self.fixture.client.post('/api/v1/doctors/secretary-invitations/check-setup', json=data)
        self.assertEqual(check(proof).status_code, 200)
        self.assertEqual(check({**proof, 'token': 'z'*43}).status_code, 403)
        row = self.db.data['secretary_invitations'][proof['invitationId']]
        row['expiresAt'] = invitations.now() - timedelta(seconds=1)
        self.assertEqual(check(proof).status_code, 403)
        row['expiresAt'] = invitations.now() + timedelta(days=1)
        row['state'] = 'revoked'
        self.assertEqual(check(proof).status_code, 403)

    def test_cancelled_doctor_invitation_can_be_replaced_without_creating_another_auth_account(self):
        body = {k: v for k, v in self.body.items() if k != 'clinic'} | {'soloPractice': True}
        call = self.fixture.call
        path = '/admin/doctor-invitations'
        first = call('admin', 'post', path, json=body).json['data']
        key = first['id']
        cancelled = call('admin', 'post', f'{path}/{key}/actions',
                         json={'action': 'revoke', 'expectedRevision': first['revision']})
        self.assertEqual(cancelled.status_code, 200, cancelled.json)
        self.assertEqual(call('admin', 'post', path, json=body).json['data']['state'], 'revoked')
        replacement = call('admin', 'post', path, json={**body, 'idempotencyKey': 'replacement-command-12345'})
        self.assertEqual(replacement.status_code, 201, replacement.json)
        second = replacement.json['data']
        self.assertNotEqual(second['id'], key)
        self.assertEqual(second['deliveryState'], 'sent')
        self.assertEqual(len(self.records), 1)
        uid = next(iter(self.records))
        self.assertEqual(self.db.data['users'][uid]['pendingInvitationId'], second['id'])
        self.assertFalse(self.db.data['users'][uid]['isActive'])

    def test_secretary_cannot_read_or_mutate_another_clinics_appointments(self):
        self.db.data['users']['secretary']['clinic'] = 'Synthetic Clinic A'
        self.db.data['patients']['record-a']['clinic'] = 'Synthetic Clinic A'
        self.db.data['patients']['record-b']['clinic'] = 'Synthetic Clinic B'
        appointments = self.db.data['appointments']
        appointments['same-clinic'] = {'clinicName': 'Synthetic Clinic A', 'patientId': 'record-a',
                                       'doctorId': 'doctor-a', 'status': 'pending', 'revision': 0}
        appointments['other-clinic'] = {'clinicName': 'Synthetic Clinic B', 'patientId': 'record-b',
                                        'doctorId': 'doctor-b', 'status': 'pending', 'revision': 0, 'paymentVersion': 1}
        appointments['wrong-patient'] = {**appointments['other-clinic'], 'clinicName': 'Synthetic Clinic A'}
        call = self.fixture.call
        for path in ('/appointments/', '/appointments/?paging=cursor&pageSize=20'):
            result = call('secretary', 'get', path)
            self.assertEqual(result.status_code, 200, result.json)
            self.assertIn('same-clinic', result.get_data(as_text=True))
            self.assertNotIn('other-clinic', result.get_data(as_text=True))
            self.assertNotIn('wrong-patient', result.get_data(as_text=True))
        path = '/appointments/other-clinic'
        self.assertEqual(call('secretary', 'get', path).status_code, 403)
        self.assertEqual(call('secretary', 'put', path, json={'status': 'cancelled', 'expectedRevision': 0}).status_code, 403)
        self.assertEqual(call('secretary', 'get', '/payments/appointments/other-clinic/refund-preview').status_code, 403)
        self.assertEqual(call('secretary', 'get', '/appointments/wrong-patient').status_code, 403)
        self.assertEqual(call('secretary', 'put', '/appointments/wrong-patient', json={'status': 'cancelled', 'expectedRevision': 0}).status_code, 403)
        self.assertEqual(call('secretary', 'get', '/payments/appointments/wrong-patient/refund-preview').status_code, 403)
        payments = call('secretary', 'get', '/payments/worklist')
        self.assertEqual(payments.status_code, 200, payments.json)
        self.assertNotIn('other-clinic', payments.get_data(as_text=True))
        self.assertNotIn('wrong-patient', payments.get_data(as_text=True))
        self.assertEqual(call('secretary', 'put', '/appointments/same-clinic',
                             json={'status': 'cancelled', 'expectedRevision': 0}).status_code, 200)
        self.assertEqual(appointments['other-clinic']['status'], 'pending')

    def test_secretary_cannot_follow_foreign_patient_alias(self):
        self.db.data['users']['secretary']['clinic'] = 'Synthetic Clinic A'
        self.db.data['patients']['record-a']['clinic'] = 'Synthetic Clinic A'
        self.db.data['patients']['record-b'].update(clinic='Synthetic Clinic B', mergedInto='record-a')
        call = self.fixture.call
        self.assertEqual(call('secretary', 'get', '/patients/record-a').status_code, 200)
        self.assertEqual(call('secretary', 'get', '/patients/record-b').status_code, 403)
        self.assertEqual(call('secretary', 'put', '/patients/record-b', json={'f_name': 'Changed'}).status_code, 403)

    def test_unassigned_secretary_cannot_access_legacy_rows_when_clinics_exist(self):
        self.db.data['clinics'] = {'clinic-a': {'name': 'Synthetic Clinic A'}}
        self.assertEqual(self.fixture.call('secretary', 'get', '/patients/').status_code, 403)

    def test_secretary_patient_registration_and_directory_are_clinic_scoped(self):
        from services.operations import directory_fields
        self.db.data['users']['secretary']['clinic'] = 'Synthetic Clinic A'
        call = self.fixture.call
        created = call('secretary', 'post', '/patients/', json={'f_name': 'Synthetic', 'l_name': 'Clinic Patient', 'contactNumber': '0917 000 0003'})
        self.assertEqual(created.status_code, 201, created.json)
        patient_id = created.json['patient']['id']
        self.assertEqual(self.db.data['patients'][patient_id]['clinic'], 'Synthetic Clinic A')
        self.assertEqual(call('secretary', 'get', f'/patients/{patient_id}').status_code, 200)
        foreign = self.db.data['patients']['record-b']
        foreign['clinic'] = 'Synthetic Clinic B'
        for row in self.db.data['patients'].values():
            row.update(directory_fields(row))
        self.db.data.setdefault('operations', {})['directory'] = {'version': 3}
        for path in ('/patients/', '/patients/?directoryMode=indexed&pageSize=10'):
            result = call('secretary', 'get', path)
            self.assertEqual(result.status_code, 200, result.json)
            records = result.json if isinstance(result.json, list) else result.json['patients']
            self.assertEqual([row['id'] for row in records], [patient_id])
        self.assertEqual(call('secretary', 'get', '/patients/record-b').status_code, 403)
        self.assertEqual(call('secretary', 'put', '/patients/record-b', json={'f_name': 'Changed'}).status_code, 403)
        for method in ('get', 'post', 'put'):
            self.assertEqual(call('secretary', method, '/patients/record-b/portal-invitation', json={}).status_code, 403)

    def test_patient_registration_uses_secretary_clinic_id_and_rejects_foreign_clinic(self):
        self.db.data['clinics'] = {'clinic-a': {'name': 'Synthetic Clinic A'}, 'clinic-b': {'name': 'Synthetic Clinic B'}}
        self.db.data['users']['secretary'].update(clinic='Synthetic Clinic A', clinicId='clinic-a')
        body = {'f_name': 'Synthetic', 'l_name': 'Assigned', 'contactNumber': '0917 000 0004'}
        result = self.fixture.call('secretary', 'post', '/patients/', json=body)
        self.assertEqual(result.status_code, 201, result.json)
        saved = self.db.data['patients'][result.json['patient']['id']]
        self.assertEqual((saved['clinic'], saved['clinicId']), ('Synthetic Clinic A', 'clinic-a'))
        foreign = self.fixture.call('secretary', 'post', '/patients/', json={**body, 'clinic': 'Synthetic Clinic B'})
        self.assertEqual(foreign.status_code, 400)

    def test_secretary_cannot_exclude_a_foreign_appointment_from_availability(self):
        self.db.data['users']['secretary']['clinic'] = 'Synthetic Clinic A'
        self.db.data['users']['doctor-b']['affiliations'] = [{'name': 'Synthetic Clinic B', 'type': 'Clinic'}]
        day = fixtures.future_booking_day()
        self.db.data['appointments']['foreign-slot'] = {
            'clinicName': 'Synthetic Clinic B', 'doctorId': 'doctor-b', 'patientId': 'record-b',
            'date': day, 'time': '09:00', 'status': 'pending',
        }
        result = self.fixture.call('secretary', 'get', f'/doctors/availability/doctor-b?date={day}&excludeAppointmentId=foreign-slot')
        self.assertEqual(result.status_code, 403, result.json)

    def test_clinic_scope_blocks_foreign_requests_labs_orders_and_downloads(self):
        from pathlib import Path
        from services.upload_clearance import trusted_generated
        self.db.data['users']['secretary']['clinic'] = 'Synthetic Clinic A'
        self.db.data['users']['doctor-a'].update(
            managedClinicIds=['clinic-a'], affiliations=[{'id': 'clinic-a', 'name': 'Synthetic Clinic A'}])
        self.db.data['patients']['record-a']['clinic'] = 'Synthetic Clinic A'
        self.db.data['patients']['record-b']['clinic'] = 'Synthetic Clinic B'
        for key, patient in [('local', 'record-a'), ('foreign', 'record-b')]:
            row = {'patientId': patient, 'revision': 0, 'doctorId': 'doctor-a'}
            self.db.data.setdefault('requests', {})[key] = {
                **row, 'type': 'Medical Certificate', 'status': 'Pending Review', 'assignedDoctorId': 'doctor-a'}
            self.db.data.setdefault('orders', {})[key] = {**row, 'type': 'Laboratory Request'}
            self.db.data.setdefault('laboratory', {})[key] = {**row, 'test': 'Synthetic test'}
            filename = key + '-clinic.pdf'
            raw = b'%PDF synthetic clinic test'
            Path(self.fixture.directory.name, filename).write_bytes(raw)
            self.db.data.setdefault('uploaded_files', {})[filename] = {
                'ownerId': 'secretary', 'patientId': patient, 'state': 'linked',
                **trusted_generated(raw, 'document_jobs/synthetic')}
        call = self.fixture.call
        for actor in ('secretary', 'doctor-a'):
            for base in ('/requests/', '/laboratory', '/orders'):
                for path in (base, base + '?paging=cursor&pageSize=20'):
                    response = call(actor, 'get', path)
                    self.assertEqual(response.status_code, 200, response.json)
                    self.assertIn('"local"', response.get_data(as_text=True))
                    self.assertNotIn('"foreign"', response.get_data(as_text=True))
            for path in ('/requests/foreign/sources', '/laboratory/foreign', '/orders/foreign', '/upload/foreign-clinic.pdf'):
                self.assertEqual(call(actor, 'get', path).status_code, 403, path)
            local = call(actor, 'get', '/upload/local-clinic.pdf')
            try:
                self.assertEqual(local.status_code, 200)
            finally:
                local.close()
        foreign = call('secretary', 'post', '/requests/foreign/actions', json={'action': 'start', 'expectedRevision': 0})
        self.assertEqual(foreign.status_code, 403, foreign.json)
        own = call('secretary', 'post', '/requests/local/actions', json={'action': 'start', 'expectedRevision': 0})
        self.assertEqual(own.status_code, 200, own.json)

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

    def test_doctor_mail_uses_one_direct_setup_link(self):
        from services import invitation_mail as mail
        import os
        with patch.dict(os.environ, self.config, clear=True), patch.object(mail, 'deliver_message') as send:
            mail.send_invitation('doctor@example.test', 'https://firebase.example.test/reset',
                                 'https://clinic.example.test/doctor/activate#invitation=synthetic&oobCode=code',
                                 account_kind='doctor')
        message = send.call_args.args[0]
        html = message.get_body(preferencelist=('html',)).get_content()
        self.assertIn('Set up my account', html)
        self.assertIn('/doctor/activate#invitation=synthetic&amp;oobCode=code', html)
        self.assertNotIn('https://firebase.example.test/reset', html)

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
                self.assertIn('https://synthetic.test/activate',message.get_body(preferencelist=('plain',)).get_content())
                html=message.get_body(preferencelist=('html',)).get_content()
                self.assertIn('Set up my account',html)
                self.assertIn('href="https://synthetic.test/activate"',html)
                self.assertNotIn('https://synthetic.test/setup',html)
                self.assertNotIn('Local testing',html)
                if port=='587':client.starttls.assert_called_once();self.assertTrue(client.starttls.call_args.kwargs['context'].check_hostname)
                else:self.assertTrue(connection.call_args.kwargs['context'].check_hostname)

if __name__=='__main__':unittest.main()

"""Patient invitation boundaries with synthetic identities and captured mail."""
import time
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import test_phase1_access as fixtures
from services import patient_invitations as invitations


class PatientInvitationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db; self.records = {}; self.links = []
        def get(uid):
            if uid not in self.records: raise invitations.auth.UserNotFoundError('Synthetic absent')
            return self.records[uid]
        def get_by_email(email):
            for record in self.records.values():
                if record.email == email:
                    return record
            raise invitations.auth.UserNotFoundError('Synthetic absent')
        def create(**data):
            self.assertNotIn('password', data)
            if any(row.email == data['email'] for row in self.records.values()): raise invitations.auth.EmailAlreadyExistsError('Synthetic duplicate', None, None)
            row = SimpleNamespace(uid=data['uid'], email=data['email'], disabled=data['disabled']); self.records[row.uid] = row
            return row
        def link(email, settings):
            self.links.append(settings.url); return 'https://synthetic.example.test/password?oobCode=synthetic-code'
        for manager in [patch.object(invitations, 'atomic', side_effect=fixtures.memory_atomic),
                        patch.object(invitations.auth, 'get_user', side_effect=get), patch.object(invitations.auth, 'create_user', side_effect=create),
                        patch.object(invitations.auth, 'get_user_by_email', side_effect=get_by_email),
                        patch.object(invitations.auth, 'generate_password_reset_link', side_effect=link),
                        patch.object(invitations.invitation_mail, 'configuration', return_value={'origin':'https://clinic.example.test'}),
                        patch.object(invitations.invitation_mail, 'send_invitation'),
                        patch.object(invitations.invitation_mail, 'send_patient_clinic_link',
                                     side_effect=lambda email, url, clinic, config: self.links.append(url))]:
            manager.start(); self.addCleanup(manager.stop)

    def send(self, actor='secretary', pid='record-b'):
        return self.fixture.call(actor, 'post', f'/patients/{pid}/portal-invitation', json={})

    def proof(self):
        query = parse_qs(urlsplit(self.links[-1]).fragment); key = query['invitation'][0]
        row = self.db.data['patient_invitations'][key]
        return {'invitationId':key, 'token':query['token'][0]}, {'uid':row['uid'], 'email':row['email'], 'auth_time':int(time.time()), 'firebase':{'sign_in_provider':'password'}}

    def activate(self, proof, identity):
        with patch('firebase_config.verify_token', return_value=identity):
            return self.fixture.client.post('/api/v1/patients/portal-invitations/activate', headers={'Authorization':'Bearer synthetic'}, json=proof)

    def test_registration_link_is_private_and_pending_account_is_blocked(self):
        response = self.send(); self.assertEqual(response.status_code, 201, response.json)
        proof, identity = self.proof()
        self.assertEqual(response.json['invitation']['deliveryState'], 'sent')
        self.assertNotIn(proof['token'], repr(self.db.data)); self.assertNotIn(proof['token'], repr(response.json))
        self.assertFalse(self.db.data['users'][identity['uid']]['isActive'])
        self.assertNotIn('uid', self.db.data['patients']['record-b'])
        self.assertEqual(self.fixture.call(identity['uid'], 'get', '/profile').status_code, 403)
        self.assertEqual(self.send().status_code, 201); self.assertEqual(len(self.links), 1)

    def test_birth_date_must_match_the_record_before_setup_and_locks_after_five_misses(self):
        self.db.data['patients']['record-b']['dob'] = '1990-05-01'
        self.assertEqual(self.send().status_code, 201)
        proof, identity = self.proof()
        check = lambda data: self.fixture.client.post('/api/v1/patients/portal-invitations/check-setup', json=data)
        missing = check(proof)
        self.assertEqual(missing.status_code, 400, missing.json)  # correctable: the page keeps the invitation
        self.assertIn('date of birth', missing.json['message'])
        self.assertEqual(check({**proof, 'birthDate': '1990-05-01'}).status_code, 200)
        for _ in range(3):
            self.assertEqual(check({**proof, 'birthDate': '1991-01-01'}).status_code, 400)
        locked = check({**proof, 'birthDate': '1991-01-01'})  # fifth miss, counting the missing date
        self.assertEqual(locked.status_code, 429, locked.json)
        self.assertEqual(check({**proof, 'birthDate': '1990-05-01'}).status_code, 429)  # even the right date, until resent
        self.assertEqual(self.activate({**proof, 'birthDate': '1990-05-01'}, identity).status_code, 429)
        self.assertFalse(self.db.data['users'][identity['uid']]['isActive'])
        status = self.fixture.call('secretary', 'get', '/patients/record-b/portal-invitation').json
        self.assertTrue(status['invitation']['birthDateLocked'], status)

    def test_activation_also_checks_the_birth_date_and_succeeds_when_it_matches(self):
        self.db.data['patients']['record-b']['dob'] = '1990-05-01'
        self.assertEqual(self.send().status_code, 201)
        proof, identity = self.proof()
        self.assertEqual(self.activate({**proof, 'birthDate': '1985-12-12'}, identity).status_code, 400)
        self.assertFalse(self.db.data['users'][identity['uid']]['isActive'])
        result = self.activate({**proof, 'birthDate': '1990-05-01'}, identity)
        self.assertEqual(result.status_code, 200, result.json)
        self.assertTrue(self.db.data['users'][identity['uid']]['isActive'])

    def test_records_without_an_exact_birth_date_skip_the_check(self):
        self.db.data['patients']['record-b'].pop('dob', None)
        self.assertEqual(self.send().status_code, 201)
        proof, identity = self.proof()
        self.assertEqual(self.activate(proof, identity).status_code, 200)

    def test_new_patient_setup_link_checks_pending_invitation(self):
        self.assertEqual(self.send().status_code, 201)
        args = invitations.invitation_mail.send_invitation.call_args.args
        params = parse_qs(urlsplit(args[2]).fragment)
        self.assertEqual(params['oobCode'], ['synthetic-code'])
        proof = {'invitationId': params['invitation'][0], 'token': params['token'][0]}
        check = lambda data: self.fixture.client.post('/api/v1/patients/portal-invitations/check-setup', json=data)
        self.assertEqual(check(proof).status_code, 200)
        self.assertEqual(check({**proof, 'token': 'z'*43}).status_code, 403)
        row = self.db.data['patient_invitations'][proof['invitationId']]
        row['expiresAt'] = invitations.now() - timedelta(seconds=1)
        self.assertEqual(check(proof).status_code, 403)
        row['expiresAt'] = invitations.now() + timedelta(days=1)
        row['clinicLink'] = True
        self.assertEqual(check(proof).status_code, 403)
        row['clinicLink'] = False
        row['state'] = 'revoked'
        self.assertEqual(check(proof).status_code, 403)

    def test_activation_links_only_invited_record_and_replay_is_idempotent(self):
        self.send(); proof, identity = self.proof()
        self.assertIn('/patient/activate#', self.links[-1])
        for _ in range(2): self.assertEqual(self.activate(proof, identity).status_code, 200)
        self.assertEqual(self.db.data['patients']['record-b']['uid'], identity['uid'])
        self.assertEqual(self.db.data['patients']['record-a']['uid'], 'patient-a')
        self.assertEqual(self.db.data['users'][identity['uid']]['role'], 'Patient')
        self.assertEqual(self.db.data['users'][identity['uid']]['patientId'], 'record-b')
        self.assertEqual(self.fixture.call(identity['uid'], 'get', '/patients/record-a').status_code, 403)

    def test_cancelled_and_expired_invitations_cannot_activate(self):
        self.send(); proof, identity = self.proof()
        row = self.db.data['patient_invitations'][proof['invitationId']]
        row['expiresAt'] -= timedelta(days=3)
        self.assertEqual(self.activate(proof, identity).status_code, 403)
        response = self.fixture.call('secretary', 'put', '/patients/record-b/portal-invitation', json={'action':'revoke','expectedRevision':row['revision']})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.activate(proof, identity).status_code, 403)
        self.assertFalse(self.db.data['users'][identity['uid']]['isActive'])

    def test_active_colleague_resend_hands_over_sponsorship_and_invalidates_old_proof(self):
        self.send(); old, identity = self.proof()
        row = self.db.data['patient_invitations'][old['invitationId']]
        self.db.data['users']['secretary']['isActive'] = False
        self.assertEqual(self.activate(old, identity).status_code,403)
        row['lastDeliveryAt'] -= timedelta(minutes=2)
        response = self.fixture.call('doctor-a','put','/patients/record-b/portal-invitation',json={'action':'resend','expectedRevision':row['revision']})
        self.assertEqual(response.status_code,200,response.json)
        saved = self.db.data['patient_invitations'][old['invitationId']]
        self.assertEqual(saved['inviterId'],'secretary')
        self.assertEqual(saved['deliverySponsorId'],'doctor-a')
        new, identity = self.proof()
        self.assertNotEqual(new['token'],old['token'])
        self.assertEqual(self.activate(old,identity).status_code,403)
        self.assertEqual(self.activate(new,identity).status_code,200)

    def test_inactive_current_sponsor_and_cancelled_resent_link_remain_blocked(self):
        self.send(); old, _ = self.proof()
        row=self.db.data['patient_invitations'][old['invitationId']]
        row['lastDeliveryAt']-=timedelta(minutes=2)
        response=self.fixture.call('doctor-a','put','/patients/record-b/portal-invitation',json={'action':'resend','expectedRevision':row['revision']})
        self.assertEqual(response.status_code,200,response.json)
        new,identity=self.proof()
        self.db.data['users']['doctor-a']['isActive']=False
        self.assertEqual(self.activate(new,identity).status_code,403)
        saved=self.db.data['patient_invitations'][new['invitationId']]
        self.assertEqual(self.fixture.call('secretary','put','/patients/record-b/portal-invitation',json={'action':'revoke','expectedRevision':saved['revision']}).status_code,200)
        self.db.data['users']['doctor-a']['isActive']=True
        self.assertEqual(self.activate(new,identity).status_code,403)

    def test_stale_resend_cannot_change_current_sponsor_or_proof(self):
        self.send(); old,_=self.proof()
        row=self.db.data['patient_invitations'][old['invitationId']]
        row['lastDeliveryAt']-=timedelta(minutes=2)
        expected=row['revision']
        self.assertEqual(self.fixture.call('doctor-a','put','/patients/record-b/portal-invitation',json={'action':'resend','expectedRevision':expected}).status_code,200)
        saved=self.db.data['patient_invitations'][old['invitationId']].copy()
        self.assertEqual(self.fixture.call('doctor-b','put','/patients/record-b/portal-invitation',json={'action':'resend','expectedRevision':expected}).status_code,409)
        self.assertEqual(self.db.data['patient_invitations'][old['invitationId']],saved)

    def test_legacy_link_without_delivery_sponsor_still_uses_active_original_inviter(self):
        self.send();proof,identity=self.proof()
        self.db.data['patient_invitations'][proof['invitationId']].pop('deliverySponsorId')
        self.assertEqual(self.activate(proof,identity).status_code,200)

    def test_existing_identity_is_never_adopted_by_email(self):
        self.records['existing'] = SimpleNamespace(uid='existing', email='shared@example.test', disabled=False)
        self.assertEqual(self.send().status_code, 409)
        self.assertNotIn('uid', self.db.data['patients']['record-b'])
        self.assertNotIn('existing', self.db.data['users'])

    def test_existing_patient_links_second_clinic_only_after_staff_review_and_acceptance(self):
        self.records['patient-a'] = SimpleNamespace(uid='patient-a', email='shared@example.test', disabled=False)
        self.db.data['patients']['record-a']['clinic'] = 'First Clinic'
        sent = self.send()
        self.assertEqual(sent.status_code, 201, sent.json)
        invitation = sent.json['invitation']
        self.assertTrue(invitation['clinicLink'])
        proof, identity = self.proof()
        self.assertEqual(self.activate(proof, identity).status_code, 409)
        self.assertNotIn('uid', self.db.data['patients']['record-b'])
        reviewed = self.fixture.call('secretary', 'put', '/patients/record-b/portal-invitation',
                                     json={'action':'verify-identity', 'expectedRevision':invitation['revision']})
        self.assertEqual(reviewed.status_code, 200, reviewed.json)
        for _ in range(2):
            accepted = self.activate(proof, identity)
            self.assertEqual(accepted.status_code, 200, accepted.json)
            self.assertEqual(accepted.json['data']['state'], 'linked')
        self.assertEqual(self.db.data['users']['patient-a']['patientId'], 'record-a')
        self.assertEqual(self.db.data['patients']['record-b']['uid'], 'patient-a')

    def test_wrong_email_role_or_patient_changes_block_activation(self):
        self.send(); proof, identity = self.proof()
        self.assertEqual(self.activate(proof, {**identity, 'email':'wrong@example.test'}).status_code, 403)
        self.assertEqual(self.activate({**proof, 'role':'Administrator'}, identity).status_code, 400)
        self.db.data['patients']['record-b']['email'] = 'changed@example.test'
        self.assertEqual(self.activate(proof, identity).status_code, 403)

    def test_patient_cannot_create_or_manage_and_linked_record_is_preserved(self):
        self.assertEqual(self.send('patient-a').status_code, 403)
        self.assertEqual(self.send(pid='record-a').status_code, 409)
        self.assertEqual(self.db.data['patients']['record-a']['uid'], 'patient-a')

    def test_existing_profile_link_cannot_be_replaced_even_if_record_uid_is_missing(self):
        self.db.data['users']['legacy-patient'] = {'role':'Patient', 'patientId':'record-b'}
        self.assertEqual(self.send().status_code, 409)
        self.assertEqual(len(self.records), 0)

    def test_resend_rotates_proof_and_stale_commands_are_rejected(self):
        self.send(); old, identity = self.proof()
        row = self.db.data['patient_invitations'][old['invitationId']]
        row['lastDeliveryAt'] -= timedelta(minutes=2)
        expected = row['revision']
        response = self.fixture.call('secretary', 'put', '/patients/record-b/portal-invitation', json={'action':'resend','expectedRevision':expected})
        self.assertEqual(response.status_code, 200, response.json)
        new, identity = self.proof(); self.assertNotEqual(old['token'], new['token'])
        self.assertEqual(self.activate(old, identity).status_code, 403)
        stale = self.fixture.call('secretary', 'put', '/patients/record-b/portal-invitation', json={'action':'revoke','expectedRevision':expected})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.activate(new, identity).status_code, 200)


if __name__ == '__main__': unittest.main()

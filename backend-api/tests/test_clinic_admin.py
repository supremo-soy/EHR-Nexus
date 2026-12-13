"""EHR Nexus admin -> clinic administrator -> doctors and secretaries. Synthetic accounts, captured mail, no provider IO."""
import time
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import test_phase1_access as fixtures
import test_security_hardening_phase23 as base
from services import clinic_applications, secretary_invitations as invitations
from services.clinic_registration import clinic_key
from services.clinical_contract import ClinicalError
from utils.auth import clinic_admin_allowed

APPLICATION = {'clinicName': 'Synthetic Family Clinic', 'address': '1 Sample Street', 'phone': '032 000 0000', 'email': 'front@clinic.test',
               'f_name': 'Casey', 'm_name': '', 'l_name': 'Manager', 'adminEmail': 'Manager@Clinic.test', 'adminPhone': '0917 000 1111',
               'businessPermitNumber': 'BP-2026-0001', 'dohLicenseNumber': '', 'confirmed': True, 'idempotencyKey': 'registration-key-000001'}
PERSON = {'f_name': 'Alex', 'm_name': '', 'l_name': 'Rivera', 'email': 'alex@example.test', 'idempotencyKey': 'invitation-key-000001'}


# Endpoints that work without signing in; each checks its own proof and none reads by account role.
PUBLIC = {'password_reset_email', 'health_check', 'ready_check', 'doctors.activate_secretary_invitation', 'doctors.activate_doctor_invitation',
          'doctors.check_doctor_invitation_setup', 'doctors.check_secretary_invitation_setup', 'patients.activate_patient_invitation',
          'patients.check_patient_invitation_setup', 'payments.webhook'}


class ClinicAdminCase(unittest.TestCase):
    def setUp(self):
        self.base = base.SecurityPhase23Tests(); self.base.setUp(); self.addCleanup(self.base.doCleanups)
        self.db, self.call, self.links = self.base.db, self.base.fixture.call, self.base.links
        for target in ('services.clinic_registration.atomic', 'services.clinic_applications.atomic', 'services.clinic_portal.atomic',
                       'services.clinical_contract.atomic'):
            item = patch(target, side_effect=fixtures.memory_atomic); item.start(); self.addCleanup(item.stop)

    def public(self, path, body):
        return self.base.fixture.client.post('/api/v1' + path, json=body)

    def register(self, **changes):
        return self.public('/clinic/registrations', {**APPLICATION, **changes})

    def waiting(self):
        return self.call('admin', 'get', '/admin/clinic-registrations').json['data']

    def proof(self, collection):
        params = parse_qs(urlsplit(self.links[-1][1]).fragment)
        key = params['invitation'][0]
        row = self.db.data[collection][key]
        decoded = {'uid': row['uid'], 'email': row['email'], 'auth_time': int(time.time()), 'firebase': {'sign_in_provider': 'password'}}
        return {'invitationId': key, 'token': params['token'][0]}, decoded

    def activate(self, path, collection, **profile):
        proof, decoded = self.proof(collection)
        with patch('firebase_config.verify_token', return_value=decoded):
            result = self.base.fixture.client.post('/api/v1' + path, headers={'Authorization': 'Bearer synthetic'}, json={**proof, 'phone': '0917 000 2222', **profile})
        return result, decoded['uid']

    def clinic(self, name='Synthetic Family Clinic', email='manager@clinic.test', key='registration-key-000001'):
        """A verified clinic with an active clinic administrator; returns (clinic id, administrator uid)."""
        self.assertEqual(self.register(clinicName=name, adminEmail=email, idempotencyKey=key).status_code, 201)
        row = next(row for row in self.waiting() if row['clinic']['name'] == name)
        done = self.call('admin', 'post', f"/admin/clinic-registrations/{row['id']}/review", json={'action': 'approve', 'expectedRevision': 0})
        self.assertEqual(done.status_code, 200, done.json)
        result, uid = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations', phone=APPLICATION['adminPhone'])
        self.assertEqual(result.status_code, 200, result.json)
        self.base.fixture.seed_session(uid, force=True)
        return clinic_key({'name': name}), uid

    def doctor(self, admin, **changes):
        """A doctor invited, set up and approved by the clinic administrator."""
        created = self.call(admin, 'post', '/clinic/doctor-invitations', json={**PERSON, **changes})
        self.assertEqual(created.status_code, 201, created.json)
        result, uid = self.activate('/doctors/doctor-invitations/activate', 'doctor_invitations', specialty='Internal Medicine', prcNumber='SYN-1',
                                    ptrNumber='SYN-PTR-1', signatureUrl=base.SIGNATURE)
        self.assertEqual(result.json['data']['state'], 'awaiting-approval', result.json)
        row = next(row for row in self.call(admin, 'get', '/clinic/doctor-invitations').json['data'] if row['id'] == created.json['data']['id'])
        approved = self.call(admin, 'post', f"/clinic/doctor-invitations/{row['id']}/actions", json={'action': 'approve', 'expectedRevision': row['revision']})
        self.assertEqual(approved.status_code, 200, approved.json)
        self.base.fixture.seed_session(uid, force=True)
        return uid, row['id']


class RegistrationTests(ClinicAdminCase):
    def test_patient_accounts_are_scoped_to_the_administrators_clinic(self):
        key, admin = self.clinic()
        clinic = APPLICATION['clinicName']
        self.db.data['users'].update({
            'registered': {'role': 'Patient'},
            'pending-account': {'role': 'Patient', 'pendingInvitationId': 'pending'},
            'other-account': {'role': 'Patient'},
        })
        self.db.data['patients'].update({
            'registered': {'clinicId': key, 'clinicName': clinic, 'uid': 'registered',
                           'name': 'Sample Name Jr.', 'email': 'private@example.test'},
            'pending-account': {'clinicName': clinic, 'uid': 'pending-account', 'name': 'Pending Name'},
            'other-account': {'clinicName': 'Other Clinic', 'uid': 'other-account', 'name': 'Outside Name'},
            'unlinked': {'clinicName': clinic, 'name': 'Unlinked Patient'},
        })
        result = self.call(admin, 'get', '/clinic/patient-accounts')
        self.assertEqual(result.status_code, 200, result.json)
        rows = {row['id']: row for row in result.json['data']['accounts']}
        self.assertEqual(set(rows), {'registered', 'pending-account'})  # other clinics' patients never appear
        self.assertEqual(rows['registered']['name'], 'Sample Name Jr.'); self.assertTrue(rows['pending-account']['invitationPending'])
        self.assertNotIn('dob', rows['registered']); self.assertNotIn('patientId', rows['registered'])  # accounts only
        self.assertEqual(self.call('secretary', 'get', '/clinic/patient-accounts').status_code, 403)

    def test_role_query_returns_only_accounts_of_the_selected_role(self):
        response = self.call('admin', 'get', '/admin/users?role=Doctor')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertTrue(response.json['data'])
        self.assertTrue(all(row['role'] == 'Doctor' for row in response.json['data']))

    def test_optional_suffix_survives_clinic_admin_invitation(self):
        self.assertEqual(self.register(suffix='Jr.').status_code, 201)
        row = self.waiting()[0]
        self.assertEqual(row['suffix'], 'Jr.')
        approved = self.call('admin', 'post', f"/admin/clinic-registrations/{row['id']}/review",
                             json={'action': 'approve', 'expectedRevision': 0})
        self.assertEqual(approved.status_code, 200, approved.json)
        activated, uid = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations', phone=APPLICATION['adminPhone'])
        self.assertEqual(activated.status_code, 200, activated.json)
        self.assertEqual(self.db.data['users'][uid]['name'], 'Casey Manager Jr.')
        self.assertEqual(self.db.data['users'][uid]['suffix'], 'Jr.')

    def test_a_public_registration_creates_no_account_and_sends_no_mail(self):
        users = dict(self.db.data['users'])
        result = self.register()
        self.assertEqual(result.status_code, 201, result.json)
        self.assertEqual(set(result.json['data']), {'reference'})
        self.assertEqual((self.db.data['users'], self.db.data.get('clinics', {}), self.links), (users, {}, []))
        self.assertEqual(self.register().json, result.json)  # a repeated click is the same registration
        self.assertEqual(self.register(address='Another address').status_code, 409)
        self.assertEqual(len(self.db.data['clinic_registrations']), 1)

    def test_the_clinic_administrator_sets_up_with_the_registered_mobile_number(self):
        self.assertEqual(self.register().status_code, 201)
        row = self.waiting()[0]
        self.assertEqual(self.call('admin', 'post', f"/admin/clinic-registrations/{row['id']}/review", json={'action': 'approve', 'expectedRevision': 0}).status_code, 200)
        result, _ = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations', phone='0917 000 9999')
        self.assertEqual(result.status_code, 400, result.json)
        self.assertIn('mobile number you gave', result.json['message'])

    def test_incomplete_or_unconfirmed_registrations_are_refused(self):
        for changes in ({'clinicName': ''}, {'address': ' '}, {'phone': '', 'email': ''}, {'f_name': ''}, {'l_name': ''}, {'adminEmail': 'no'}, {'adminPhone': '12'}, {'adminEmail': 'FRONT@clinic.test'},
                        {'businessPermitNumber': '', 'dohLicenseNumber': ''}, {'businessPermitNumber': '<b>'}, {'confirmed': False}, {'confirmed': 'yes'},
                        {'idempotencyKey': 'short'}, {'role': 'Administrator'}, {'clinicName': 5}):
            with self.subTest(changes=changes):
                self.assertEqual(self.register(**changes).status_code, 400)
        self.assertEqual(self.public('/clinic/registrations', ['x']).status_code, 400)
        self.assertFalse(self.db.data.get('clinic_registrations'))

    def test_registrations_are_limited_per_address_and_in_total(self):
        statuses = [self.register(idempotencyKey=f'registration-key-{n:06d}').status_code for n in range(7)]
        self.assertEqual(statuses, [201] * 5 + [429] * 2)
        self.db.data['operation_budgets'] = {}
        with patch.object(clinic_applications, 'MAX_WAITING', 5):
            self.assertEqual(self.register(idempotencyKey='registration-key-999999').status_code, 429)

    def test_public_answers_do_not_reveal_known_clinics_or_emails(self):
        self.clinic()
        again = self.register(idempotencyKey='registration-key-000002')
        self.assertEqual((again.status_code, set(again.json['data'])), (201, {'reference'}))
        row = self.waiting()[0]
        self.assertTrue(row['sameClinicName'])  # only the reviewer is told
        refused = self.call('admin', 'post', f"/admin/clinic-registrations/{row['id']}/review", json={'action': 'approve', 'expectedRevision': 0})
        self.assertEqual(refused.status_code, 409)
        self.assertEqual(len(self.db.data['clinics']), 1)

    def test_only_the_administrator_reviews(self):
        self.register()
        key = next(iter(self.db.data['clinic_registrations']))
        for actor in ('doctor-a', 'secretary', 'patient-a'):
            self.assertEqual(self.call(actor, 'get', '/admin/clinic-registrations').status_code, 403)
            self.assertEqual(self.call(actor, 'post', f'/admin/clinic-registrations/{key}/review', json={'action': 'approve', 'expectedRevision': 0}).status_code, 403)
        self.assertEqual(self.public(f'/admin/clinic-registrations/{key}/review', {}).status_code, 401)

    def test_refusal_needs_a_reason_and_creates_nothing(self):
        self.register()
        row = self.waiting()[0]
        path = f"/admin/clinic-registrations/{row['id']}/review"
        self.assertEqual(self.call('admin', 'post', path, json={'action': 'reject', 'expectedRevision': 0, 'reason': ''}).status_code, 400)
        self.assertEqual(self.call('admin', 'post', path, json={'action': 'reject', 'expectedRevision': 3, 'reason': 'Permit not found'}).status_code, 409)
        with patch.object(invitations.invitation_mail, 'send_registration_refusal') as mail:
            done = self.call('admin', 'post', path, json={'action': 'reject', 'expectedRevision': 0, 'reason': 'Permit not found'})
        self.assertEqual((done.status_code, done.json['data']['state'], done.json['data']['emailSent']), (200, 'rejected', True))
        self.assertEqual(mail.call_args.args[:3], ('manager@clinic.test', 'Synthetic Family Clinic', 'Permit not found'))
        self.assertFalse(self.db.data.get('clinics'))
        self.assertEqual(self.call('admin', 'post', path, json={'action': 'approve', 'expectedRevision': 1}).status_code, 409)

    def test_approval_creates_the_clinic_and_the_emailed_person_becomes_its_administrator(self):
        key, uid = self.clinic()
        clinic, user = self.db.data['clinics'][key], self.db.data['users'][uid]
        self.assertEqual((clinic['clinicAdminId'], clinic['businessPermitNumber'], clinic['verifiedBy']), (uid, 'BP-2026-0001', 'admin'))
        self.assertEqual((user['role'], user['isActive'], user['clinicAdminOf'], user['email']), ('ClinicAdmin', True, key, 'manager@clinic.test'))
        self.assertIn('/clinic/activate#', self.links[-1][1])
        listed = self.call('admin', 'get', '/admin/clinics').json['data'][0]
        self.assertEqual((listed['clinicAdmin']['state'], listed['clinicAdmin']['email']), ('active', 'manager@clinic.test'))
        self.assertEqual(self.call(uid, 'get', '/clinic/details').json['data']['name'], 'Synthetic Family Clinic')

    def test_approval_survives_an_email_already_in_use(self):
        self.register()
        self.base.records['other'] = type('R', (), {'uid': 'other', 'email': 'manager@clinic.test', 'disabled': False})()
        row = self.waiting()[0]
        done = self.call('admin', 'post', f"/admin/clinic-registrations/{row['id']}/review", json={'action': 'approve', 'expectedRevision': 0})
        self.assertEqual((done.status_code, done.json['data']['state'], done.json['data']['invitation']), (200, 'approved', None))
        self.assertIn('already uses this email', done.json['data']['invitationProblem'])
        key = next(iter(self.db.data['clinics']))
        self.assertEqual(self.call('admin', 'get', '/admin/clinics').json['data'][0]['clinicAdmin']['state'], 'none')
        invited = self.call('admin', 'post', f'/admin/clinics/{key}/administrator', json={**PERSON, 'email': 'second@clinic.test'})
        self.assertEqual(invited.status_code, 201, invited.json)


class ClinicAdministratorInvitationTests(ClinicAdminCase):
    def add_clinic(self):
        return self.call('admin', 'post', '/admin/clinics', json={'name': 'Added Clinic', 'address': 'Address', 'phone': '032 1', 'email': ''}).json['data']['id']

    def test_one_open_invitation_and_one_active_administrator_per_clinic(self):
        key = self.add_clinic()
        path = f'/admin/clinics/{key}/administrator'
        first = self.call('admin', 'post', path, json=PERSON).json['data']
        other = {**PERSON, 'email': 'other@example.test', 'idempotencyKey': 'invitation-key-000002'}
        self.assertEqual(self.call('admin', 'post', path, json=other).status_code, 409)
        actions = f"/admin/clinic-admin-invitations/{first['id']}/actions"
        self.assertEqual(self.call('admin', 'post', actions, json={'action': 'revoke', 'expectedRevision': first['revision']}).status_code, 200)
        self.assertIsNone(self.db.data['clinics'][key]['pendingClinicAdminInvitation'])
        self.assertEqual(self.call('admin', 'post', path, json=other).status_code, 201)
        result, uid = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations', phone=APPLICATION['adminPhone'])
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.call('admin', 'post', path, json={**PERSON, 'email': 'third@example.test', 'idempotencyKey': 'invitation-key-000003'}).status_code, 409)
        # A deactivated administrator can be replaced; the old account loses the clinic.
        self.db.data['users'][uid]['isActive'] = False
        self.assertEqual(self.call('admin', 'post', path, json={**PERSON, 'email': 'third@example.test', 'idempotencyKey': 'invitation-key-000003'}).status_code, 201)
        result, replacement = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations', phone=APPLICATION['adminPhone'])
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.db.data['clinics'][key]['clinicAdminId'], replacement)
        self.db.data['users'][uid]['isActive'] = True
        self.base.fixture.seed_session(uid, force=True)
        self.assertEqual(self.call(uid, 'get', '/clinic/team').status_code, 403)

    def test_an_expired_or_wrong_link_cannot_activate(self):
        key = self.add_clinic()
        self.call('admin', 'post', f'/admin/clinics/{key}/administrator', json=PERSON)
        proof, decoded = self.proof('clinic_admin_invitations')
        self.assertEqual(self.public('/clinic/administrator/check-setup', proof).status_code, 200)
        self.assertEqual(self.public('/clinic/administrator/check-setup', {**proof, 'token': 'z' * 43}).status_code, 403)
        # A proof for one kind of account cannot open another.
        self.assertEqual(self.public('/doctors/doctor-invitations/check-setup', proof).status_code, 403)
        self.db.data['clinic_admin_invitations'][proof['invitationId']]['expiresAt'] = invitations.now() - timedelta(seconds=1)
        result, uid = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations', phone=APPLICATION['adminPhone'])
        self.assertEqual(result.status_code, 403)
        self.assertFalse(self.db.data['users'][uid]['isActive'])

    def test_only_administrators_invite_and_the_role_cannot_be_assigned_directly(self):
        key, uid = self.clinic()
        other = self.add_clinic()
        for actor in (uid, 'doctor-a', 'secretary'):
            self.assertEqual(self.call(actor, 'post', f'/admin/clinics/{other}/administrator', json=PERSON).status_code, 403)
        self.assertEqual(self.call('admin', 'post', '/admin/users', json={'email': 'x@example.test', 'password': 'Synthetic123', 'role': 'ClinicAdmin', 'f_name': 'A', 'l_name': 'B'}).status_code, 400)
        for target, role in (('secretary', 'ClinicAdmin'), (uid, 'Administrator'), (uid, 'Doctor')):
            changed = self.call('admin', 'patch', f'/admin/users/{target}', json={'role': role, 'expectedRevision': self.db.data['users'][target].get('accessRevision', 0)})
            self.assertEqual(changed.status_code, 409, (target, role))


class AccessBoundaryTests(ClinicAdminCase):
    def test_every_other_endpoint_refuses_a_clinic_administrator(self):
        _, uid = self.clinic()
        app = fixtures.server.app
        checked = 0
        for rule in app.url_map.iter_rules():
            if not rule.rule.startswith('/api/v1/') or clinic_admin_allowed(rule.endpoint):
                continue
            path = rule.rule[len('/api/v1'):]
            for argument in rule.arguments:
                path = path.replace(f'<{argument}>', 'record-a').replace(f'<path:{argument}>', 'record-a')
            if rule.endpoint in PUBLIC:
                continue
            for method in rule.methods & {'GET', 'POST', 'PUT', 'PATCH', 'DELETE'}:
                response = self.call(uid, method.lower(), path, json={})
                checked += 1
                self.assertEqual(response.status_code, 403, (method, rule.rule, response.json))
        self.assertGreater(checked, 120)

    def test_allowed_endpoints_are_the_portal_and_the_persons_own_account(self):
        allowed = {rule.endpoint for rule in fixtures.server.app.url_map.iter_rules() if clinic_admin_allowed(rule.endpoint)}
        self.assertEqual({name.split('.')[0] for name in allowed}, {'clinic', 'account', 'notifications', 'profile'})
        self.assertEqual({name for name in allowed if name.startswith('profile.')}, {'profile.get_profile'})
        _, uid = self.clinic()
        for path in ('/account', '/profile', '/clinic/details', '/clinic/team', '/clinic/doctor-invitations', '/clinic/secretary-invitations', '/clinic/doctor-requests'):
            self.assertEqual(self.call(uid, 'get', path).status_code, 200, path)
        self.assertEqual(self.call(uid, 'get', '/account/issues').status_code, 403)

    def test_other_roles_cannot_use_the_clinic_portal(self):
        self.clinic()
        for actor in ('admin', 'doctor-a', 'secretary', 'patient-a'):
            for path in ('/clinic/details', '/clinic/team', '/clinic/doctor-invitations', '/clinic/secretary-invitations'):
                self.assertEqual(self.call(actor, 'get', path).status_code, 403, (actor, path))

    def test_the_patient_filter_gives_a_clinic_administrator_nothing(self):
        from services.clinic_registration import patient_clinics, patient_in_clinics
        _, uid = self.clinic()
        clinics = patient_clinics(self.db, {'uid': uid, 'role': 'ClinicAdmin'})
        for patient in ({}, {'clinic': 'Synthetic Family Clinic'}, {'clinic': 'General Clinic'}):
            self.assertFalse(patient_in_clinics(patient, clinics))


class ClinicTeamTests(ClinicAdminCase):
    def test_clinic_invites_and_approves_its_doctor(self):
        key, admin = self.clinic()
        uid, invitation = self.doctor(admin)
        doctor = self.db.data['users'][uid]
        self.assertEqual((doctor['isActive'], doctor['managedClinicIds'], doctor['clinic'], doctor['prcNumber']), (True, [key], 'Synthetic Family Clinic', 'SYN-1'))
        # The clinic has its own administrator, so no doctor becomes one.
        self.assertNotIn('administratorDoctorId', self.db.data['clinics'][key])
        self.assertFalse(self.call(uid, 'get', '/profile/clinic-details').json['data'][0]['canEdit'])
        team = self.call(admin, 'get', '/clinic/team').json['data']
        self.assertEqual([(row['id'], row['role'], row['isActive']) for row in team], [(uid, 'Doctor', True)])
        # The EHR Nexus administrator neither lists nor manages the clinic's invitations.
        self.assertEqual(self.call('admin', 'get', '/admin/doctor-invitations').json['data'], [])
        self.assertEqual(self.call('admin', 'post', f'/admin/doctor-invitations/{invitation}/actions', json={'action': 'revoke', 'expectedRevision': 9}).status_code, 403)

    def test_a_doctor_waits_for_approval_and_a_cancelled_invitation_can_be_replaced(self):
        _, admin = self.clinic()
        first = self.call(admin, 'post', '/clinic/doctor-invitations', json=PERSON).json['data']
        accounts = len(self.base.records)
        path = f"/clinic/doctor-invitations/{first['id']}/actions"
        self.assertEqual(self.call(admin, 'post', path, json={'action': 'approve', 'expectedRevision': first['revision']}).status_code, 409)
        self.assertEqual(self.call(admin, 'post', path, json={'action': 'revoke', 'expectedRevision': first['revision']}).status_code, 200)
        self.assertEqual(self.call(admin, 'post', '/clinic/doctor-invitations', json=PERSON).json['data']['state'], 'revoked')
        second = self.call(admin, 'post', '/clinic/doctor-invitations', json={**PERSON, 'idempotencyKey': 'invitation-key-000009'})
        self.assertEqual((second.status_code, second.json['data']['deliveryState'], len(self.base.records)), (201, 'sent', accounts))
        self.assertEqual(self.call(admin, 'post', '/clinic/doctor-invitations', json={**PERSON, 'clinicId': 'a' * 64, 'idempotencyKey': 'invitation-key-000010'}).status_code, 400)

    def test_a_secretary_cannot_reuse_a_mobile_number_already_on_an_account(self):
        _, admin = self.clinic()  # the clinic administrator set up with 0917 000 1111
        self.call(admin, 'post', '/clinic/secretary-invitations', json={**PERSON, 'email': 'desk@example.test'})
        taken, uid = self.activate('/doctors/secretary-invitations/activate', 'secretary_invitations', phone='09170001111')
        self.assertEqual(taken.status_code, 409, taken.json)
        self.assertIn('already used by another account', taken.json['message'])
        self.assertFalse(self.db.data['users'][uid].get('isActive'))
        fresh, _ = self.activate('/doctors/secretary-invitations/activate', 'secretary_invitations', phone='0917 000 4444')
        self.assertEqual(fresh.status_code, 200, fresh.json)

    def test_the_same_number_in_international_format_is_still_taken(self):
        _, admin = self.clinic()  # administrator: 0917 000 1111
        self.call(admin, 'post', '/clinic/secretary-invitations', json={**PERSON, 'email': 'desk@example.test'})
        taken, _ = self.activate('/doctors/secretary-invitations/activate', 'secretary_invitations', phone='+63 917 000 1111')
        self.assertEqual(taken.status_code, 409, taken.json)

    def test_the_clinic_administrator_may_type_the_registered_number_in_international_format(self):
        self.assertEqual(self.register().status_code, 201)
        row = self.waiting()[0]
        self.call('admin', 'post', f"/admin/clinic-registrations/{row['id']}/review", json={'action': 'approve', 'expectedRevision': 0})
        result, uid = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations', phone='+63 917 000 1111')
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.db.data['users'][uid]['phoneDigits'], '09170001111')

    def test_a_number_held_by_a_doctor_waiting_for_approval_is_taken(self):
        _, admin = self.clinic()
        self.db.data.setdefault('doctor_invitations', {})['waiting'] = {'state': 'awaiting-approval', 'uid': 'waiting-doctor', 'phone': '0917 000 5555'}
        self.call(admin, 'post', '/clinic/secretary-invitations', json={**PERSON, 'email': 'desk@example.test'})
        taken, _ = self.activate('/doctors/secretary-invitations/activate', 'secretary_invitations', phone='09170005555')
        self.assertEqual(taken.status_code, 409, taken.json)

    def test_clinic_invites_its_secretary_who_then_registers_patients_of_that_clinic(self):
        _, admin = self.clinic()
        body = {**PERSON, 'email': 'desk@example.test', 'position': 'receptionist'}
        created = self.call(admin, 'post', '/clinic/secretary-invitations', json=body)
        self.assertEqual((created.status_code, created.json['data']['position'], created.json['data']['clinic']), (201, 'receptionist', 'Synthetic Family Clinic'))
        result, uid = self.activate('/doctors/secretary-invitations/activate', 'secretary_invitations')
        self.assertEqual(result.status_code, 200, result.json)
        self.base.fixture.seed_session(uid, force=True)
        patient = self.call(uid, 'post', '/patients/', json={'f_name': 'New', 'l_name': 'Patient', 'dob': '1990-01-01', 'gender': 'Female', 'sexAtBirth': 'female',
                                                            'address': 'Synthetic address', 'phone': '0917 000 3333'})
        self.assertIn(patient.status_code, (200, 201), patient.json)
        saved = [row for row in self.db.data['patients'].values() if row.get('l_name') == 'Patient'][0]
        self.assertEqual(saved.get('clinic') or saved.get('clinicName'), 'Synthetic Family Clinic')
        # The clinic administrator still cannot open that patient.
        self.assertEqual(self.call(admin, 'get', '/patients/').status_code, 403)

    def test_clinics_cannot_see_or_manage_each_other(self):
        _, first = self.clinic()
        _, second = self.clinic('Other Clinic', 'other@clinic.test', 'registration-key-000002')
        uid, invitation = self.doctor(first)
        desk = self.call(first, 'post', '/clinic/secretary-invitations', json={**PERSON, 'email': 'desk@example.test'}).json['data']
        self.assertEqual(self.call(second, 'get', '/clinic/team').json['data'], [])
        for path in ('/clinic/doctor-invitations', '/clinic/secretary-invitations'):
            self.assertEqual(self.call(second, 'get', path).json['data'], [])
        for path, key in (('doctor', invitation), ('secretary', desk['id'])):
            self.assertEqual(self.call(second, 'post', f'/clinic/{path}-invitations/{key}/actions', json={'action': 'revoke', 'expectedRevision': 2}).status_code, 403)
        revision = self.db.data['users'][uid]['accessRevision']
        self.assertEqual(self.call(second, 'patch', f'/clinic/team/{uid}', json={'isActive': False, 'expectedRevision': revision}).status_code, 403)
        self.assertEqual(self.call(second, 'post', f'/clinic/team/{uid}/remove', json={'expectedRevision': revision}).status_code, 403)

    def test_clinic_details_belong_to_the_clinic_administrator(self):
        key, admin = self.clinic()
        self.db.data['clinics'][key]['administratorDoctorId'] = 'doctor-a'
        self.db.data['users']['doctor-a'].update(managedClinicIds=[key], affiliations=[{'id': key, 'name': 'Synthetic Family Clinic'}])
        body = {'address': 'New address', 'phone': '032 222 2222', 'email': '', 'expectedRevision': 0}
        self.assertEqual(self.call('doctor-a', 'put', '/profile/clinic-details/' + key, json=body).status_code, 403)
        saved = self.call(admin, 'put', '/clinic/details', json=body)
        self.assertEqual((saved.status_code, saved.json['data']['address'], saved.json['data']['revision']), (200, 'New address', 1))
        self.assertEqual(self.call(admin, 'put', '/clinic/details', json=body).status_code, 409)
        self.assertEqual(self.call(admin, 'put', '/clinic/details', json={**body, 'expectedRevision': 1, 'name': 'Renamed'}).status_code, 400)

    def test_clinic_hours_limit_the_bookings_of_its_doctor(self):
        key, admin = self.clinic()
        uid, _ = self.doctor(admin)
        body = {'address': 'A', 'phone': '1234567', 'email': ''}
        slots = lambda: self.call(uid, 'get', f'/doctors/availability/{uid}?date=2099-12-07').json['slots']
        first = lambda: (slots()[0], slots()[-1])
        before = first()
        for revision, hours in enumerate(({'startTime': '07:00', 'endTime': '20:00'}, {'startTime': '10:00', 'endTime': '12:00'})):
            saved = self.call(admin, 'put', '/clinic/details', json={**body, **hours, 'expectedRevision': revision})
            self.assertEqual((saved.status_code, saved.json['data']['startTime'], saved.json['data']['endTime']), (200, hours['startTime'], hours['endTime']), saved.json)
            from services.scheduling import clinic_hours, working_window
            profile = self.db.data['users'][uid]
            window = working_window(profile, None, clinic_hours(self.db, profile))
            self.assertEqual((f'{window[0] // 60:02}:00', f'{window[1] // 60:02}:00'), (hours['startTime'], hours['endTime']))
        self.assertNotEqual(first(), before)
        self.assertEqual(len(slots()), 4)
        # Hours are kept when a client does not send them, and cleared when both are empty.
        kept = self.call(admin, 'put', '/clinic/details', json={**body, 'expectedRevision': 2})
        self.assertEqual(kept.json['data']['startTime'], '10:00')
        cleared = self.call(admin, 'put', '/clinic/details', json={**body, 'startTime': '', 'endTime': '', 'expectedRevision': 3})
        self.assertEqual((cleared.json['data']['startTime'], first()), ('', before))

    def test_clinic_hours_are_validated_and_belong_to_the_clinic_administrator(self):
        key, admin = self.clinic()
        body = {'address': 'A', 'phone': '1234567', 'email': '', 'expectedRevision': 0}
        for hours in ({'startTime': '18:00', 'endTime': '08:00'}, {'startTime': '08:00'}, {'endTime': '08:00'}, {'startTime': '8', 'endTime': '17:00'}, {'startTime': '08:00', 'endTime': '24:00'}, {'startTime': 8, 'endTime': 17}):
            with self.subTest(hours=hours):
                self.assertEqual(self.call(admin, 'put', '/clinic/details', json={**body, **hours}).status_code, 400)
        self.assertNotIn('startTime', self.db.data['clinics'][key])

    def test_several_clinics_keep_the_doctors_own_hours_and_one_clinic_follows_the_clinic(self):
        from services.scheduling import working_window
        here = {'name': 'Here', 'startTime': '13:00', 'endTime': '16:00'}
        self.assertEqual(working_window({'affiliations': [here]}, 'Here', ('08:00', '20:00'))[:2], (480, 1200))
        self.assertEqual(working_window({'affiliations': [here, {'name': 'There'}]}, 'Here', ('08:00', '15:00'))[:2], (780, 900))
        self.assertEqual(working_window({'affiliations': [here]}, 'Here')[:2], (780, 960))

    def test_a_booked_visit_can_still_be_confirmed_after_the_hours_change(self):
        from services.scheduling import normalize, prepare_booking
        key, admin = self.clinic()
        uid, _ = self.doctor(admin)
        self.db.data['clinics'][key].update(startTime='07:00', endTime='20:00')
        self.db.data['appointments'] = {}
        old = normalize({'patientId': 'record-a', 'doctorId': uid, 'date': '2026-12-07', 'time': '18:00', 'status': 'pending', 'clinicName': 'Synthetic Family Clinic'})
        tx = fixtures.BufferedTransaction()
        prepare_booking(self.db, tx, old, 'x')
        self.db.data['clinics'][key].update(startTime='09:00', endTime='12:00')
        prepare_booking(self.db, tx, normalize({'status': 'confirmed'}, old), 'x', old)
        with self.assertRaises(ClinicalError):
            prepare_booking(self.db, tx, normalize({'time': '18:30'}, old), 'x', old)

    def test_doctor_settings_know_when_the_clinic_is_managed(self):
        _, admin = self.clinic()
        uid, _ = self.doctor(admin)
        details = lambda: self.call(uid, 'get', '/profile/clinic-details').json['data'][0]['managedByClinic']
        self.assertTrue(details())
        self.db.data['users'][uid]['affiliations'].append({'name': 'Other Hospital'})
        self.assertFalse(details())

    def test_doctors_invite_secretaries_only_until_the_clinic_has_an_administrator(self):
        key = self.call('admin', 'post', '/admin/clinics', json={'name': 'General Clinic', 'address': 'Address', 'phone': '032 1', 'email': ''}).json['data']['id']
        self.assertEqual(self.call('doctor-a', 'get', '/doctors/secretary-invitations').json['invitableClinics'], ['General Clinic'])
        self.assertEqual(self.base.create().status_code, 201)
        self.call('admin', 'post', f'/admin/clinics/{key}/administrator', json=PERSON)
        result, _ = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations', phone=APPLICATION['adminPhone'])
        self.assertEqual(result.status_code, 200, result.json)
        refused = self.base.create(email='late@example.test', idempotencyKey='synthetic-command-99999')
        self.assertEqual(refused.status_code, 403)
        self.assertIn('clinic administrator', refused.json['message'])
        self.assertEqual(self.call('doctor-a', 'get', '/doctors/secretary-invitations').json['invitableClinics'], [])

    def test_an_invitation_stops_when_its_clinic_administrator_is_removed(self):
        key, admin = self.clinic()
        self.call(admin, 'post', '/clinic/secretary-invitations', json={**PERSON, 'email': 'desk@example.test'})
        self.db.data['clinics'][key]['clinicAdminId'] = 'someone-else'
        result, uid = self.activate('/doctors/secretary-invitations/activate', 'secretary_invitations')
        self.assertEqual(result.status_code, 403)
        self.assertFalse(self.db.data['users'][uid]['isActive'])


class CheckedLicenseTests(ClinicAdminCase):
    """A doctor opens without a second approval only with the PRC number the clinic administrator checked."""
    def invite(self, admin, **changes):
        return self.call(admin, 'post', '/clinic/doctor-invitations', json={**PERSON, 'prcNumber': '0012345', 'prcChecked': True, **changes})

    def setup_doctor(self, prc='0012345'):
        return self.activate('/doctors/doctor-invitations/activate', 'doctor_invitations', specialty='Internal Medicine', prcNumber=prc,
                             ptrNumber='SYN-PTR-1', signatureUrl=base.SIGNATURE)

    def notices(self, admin):
        return [row['title'] for row in self.db.data.get('notifications', {}).values() if row.get('recipientId') == admin and row.get('kind') == 'doctor-invitation']

    def test_the_same_number_opens_the_account_and_tells_the_clinic(self):
        key, admin = self.clinic()
        created = self.invite(admin)
        self.assertEqual(created.status_code, 201, created.json)
        uid = self.db.data['doctor_invitations'][created.json['data']['id']]['uid']
        self.assertFalse(self.db.data['users'][uid]['isActive'])
        result, uid = self.setup_doctor('12-345')
        self.assertEqual((result.status_code, result.json['data']['state']), (200, 'active'), result.json)
        doctor = self.db.data['users'][uid]
        self.assertEqual((doctor['isActive'], doctor['managedClinicIds'], doctor['prcNumber'], doctor['doctorRegistrationReviewed'], doctor['pendingInvitationId']), (True, [key], '12-345', True, None))
        self.assertTrue(doctor['signatureUrl'] and doctor['ptrNumber'] and doctor['phone'])
        self.assertEqual(self.notices(admin), ['Doctor joined your clinic'])
        saved = self.db.data['doctor_invitations'][created.json['data']['id']]
        self.assertEqual((saved['state'], saved['tokenHash']), ('active', None))
        self.assertTrue(any('ACTIVATE_CHECKED_PRC' in row['action'] for row in self.db.data['auditLogs'].values()))

    def test_a_different_number_is_refused_without_revealing_the_checked_one(self):
        _, admin = self.clinic()
        self.invite(admin)
        result, uid = self.setup_doctor('0099999')
        self.assertEqual(result.status_code, 400, result.json)
        self.assertIn('does not match the one your clinic entered', result.json['message'])
        self.assertNotIn('0012345', result.get_data(as_text=True))
        self.assertFalse(self.db.data['users'][uid]['isActive'])
        matched, _ = self.setup_doctor('0012345')  # entering it again correctly works
        self.assertEqual(matched.status_code, 200, matched.json)

    def test_without_a_checked_number_the_clinic_still_approves(self):
        _, admin = self.clinic()
        self.assertEqual(self.call(admin, 'post', '/clinic/doctor-invitations', json=PERSON).status_code, 201)
        result, uid = self.setup_doctor()
        self.assertEqual((result.json['data']['state'], self.db.data['users'][uid]['isActive']), ('awaiting-approval', False))
        self.assertEqual(self.notices(admin), ['Doctor waiting for approval'])

    def test_an_unconfirmed_or_invalid_number_is_refused(self):
        _, admin = self.clinic()
        for changes in ({'prcChecked': False}, {'prcChecked': 'yes'}, {'prcNumber': ''}, {'prcNumber': '000'}, {'prcNumber': '12'}, {'prcNumber': 'ABC123'}, {'prcNumber': 12345}, {'prcNumber': '1' * 11}):
            with self.subTest(changes=changes):
                self.assertEqual(self.invite(admin, **changes).status_code, 400)
        self.assertFalse(self.db.data.get('doctor_invitations'))
        self.assertEqual(self.call(admin, 'post', '/clinic/secretary-invitations', json={**PERSON, 'prcNumber': '0012345', 'prcChecked': True}).status_code, 400)

    def test_only_the_check_of_the_current_inviter_counts(self):
        _, admin = self.clinic()
        created = self.invite(admin)
        self.db.data['doctor_invitations'][created.json['data']['id']]['prcCheckedBy'] = 'previous-administrator'
        result, uid = self.setup_doctor()
        self.assertEqual((result.json['data']['state'], self.db.data['users'][uid]['isActive']), ('awaiting-approval', False))

    def test_the_doctor_cannot_supply_the_checked_number(self):
        _, admin = self.clinic()
        self.call(admin, 'post', '/clinic/doctor-invitations', json=PERSON)
        proof, decoded = self.proof('doctor_invitations')
        with patch('firebase_config.verify_token', return_value=decoded):
            result = self.base.fixture.client.post('/api/v1/doctors/doctor-invitations/activate', headers={'Authorization': 'Bearer synthetic'}, json={
                **proof, 'phone': '0917 000 2222', 'specialty': 'X', 'prcNumber': '0012345', 'ptrNumber': 'P', 'signatureUrl': base.SIGNATURE, 'checkedPrcNumber': '0012345'})
        self.assertEqual(result.status_code, 400)


class StaffAccessTests(ClinicAdminCase):
    def change(self, admin, uid, active, revision=None):
        revision = self.db.data['users'][uid].get('accessRevision', 0) if revision is None else revision
        with patch('routes.admin.firebase_auth.update_user') as update, patch('routes.admin.firebase_auth.revoke_refresh_tokens') as revoke, \
                patch('services.account_recovery.transact', side_effect=fixtures.memory_atomic):
            response = self.call(admin, 'patch', f'/clinic/team/{uid}', json={'isActive': active, 'expectedRevision': revision})
        return response, update, revoke

    def test_clinic_deactivates_and_restores_its_own_doctor(self):
        key, admin = self.clinic()
        uid, _ = self.doctor(admin)
        response, update, revoke = self.change(admin, uid, False)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual((self.db.data['users'][uid]['isActive'], self.db.data['users'][uid]['accessDisabledByClinic']), (False, key))
        self.assertTrue(revoke.called and update.call_args.kwargs['disabled'])
        self.assertEqual(self.call(uid, 'get', '/account').status_code, 403)
        self.assertTrue(self.call(admin, 'get', '/clinic/team').json['data'][0]['canReactivate'])
        self.assertEqual(self.change(admin, uid, True)[0].status_code, 200)
        self.assertTrue(self.db.data['users'][uid]['isActive'])

    def test_clinic_cannot_restore_an_account_the_administrator_disabled(self):
        _, admin = self.clinic()
        uid, _ = self.doctor(admin)
        self.db.data['users'][uid].update(isActive=False)
        self.assertEqual(self.change(admin, uid, True)[0].status_code, 403)
        self.assertFalse(self.db.data['users'][uid]['isActive'])

    def test_clinic_cannot_touch_administrators_patients_itself_or_stale_rows(self):
        _, admin = self.clinic()
        uid, _ = self.doctor(admin)
        for target in ('admin', 'patient-a', admin, 'doctor-b', 'missing'):
            self.assertEqual(self.change(admin, target, False, 0)[0].status_code if target in self.db.data['users'] or target == 'missing' and
                             self.db.data['users'].setdefault('missing', {}) is not None else 403, 403, target)
        self.assertEqual(self.change(admin, uid, False, 99)[0].status_code, 409)
        for body in ({'isActive': 'no', 'expectedRevision': 1}, {'isActive': False}, {'isActive': False, 'expectedRevision': 1, 'role': 'Administrator'}):
            self.assertEqual(self.call(admin, 'patch', f'/clinic/team/{uid}', json=body).status_code, 400)

    def test_a_doctor_of_two_clinics_is_removed_not_deactivated(self):
        key, admin = self.clinic()
        uid, _ = self.doctor(admin)
        doctor = self.db.data['users'][uid]
        self.assertEqual(self.call(admin, 'post', f'/clinic/team/{uid}/remove', json={'expectedRevision': doctor['accessRevision']}).status_code, 409)
        doctor['managedClinicIds'].append('b' * 64); doctor['affiliations'].append({'id': 'b' * 64, 'name': 'Second Clinic'})
        self.assertEqual(self.change(admin, uid, False)[0].status_code, 409)
        self.db.data['appointments']['soon'] = {'doctorId': uid, 'clinicName': 'Synthetic Family Clinic', 'date': '2999-01-01', 'status': 'confirmed'}
        self.assertEqual(self.call(admin, 'post', f'/clinic/team/{uid}/remove', json={'expectedRevision': doctor['accessRevision']}).status_code, 409)
        self.db.data['appointments']['soon']['status'] = 'cancelled'
        self.assertEqual(self.call(admin, 'post', f'/clinic/team/{uid}/remove', json={'expectedRevision': doctor['accessRevision']}).status_code, 200)
        doctor = self.db.data['users'][uid]
        self.assertEqual((doctor['managedClinicIds'], [a['name'] for a in doctor['affiliations']], doctor['clinic'], doctor['isActive']),
                         (['b' * 64], ['Second Clinic'], 'Second Clinic', True))
        from services.clinic_registration import patient_clinics
        self.assertNotIn('Synthetic Family Clinic', patient_clinics(self.db, {'uid': uid, 'role': 'Doctor'}))


class ExistingDoctorTests(ClinicAdminCase):
    def two_clinics(self):
        first, admin = self.clinic()
        uid, _ = self.doctor(admin)
        second, other = self.clinic('Other Clinic', 'other@clinic.test', 'registration-key-000002')
        return first, second, other, uid

    def test_a_doctor_joins_a_second_clinic_only_by_accepting(self):
        first, second, other, uid = self.two_clinics()
        asked = self.call(other, 'post', '/clinic/doctor-requests', json={'email': ' ALEX@example.test '})
        self.assertEqual(asked.status_code, 201, asked.json)
        self.assertEqual(self.db.data['users'][uid]['managedClinicIds'], [first])
        self.assertTrue(any(row.get('recipientId') == uid and row.get('kind') == 'clinic-request' for row in self.db.data['notifications'].values()))
        request = self.call(uid, 'get', '/doctors/clinic-requests').json['data'][0]
        path = f"/doctors/clinic-requests/{request['id']}"
        self.assertEqual(self.call('doctor-a', 'post', path, json={'action': 'accept', 'expectedRevision': 0}).status_code, 403)
        self.assertEqual(self.call(uid, 'post', path, json={'action': 'accept', 'expectedRevision': 4}).status_code, 409)
        done = self.call(uid, 'post', path, json={'action': 'accept', 'expectedRevision': 0})
        self.assertEqual((done.status_code, done.json['data']['state']), (200, 'accepted'))
        self.assertEqual(self.db.data['users'][uid]['managedClinicIds'], [first, second])
        self.assertEqual([row['id'] for row in self.call(other, 'get', '/clinic/team').json['data']], [uid])
        self.assertEqual(self.call(other, 'post', '/clinic/doctor-requests', json={'email': 'alex@example.test'}).status_code, 409)

    def test_declined_or_cancelled_requests_change_nothing(self):
        first, _, other, uid = self.two_clinics()
        request = self.call(other, 'post', '/clinic/doctor-requests', json={'email': 'alex@example.test'}).json['data']
        self.assertEqual(self.call(other, 'post', f"/clinic/doctor-requests/{request['id']}/cancel", json={}).json['data']['state'], 'cancelled')
        self.assertEqual(self.call(uid, 'post', f"/doctors/clinic-requests/{request['id']}", json={'action': 'accept', 'expectedRevision': 1}).status_code, 409)
        self.assertEqual(self.db.data['users'][uid]['managedClinicIds'], [first])
        self.assertEqual(self.call(other, 'post', '/clinic/doctor-requests', json={'email': 'alex@example.test'}).status_code, 429)
        for email in ('nobody@example.test', '', None, 5):
            self.assertIn(self.call(other, 'post', '/clinic/doctor-requests', json={'email': email}).status_code, (400, 404))

    def test_an_older_doctor_keeps_the_current_clinic_when_joining(self):
        _, other = self.clinic('Other Clinic', 'other@clinic.test', 'registration-key-000002')
        self.db.data['users']['doctor-b'].update(email='older@example.test', clinic='Older Clinic')
        request = self.call(other, 'post', '/clinic/doctor-requests', json={'email': 'older@example.test'}).json['data']
        path = f"/doctors/clinic-requests/{request['id']}"
        self.assertEqual(self.call('doctor-b', 'post', path, json={'action': 'accept', 'expectedRevision': 0}).status_code, 409)
        older = self.call('admin', 'post', '/admin/clinics', json={'name': 'Older Clinic', 'address': 'Address', 'phone': '032 1', 'email': ''}).json['data']['id']
        self.assertEqual(self.call('doctor-b', 'post', path, json={'action': 'accept', 'expectedRevision': 0}).status_code, 200)
        doctor = self.db.data['users']['doctor-b']
        self.assertEqual((doctor['managedClinicIds'], [row['name'] for row in doctor['affiliations']]), ([older, clinic_key({'name': 'Other Clinic'})], ['Older Clinic', 'Other Clinic']))


class OverviewCountTests(ClinicAdminCase):
    """The overview shows counts of this clinic only, and never a patient's name or the reason for a visit."""
    def setUp(self):
        super().setUp()
        item = patch('services.clinic_activity.last_sign_ins', side_effect=lambda uids: {uid: 1764000000000 for uid in uids})
        item.start(); self.addCleanup(item.stop)
        clock = patch('services.clinic_activity.now', return_value=datetime(2026, 11, 25, 17, tzinfo=timezone.utc))  # November 26 in Manila
        clock.start(); self.addCleanup(clock.stop)
        self.db.data['appointments'], self.db.data['patients'] = {}, {}

    def book(self, key, **row):
        self.db.data['appointments'][key] = {'date': '2026-11-26', 'status': 'confirmed', 'patientName': 'Private Person', 'reason': 'private reason', **row}

    def counts(self, admin):
        result = self.call(admin, 'get', '/clinic/activity')
        self.assertEqual(result.status_code, 200, result.json)
        self.assertNotIn('rivate', result.get_data(as_text=True))
        return result.json['data']

    def test_a_new_clinic_counts_nothing(self):
        _, admin = self.clinic()
        data = self.counts(admin)
        self.assertEqual((data['date'], data['patients'], data['doctors'], data['appointments']['today']['total']), ('2026-11-26', {'total': 0, 'newThisMonth': 0}, [], 0))
        self.assertEqual([row['date'] for row in data['appointments']['days']], [f'2026-11-{day}' for day in range(20, 27)])

    def test_appointments_of_this_clinic_by_day_status_and_doctor(self):
        _, admin = self.clinic()
        uid, _ = self.doctor(admin)
        name = 'Synthetic Family Clinic'
        for number, status in enumerate(('confirmed', 'Approved', 'pending', 'pending approval', 'awaiting_payment', 'payment_review', 'completed', 'cancelled', 'declined', 'expired')):
            self.book(f'own-{number}', clinicName=name, doctorId=uid, status=status)
        self.book('quoted', feeQuote={'clinicName': name}, doctorId='doctor-b')
        self.book('untagged', doctorId=uid)
        self.book('first-day', clinicName=name, date='2026-11-20')
        self.book('too-old', clinicName=name, date='2026-11-19')
        self.book('tomorrow', clinicName=name, date='2026-11-27')
        self.book('other', clinicName='Other Clinic', doctorId=uid)
        self.book('disagrees', clinicName=name, feeQuote={'clinicName': 'Other Clinic'})
        self.book('stranger', doctorId='doctor-b')
        self.book('nobody')
        data = self.counts(admin)
        self.assertEqual(data['appointments']['today'], {'confirmed': 4, 'waiting': 4, 'completed': 1, 'cancelled': 3, 'total': 9})
        self.assertEqual([row['count'] for row in data['appointments']['days']], [1, 0, 0, 0, 0, 0, 9])
        self.assertEqual(data['doctors'], [{'id': uid, 'appointmentsToday': 8, 'lastSignInAt': 1764000000000}])

    def test_an_untagged_appointment_of_a_doctor_with_two_clinics_is_not_claimed(self):
        _, admin = self.clinic()
        uid, _ = self.doctor(admin)
        self.db.data['users'][uid]['managedClinicIds'].append('f' * 64)
        self.book('untagged', doctorId=uid)
        self.assertEqual(self.counts(admin)['appointments']['today']['total'], 0)

    def test_patients_of_this_clinic_once_each(self):
        key, admin = self.clinic()
        name, month, before = 'Synthetic Family Clinic', datetime(2026, 11, 1, 1, tzinfo=timezone.utc), datetime(2026, 10, 31, 15, tzinfo=timezone.utc)
        self.db.data['patients'] = {
            'a': {'clinic': name, 'clinicId': key, 'created_at': month, 'name': 'Private Person'}, 'b': {'clinicName': name, 'created_at': before}, 'c': {'clinicId': key},
            'boundary': {'clinic': name, 'created_at': datetime(2026, 10, 31, 16, tzinfo=timezone.utc)},  # November 1 in Manila
            'other': {'clinic': 'Other Clinic', 'created_at': month}, 'mixed': {'clinic': name, 'clinicId': 'f' * 64}, 'untagged': {'created_at': month},
            'merged': {'clinic': name, 'mergedInto': 'a'}, 'deleted': {'clinic': name, 'isDeleted': True}, 'archived': {'clinic': name, 'status': 'Archived'}}
        self.assertEqual(self.counts(admin)['patients'], {'total': 4, 'newThisMonth': 2})

    def test_too_many_patients_is_unknown_and_never_zero(self):
        _, admin = self.clinic()
        with patch('services.clinic_activity.patient_counts', side_effect=ClinicalError('too many', 503)):
            self.assertIsNone(self.counts(admin)['patients'])

    def test_only_the_fields_needed_for_counting_are_read(self):
        from services import clinic_activity
        for field in ('name', 'patientName', 'patient', 'reason', 'notes', 'symptoms', 'patientId'):
            self.assertNotIn(field, clinic_activity.APPOINTMENT_FIELDS + clinic_activity.PATIENT_FIELDS)

    def test_other_roles_and_removed_administrators_are_refused(self):
        key, admin = self.clinic()
        for actor in ('admin', 'doctor-b'):
            self.assertEqual(self.call(actor, 'get', '/clinic/activity').status_code, 403)
        self.db.data['clinics'][key]['clinicAdminId'] = 'someone-else'
        self.assertEqual(self.call(admin, 'get', '/clinic/activity').status_code, 403)


class SignInTimeTests(unittest.TestCase):
    def test_sign_in_times_are_optional(self):
        from services.clinic_activity import last_sign_ins
        with patch('firebase_admin.auth.get_users', side_effect=RuntimeError('offline')):
            self.assertIsNone(last_sign_ins(['a']))
        users = [SimpleNamespace(uid=uid, user_metadata=SimpleNamespace(last_sign_in_timestamp=stamp)) for uid, stamp in (('a', 5), ('b', None))]
        with patch('firebase_admin.auth.get_users', return_value=SimpleNamespace(users=users)) as call:
            self.assertEqual(last_sign_ins(['a', 'b']), {'a': 5})
            self.assertEqual(last_sign_ins([]), {})
        self.assertEqual(call.call_count, 1)


if __name__ == '__main__':
    unittest.main()


class PatientAccessTests(ClinicAdminCase):
    def change(self, admin, uid, active, revision=0):
        with patch('routes.admin.firebase_auth.update_user'), patch('routes.admin.firebase_auth.revoke_refresh_tokens') as revoke,                 patch('services.account_recovery.transact', side_effect=fixtures.memory_atomic):
            response = self.call(admin, 'patch', f'/clinic/patient-accounts/{uid}', json={'isActive': active, 'expectedRevision': revision})
        return response, revoke

    def setup_patients(self, key):
        clinic = APPLICATION['clinicName']
        self.db.data['users'].update({'own': {'role': 'Patient', 'isActive': True, 'accessRevision': 0},
                                      'shared': {'role': 'Patient', 'isActive': True, 'accessRevision': 0},
                                      'outside': {'role': 'Patient', 'isActive': True, 'accessRevision': 0}})
        self.db.data['patients'].update({'own-record': {'clinicId': key, 'clinicName': clinic, 'uid': 'own', 'name': 'Own Patient'},
                                         'shared-here': {'clinicId': key, 'clinicName': clinic, 'uid': 'shared', 'name': 'Shared Patient'},
                                         'shared-there': {'clinicName': 'Other Clinic', 'uid': 'shared', 'name': 'Shared Patient'},
                                         'outside-record': {'clinicName': 'Other Clinic', 'uid': 'outside', 'name': 'Outside Patient'}})

    def test_clinic_deactivates_and_restores_its_own_patient(self):
        key, admin = self.clinic(); self.setup_patients(key)
        response, revoke = self.change(admin, 'own', False)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual((self.db.data['users']['own']['isActive'], self.db.data['users']['own']['accessDisabledByClinic']), (False, key))
        self.assertTrue(revoke.called)
        restored, _ = self.change(admin, 'own', True, 1)
        self.assertEqual(restored.status_code, 200, restored.json)
        self.assertTrue(self.db.data['users']['own']['isActive'])

    def test_an_account_switched_off_by_ehr_nexus_cannot_be_claimed_and_restored_by_the_clinic(self):
        key, admin = self.clinic(); self.setup_patients(key)
        self.db.data['users']['own'].update(isActive=False, accessDisabledByClinic=None)
        refused, _ = self.change(admin, 'own', False)
        self.assertEqual(refused.status_code, 409, refused.json)
        self.assertIsNone(self.db.data['users']['own']['accessDisabledByClinic'])
        self.assertEqual(self.change(admin, 'own', True)[0].status_code, 403)

    def test_other_clinics_patients_and_shared_accounts_are_protected(self):
        key, admin = self.clinic(); self.setup_patients(key)
        self.assertEqual(self.change(admin, 'outside', False)[0].status_code, 403)
        shared, _ = self.change(admin, 'shared', False)
        self.assertEqual(shared.status_code, 409); self.assertIn('another clinic', shared.json['message'])
        self.assertTrue(self.db.data['users']['shared']['isActive'])
        self.assertEqual(self.call('secretary', 'patch', '/clinic/patient-accounts/own', json={'isActive': False, 'expectedRevision': 0}).status_code, 403)

class ReviewFollowUpTests(PatientAccessTests):
    def test_patients_also_at_another_clinic_are_flagged_in_the_list(self):
        key, admin = self.clinic(); self.setup_patients(key)
        rows = {row['id']: row for row in self.call(admin, 'get', '/clinic/patient-accounts').json['data']['accounts']}
        self.assertTrue(rows['shared']['otherClinics']); self.assertFalse(rows['own']['otherClinics'])

    def test_a_staff_phone_change_in_settings_is_checked_and_recorded(self):
        _, admin = self.clinic()  # administrator: 0917 000 1111
        from unittest.mock import patch
        import test_phase1_access as base
        self.db.data['users']['doctor-b'].update(phone='0918 222 3333', phoneDigits='09182223333')
        revision = self.db.data['users'][admin].get('revision', 0)
        taken = self.call(admin, 'put', '/account', json={'phone': '+63 918 222 3333', 'expectedRevision': revision})
        self.assertEqual(taken.status_code, 409, taken.json)
        moved = self.call(admin, 'put', '/account', json={'phone': '0918 555 6666', 'expectedRevision': revision})
        self.assertEqual(moved.status_code, 200, moved.json)
        self.assertEqual(self.db.data['users'][admin]['phoneDigits'], '09185556666')

class SharedPhoneTests(PatientAccessTests):
    def test_staff_may_share_a_family_phone_with_a_patient(self):
        _, admin = self.clinic()
        self.db.data['users']['family-patient'] = {'role': 'Patient', 'phone': '0917 000 7777', 'phoneDigits': '09170007777'}
        self.call(admin, 'post', '/clinic/secretary-invitations', json={**PERSON, 'email': 'desk@example.test'})
        result, _ = self.activate('/doctors/secretary-invitations/activate', 'secretary_invitations', phone='+63 917 000 7777')
        self.assertEqual(result.status_code, 200, result.json)

    def test_a_waiting_doctors_number_is_matched_whatever_the_format(self):
        _, admin = self.clinic()
        self.db.data.setdefault('doctor_invitations', {})['waiting'] = {'state': 'awaiting-approval', 'uid': 'waiting-doctor',
                                                                       'phone': '(0917) 000-5555', 'phoneDigits': '09170005555'}
        self.call(admin, 'post', '/clinic/secretary-invitations', json={**PERSON, 'email': 'desk@example.test'})
        taken, _ = self.activate('/doctors/secretary-invitations/activate', 'secretary_invitations', phone='09170005555')
        self.assertEqual(taken.status_code, 409, taken.json)


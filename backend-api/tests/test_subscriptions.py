"""Clinic subscriptions in PayMongo test mode: plans, limits, payment, grace and read-only. Synthetic data, mocked provider."""
import copy
import hashlib
import hmac
import json
import os
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4
import test_clinic_admin as clinic_case
import test_phase1_access as fixtures
from services import subscriptions as plans
from services.appointment_billing import instant, now
from services.clinic_registration import clinic_key

NAME = 'Synthetic Family Clinic'


class SubscriptionCase(clinic_case.ClinicAdminCase):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, {'PAYMENTS_MODE': 'sandbox', 'PAYMENTS_SANDBOX_ENABLED': 'true', 'PAYMONGO_SECRET_KEY': 'sk_test_synthetic',
                                      'PAYMONGO_WEBHOOK_SECRET': 'whsk_synthetic', 'PAYMENTS_RETURN_ORIGIN': 'http://localhost:5173'})
        env.start(); self.addCleanup(env.stop)
        self.sessions = {}
        for target, effect in (('services.subscriptions.atomic', fixtures.memory_atomic), ('services.subscription_payments.atomic', fixtures.memory_atomic),
                               ('services.paymongo_checkout.create_session', self.create_session), ('services.paymongo_checkout.get_checkout', self.get_session)):
            item = patch(target, side_effect=effect); setattr(self, target.split('.')[-1], item.start()); self.addCleanup(item.stop)

    def create_session(self, attempt_id, description, item, amount, currency, return_path):
        key = f'cs_{len(self.sessions)}'
        self.sessions[key] = {'id': key, 'type': 'checkout_session', 'attributes': {'livemode': False, 'reference_number': attempt_id, 'status': 'active',
            'checkout_url': 'https://checkout.paymongo.com/' + key, 'payments': []}}
        return copy.deepcopy(self.sessions[key])

    def get_session(self, key):
        return copy.deepcopy(self.sessions[key])

    def clinic(self, *args, **kwargs):
        self.key, self.admin = super().clinic(*args, **kwargs)
        return self.key, self.admin

    def set(self, **changes):
        self.db.data['clinic_subscriptions'][self.key].update(changes)

    def ended(self, days_ago, **changes):
        self.set(periodEnd=(now() - timedelta(days=days_ago)).isoformat(), **changes)

    def row(self):
        return self.db.data['clinic_subscriptions'][self.key]

    def checkout(self, plan='basic', interval='monthly', **extra):
        return self.call(self.admin, 'post', '/clinic/subscription/checkout', json={'plan': plan, 'interval': interval, 'idempotencyKey': str(uuid4()), **extra})

    def pay(self, key='cs_0', amount=99900, payment='pay_0', **extra):
        self.sessions[key]['attributes']['payments'] = [{'id': payment, 'attributes': {'status': 'paid', 'amount': amount, 'currency': 'PHP', 'livemode': False,
            'paid_at': int(time.time()), 'source': {'type': 'gcash'}, **extra}}]

    def webhook(self, key='cs_0', event_id='evt_1', secret=b'whsk_synthetic'):
        raw = json.dumps({'data': {'id': event_id, 'type': 'event', 'attributes': {'type': 'checkout_session.payment.paid', 'livemode': False, 'data': {'id': key}}}}).encode()
        stamp = str(int(time.time()))
        digest = hmac.new(secret, stamp.encode() + b'.' + raw, hashlib.sha256).hexdigest()
        return self.base.fixture.client.post('/api/v1/payments/webhook', data=raw, content_type='application/json', headers={'Paymongo-Signature': f't={stamp},te={digest},li='})

    def overview(self):
        return self.call(self.admin, 'get', '/clinic/subscription').json['data']

    def staff(self):
        """The fixture's doctor, secretary and patient become members of the clinic."""
        self.db.data['users']['doctor-a'].update(managedClinicIds=[self.key], affiliations=[{'id': self.key, 'name': NAME}], clinic=NAME, isActive=True)
        self.db.data['users']['secretary'].update(clinic=NAME)
        self.db.data['patients']['record-a'].update(clinic=NAME, f_name='Synthetic', l_name='A')


class PlanTests(SubscriptionCase):
    def test_the_plan_file_is_valid_and_yearly_costs_ten_months(self):
        rules = plans.catalog()
        self.assertEqual([p['id'] for p in rules['plans'].values()], ['trial', 'basic', 'pro'])
        for plan in ('basic', 'pro'):
            self.assertEqual(rules['plans'][plan]['yearlyMinor'], rules['plans'][plan]['monthlyMinor'] * 10)
        for field in plans.LIMITS:  # a larger plan never allows less
            values = [rules['plans'][plan][field] for plan in ('trial', 'basic', 'pro')]
            self.assertEqual(values, sorted(values))

    def test_a_new_clinic_starts_its_trial_when_its_administrator_activates(self):
        self.register()
        self.assertFalse(self.db.data.get('clinic_subscriptions'))
        self.db.data['clinic_registrations'] = {}
        self.db.data['operation_budgets'] = {}
        self.clinic()
        data = self.overview()
        self.assertEqual((data['status'], data['plan'], data['limits']), ('trial', 'trial', {'doctors': 2, 'secretaries': 1, 'labReads': 50, 'aiUses': 100}))
        self.assertAlmostEqual((instant(data['periodEnd']) - now()).total_seconds(), 30 * 86400, delta=60)

    def test_replacing_the_administrator_does_not_give_a_second_trial(self):
        self.clinic()
        self.ended(60)
        before = dict(self.row())
        self.db.data['users'][self.admin]['isActive'] = False
        self.call('admin', 'post', f'/admin/clinics/{self.key}/administrator', json=clinic_case.PERSON)
        result, _ = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations')
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.row(), before)

    def test_clinics_from_before_subscriptions_have_no_limits(self):
        key = 'e' * 64
        self.db.data['clinics'] = {key: {'name': 'Earlier Clinic', 'address': 'A', 'contact': 'C'}}
        self.call('admin', 'post', f'/admin/clinics/{key}/administrator', json=clinic_case.PERSON)
        result, uid = self.activate('/clinic/administrator/activate', 'clinic_admin_invitations')
        self.assertEqual(result.status_code, 200, result.json)
        self.assertFalse(self.db.data.get('clinic_subscriptions'))
        self.base.fixture.seed_session(uid, force=True)
        self.key, self.admin = key, uid
        self.assertEqual(self.overview()['status'], 'not-started')
        self.assertIsNone(plans.blocked(self.db, key))
        for n in range(4):
            sent = self.call(uid, 'post', '/clinic/doctor-invitations', json={**clinic_case.PERSON, 'email': f'd{n}@example.test', 'idempotencyKey': f'invitation-many-{n:04d}'})
            self.assertEqual(sent.status_code, 201, sent.json)

    def test_status_moves_from_active_to_grace_to_read_only(self):
        self.clinic()
        for days, status in ((-1, 'trial'), (0.1, 'grace'), (6.9, 'grace'), (7.1, 'read-only')):
            self.ended(days)
            self.assertEqual(self.overview()['status'], status, days)
        self.ended(-1, plan='basic')
        self.assertEqual(self.overview()['status'], 'active')

    def test_months_are_calendar_months(self):
        start = datetime(2026, 1, 31, 2, 0, tzinfo=timezone.utc)
        self.assertEqual(plans.add_months(start, 1).date().isoformat(), '2026-02-28')
        self.assertEqual(plans.add_months(start, 12).date().isoformat(), '2027-01-31')
        self.assertEqual(plans.add_months(datetime(2028, 2, 29, 2, tzinfo=timezone.utc), 12).date().isoformat(), '2029-02-28')

    def test_periods_extend_and_convert_without_losing_paid_days(self):
        at = datetime(2026, 11, 1, 2, tzinfo=timezone.utc)
        row = {'plan': 'basic', 'periodStart': (at - timedelta(days=20)).isoformat(), 'periodEnd': (at + timedelta(days=10)).isoformat(), 'monthlyMinor': 99900, 'revision': 4}
        same = plans.paid_period(row, 'basic', 'monthly', at)
        self.assertEqual((same['periodEnd'], same['revision']), (plans.add_months(at + timedelta(days=10), 1).isoformat(), 5))
        up = instant(plans.paid_period(row, 'pro', 'monthly', at)['periodEnd'])
        self.assertAlmostEqual((up - plans.add_months(at, 1)).total_seconds() / 86400, 10 * 99900 / 249900, delta=1)
        ended = {**row, 'periodEnd': (at - timedelta(days=3)).isoformat()}
        self.assertEqual(instant(plans.paid_period(ended, 'basic', 'monthly', at)['periodEnd']), plans.add_months(at - timedelta(days=3), 1))  # grace days are not free
        self.assertEqual(instant(plans.paid_period({**row, 'periodEnd': (at - timedelta(days=30)).isoformat()}, 'basic', 'monthly', at)['periodEnd']), plans.add_months(at, 1))
        trial = {'plan': 'trial', 'periodStart': at.isoformat(), 'periodEnd': (at + timedelta(days=25)).isoformat(), 'monthlyMinor': 0, 'revision': 0}
        self.assertEqual(instant(plans.paid_period(trial, 'pro', 'yearly', at)['periodEnd']), plans.add_months(at, 12))


class PaymentTests(SubscriptionCase):
    def setUp(self):
        super().setUp()
        self.clinic()

    def test_a_verified_test_payment_activates_the_plan_once(self):
        made = self.checkout()
        self.assertEqual((made.status_code, made.json['data']['mode']), (200, 'sandbox'), made.json)
        self.assertTrue(made.json['data']['checkoutUrl'].startswith('https://checkout.paymongo.com/'))
        self.assertEqual(self.overview()['plan'], 'trial')  # opening a checkout changes nothing
        self.pay()
        self.assertEqual(self.webhook().json['subscription'], 'basic')
        data = self.overview()
        self.assertEqual((data['status'], data['plan'], data['interval'], len(data['payments'])), ('active', 'basic', 'monthly', 1))
        path = '/clinic/subscription/payments/' + data['payments'][0]['id'] + '/receipt'
        receipt = self.call(self.admin, 'get', path)
        self.assertEqual(receipt.status_code, 200)
        self.assertTrue(receipt.data.startswith(b'%PDF'))
        self.assertEqual(self.call('patient-a', 'get', path).status_code, 403)
        end = data['periodEnd']
        self.assertTrue(self.webhook().json['duplicate'])
        self.assertTrue(self.webhook(event_id='evt_2').json['duplicate'])
        self.call(self.admin, 'post', '/clinic/subscription/check-payment', json={})
        self.assertEqual((self.overview()['periodEnd'], len(self.db.data['subscription_payments'])), (end, 1))

    def test_yearly_pro(self):
        self.checkout('pro', 'yearly'); self.pay(amount=2499000)
        self.assertEqual(self.webhook().status_code, 200)
        self.assertGreater(instant(self.overview()['periodEnd']), now() + timedelta(days=360))

    def test_anything_that_does_not_match_changes_nothing(self):
        self.checkout()
        before = dict(self.row())
        for extra in ({'amount': 100}, {'currency': 'USD'}, {'livemode': True}, {'source': {'type': 'bank'}}, {'status': 'failed'}):
            self.pay(**extra)
            self.assertEqual(self.webhook().status_code, 409, extra)
        self.pay()
        self.assertEqual(self.webhook(secret=b'wrong').status_code, 401)
        self.sessions['cs_0']['attributes']['payments'] *= 2
        self.assertEqual(self.webhook().status_code, 409)
        self.assertEqual(self.row(), before)
        self.assertFalse(self.db.data.get('subscription_payments'))

    def test_a_payment_cannot_pay_twice_or_for_an_appointment(self):
        self.checkout(); self.pay(); self.webhook()
        self.checkout('pro'); self.pay('cs_1', 249900, 'pay_0')
        self.assertEqual(self.webhook('cs_1', 'evt_9').status_code, 409)
        self.db.data['appointment_payments'] = {'pay_7': {'attemptId': 'other'}}
        self.pay('cs_1', 249900, 'pay_7')
        self.assertEqual(self.webhook('cs_1', 'evt_10').status_code, 409)
        self.assertEqual(self.overview()['plan'], 'basic')

    def test_the_same_unpaid_choice_reuses_its_checkout(self):
        first = self.checkout().json['data']
        self.assertEqual(self.checkout().json['data'], first)
        self.assertEqual(len(self.sessions), 1)
        self.assertNotEqual(self.checkout('pro').json['data']['checkoutUrl'], first['checkoutUrl'])

    def test_a_lost_provider_answer_never_creates_a_second_checkout(self):
        key = str(uuid4())
        self.get_checkout.side_effect = RuntimeError('lost')
        self.assertEqual(self.checkout(idempotencyKey=key).status_code, 502)
        self.get_checkout.side_effect = self.get_session
        again = self.checkout(idempotencyKey=key)
        self.assertEqual((again.status_code, len(self.sessions)), (200, 1), again.json)

    def test_a_lost_callback_is_found_by_check_payment_or_the_daily_run(self):
        self.checkout()
        self.assertFalse(self.call(self.admin, 'post', '/clinic/subscription/check-payment', json={}).json['data']['paymentFound'])
        self.pay()
        found = self.call(self.admin, 'post', '/clinic/subscription/check-payment', json={}).json['data']
        self.assertEqual((found['paymentFound'], found['plan']), (True, 'basic'))
        self.checkout('pro'); self.pay('cs_1', 249900, 'pay_1')
        plans.daily_maintenance(self.db)
        self.assertEqual(self.overview()['plan'], 'pro')

    def test_return_after_webhook_reports_the_verified_checkout(self):
        attempt = self.checkout().json['data']['attemptId']
        self.pay()
        self.assertEqual(self.webhook().status_code, 200)
        response = self.call(self.admin, 'post', '/clinic/subscription/check-payment', json={'attemptId': attempt})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertTrue(response.json['data']['paymentFound'])
        self.assertEqual(len(response.json['data']['payments']), 1)
        unknown = self.call(self.admin, 'post', '/clinic/subscription/check-payment', json={'attemptId': '0' * 64})
        self.assertEqual(unknown.status_code, 404)

    def test_clinic_check_recovers_older_pending_checkout_after_newer_one_already_paid(self):
        first = self.checkout().json['data']['attemptId']
        second = self.checkout('pro').json['data']['attemptId']
        attempts = self.db.data['subscription_payment_attempts']
        attempts[first]['createdAt'] = (now() - timedelta(hours=1)).isoformat()
        self.pay('cs_1', 249900, 'pay_1')
        self.assertEqual(self.webhook('cs_1').status_code, 200)
        self.assertEqual(attempts[second]['state'], 'paid')

        path = '/clinic/subscription/check-payment'
        waiting = self.call(self.admin, 'post', path, json={}).json['data']
        self.assertFalse(waiting['paymentFound'])
        self.assertTrue(waiting['paymentWaiting'])

        self.pay()
        recovered = self.call(self.admin, 'post', path, json={}).json['data']
        self.assertTrue(recovered['paymentFound'])
        self.assertEqual(len(recovered['payments']), 2)

    def test_exact_check_reports_expired_checkout_without_confirming_another(self):
        attempt = self.checkout().json['data']['attemptId']
        self.sessions['cs_0']['attributes']['status'] = 'expired'
        self.checkout('pro')
        response = self.call(self.admin, 'post', '/clinic/subscription/check-payment', json={'attemptId': attempt})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['data']['checkoutState'], 'closed')
        self.assertTrue(response.json['data']['paymentWaiting'])
        self.assertFalse(response.json['data']['paymentFound'])

    def test_invalid_choices_and_unconfigured_checkout(self):
        for body in ({'plan': 'trial'}, {'plan': 'gold'}, {'interval': 'weekly'}, {'idempotencyKey': 'x'}, {'amountMinor': 1}):
            self.assertEqual(self.checkout(**body).status_code, 400, body)
        with patch.dict(os.environ, {'PAYMENTS_SANDBOX_ENABLED': 'false'}):
            self.assertEqual(self.checkout().status_code, 503)
            self.assertFalse(self.overview()['checkoutAvailable'])
        self.assertFalse(self.sessions)

    def test_a_smaller_plan_is_refused_while_too_many_accounts_are_active(self):
        for n in range(3):
            self.db.data['users'][f'd{n}'] = {'role': 'Doctor', 'isActive': True, 'managedClinicIds': [self.key]}
        refused = self.checkout('basic')
        self.assertEqual(refused.status_code, 409)
        self.assertIn('3 doctors', refused.json['message'])
        self.assertEqual(self.checkout('pro').status_code, 200)

    def test_other_accounts_and_clinics_cannot_pay_or_see_payments(self):
        for actor in ('admin', 'doctor-a', 'secretary', 'patient-a'):
            self.assertEqual(self.call(actor, 'get', '/clinic/subscription').status_code, 403)
            self.assertEqual(self.call(actor, 'post', '/clinic/subscription/checkout', json={}).status_code, 403)
        self.checkout(); self.pay(); self.webhook()
        first = self.key
        self.clinic('Other Clinic', 'other@clinic.test', 'registration-key-000002')
        self.assertEqual((self.overview()['plan'], self.overview()['payments']), ('trial', []))
        self.assertNotEqual(first, self.key)

    def test_ordinary_appointment_callbacks_are_untouched(self):
        self.sessions['cs_x'] = {'id': 'cs_x', 'type': 'checkout_session', 'attributes': {'livemode': False, 'reference_number': 'f' * 64, 'status': 'active', 'payments': []}}
        self.assertTrue(self.webhook('cs_x').json['ignored'])


class LimitTests(SubscriptionCase):
    def setUp(self):
        super().setUp()
        self.clinic()
        self.staff()

    def invite(self, role, n):
        return self.call(self.admin, 'post', f'/clinic/{role}-invitations', json={**clinic_case.PERSON, 'email': f'{role}{n}@example.test', 'idempotencyKey': f'invite-{role}-{n:06d}'})

    def test_seats_count_active_accounts_and_open_invitations(self):
        self.assertEqual(self.overview()['seats'], {'doctors': 1, 'secretaries': 1})
        first = self.invite('doctor', 1)
        self.assertEqual(first.status_code, 201, first.json)
        refused = self.invite('doctor', 2)
        self.assertEqual(refused.status_code, 403)
        self.assertIn('allows 2 doctors', refused.json['message'])
        self.assertEqual(self.invite('doctor', 1).status_code, 201)  # the same invitation, repeated
        row = first.json['data']
        self.call(self.admin, 'post', f"/clinic/doctor-invitations/{row['id']}/actions", json={'action': 'revoke', 'expectedRevision': row['revision']})
        self.assertEqual(self.invite('doctor', 3).status_code, 201)
        self.assertEqual(self.invite('secretary', 1).status_code, 403)

    def test_an_expired_invitation_cannot_be_resent_past_the_limit(self):
        row = self.invite('doctor', 1).json['data']
        stored = self.db.data['doctor_invitations'][row['id']]
        stored.update(expiresAt=now() - timedelta(hours=1), lastDeliveryAt=now() - timedelta(hours=1))
        self.assertEqual(self.invite('doctor', 2).status_code, 201)
        resend = self.call(self.admin, 'post', f"/clinic/doctor-invitations/{row['id']}/actions", json={'action': 'resend', 'expectedRevision': row['revision']})
        self.assertEqual(resend.status_code, 403)

    def test_a_doctor_cannot_join_a_full_clinic(self):
        self.invite('doctor', 1)
        self.db.data['users']['doctor-b'].update(email='b@example.test', managedClinicIds=['f' * 64], affiliations=[{'id': 'f' * 64, 'name': 'Other'}])
        asked = self.call(self.admin, 'post', '/clinic/doctor-requests', json={'email': 'b@example.test'}).json['data']
        self.assertEqual(self.call('doctor-b', 'post', f"/doctors/clinic-requests/{asked['id']}", json={'action': 'accept', 'expectedRevision': 0}).status_code, 403)

    def analyse(self, key):
        return self.call('doctor-a', 'post', '/ai/correlate', json={'patient': {'id': 'record-a'}, 'current': {'subjective': 'fever and cough'}, 'analysisRequestId': key})

    def test_ai_use_counts_once_per_request_and_stops_at_the_limit(self):
        for _ in range(2):
            self.assertEqual(self.analyse('analysis-000001').status_code, 202)
        self.assertEqual(self.overview()['usage']['aiUses'], 1)
        self.db.data['clinic_usage'][self.key + '-trial']['aiUses'] = 100
        refused = self.analyse('analysis-000002')
        self.assertEqual(refused.status_code, 403)
        self.assertIn('all 100', refused.json['message'])
        self.assertEqual(self.analyse('analysis-000001').status_code, 202)  # already counted
        # Safety checks never depend on the plan.
        check = self.call('doctor-a', 'post', '/ai/medication-check', json={'patientId': 'record-a', 'new_medications': [{'name': 'ibuprofen'}]})
        self.assertEqual(check.status_code, 200, check.json)

    def test_paid_use_restarts_every_30_days_from_the_subscription_start(self):
        start = now()
        self.set(plan='basic', periodStart=start.isoformat(), periodEnd=(start + timedelta(days=60)).isoformat())
        first = plans.usage_key(self.key, self.row(), start + timedelta(days=1))
        self.assertEqual(first, plans.usage_key(self.key, self.row(), start + timedelta(days=29, hours=23)))
        self.assertNotEqual(first, plans.usage_key(self.key, self.row(), start + timedelta(days=30, minutes=1)))
        self.assertEqual(plans.usage_period(self.row(), start + timedelta(days=31))[1], start + timedelta(days=60))
        self.assertEqual(plans.usage_key(self.key, {'plan': 'trial'}), plans.usage_key(self.key, {'plan': 'trial'}, now() + timedelta(days=32)))

    def submit(self, name):
        self.db.data.setdefault('uploaded_files', {})[name] = {'ownerId': 'patient-a', 'originalFilename': name, 'state': 'unattached'}
        return self.call('patient-a', 'post', '/laboratory/submissions', json={'filename': name, 'fileUrl': '/api/v1/upload/' + name, 'documentCategory': 'laboratory'})

    def test_lab_upload_is_always_stored_but_reading_stops_at_the_limit(self):
        self.assertEqual(self.submit('one.pdf').json['lab']['processingState'], 'queued')
        self.assertEqual(self.overview()['usage']['labReads'], 1)
        self.db.data['clinic_usage'][self.key + '-trial']['labReads'] = 50
        second = self.submit('two.pdf')
        self.assertEqual((second.status_code, second.json['lab']['processingState']), (201, 'not-started'), second.json)
        row = self.db.data['laboratory'][second.json['lab']['id']]
        self.assertIn('all 50', row['processingMessage'])
        self.assertNotIn('processingTaskId', row)
        self.assertEqual(self.overview()['usage']['labReads'], 50)


class ReadOnlyTests(SubscriptionCase):
    def setUp(self):
        super().setUp()
        self.clinic()
        self.staff()
        self.command = {'patientId': 'record-a', 'idempotencyKey': 'synthetic-complete-1', 'finalDiagnosis': 'Synthetic',
                        'soap': {k: 'Synthetic reviewed section' for k in ('subjective', 'objective', 'assessment', 'plan')}}

    def patient(self):
        return self.call('secretary', 'post', '/patients/', json={'f_name': 'New', 'l_name': 'Patient', 'dob': '1990-01-01', 'gender': 'Female', 'sexAtBirth': 'female',
                                                                 'address': 'Synthetic address', 'phone': '0917 000 3333'})

    def draft(self, revision=0):
        return self.call('doctor-a', 'put', '/patients/record-a/draft', json={'formData': {'subjective': 'x'}, 'expectedRevision': revision})

    def test_grace_changes_nothing(self):
        self.ended(3)
        self.assertEqual(self.patient().status_code, 201)
        self.assertEqual(self.draft().status_code, 200)
        self.assertEqual(self.call('doctor-a', 'post', '/ai/correlate', json={'patient': {'id': 'record-a'}, 'current': {'subjective': 'fever'}}).status_code, 202)

    def test_new_work_stops(self):
        self.ended(8)
        for response in (self.patient(), self.draft(), self.call('doctor-a', 'post', '/consultations/', json={'patientId': 'record-a', 'soap': {}}),
                         self.call('doctor-a', 'post', '/consultations/complete', json=self.command),
                         self.call('doctor-a', 'post', '/ai/correlate', json={'patient': {'id': 'record-a'}, 'current': {'subjective': 'fever'}}),
                         self.call('doctor-a', 'post', '/ai/suggest', json={'field': 'plan', 'patient': {'id': 'record-a'}, 'soap': {'subjective': 'x'}}),
                         self.call(self.admin, 'post', '/clinic/secretary-invitations', json={**clinic_case.PERSON, 'email': 'z@example.test'})):
            self.assertEqual(response.status_code, 403, response.json)
            self.assertIn('read-only', response.json['message'])
        self.assertFalse(self.db.data.get('clinical_drafts'))

    def test_reading_safety_checks_and_documents_continue(self):
        self.ended(400)
        for actor, path in (('doctor-a', '/patients/record-a'), ('secretary', '/patients/record-a'), ('patient-a', '/patients/record-a'), ('doctor-a', '/consultations/record-a'),
                            ('patient-a', '/appointments/'), ('doctor-a', '/laboratory/?patientId=record-a')):
            self.assertEqual(self.call(actor, 'get', path).status_code, 200, (actor, path))
        self.assertEqual(self.call('doctor-a', 'post', '/ai/medication-check', json={'patientId': 'record-a', 'new_medications': [{'name': 'ibuprofen'}]}).status_code, 200)
        self.db.data['uploaded_files'] = {'late.pdf': {'ownerId': 'patient-a', 'originalFilename': 'late.pdf', 'state': 'unattached'}}
        stored = self.call('patient-a', 'post', '/laboratory/submissions', json={'filename': 'late.pdf', 'fileUrl': '/api/v1/upload/late.pdf', 'documentCategory': 'laboratory'})
        self.assertEqual((stored.status_code, stored.json['lab']['processingState']), (201, 'not-started'))

    def test_an_open_consultation_can_be_continued_and_signed(self):
        self.assertEqual(self.draft().status_code, 200)
        self.ended(8)
        self.assertEqual(self.draft(1).status_code, 200)
        signed = self.call('doctor-a', 'post', '/consultations/complete', json=self.command)
        self.assertEqual(signed.status_code, 200, signed.json)

    def test_a_saved_encounter_can_be_signed(self):
        self.db.data['consultations']['open'] = {'patientId': 'record-a', 'doctorId': 'doctor-a', 'status': 'Draft', 'revision': 1, 'soap': {}}
        self.ended(8)
        signed = self.call('doctor-a', 'post', '/consultations/complete', json={**self.command, 'consultationId': 'open', 'expectedRevision': 1})
        self.assertEqual(signed.status_code, 200, signed.json)

    def test_another_clinics_patients_are_not_affected(self):
        self.ended(8)
        other = 'f' * 64
        self.db.data['clinics'][other] = {'name': 'Other Clinic', 'address': 'A', 'contact': 'C'}
        self.db.data['users']['doctor-a'].update(managedClinicIds=[self.key, other], affiliations=[{'id': self.key, 'name': NAME}, {'id': other, 'name': 'Other Clinic'}])
        self.db.data['patients']['record-b'].update(clinic='Other Clinic')
        self.assertEqual(self.call('doctor-a', 'put', '/patients/record-b/draft', json={'formData': {'subjective': 'x'}, 'expectedRevision': 0}).status_code, 200)

    def test_paying_restores_everything(self):
        self.ended(60)
        self.checkout(); self.pay(); self.webhook()
        self.assertEqual(self.patient().status_code, 201)
        self.assertGreater(instant(self.overview()['periodEnd']), now() + timedelta(days=27))

    def test_staff_are_told_without_payment_details(self):
        self.assertEqual(self.call('doctor-a', 'get', '/profile/clinic-subscriptions').json['data'], [])
        self.ended(2)
        for actor in ('doctor-a', 'secretary'):
            data = self.call(actor, 'get', '/profile/clinic-subscriptions').json['data']
            self.assertEqual([(row['clinicName'], row['status'], sorted(row)) for row in data], [(NAME, 'grace', ['clinicName', 'readOnlyOn', 'status'])])
        self.assertEqual(self.call('patient-a', 'get', '/profile/clinic-subscriptions').status_code, 403)


class AdministrationTests(SubscriptionCase):
    def setUp(self):
        super().setUp()
        self.clinic()

    def act(self, body, key=None, actor='admin'):
        return self.call(actor, 'post', f'/admin/subscriptions/{key or self.key}/actions', json=body)

    def test_admin_lists_plans_and_payments(self):
        self.checkout(); self.pay(); self.webhook()
        data = self.call('admin', 'get', '/admin/subscriptions').json['data']
        self.assertEqual([(row['clinicName'], row['status'], row['plan']) for row in data['clinics']], [(NAME, 'active', 'basic')])
        self.assertEqual([(row['amountMinor'], row['plan']) for row in data['payments']], [(99900, 'basic')])
        for actor in (self.admin, 'doctor-a', 'secretary'):
            self.assertEqual(self.call(actor, 'get', '/admin/subscriptions').status_code, 403)

    def test_extension_needs_a_reason_and_the_current_revision(self):
        self.ended(20)
        self.assertEqual(self.act({'action': 'extend', 'days': 10, 'reason': '', 'expectedRevision': 0}).status_code, 400)
        for days in (0, 91, True, '5'):
            self.assertEqual(self.act({'action': 'extend', 'days': days, 'reason': 'Panel demo', 'expectedRevision': 0}).status_code, 400, days)
        self.assertEqual(self.act({'action': 'extend', 'days': 10, 'reason': 'Panel demo', 'expectedRevision': 9}).status_code, 409)
        done = self.act({'action': 'extend', 'days': 10, 'reason': 'Panel demo', 'expectedRevision': 0})
        self.assertEqual((done.status_code, done.json['data']['status'], done.json['data']['revision']), (200, 'trial', 1))
        self.assertAlmostEqual((instant(self.row()['periodEnd']) - now()).total_seconds(), 10 * 86400, delta=60)
        self.assertTrue(any(row.get('action') == 'SUBSCRIPTION_EXTEND' and row.get('reason') == 'Panel demo' for row in self.db.data['auditLogs'].values()))
        self.assertEqual(self.act({'action': 'extend', 'days': 1, 'reason': 'x', 'expectedRevision': 1}, actor=self.admin).status_code, 403)

    def test_an_earlier_clinic_can_be_given_a_trial_once(self):
        key = 'e' * 64
        self.db.data['clinics'][key] = {'name': 'Earlier Clinic', 'address': 'A', 'contact': 'C'}
        self.assertEqual(self.act({'action': 'extend', 'days': 5, 'reason': 'x', 'expectedRevision': 0}, key).status_code, 409)
        self.assertEqual(self.act({'action': 'start-trial', 'expectedRevision': 0}, key).json['data']['status'], 'trial')
        self.assertEqual(self.act({'action': 'start-trial', 'expectedRevision': 0}, key).status_code, 409)
        self.assertEqual(self.act({'action': 'start-trial', 'expectedRevision': 0}, 'd' * 64).status_code, 404)

    def test_reminders_are_sent_once_per_stage(self):
        def notices():
            return [row['message'] for row in self.db.data.get('notifications', {}).values() if row.get('kind') == 'subscription']
        with patch('services.invitation_mail.send_subscription_notice') as mail:
            for days, count in ((-20, 0), (-6.5, 1), (-6.2, 1), (-2.5, 2), (-0.5, 3), (1, 4), (8, 5), (9, 5)):
                end = now() - timedelta(days=days)
                # The same period end each time, seen on a later day.
                base = self.db.data['clinic_subscriptions'][self.key]
                base['periodEnd'] = getattr(self, 'fixed_end', end.isoformat()) if hasattr(self, 'fixed_end') else end.isoformat()
                if days == -20: self.fixed_end = base['periodEnd']
                at = instant(self.fixed_end) + timedelta(days=days)
                with patch('services.subscriptions.now', return_value=at):
                    plans.daily_maintenance(self.db)
                    self.assertEqual(plans.daily_maintenance(self.db)['sent'], 0)  # once a day
                self.assertEqual(len(notices()), count, days)
                self.db.data['operations'].pop('subscription_maintenance', None)
            self.assertEqual(mail.call_count, 5)
        self.assertTrue(all(row['recipientId'] == self.admin for row in self.db.data['notifications'].values() if row.get('kind') == 'subscription'))

    def test_a_mail_failure_keeps_the_in_app_notice(self):
        self.ended(1)
        with patch('services.invitation_mail.send_subscription_notice', side_effect=OSError()):
            self.assertEqual(plans.daily_maintenance(self.db)['sent'], 1)


if __name__ == '__main__':
    unittest.main()

"""Run only in the isolated demo emulator, never with service credentials."""
import os
import sys
import unittest
import time
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
import urllib.request

if os.environ.get('FIRESTORE_EMULATOR_HOST') not in tuple(f'{host}:{port}' for host in ('127.0.0.1', 'localhost') for port in (8089, 18089, 28089, 38089, 48089)):
    raise RuntimeError('This destructive synthetic fixture reset requires an isolated demo emulator on an allowlisted local test port')
os.environ['GCLOUD_PROJECT'] = 'demo-ehr-nexus'
os.environ.update(APP_ENV='development', FIREBASE_SERVICE_ACCOUNT_KEY_PATH='',
    PAYMENTS_MODE='sandbox', PAYMENTS_SANDBOX_ENABLED='false', PAYMONGO_SECRET_KEY='',
    PAYMONGO_PUBLIC_KEY='', PAYMONGO_WEBHOOK_SECRET='', INTERNAL_AI_SECRET='synthetic-integration',
    INTERNAL_AI_SECRET_FILE='', AI_SERVICE_URL='http://127.0.0.1:5599',
    RATELIMIT_STORAGE_URI='memory://', DIRECTORY_INDEXED='false', DASHBOARD_MATERIALIZED='false',
    MAINTENANCE_MODE='false', UPLOAD_FOLDER=str(Path(__file__).resolve().parents[2]/'.cache/quality/integration-uploads'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import firebase_admin
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials

class EmulatorCredential(credentials.Base):
    def get_credential(self):
        return AnonymousCredentials()

firebase_admin.initialize_app(EmulatorCredential(), {'projectId': 'demo-ehr-nexus'})
import firebase_config
with patch.object(firebase_config, 'initialize_firebase'):
    import app as server
from utils import auth
db = firestore.client()
from services import paymongo_checkout as payment_provider
def no_external_payment_transport(*args, **kwargs):
    raise AssertionError('Integration payment transport must be simulated explicitly')
payment_provider.provider_request = no_external_payment_transport

class RealFirestoreWorkflows(unittest.TestCase):
    def test_phase7_registration_is_bounded_and_protected_reads_require_the_session(self):
        import uuid
        from services.account_settings import session_digest
        key=str(uuid.uuid4())
        with server.app.test_client() as client:
            self.assertEqual(client.get('/api/v1/profile',headers={'Authorization':'Bearer doctor'}).status_code,401)
            for _ in range(2):
                result=client.post('/api/v1/account/sessions',json={'sessionKey':key},headers={'Authorization':'Bearer doctor'})
                self.assertEqual(result.status_code,200,result.json)
                self.assertEqual(result.json['absoluteExpiresAt'],self.auth_time+28800)
            headers={'Authorization':'Bearer doctor','X-Web-Session':key}
            self.assertEqual(client.get('/api/v1/profile',headers=headers).status_code,200)
            db.collection('accountSessions').document(session_digest('doctor',key)).update({'expiresAt':0})
            self.assertEqual(client.get('/api/v1/profile',headers=headers).status_code,401)

    def test_phase6_authoritative_access_change_aborts_real_transaction(self):
        from flask import request
        from services.clinical_contract import atomic,ClinicalError
        actor_ref=db.collection('users').document('phase6-admin')
        patient_ref=db.collection('patients').document('q')
        before=patient_ref.get().to_dict()
        for change in ({'role':'Secretary'},{'isActive':False},{'accessRevision':1}):
            actor_ref.set({'role':'Administrator',**change})
            with server.app.test_request_context('/api/v1/patients/q',method='DELETE'):
                request.user={'uid':'phase6-admin','role':'Administrator','auth_time':int(time.time())}
                request.account_profile={'role':'Administrator','accessRevision':0}
                with self.assertRaises(ClinicalError) as error:
                    atomic(db,lambda tx:tx.update(patient_ref,{'isDeleted':True}))
                self.assertEqual(error.exception.status,403)
            self.assertEqual(patient_ref.get().to_dict(),before)

    def test_phase4_scan_claim_is_exclusive_and_uncleared_bytes_stay_private(self):
        from services import upload_clearance as clearance
        import fitz
        from pathlib import Path
        from datetime import datetime,timezone
        root=Path(os.environ['UPLOAD_FOLDER']);root.mkdir(parents=True,exist_ok=True)
        name='scan-race.pdf'
        with fitz.open() as pdf:
            pdf.new_page().insert_text((30,30),'Harmless synthetic scanner race')
            raw=pdf.tobytes()
        (root/name).unlink(missing_ok=True)
        (root/'.quarantine'/name).unlink(missing_ok=True)
        clearance.store(db,root,name,raw,{'ownerId':'patient','ownerRole':'Patient','state':'unattached'})
        self.assertEqual(self.call('/upload/'+name,{},'patient',method='get').status_code,423)
        calls=[]
        def scanner(path):
            calls.append(1);time.sleep(.2)
            return {'verdict':'clean','engine':'Synthetic test adapter','engineVersion':'integration-v1','signatureVersion':'synthetic','signatureUpdatedAt':datetime.now(timezone.utc)}
        with ThreadPoolExecutor(max_workers=2) as pool:
            states=list(pool.map(lambda _:clearance.process_one(db,name,root,scanner),range(2)))
        self.assertEqual(len(calls),1);self.assertEqual(states.count('clean'),1)
        self.assertEqual(self.call('/upload/'+name,{},'patient',method='get').data,raw)
        self.assertEqual(self.call('/upload/'+name+'/scan',{},'other',method='get').status_code,403)
        (root/name).write_bytes(raw+b'changed')
        self.assertEqual(self.call('/upload/'+name,{},'patient',method='get').status_code,423)

    def test_phase23_invitation_creation_and_activation_are_single_commit_under_races(self):
        from services import secretary_invitations as invites
        from types import SimpleNamespace
        from urllib.parse import parse_qs, urlsplit
        records={}; links=[]
        def get(uid):
            if uid not in records: raise invites.auth.UserNotFoundError('synthetic absent')
            return records[uid]
        def create(**data):
            self.assertNotIn('password',data)
            records[data['uid']]=SimpleNamespace(uid=data['uid'],email=data['email'],disabled=False)
            return records[data['uid']]
        def link(email,settings):
            links.append(settings.url)
            return 'https://synthetic.example.test/setup'
        actor={'uid':'doctor','role':'Doctor'}
        body={'f_name':'Synthetic','l_name':'Secretary','email':'synthetic-staff@example.test','clinic':'General Clinic','idempotencyKey':'synthetic-invitation-command'}
        with patch.object(invites.invitation_mail,'configuration',return_value={'origin':'https://synthetic.example.test'}),patch.object(invites.invitation_mail,'send_invitation') as mail,patch.object(invites.auth,'get_user',side_effect=get),patch.object(invites.auth,'create_user',side_effect=create) as account,patch.object(invites.auth,'generate_password_reset_link',side_effect=link):
            with ThreadPoolExecutor(max_workers=2) as pool:
                created=list(pool.map(lambda _:invites.create_invitation(db,actor,body),range(2)))
            self.assertEqual(created[0]['id'],created[1]['id']);account.assert_called_once();mail.assert_called_once()
            params=parse_qs(urlsplit(links[0]).fragment);proof={'invitationId':params['invitation'][0],'token':params['token'][0]}
            row=db.collection('secretary_invitations').document(proof['invitationId']).get().to_dict()
            decoded={'uid':row['uid'],'email':row['email'],'auth_time':int(time.time()),'firebase':{'sign_in_provider':'password'}}
            with ThreadPoolExecutor(max_workers=2) as pool:
                activated=list(pool.map(lambda _:invites.activate(db,decoded,proof),range(2)))
            self.assertTrue(all(v['state']=='active' for v in activated))
            profile=db.collection('users').document(row['uid']).get().to_dict()
            self.assertEqual(profile['accessRevision'],1);self.assertEqual(profile['role'],'Secretary')
            audits=[s.to_dict() for s in db.collection('auditLogs').where('action','==','SECRETARY_INVITATION_ACTIVATE').stream()]
            self.assertEqual(len(audits),1);self.assertNotIn(proof['token'],repr(audits))

    def test_phase7_future_heartbeats_cannot_report_worker_or_payments_ready(self):
        from services.runtime import readiness
        from datetime import datetime,timezone
        at=datetime.now(timezone.utc)
        for name in ('worker_heartbeats','payment_worker_heartbeats'):
            db.collection(name).document('synthetic').set({'at':at+timedelta(hours=1)})
        with patch.dict(os.environ,{'PAYMENTS_SANDBOX_ENABLED':'true'}):
            checks=readiness(db,at);self.assertFalse(checks['worker']);self.assertFalse(checks['payments'])
            for name in ('worker_heartbeats','payment_worker_heartbeats'):db.collection(name).document('synthetic').set({'at':at})
            checks=readiness(db,at);self.assertTrue(checks['worker']);self.assertTrue(checks['payments'])

    def test_phase7_monitor_incident_acknowledgement_and_resolution_are_durable(self):
        from services.operational_monitoring import publish,inbox
        from datetime import datetime,timezone
        at=datetime.now(timezone.utc)
        sample={'checkedAt':at.isoformat(),'readiness':{'database':True,'worker':False,'rateLimiter':True,'uploadStorage':True,'ai':True},
                'queue':{'olderThan60Seconds':0,'expiredLeases':0,'failedLast15Minutes':0},'freePercent':80,'lastVerifiedBackupAt':at.isoformat()}
        publish(db,sample);publish(db,sample)
        self.assertEqual(len(list(db.collection('operational_events').stream())),1)
        alert=inbox(db)['alerts'][0]
        db.collection('users').document('admin').set({'role':'Administrator'})
        result=self.call('/admin/operations/alerts/worker/acknowledge',{'expectedRevision':alert['revision']},'admin')
        self.assertEqual(result.status_code,200,result.json)
        self.assertTrue(inbox(db)['alerts'][0]['active']);self.assertTrue(inbox(db)['alerts'][0]['acknowledgedAt'])
        self.assertTrue(any('operational_alerts/worker' in s.to_dict().get('resources',[]) for s in db.collection('auditLogs').stream()))
        sample['readiness']['worker']=True;sample['checkedAt']=(at+timedelta(seconds=1)).isoformat();publish(db,sample)
        self.assertEqual(inbox(db)['alerts'],[]);self.assertEqual(len(list(db.collection('operational_events').stream())),2)

    def test_phase6_daily_reconciliation_resumes_pages_and_excludes_a_second_worker(self):
        from services.payment_reconciliation import daily_reconciliation
        from services.appointment_billing import now
        for key in ('a','b','c'):
            db.collection('appointments').document(key).set({'paymentVersion':1,'status':'pending'})
        with patch('services.payment_reconciliation.checkout_ready',return_value=True):
            self.assertEqual(daily_reconciliation(db,limit=1)['state'],'running')
            report = db.collection('operations').document('payment_reconciliation').get().to_dict()
            self.assertEqual((report['cursor'],report['checked']),('a',1))
            self.assertEqual(daily_reconciliation(db,limit=1)['state'],'running')
            db.collection('operations').document('payment_reconciliation').update({'leaseUntil':(now()+timedelta(minutes=5)).isoformat()})
            self.assertEqual(daily_reconciliation(db,limit=1)['state'],'already_running_or_complete')
            db.collection('operations').document('payment_reconciliation').update({'leaseUntil':(now()-timedelta(seconds=1)).isoformat()})
            self.assertEqual(daily_reconciliation(db,limit=1)['state'],'complete')
        final = db.collection('operations').document('payment_reconciliation').get().to_dict()
        self.assertEqual(final['checked'],3);self.assertFalse(final['bankSettlementVerified'])
        history=list(db.collection('payment_reconciliation_runs').stream())
        self.assertEqual(len(history),1)
        self.assertEqual(history[0].to_dict()['checked'],3)

    def test_phase6_checkout_poll_uses_saved_session_and_persists_recovery(self):
        from services.payment_reconciliation import process_pending_checkouts
        from services.appointment_billing import now
        aid='recover-booking';attempt='a'*64
        db.collection('appointments').document(aid).set({'paymentVersion':1,'checkoutAttemptId':attempt,'quoteId':'quote','patientId':'p',
            'status':'awaiting_payment','paymentStatus':'processing','paymentDueAt':(now()+timedelta(hours=1)).isoformat()})
        db.collection('appointment_payment_attempts').document(attempt).set({'state':'unconfirmed','sessionId':'cs_recover','mode':'sandbox',
            'appointmentId':aid,'quoteId':'quote','nextCheckAt':now().isoformat(),'feeQuote':{'amountMinor':50000,'currency':'PHP'}})
        attrs={'status':'paid','amount':50000,'currency':'PHP','livemode':False,'paid_at':int(time.time()),'source':{'type':'gcash'},'fee':100,'net_amount':49900,'refunds':[]}
        session={'id':'cs_recover','type':'checkout_session','attributes':{'reference_number':attempt,'livemode':False,'payments':[{'id':'pay_recover','attributes':attrs}]}}
        with patch('services.payment_reconciliation.checkout_ready',return_value=True),patch('services.paymongo_checkout.get_checkout',return_value=session),\
             patch('services.paymongo_checkout.get_payment',return_value={'id':'pay_recover','attributes':attrs}),\
             patch('services.paymongo_checkout.create_checkout',side_effect=AssertionError('Recovery cannot create a charge')):
            process_pending_checkouts(db)
            process_pending_checkouts(db)
        self.assertEqual(db.collection('appointments').document(aid).get().to_dict()['status'],'confirmed')
        self.assertEqual(len(list(db.collection('appointment_payments').stream())),1)

    def setUp(self):
        host = os.environ['FIRESTORE_EMULATOR_HOST']
        req = urllib.request.Request(f'http://{host}/emulator/v1/projects/demo-ehr-nexus/databases/(default)/documents', method='DELETE')
        urllib.request.urlopen(req, timeout=30).close()
        for uid, row in {'doctor': {'role': 'Doctor'}, 'patient': {'role': 'Patient', 'patientId': 'p'},
                         'other': {'role': 'Patient', 'patientId': 'q'}}.items():
            db.collection('users').document(uid).set(row)
        db.collection('patients').document('p').set({'name': 'Synthetic Patient', 'dob': '2000-01-01'})
        db.collection('patients').document('q').set({'name': 'Synthetic Other'})
        self.auth_time=int(time.time());self.session_keys={}
        self.auth_patch = patch.object(auth, 'verify_token', side_effect=lambda token: {'uid': token, 'auth_time':self.auth_time})
        self.auth_patch.start()
        self.addCleanup(self.auth_patch.stop)
        server.app.config.update(TESTING=True)
        server.limiter.enabled = False
        self.booking = {'patientId': 'p', 'doctorId': 'doctor', 'patientName': 'Synthetic',
                        'date': '2026-11-02', 'time': '9:00 AM', 'type': 'Consultation'}
        # Payment acceptance fixtures stay in the future as the repeatable demo gate ages.
        from datetime import datetime, timedelta
        from services.clinical_contract import CLINIC_TZ
        self.payment_date = datetime.now(CLINIC_TZ).date() + timedelta(days=14)
        self.payment_date += timedelta(days=(7 - self.payment_date.weekday()) % 7)  # Monday; reschedule target is Tuesday.
        self.booking['date'] = self.payment_date.isoformat()
        self.payment_booking = {**self.booking, 'date': self.payment_date.isoformat()}
        self.command = {'patientId': 'p', 'idempotencyKey': 'test-completion',
                        'soap': {key: 'Synthetic section' for key in ('subjective', 'objective', 'assessment', 'plan')},
                        'finalDiagnosis': 'Synthetic diagnosis',
                        'medications': [{'name': 'Synthetic drug', 'dosage': '1 mg', 'frequency': 'daily', 'duration': '1 day'}],
                        'labs': [{'name': 'Synthetic panel'}]}
        review = self.call('/ai/medication-check', {'patientId': 'p', 'new_medications': self.command['medications']}).json
        self.command['medicationReview'] = {'fingerprint': review['fingerprint'], 'coverageAcknowledged': True,
            'unknownAllergiesAcknowledged': True, 'overrideConflictIds': [], 'reason': 'Synthetic regimen reviewed for this test'}


    def call(self, path, data, actor='doctor', method='post'):
        if actor not in self.session_keys and db.collection('users').document(actor).get().exists:
            import uuid
            key=str(uuid.uuid4())
            with server.app.test_client() as bootstrap:
                result=bootstrap.post('/api/v1/account/sessions',json={'sessionKey':key},headers={'Authorization':'Bearer '+actor})
                self.assertEqual(result.status_code,200,result.json)
            self.session_keys[actor]=key
        if path == '/appointments/' and method == 'post' and actor == 'patient' and 'quoteId' not in data:
            quote = self.call('/payments/quotes', {'doctorId': data['doctorId'], 'clinicName': 'General Clinic', 'patientId': data['patientId']}, actor).json['data']
            data = {**data, 'type': 'Consultation', 'quoteId': quote['id'], 'acceptedPolicyVersion': quote['policyVersion']}
        with server.app.test_client() as client:
            return getattr(client, method)(f'/api/v1{path}', json=data, headers={'Authorization': f'Bearer {actor}','X-Web-Session':self.session_keys.get(actor,'')})

    def test_concurrent_booking_single_reservation_and_release(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(lambda _: self.call('/appointments/', self.booking, 'patient'), range(4)))
        self.assertEqual(sorted(r.status_code for r in responses), [201, 409, 409, 409], [r.json for r in responses])
        winner = next(r.json['appointment'] for r in responses if r.status_code == 201)
        self.assertEqual(self.call('/appointments/', {**self.booking, 'time': '09:15'}, 'patient').status_code, 409)
        moved = self.call(f"/appointments/{winner['id']}", {'date': (self.payment_date + timedelta(days=1)).isoformat(),
            'time': '09:00', 'expectedRevision': winner['revision']}, 'patient', 'put')
        self.assertEqual(moved.status_code, 200, moved.json)
        self.assertEqual(self.call('/appointments/', self.booking, 'patient').status_code, 201)

    def test_payment_quote_consumed_once_under_concurrent_booking(self):
        quote = self.call('/payments/quotes', {'doctorId': 'doctor', 'clinicName': 'General Clinic', 'patientId': 'p'}, 'patient').json['data']
        booking = {**self.payment_booking, 'quoteId': quote['id'], 'acceptedPolicyVersion': quote['policyVersion']}
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda hour: self.call('/appointments/', {**booking, 'time': f'{hour}:00'}, 'patient'), ['10', '11']))
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
        self.assertEqual(len(list(db.collection('appointments').stream())), 1)

    def test_payment_expiry_job_releases_due_quoted_reservation(self):
        from datetime import datetime, timezone, timedelta
        from services.appointment_payments import expire_due_reservations
        row = self.call('/appointments/', self.payment_booking, 'patient').json['appointment']
        past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        db.collection('appointments').document(row['id']).update({'reservationExpiresAt': past, 'expiryCheckAt': past})
        self.assertEqual(expire_due_reservations(db), 1)
        self.assertEqual(db.collection('appointments').document(row['id']).get().to_dict()['status'], 'expired')

    def paid_finance_fixture(self):
        """Synthetic settled ledger only; no provider or real financial operations."""
        from datetime import datetime, timezone
        db.collection('users').document('secretary').set({'role': 'Secretary'})
        row = self.call('/appointments/', self.payment_booking, 'patient').json['appointment']
        db.collection('appointments').document(row['id']).update({'status': 'confirmed', 'bookingStatus': 'confirmed', 'paymentStatus': 'paid'})
        db.collection('appointment_payments').document('pay_synthetic').set({'appointmentId': row['id'], 'amountMinor': 50000,
            'currency': 'PHP', 'sourceMethod': 'gcash', 'status': 'paid', 'mode': 'sandbox', 'verifiedAt': datetime.now(timezone.utc).isoformat()})
        return row

    def test_concurrent_refund_reserves_and_settles_once(self):
        from uuid import uuid4
        from services.payment_operations import apply_refund, process_pending_refunds
        row = self.paid_finance_fixture()
        preview = self.call(f"/payments/appointments/{row['id']}/refund-preview", None, 'secretary', 'get').json['data']
        def cancel(_):
            return self.call('/payments/refunds', {'appointmentId': row['id'], 'kind': 'patient_cancellation',
                'expectedRevision': preview['revision'], 'expectedRefundMinor': preview['amountMinor'], 'reason': 'Synthetic cancellation', 'idempotencyKey': str(uuid4())}, 'secretary')
        with patch('services.payment_operations.checkout_ready', return_value=False):
            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(cancel, range(3)))
            self.assertTrue(any(r.status_code == 200 for r in results), [r.json for r in results])
            self.assertTrue(all(r.status_code in (200, 409) for r in results), [r.json for r in results])
            process_pending_refunds(db)  # Exercise the actual indexed worker query.
        commands = list(db.collection('appointment_refunds').stream())
        self.assertEqual(len(commands), 1)
        self.assertEqual(db.collection('appointment_payments').document('pay_synthetic').get().to_dict()['reservedRefundMinor'], 25000)
        resource = {'id': 'ref_synthetic', 'type': 'refund', 'attributes': {'livemode': False, 'amount': 25000,
            'currency': 'PHP', 'payment_id': 'pay_synthetic', 'notes': 'EHR sandbox refund ' + commands[0].id, 'status': 'succeeded'}}
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda _: apply_refund(db, resource), range(3)))
        ledger = db.collection('appointment_payments').document('pay_synthetic').get().to_dict()
        self.assertEqual((ledger['reservedRefundMinor'], ledger['refundedMinor']), (0, 25000))
        worklist = self.call('/payments/worklist', None, 'secretary', 'get')
        self.assertEqual(worklist.status_code, 200, worklist.json)
        self.assertEqual(worklist.json['data']['items'][0]['refundedMinor'], 25000)

    def test_concurrent_paid_reschedule_consumes_quote_once(self):
        from uuid import uuid4
        from datetime import timedelta
        row = self.paid_finance_fixture()
        target_date = (self.payment_date + timedelta(days=1)).isoformat()
        quote = self.call(f"/payments/appointments/{row['id']}/reschedule-quote", {'date': target_date, 'time': '10:00'}, 'secretary').json['data']
        def change(_):
            return self.call('/payments/reschedules', {'quoteId': quote['id'], 'idempotencyKey': str(uuid4()),
                'patientConsentConfirmed': True, 'reason': 'Synthetic agreed change'}, 'secretary')
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(change, range(3)))
        self.assertTrue(all(r.status_code == 200 for r in results), [r.json for r in results])
        self.assertEqual(len({r.json['data']['id'] for r in results}), 1)
        self.assertEqual(len(list(db.collection('appointment_financial_changes').stream())), 1)
        current = db.collection('appointments').document(row['id']).get().to_dict()
        self.assertEqual((current['date'], current['status'], current['paymentDueMinor']), (target_date, 'confirmed', 0))
        self.assertEqual(self.call('/appointments/', self.payment_booking, 'patient').status_code, 201)

    def test_payment_checkout_and_webhook_are_transactionally_idempotent(self):
        import copy
        import hashlib
        import hmac
        import json
        import time
        from uuid import uuid4
        booking = self.call('/appointments/', self.payment_booking, 'patient').json['appointment']
        approved = self.call('/appointments/' + booking['id'], {'status': 'confirmed', 'expectedRevision': booking['revision']}, 'doctor', 'put')
        self.assertEqual(approved.status_code, 200, approved.json)
        self.assertEqual(approved.json['appointment']['status'], 'awaiting_payment')
        session = {}
        def create(attempt, quote):
            session.update(id='cs_synthetic', type='checkout_session', attributes={
                'livemode': False, 'status': 'active', 'reference_number': attempt,
                'checkout_url': 'https://checkout.paymongo.com/cs_synthetic', 'payments': []})
            return copy.deepcopy(session)
        settings = {'PAYMENTS_MODE': 'sandbox', 'PAYMENTS_SANDBOX_ENABLED': 'true', 'PAYMONGO_SECRET_KEY': 'sk_test_synthetic',
                    'PAYMONGO_WEBHOOK_SECRET': 'whsk_synthetic', 'PAYMENTS_RETURN_ORIGIN': 'http://localhost:5173'}
        with patch.dict(os.environ, settings), patch('services.paymongo_checkout.create_checkout', side_effect=create) as gateway, \
             patch('services.paymongo_checkout.get_checkout', side_effect=lambda key: copy.deepcopy(session)):
            with ThreadPoolExecutor(max_workers=3) as pool:
                responses = list(pool.map(lambda _: self.call('/payments/checkout', {'appointmentId': booking['id'], 'quoteId': booking['quoteId'], 'idempotencyKey': str(uuid4())}, 'patient'), range(3)))
            self.assertTrue(any(response.status_code == 200 for response in responses), [response.json for response in responses])
            self.assertTrue(all(response.status_code in (200, 409) for response in responses))
            gateway.assert_called_once()
            session['attributes']['payments'] = [{'id': 'pay_synthetic', 'attributes': {'status': 'paid', 'amount': 50000,
                'currency': 'PHP', 'livemode': False, 'source': {'type': 'gcash'}, 'paid_at': int(time.time())}}]
            body = json.dumps({'data': {'attributes': {'type': 'checkout_session.payment.paid', 'livemode': False, 'data': {'id': 'cs_synthetic'}}}}).encode()
            timestamp = str(int(time.time()))
            signature = hmac.new(b'whsk_synthetic', timestamp.encode() + b'.' + body, hashlib.sha256).hexdigest()
            def deliver(_):
                with server.app.test_client() as client:
                    return client.post('/api/v1/payments/webhook', data=body, content_type='application/json', headers={'Paymongo-Signature': f't={timestamp},te={signature},li='})
            with patch('services.paymongo_checkout.get_checkout', return_value=session):
                with ThreadPoolExecutor(max_workers=3) as pool:
                    deliveries = list(pool.map(deliver, range(3)))
            self.assertTrue(all(response.status_code == 200 for response in deliveries), [response.json for response in deliveries])
        row = db.collection('appointments').document(booking['id']).get().to_dict()
        self.assertEqual((row['status'], row['paymentStatus']), ('confirmed', 'paid'))
        self.assertEqual(len(list(db.collection('appointment_payments').stream())), 1)

    def test_revisionless_lab_review_assignment_and_concurrent_conflict(self):
        db.collection('laboratory').document('old-lab').set({'test':'Synthetic old report','patient':'Pending Assignment','biomarkers':[]})
        loaded=self.call('/laboratory/old-lab',None,method='get')
        self.assertEqual(loaded.json['lab']['revision'],0)
        body={'expectedRevision':0,'patientId':'p','state':'verified',
              'biomarkers':[{'name':'Synthetic observation','value':'8','unit':'mg/L','referenceRange':'1-10'}]}
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies=list(pool.map(lambda _:self.call('/laboratory/old-lab/review',body),range(2)))
        self.assertEqual(sorted(reply.status_code for reply in replies),[200,409],[reply.json for reply in replies])
        latest=self.call('/laboratory/old-lab',None,method='get').json['lab']
        self.assertEqual(latest['revision'],1)
        self.assertEqual(latest['patientId'],'p')
        self.assertEqual(latest['state'],'verified')
        self.assertEqual(self.call('/laboratory/old-lab',None,'other','get').status_code,403)

    def test_history_summaries_and_open_note_with_real_firestore(self):
        from datetime import datetime, timezone
        batch = db.batch()
        for index in range(12):
            batch.set(db.collection('consultations').document(f'c-{index:02}'), {
                'doctorId': 'doctor', 'patientId': 'p', 'status': 'Finalized', 'revision': 1,
                'date': f'2026-10-{index + 1:02}', 'soap': {'subjective': 'Synthetic note'}})
        batch.set(db.collection('consultations').document('timestamp'), {
            'doctorId': 'doctor', 'patientId': 'q',
            'date': datetime(2026, 10, 12, 17, 0, tzinfo=timezone.utc)})
        batch.set(db.collection('consultations').document('foreign'), {'doctorId': 'another-doctor', 'patientId': 'q', 'date': '2026-10-31'})
        batch.set(db.collection('consultations').document('c-11').collection('addenda').document('a'), {'text': 'Synthetic addendum'})
        batch.set(db.collection('orders').document('linked'), {'patientId': 'p', 'doctorId': 'doctor', 'consultationId': 'c-11'})
        batch.set(db.collection('orders').document('legacy'), {'patientId': 'p', 'date': '2026-10-12'})
        batch.commit()
        result = self.call('/consultations/history', None, method='get')
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(result.json['total'], 13)
        self.assertEqual(len(result.json['consultations']), 10)
        self.assertEqual(result.json['consultations'][0]['patient']['name'], 'Synthetic Other')
        self.assertNotIn('addenda', result.json['consultations'][0])
        second = self.call('/consultations/history?page=2', None, method='get')
        self.assertEqual(len(second.json['consultations']), 3)
        filtered = self.call('/consultations/history?startDate=2026-10-13&endDate=2026-10-13', None, method='get')
        self.assertEqual([row['id'] for row in filtered.json['consultations']], ['timestamp'])
        opened = self.call('/consultations/record/c-11', None, method='get')
        self.assertEqual(opened.json['consultation']['addenda'][0]['text'], 'Synthetic addendum')
        self.assertEqual({o['id'] for o in opened.json['orders']}, {'linked', 'legacy'})
        self.assertEqual(self.call('/consultations/record/foreign', None, method='get').status_code, 403)
        self.assertEqual(self.call('/consultations/history', None, 'patient', 'get').status_code, 403)

    def test_concurrent_diagnostic_retries_create_one_job(self):
        body = {'patient': {'id':'p'}, 'current': {'subjective':'Synthetic cough', 'temp':98.6, 'temperatureUnit':'F'},
                'analysisRequestId':'synthetic-concurrent-retry'}
        with ThreadPoolExecutor(max_workers=3) as pool:
            responses = list(pool.map(lambda _: self.call('/ai/correlate', body), range(3)))
        self.assertEqual([r.status_code for r in responses], [202,202,202], [r.json for r in responses])
        self.assertEqual(len({r.json['taskId'] for r in responses}), 1)
        self.assertEqual(len(list(db.collection('tasks').stream())), 1)
        self.assertEqual(len(list(db.collection('task_payloads').stream())), 1)
        body['current']['subjective'] = 'Different finding'
        self.assertEqual(self.call('/ai/correlate', body).status_code, 409)

    def test_concurrent_completion_replays_one_record_set(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            responses = list(pool.map(lambda _: self.call('/consultations/complete', self.command), range(3)))
        self.assertTrue(all(r.status_code == 200 for r in responses), [r.json for r in responses])
        self.assertEqual(len(list(db.collection('consultations').stream())), 1)
        self.assertEqual(len(list(db.collection('orders').stream())), 2)
        self.assertEqual(len(list(db.collection('medications').stream())), 1)
        self.assertEqual(len(list(db.collection('document_jobs').stream())), 1)
        self.assertTrue(db.collection('patients').document('p').get().to_dict()['lastVisit'])

    def test_concurrent_prescriptions_invalidate_the_second_review(self):
        commands = [{**self.command, 'idempotencyKey': f'competing-{n}'} for n in range(2)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda command: self.call('/consultations/complete', command), commands))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409], [r.json for r in responses])
        self.assertEqual(len(list(db.collection('medications').stream())), 1)
        self.assertEqual(len(list(db.collection('prescribing_reviews').stream())), 1)
        self.assertEqual(db.collection('medication_revisions').document('p').get().to_dict()['revision'], 1)

    def test_booking_conflict_rolls_back_signing_and_orders(self):
        self.assertEqual(self.call('/appointments/', self.booking, 'patient').status_code, 201)
        command = {**self.command, 'followUp': {'date': self.booking['date'], 'time': '09:10'}}
        self.assertEqual(self.call('/consultations/complete', command).status_code, 409)
        self.assertEqual(list(db.collection('orders').stream()), [])
        self.assertEqual(list(db.collection('consultations').stream()), [])
        self.assertNotIn('lastVisit', db.collection('patients').document('p').get().to_dict())

    def test_two_results_cannot_claim_one_order(self):
        db.collection('orders').document('lab').set({'patientId': 'p', 'type': 'Laboratory Request', 'status': 'pending'})
        for filename in ('one.pdf', 'two.pdf'):
            from services.upload_clearance import trusted_generated
            root=Path(os.environ['UPLOAD_FOLDER']);root.mkdir(parents=True,exist_ok=True)
            raw=b'%PDF synthetic race fixture';(root/filename).write_bytes(raw)
            db.collection('uploaded_files').document(filename).set({'ownerId': 'patient', 'state': 'unattached',**trusted_generated(raw,'synthetic-fixture')})
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda name: self.call('/orders/lab/results', {'fileUrl': f'/api/v1/upload/{name}'}, 'patient'), ('one.pdf', 'two.pdf')))
        self.assertEqual(sorted(r.status_code for r in responses), [201, 409], [r.json for r in responses])
        self.assertEqual(len(list(db.collection('laboratory').stream())), 1)
        self.assertEqual(sum(d.to_dict().get('state') == 'linked' for d in db.collection('uploaded_files').stream()), 1)

    def test_revision_prevents_lost_updates(self):
        response = self.call('/consultations/', {'patientId': 'p', 'soap': self.command['soap']})
        self.assertEqual(response.status_code, 201, response.json)
        cid = response.json['consultation']['id']
        payload = {'expectedRevision': 1, 'finalDiagnosis': 'Synthetic update'}
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: self.call(f'/consultations/{cid}', payload, method='put'), range(2)))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409], [r.json for r in responses])

    def test_document_failure_retry_and_patient_download(self):
        import tempfile
        import pathlib
        outcome = self.call('/consultations/complete', self.command).json['completion']
        order_id = outcome['orderIds'][0]
        with patch('routes.pdf_generator.generate_prescription_pdf', side_effect=RuntimeError('Synthetic rendering failure')):
            self.assertEqual(self.call(f'/orders/{order_id}/document', {}).status_code, 503)
        self.assertEqual(len(list(db.collection('consultations').stream())), 1)
        root = pathlib.Path(__file__).resolve().parents[1] / '.test-tmp'
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as directory, patch.dict(server.app.config, UPLOAD_FOLDER=directory):
            response = self.call(f'/orders/{order_id}/document', {})
            self.assertEqual(response.status_code, 200, response.json)
            url = response.json['document']['url']
            with server.app.test_client() as client:
                download = self.call(url.removeprefix('/api/v1'),None,'patient','get')
                self.assertEqual(download.status_code, 200)
                self.assertTrue(download.data.startswith(b'%PDF'))
                download.close()
                denied = self.call(url.removeprefix('/api/v1'),None,'other','get')
                self.assertEqual(denied.status_code, 403)
            repeated = self.call(f'/orders/{order_id}/document', {})
            self.assertEqual(repeated.json['document']['url'], url)

    def test_reviewed_migration_is_repeatable_and_detects_stale_exports(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
        from phase2_migration import fingerprint
        from apply_phase2_migration import apply_change
        from services.clinical_contract import ClinicalError
        source = {'patient_id': 'p', 'biomarkers': [{'name': 'Synthetic', 'value': 4, 'units': 'mmol/L'}]}
        db.collection('laboratories').document('old').set(source)
        change = {'collection': 'laboratory', 'id': 'legacy-old', 'sourceCollection': 'laboratories', 'sourceId': 'old',
                  'beforeHash': fingerprint(source), 'create': {'patientId': 'p', 'state': 'unreviewed-legacy', 'biomarkers': source['biomarkers']}}
        self.assertEqual(apply_change(db, change, 'synthetic-review'), 'applied')
        self.assertEqual(apply_change(db, change, 'synthetic-review'), 'already-applied')
        patient = db.collection('patients').document('p').get().to_dict()
        patient_change = {'collection': 'patients', 'id': 'p', 'beforeHash': fingerprint(patient), 'patch': {'schemaVersion': 2}}
        db.collection('patients').document('p').update({'name': 'Changed after export'})
        with self.assertRaises(ClinicalError):
            apply_change(db, patient_change, 'synthetic-review')
        self.assertNotIn('schemaVersion', db.collection('patients').document('p').get().to_dict())

    def test_concurrent_draft_revisions_and_clear_tombstone(self):
        path = '/patients/p/draft'
        with ThreadPoolExecutor(max_workers=2) as executor:
            replies = list(executor.map(lambda text: self.call(path, {'formData': {'subjective': text}, 'expectedRevision': 0}, method='put'), ['A', 'B']))
        self.assertEqual(sorted(reply.status_code for reply in replies), [200, 409])
        current = self.call(path, None, method='get').json
        self.assertEqual(current['revision'], 1)
        self.assertIn(current['draft']['formData']['subjective'], ['A', 'B'])
        self.assertEqual(self.call(path + '?expectedRevision=1', None, method='delete').json['revision'], 2)
        self.assertEqual(self.call(path, {'formData': {'subjective': 'Stale'}, 'expectedRevision': 1}, method='put').status_code, 409)
        self.assertIsNone(self.call(path, None, method='get').json['draft'])

    def test_diagnostic_submission_persists_history_and_returns_completed_matches(self):
        from services.task_queue import DurableTaskQueue
        from clinical_core.correlator import correlate_diagnostics
        db.collection('consultations').document('history').set({'patientId': 'p', 'status': 'Finalized',
            'date': '2026-10-01', 'soap': {'subjective': 'Synthetic headache'}})
        current = {'subjective': 'Fever with headache, muscle pain, joint pain and rash.',
                   'objective': 'Synthetic examination', 'temp': 38.2, 'temperatureUnit': 'C',
                   'bp': '120/80', 'hr': 96, 'rr': 18, 'spo2': 98}
        response = self.call('/ai/correlate', {'patient': {'id': 'p'}, 'current': current})
        self.assertEqual(response.status_code, 202, response.json)
        key = response.json['taskId']
        queue = DurableTaskQueue(db)
        job = queue.claim(key)
        self.assertIsNotNone(job)
        self.assertEqual(job['args'][1][0]['soap']['subjective'], 'Synthetic headache')
        result = correlate_diagnostics(*job['args'])
        self.assertTrue(queue.finish(job, result))
        with server.app.test_client() as client:
            polled = client.get('/api/v1/tasks/' + key, headers={'Authorization': 'Bearer doctor',
                'Origin': 'http://localhost:5173','X-Web-Session':self.session_keys['doctor']})
        self.assertEqual(polled.status_code, 200)
        self.assertEqual(polled.headers['Access-Control-Allow-Origin'], 'http://localhost:5173')
        self.assertEqual(polled.json['status'], 'SUCCESS')
        self.assertEqual(polled.json['result'][0]['condition'], 'Consider: Dengue Fever')
        self.assertNotIn('args', polled.json)

    def test_finding_review_concurrent_retry_audit_and_rerun(self):
        from services.task_queue import DurableTaskQueue
        from clinical_core.correlator import correlate_diagnostics
        queue=DurableTaskQueue(db)
        current={'subjective':'No fever. Cough today.'}
        submitted=self.call('/ai/correlate',{'patient':{'id':'p'},'current':current})
        key=submitted.json['taskId'];job=queue.claim(key)
        result=correlate_diagnostics(*job['args']);self.assertTrue(queue.finish(job,result))
        finding=next(f for f in result[0]['findingEvidence'] if f['concept']=='fever')
        body={'findingId':finding['findingId'],'contextHash':result[0]['contextHash'],
              'corrected':{'assertion':'affirmed','temporality':'current','experiencer':'patient'},
              'reason':'Synthetic clinician interpretation review', 'requestId':'synthetic-review-retry'}
        with ThreadPoolExecutor(max_workers=3) as pool:
            replies=list(pool.map(lambda _:self.call(f'/ai/tasks/{key}/finding-reviews',body),range(3)))
        self.assertEqual([r.status_code for r in replies],[201,201,201],[r.json for r in replies])
        self.assertEqual(len({r.json['reviewId'] for r in replies}),1)
        self.assertEqual(len(list(db.collection('ai_finding_reviews').stream())),1)
        events=[s.to_dict() for s in db.collection('auditLogs').stream() if s.to_dict().get('action')=='AI_FINDING_INTERPRETATION_CORRECTED']
        self.assertEqual(len(events),1)
        reviewed={**current,'findingReviewIds':replies[0].json['reviewIds']}
        response=self.call('/ai/correlate',{'patient':{'id':'p'},'current':reviewed})
        self.assertEqual(response.status_code,202,response.json)
        job=queue.claim(response.json['taskId']);result=correlate_diagnostics(*job['args'])
        self.assertIsNotNone(result[0]['rankingScore'])
        self.assertEqual(job['args'][2]['subjective'],current['subjective'])
        self.assertTrue(queue.finish(job,result))
        self.assertEqual(len(db.collection('tasks').document(job['id']).get().to_dict()['result'][0]['findingReviews']),1)
        reviewed['subjective']='Changed notes'
        self.assertEqual(self.call('/ai/correlate',{'patient':{'id':'p'},'current':reviewed}).status_code,409)

    def test_durable_worker_claim_restart_and_expired_cleanup(self):
        from services.task_queue import DurableTaskQueue
        from datetime import datetime, timezone, timedelta
        queue, now = DurableTaskQueue(db), datetime.now(timezone.utc)
        key = queue.submit('suggest', ['plan', {'id': 'p'}, {}], 'doctor', 'p', now)
        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(pool.map(lambda _: DurableTaskQueue(db).claim(key, now), range(2)))
        self.assertEqual(sum(job is not None for job in claims), 1)
        original = next(job for job in claims if job)
        recovered = DurableTaskQueue(db).claim(key, now + timedelta(seconds=121))
        self.assertFalse(queue.finish(original, 'stale', now=now + timedelta(seconds=122)))
        self.assertTrue(queue.finish(recovered, 'recovered', now=now + timedelta(seconds=122)))
        self.assertEqual(list(queue.candidates(now + timedelta(seconds=200))), [])
        self.assertEqual(queue.purge_expired(now + timedelta(days=8)), 1)
        self.assertFalse(db.collection('tasks').document(key).get().exists)
        self.assertFalse(db.collection('task_payloads').document(key).get().exists)

    def test_indexed_directory_filters_before_pages_with_duplicate_names(self):
        from services.operations import directory_fields
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
        from phase5_migration import activate_directory
        for key in ('p', 'q'):
            ref = db.collection('patients').document(key)
            ref.update(directory_fields(ref.get().to_dict()))
        for key, status, gender in [('a', 'Active', 'male'), ('b', 'Active', 'male'), ('c', 'Archived', 'male'), ('d', 'Active', 'female')]:
            row = {'name': 'Same synthetic name', 'status': status, 'gender': gender}
            db.collection('patients').document(key).set({**row, **directory_fields(row)})
        activate_directory(db, 'synthetic-review')
        with patch.dict(os.environ, {'DIRECTORY_INDEXED': 'true'}):
            path = '/patients/?paginate=true&pageSize=1&search=same&gender=male'
            first = self.call(path, None, method='get')
            self.assertEqual(first.status_code, 200, first.json)
            self.assertEqual(first.json['patients'][0]['id'], 'a')
            self.assertTrue(first.json['hasMore'])
            second = self.call(path + '&startAfter=a', None, method='get')
            self.assertEqual(second.json['patients'][0]['id'], 'b')
            self.assertFalse(second.json['hasMore'])
        self.assertTrue(any(row.to_dict().get('action') == 'DIRECTORY_ACTIVATED' for row in db.collection('auditLogs').stream()))

    def test_encrypted_database_and_attachment_restore_drill(self):
        from services.recovery import snapshot, create_bundle, restore_empty, encode, verify_restored
        from services.local_backups import configuration_fingerprints
        import tempfile
        root = Path(__file__).resolve().parents[1] / '.test-tmp'
        root.mkdir(exist_ok=True)
        db.collection('consultations').document('signed').set({'patientId': 'p', 'patientReference':db.document('patients/p'), 'status': 'Finalized', 'signedAt': firestore.SERVER_TIMESTAMP})
        db.collection('consultations').document('signed').collection('addenda').document('add').set({'text': 'Synthetic retained addendum'})
        from services.upload_clearance import trusted_generated
        db.collection('uploaded_files').document('synthetic.pdf').set({'state': 'linked', 'patientId': 'p','ownerId':'patient','ownerRole':'Patient',**trusted_generated(b'%PDF synthetic restore drill','synthetic-fixture')})
        with tempfile.TemporaryDirectory(dir=root) as source, tempfile.TemporaryDirectory(dir=root) as target:
            Path(source, 'synthetic.pdf').write_bytes(b'%PDF synthetic restore drill')
            records = snapshot(db)
            hashes=configuration_fingerprints(Path(__file__).resolve().parents[2])
            bundle = create_bundle(records, source, 'demo-ehr-nexus', b'k' * 32,{'configurationFingerprints':hashes})
            req = urllib.request.Request(f"http://{os.environ['FIRESTORE_EMULATOR_HOST']}/emulator/v1/projects/demo-ehr-nexus/databases/(default)/documents", method='DELETE')
            urllib.request.urlopen(req, timeout=10).close()
            outcome = restore_empty(db, bundle, b'k' * 32, target)
            self.assertEqual(outcome, {'documents': len(records), 'attachments': 1,
                'attachmentsComplete': True, 'declaredAttachmentExceptions': 0})
            self.assertEqual(snapshot(db), records)
            self.assertEqual(Path(target, 'synthetic.pdf').read_bytes(), Path(source, 'synthetic.pdf').read_bytes())
            started=time.monotonic()
            verified=verify_restored(db,bundle,b'k'*32,target,{'doctor','patient','other'},hashes)
            self.assertTrue(verified['localChecksComplete'],verified)
            with patch.dict(server.app.config,{'UPLOAD_FOLDER':target}):
                own=self.call('/upload/synthetic.pdf',None,'patient','get');other=self.call('/upload/synthetic.pdf',None,'other','get')
                try:
                    self.assertEqual(own.status_code,200,own.json if own.is_json else 'download')
                    self.assertEqual(own.get_data(),b'%PDF synthetic restore drill')
                    self.assertEqual(other.status_code,403)
                finally:own.close();other.close()
            print(f'Synthetic restore readback and owned-download check: {time.monotonic()-started:.3f}s; production RPO/RTO and actual Auth restoration remain unverified')
            with self.assertRaises(ValueError): restore_empty(db, bundle, b'k' * 32, target)

    def test_restore_rejects_target_with_orphaned_subcollections(self):
        from services.recovery import create_bundle, restore_empty
        import tempfile
        root = Path(__file__).resolve().parents[1] / '.test-tmp'
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as source, tempfile.TemporaryDirectory(dir=root) as target:
            bundle = create_bundle({}, source, 'demo-ehr-nexus', b'k' * 32)
            req = urllib.request.Request(f"http://{os.environ['FIRESTORE_EMULATOR_HOST']}/emulator/v1/projects/demo-ehr-nexus/databases/(default)/documents", method='DELETE')
            urllib.request.urlopen(req, timeout=10).close()
            db.collection('consultations').document('missing-parent').collection('addenda').document('existing').set({'text': 'Synthetic orphan'})
            with self.assertRaises(ValueError): restore_empty(db, bundle, b'k' * 32, target)
            self.assertTrue(db.collection('consultations').document('missing-parent').collection('addenda').document('existing').get().exists)

    def test_indexed_directory_read_bound_with_growing_archive_fixture(self):
        from services.operations import directory_fields
        import services.operations as operations
        from time import monotonic
        for start in range(0, 2000, 400):
            batch = db.batch()
            for number in range(start, start + 400):
                row = {'name': f'Synthetic workload {number:05d}', 'status': 'Archived' if number % 2 else 'Active', 'gender': 'male'}
                batch.create(db.collection('patients').document(f'fixture-{number:05d}'), {**row, **directory_fields(row)})
            batch.commit()
        db.collection('operations').document('directory').set({'version': 3, 'reviewId': 'synthetic-fixture'})
        with patch.dict(os.environ, {'DIRECTORY_INDEXED': 'true'}), patch.object(operations, 'record_reads', wraps=operations.record_reads) as reads:
            started = monotonic()
            first = self.call('/patients/?paginate=true&pageSize=50&search=synthetic%20workload&gender=male', None, method='get')
            elapsed = monotonic() - started
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual(len(first.json['patients']), 50)
        self.assertTrue(first.json['hasMore'])
        self.assertTrue(all(row['status'] == 'Active' for row in first.json['patients']))
        self.assertEqual(reads.call_args.args, (51,))
        print(f'Synthetic 2,000-row indexed page: {elapsed:.3f}s, 51 query documents; deployment index/latency acceptance remains separate')

    def test_materialized_dashboard_isolated_and_invalidated_with_mutations(self):
        from services.dashboard_reports import refresh_reports, read_report
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        clinic_day=now.astimezone(__import__('zoneinfo').ZoneInfo('Asia/Manila')).date()
        # This read-model test needs an available fixture doctor on weekends too.
        db.collection('users').document('doctor').update({'availability':{'workingDays':[clinic_day.strftime('%A')],'startTime':'09:00','endTime':'17:00'}})
        booking = {**self.booking, 'date': clinic_day.isoformat()}
        self.assertEqual(self.call('/appointments/', booking, 'doctor').status_code, 201)
        db.collection('users').document('doctor-b').set({'role': 'Doctor'})
        db.collection('patients').document('p').update({'privateNotes': 'Synthetic private note'})
        self.assertTrue(refresh_reports(db, now))
        own = read_report(db, {'uid': 'doctor', 'role': 'Doctor'}, None, now)
        other = read_report(db, {'uid': 'doctor-b', 'role': 'Doctor'}, None, now)
        self.assertEqual(own['stats']['activePatients']['value'], '1')
        self.assertEqual(other['stats']['activePatients']['value'], '0')
        self.assertNotIn('privateNotes', own['upNext'][0])
        with patch.dict(os.environ, {'DASHBOARD_MATERIALIZED': 'true'}), patch('routes.dashboard.bounded_rows', side_effect=AssertionError('API must use its read model')):
            reply = self.call('/dashboard/', None, method='get')
            self.assertEqual(reply.status_code, 200, reply.json)
            self.assertEqual(reply.json['reportStatus'], 'current')
        self.assertEqual(self.call('/patients/', {'name': 'Synthetic newly added'}).status_code, 201)
        self.assertEqual(read_report(db, {'uid': 'doctor', 'role': 'Doctor'}, None, now)['reportStatus'], 'refresh-pending')
        self.assertTrue(refresh_reports(db, now))
        self.assertEqual(read_report(db, {'uid': 'doctor', 'role': 'Doctor'}, None, now)['reportStatus'], 'current')

    def test_projection_discards_snapshot_crossed_by_a_clinical_write(self):
        import services.dashboard_reports as reports
        self.assertTrue(reports.refresh_reports(db))
        prior = db.collection('operations').document('dashboard_projection').get().to_dict()
        original = reports.paged_rows
        def crossed(database, name, size=200):
            rows = original(database, name, size)
            if name == 'patients':
                self.assertEqual(self.call('/patients/', {'name': 'Synthetic concurrent write'}).status_code, 201)
            return rows
        with patch.object(reports, 'paged_rows', side_effect=crossed):
            self.assertFalse(reports.refresh_reports(db))
        self.assertEqual(db.collection('operations').document('dashboard_projection').get().to_dict(), prior)

    def test_mutation_audit_failure_rolls_back_actual_firestore_transaction(self):
        from services.audit_events import AuditedTransaction
        with patch.object(AuditedTransaction, 'finish', side_effect=RuntimeError('Synthetic audit failure')):
            response = self.call('/patients/', {'name': 'Synthetic new record'})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(len(list(db.collection('patients').stream())), 2)
        response = self.call('/patients/', {'name': 'Synthetic new record'})
        self.assertEqual(response.status_code, 201, response.json)
        rows = [snap.to_dict() for snap in db.collection('auditLogs').stream()]
        self.assertTrue(any(row.get('action') == 'POST:patients.create_patient' and row.get('userId') == 'doctor' for row in rows))

    def test_phase3_patient_edits_use_atomic_source_versions(self):
        version = self.call('/patients/p', None, method='get').json['version']
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda value:self.call('/patients/p', {'contactNumber':value, 'expectedVersion':version}, method='put'), ['one','two']))
        self.assertEqual(sorted(r.status_code for r in replies), [200,409], [r.json for r in replies])
        self.assertIn(db.collection('patients').document('p').get().to_dict()['contactNumber'], ('one','two'))

    def test_phase3_account_boundary_lock_has_one_winner_and_durable_recovery(self):
        from services.account_recovery import begin, complete, pending, assert_primary
        from services.clinical_contract import ClinicalError, atomic
        db.collection('users').document('quality-admin').set({'role':'Administrator'})
        def reserve(_):
            try: return begin(db, 'doctor', 'quality-admin', 'update', 0)
            except ClinicalError as error: return error.status
        with ThreadPoolExecutor(max_workers=3) as pool: results = list(pool.map(reserve, range(3)))
        winner = [v for v in results if isinstance(v,str)]
        self.assertEqual(len(winner),1,results);self.assertEqual(results.count(409),2)
        op = db.collection('account_operations').document(winner[0]).get().to_dict()
        self.assertNotIn('password',op)
        self.assertEqual([r['id'] for r in pending(db)['items']], winner)
        complete(db,winner[0],'compensated')
        self.assertFalse(db.collection('account_operation_locks').document('doctor').get().exists)
        with self.assertRaises(ClinicalError):atomic(db, lambda tx:assert_primary(db,tx,winner[0]))

    def test_phase3_indexed_directory_frozen_anchor_and_filter_binding(self):
        from services.operations import directory_fields
        from urllib.parse import quote
        for pid in ('p','q'):
            ref=db.collection('patients').document(pid);ref.update(directory_fields(ref.get().to_dict()))
        for key,status in [('a','Active'),('b','Active'),('c','Archived')]:
            row={'name':'Repeated quality name','status':status,'gender':'male'}
            db.collection('patients').document(key).set({**row,**directory_fields(row)})
        db.collection('operations').document('directory').set({'version':3})
        with patch.dict(os.environ,{'DIRECTORY_INDEXED':'true'}):
            path='/patients/?paginate=true&pageSize=1&search=repeated&gender=male'
            first=self.call(path,None,method='get');self.assertEqual(first.status_code,200,first.json)
            cursor=quote(first.json['nextCursor'],safe='')
            db.collection('patients').document('a').delete()
            second=self.call(path+'&startAfter='+cursor,None,method='get')
            self.assertEqual(second.status_code,200,second.json);self.assertEqual(second.json['patients'][0]['id'],'b')
            mismatch=self.call(path.replace('gender=male','gender=female')+'&startAfter='+cursor,None,method='get')
            self.assertEqual(mismatch.status_code,409)
            all_rows=self.call('/patients/?paginate=true&pageSize=10&search=repeated&includeArchived=true',None,method='get')
            self.assertEqual([r['id'] for r in all_rows.json['patients']],['b','c'])

    def test_phase3_reviewed_derived_migration_apply_rollback_and_stale_guard(self):
        from services.integrity_review import audit_export, apply_derived, fingerprint
        from services.clinical_contract import ClinicalError
        original={s.id:s.to_dict() for s in db.collection('patients').stream()}
        report=audit_export({'patients':original}); review=fingerprint(report)
        for change in report['changes']: apply_derived(db,change,review)
        for change in reversed(report['changes']):apply_derived(db,change,review,rollback=True)
        self.assertEqual({s.id:s.to_dict() for s in db.collection('patients').stream()},original)
        change=report['changes'][0];apply_derived(db,change,review)
        db.collection('patients').document(change['id']).update({'notes':'Later synthetic protected edit'})
        with self.assertRaises(ClinicalError):apply_derived(db,change,review,rollback=True)
        self.assertTrue(any(s.to_dict()['action']=='DERIVED_MIGRATION_ROLLED-BACK' for s in db.collection('auditLogs').stream()))

    def test_phase3_expiry_approval_race_never_reconfirms_expired_hold(self):
        from datetime import datetime,timezone
        from services.appointment_payments import expire_reservation
        row=self.call('/appointments/',self.payment_booking,'patient').json['appointment']
        past=(datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat()
        db.collection('appointments').document(row['id']).update({'reservationExpiresAt':past,'expiryCheckAt':past})
        with ThreadPoolExecutor(max_workers=2) as pool:
            approval=pool.submit(self.call,'/appointments/'+row['id'],{'status':'confirmed','expectedRevision':row['revision']},'doctor','put')
            expiry=pool.submit(expire_reservation,db,row['id'])
            self.assertEqual(approval.result().status_code,409);self.assertTrue(expiry.result())
        self.assertEqual(db.collection('appointments').document(row['id']).get().to_dict()['status'],'expired')

    def test_phase3_duplicate_addenda_retain_immutable_signed_snapshot(self):
        row=self.call('/consultations/complete',self.command).json['completion']
        ref=db.collection('consultations').document(row['consultationId']); before=ref.get().to_dict()
        payload={'text':'Synthetic signed addendum','idempotencyKey':'phase3-addendum'}
        with ThreadPoolExecutor(max_workers=3) as pool:
            replies=list(pool.map(lambda _:self.call('/consultations/'+ref.id+'/addenda',payload),range(3)))
        self.assertTrue(all(r.status_code==201 for r in replies),[r.json for r in replies])
        self.assertEqual(len(list(ref.collection('addenda').stream())),1)
        self.assertEqual(ref.get().to_dict(),before)

    def test_phase3_expired_worker_jobs_are_not_starved_by_new_backlog(self):
        from services.task_queue import DurableTaskQueue
        from datetime import datetime,timezone
        now=datetime.now(timezone.utc);queue=DurableTaskQueue(db)
        recovery=queue.submit('suggest',[],'doctor','p',now)
        db.collection('tasks').document(recovery).update({'status':'RUNNING','leaseUntil':now-timedelta(seconds=1)})
        for _ in range(8):queue.submit('suggest',[],'doctor','p',now)
        self.assertEqual(queue.candidates(now)[0],recovery)
        self.assertNotEqual(queue.candidates(now)[0],recovery)
        self.assertEqual(queue.candidates(now)[0],recovery)

    def test_phase10_shared_cost_budget_has_one_last_slot_across_clients(self):
        from services.cost_limits import consume
        from services.clinical_contract import ClinicalError
        from datetime import datetime, timezone
        at = datetime(2026, 10, 17, tzinfo=timezone.utc)
        for _ in range(9):
            consume(db, 'budget-owner', 'extract', at)
        def attempt(_):
            # Independent clients share server-side counters, not local memory.
            try:
                consume(firestore.client(), 'budget-owner', 'extract', at)
                return 200
            except ClinicalError as error:
                return error.status
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(attempt, range(3)))
        self.assertEqual(sorted(results), [200, 429, 429])
        counters = [row.to_dict()['count'] for row in db.collection('operation_budgets').stream()]
        self.assertEqual(sorted(counters), [10, 10])

if __name__ == '__main__':
    unittest.main(verbosity=2)

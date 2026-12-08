"""Patient native request/checkout recovery with synthetic provider IO only."""
import copy,hashlib,json,os,unittest
from pathlib import Path
from unittest.mock import patch
import test_appointment_payments as payments

class AndroidPatientBookingTests(unittest.TestCase):
    def setUp(self):
        self.base=payments.AppointmentPaymentsTests();self.base.setUp();self.addCleanup(self.base.doCleanups)
        self.db=self.base.db
        self.fixture=json.loads((Path(__file__).resolve().parents[2]/'security-tests/fixtures/android-patient-booking-contract.json').read_text(encoding='utf-8'))
    def call(self,*args,**kwargs):return self.base.call(*args,**kwargs)
    def command(self):
        quote=self.base.quote()
        return {**self.fixture['command'],'quoteId':quote['id'],'acceptedPolicyVersion':quote['policyVersion']}
    def book(self):
        command=self.command();result=self.call('patient-a','post','/appointments/',json=command)
        self.assertEqual(result.status_code,201,result.json);return command,result.json['appointment']
    def test_native_request_exact_replay_and_read_only_receipt_after_lost_response(self):
        command,booking=self.book();count=len(self.db.data['appointments'])
        expected='patient-booking-'+hashlib.sha256(('patient-a:'+command['requestId']).encode()).hexdigest()
        self.assertEqual(booking['id'],expected)
        self.assertEqual((booking['status'],booking['paymentStatus']),('pending','unpaid'))
        for _ in range(2):
            receipt=self.call('patient-a','post','/appointments/request-status',json={'command':command})
            self.assertEqual(receipt.status_code,200,receipt.json);self.assertEqual(receipt.json['appointment']['id'],expected)
            self.assertNotIn('creationCommandHash',receipt.json['appointment'])
        self.assertEqual(self.call('patient-a','post','/appointments/',json=command).json['appointment']['id'],expected)
        self.assertEqual(len(self.db.data['appointments']),count);self.assertEqual(self.base.create.call_count,0)
    def test_receipt_is_owner_content_scoped_and_absence_is_unconfirmed(self):
        command=self.command();before=copy.deepcopy(self.db.data['appointments'])
        status=self.call('patient-a','post','/appointments/request-status',json={'command':command})
        self.assertEqual(status.json['state'],'unconfirmed');self.assertEqual(self.db.data['appointments'],before)
        self.assertEqual(self.call('doctor-a','post','/appointments/request-status',json={'command':command}).status_code,403)
        self.assertEqual(self.call('patient-b','post','/appointments/request-status',json={'command':command}).status_code,403)
        saved=self.call('patient-a','post','/appointments/',json=command);self.assertEqual(saved.status_code,201,saved.json)
        changed={**command,'reason':'Different retained content'}
        self.assertEqual(self.call('patient-a','post','/appointments/request-status',json={'command':changed}).status_code,409)
        self.assertEqual(self.call('patient-a','post','/appointments/',json=changed).status_code,409)
    def test_replay_after_cancellation_does_not_rebook_and_doctor_contract_stays_separate(self):
        command,row=self.book();path='/appointments/'+row['id']
        self.assertEqual(self.call('patient-a','put',path,json={'status':'cancelled','expectedRevision':1}).status_code,200)
        self.assertEqual(self.call('patient-a','post','/appointments/',json=command).json['appointment']['status'],'cancelled')
        self.assertEqual(self.call('doctor-a','post','/appointments/',json=command).status_code,403)
        wrong={k:v for k,v in command.items() if k!='requestId'};wrong['idempotencyKey']='doctor-only-command-key'
        self.assertEqual(self.call('patient-a','post','/appointments/',json=wrong).status_code,403)
    def test_native_fee_quote_matches_policy_and_slot_duration_validation(self):
        response=self.call('patient-a','get','/payments/preview?doctorId=doctor-a&clinicName=General%20Clinic')
        self.assertEqual(response.status_code,200,response.json);value=response.json['data']
        self.assertEqual(value['service'],self.fixture['preview']['service']);self.assertRegex(value['clinicDate'],r'^\d{4}-\d{2}-\d{2}$')
        for duration in (0,241,'30',True):
            command=self.command();response=self.call('patient-a','post','/appointments/',json={**command,'durationMinutes':duration})
            self.assertEqual(response.status_code,400,response.json)
        self.assertFalse(self.db.data['appointments'])
    def test_native_request_approval_payment_and_doctor_queue_require_verified_provider_update(self):
        _,row=self.book();path='/payments/appointments/'+row['id']
        self.assertEqual(self.base.checkout(row).status_code,409)
        approved=self.base.approve(row);self.assertEqual(approved['status'],'awaiting_payment')
        checkout=self.base.checkout(approved);self.assertEqual(checkout.status_code,200,checkout.json)
        self.assertEqual(checkout.json['data']['checkoutUrl'],self.fixture['checkoutUrl'])
        for _ in range(3):self.assertNotEqual(self.call('patient-a','get',path).json['data']['paymentStatus'],'paid')
        self.assertEqual(self.base.create.call_count,1)
        self.base.paid();self.assertEqual(self.base.webhook().status_code,200)
        self.assertEqual(self.base.webhook().status_code,200)
        status=self.call('patient-a','get',path).json['data'];self.assertEqual((status['status'],status['paymentStatus']),('confirmed','paid'));self.assertEqual(len(status['paymentReferences']),1)
        from services.clinical_contract import CLINIC_TZ
        from datetime import datetime
        with patch('services.consultation_queue.datetime') as clock:
            clock.now.return_value=datetime(2030,1,7,tzinfo=CLINIC_TZ)
            clock.strptime.side_effect=datetime.strptime
            queue=self.call('doctor-a','get','/consultations/queue')
        self.assertEqual(queue.status_code,200,queue.json)
        self.assertTrue(next(item for item in queue.json['appointments'] if item['id']==row['id'])['canStart'])
        self.assertEqual(self.db.data['appointments'][row['id']]['bookingStatus'],'confirmed')
    def test_existing_checkout_recovery_and_ambiguous_provider_create_never_post_twice(self):
        _,row=self.book();row=self.base.approve(row)
        with patch('services.paymongo_checkout.create_checkout',side_effect=TimeoutError('Synthetic uncertain provider')) as create:
            first=self.base.checkout(row)
            create.assert_called_once()
        self.assertEqual(first.status_code,502)
        status=self.call('patient-a','get','/payments/appointments/'+row['id']).json['data']
        self.assertEqual(status['attemptStatus'],'unconfirmed');self.assertFalse(status['checkoutRecoverable']);self.assertTrue(status['checkoutRetryable'])
        # PayMongo never returned an ID, so no payment link exists; the patient can simply try again.
        retried=self.base.checkout(row)
        self.assertEqual(retried.status_code,200,retried.json);self.assertEqual(self.base.create.call_count,1)
        status=self.call('patient-a','get','/payments/appointments/'+row['id']).json['data']
        self.assertEqual(status['attemptStatus'],'ready');self.assertFalse(status['checkoutRetryable'])
    def test_unpaid_reschedule_is_versioned_and_financial_changes_are_not_patient_permissions(self):
        _,row=self.book();path='/appointments/'+row['id']
        changed=self.call('patient-a','put',path,json={'date':'2030-01-08','time':'10:00','reason':'Synthetic reschedule','expectedRevision':1})
        self.assertEqual(changed.status_code,200,changed.json);self.assertEqual(changed.json['appointment']['status'],'pending')
        self.assertEqual(self.call('patient-a','put',path,json={'status':'cancelled','expectedRevision':1}).status_code,409)
        approved=self.base.approve(changed.json['appointment']);self.assertEqual(self.base.checkout(approved).status_code,200)
        current=self.db.data['appointments'][row['id']]['revision']
        # An unpaid request can be withdrawn; its open checkout is closed at the provider first.
        self.assertEqual(self.call('patient-a','put',path,json={'status':'cancelled','expectedRevision':current}).status_code,200)
        stored=self.db.data['appointments'][row['id']];self.assertEqual(stored['status'],'cancelled')
        self.assertEqual(self.db.data['appointment_payment_attempts'][stored['checkoutAttemptId']]['state'],'expired')
        self.assertEqual(self.call('patient-b','get','/payments/appointments/'+row['id']).status_code,403)
        self.assertEqual(self.call('patient-a','post','/payments/reconcile',json={'appointmentId':row['id'],'sessionId':'cs_synthetic'}).status_code,403)
        # Patients may cancel their own paid visit with a refund; an incomplete command is refused.
        self.assertEqual(self.call('patient-a','post','/payments/refunds',json={}).status_code,400)
    def test_disabled_collection_and_expired_deadline_cannot_create_provider_session(self):
        _,row=self.book();approved=self.base.approve(row)
        with patch.dict(os.environ,PAYMENTS_SANDBOX_ENABLED='false'):
            self.assertFalse(self.call('patient-a','get','/payments/appointments/'+row['id']).json['data']['checkoutAvailable'])
            self.assertEqual(self.base.checkout(approved).status_code,503)
        self.base.overdue(approved);self.assertEqual(self.base.checkout(approved).status_code,409)
        self.assertEqual(self.base.create.call_count,0)

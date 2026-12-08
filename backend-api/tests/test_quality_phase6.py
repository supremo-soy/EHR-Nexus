"""Synthetic payment recovery/operational boundaries; no merchant network calls."""
import copy
import hashlib
import hmac
import os
import tempfile
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
import test_appointment_payments as base
from services.appointment_billing import now
from services.clinical_contract import ClinicalError
from services.payment_reconciliation import reconcile_booking, reconciliation_status
from services.payment_setup import payment_secret, validate_payment_environment
from services.payment_release import assessment


class PaymentRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.pay = base.AppointmentPaymentsTests(); self.pay.setUp(); self.addCleanup(self.pay.doCleanups)
        self.db = self.pay.db
        self.row = self.pay.approve(self.pay.book())
        self.assertEqual(self.pay.checkout(self.row).status_code, 200)
        self.attrs = {'livemode':False,'status':'paid','amount':50000,'currency':'PHP','fee':100,'net_amount':49900,'refunds':[]}
        self.payment = patch('services.paymongo_checkout.get_payment', side_effect=lambda value: {'id':value,'type':'payment','attributes':copy.deepcopy(self.attrs)})
        self.payment.start(); self.addCleanup(self.payment.stop)

    def test_missed_callback_recovers_one_ledger_entry_without_another_checkout(self):
        self.pay.paid()
        for _ in range(2):
            response = self.pay.call('secretary','post','/payments/reconciliation/check',json={'appointmentId':self.row['id']})
            self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.pay.create.call_count,1)
        self.assertEqual(len(self.db.data['appointment_payments']),1)
        ledger = self.db.data['appointment_payments']['pay_synthetic']
        self.assertEqual(ledger['verification'],'authenticated_provider_reconciliation')
        self.assertFalse(ledger['bankSettlementVerified'])
        self.assertEqual(ledger['providerFeeMinor'],100)
        self.assertEqual(self.db.data['appointments'][self.row['id']]['status'],'confirmed')
        self.assertEqual(self.pay.webhook().status_code,200)
        self.assertEqual(len(self.db.data['appointment_payments']),1)

    def test_recovery_rejects_foreign_mode_reference_and_amount(self):
        self.pay.paid()
        original = copy.deepcopy(self.pay.session)
        for change in ('mode','reference','amount'):
            self.pay.session = copy.deepcopy(original)
            if change=='mode': self.pay.session['attributes']['livemode']=True
            if change=='reference': self.pay.session['attributes']['reference_number']='b'*64
            if change=='amount': self.pay.session['attributes']['payments'][0]['attributes']['amount']=1
            with self.assertRaises(ClinicalError): reconcile_booking(self.db,self.row['id'])
        self.assertFalse(self.db.data.get('appointment_payments'))
        self.assertEqual(self.pay.create.call_count,1)

    def test_late_provider_payment_remains_review_and_never_confirms_appointment(self):
        self.pay.overdue(self.row); self.pay.paid()
        reconcile_booking(self.db,self.row['id'])
        self.assertEqual(self.db.data['appointments'][self.row['id']]['status'],'payment_review')
        report = reconciliation_status(self.db,{'uid':'secretary','role':'Secretary'})
        self.assertIn('paid_unconfirmed',[r['code'] for r in report['exceptions']])

    def test_unknown_session_is_visible_and_can_be_created_again(self):
        attempt = self.db.data['appointment_payment_attempts'][self.pay.session['attributes']['reference_number']]
        attempt.pop('sessionId');attempt['state']='unconfirmed'
        reconcile_booking(self.db,self.row['id'])
        report = self.pay.call('secretary','get','/payments/reconciliation')
        self.assertEqual(report.status_code,200)
        self.assertIn('unknown_checkout',[r['code'] for r in report.json['data']['exceptions']])
        # No payment link was ever issued for it, so the patient may start a new checkout.
        self.assertEqual(self.pay.checkout(self.row).status_code,200)
        self.assertEqual(self.pay.create.call_count,2)

    def test_recovery_rejects_other_clinics_and_requires_recent_sign_in(self):
        self.db.data['users']['secretary']['clinic'] = 'Other Clinic'
        with patch('services.paymongo_checkout.get_checkout') as retrieve:
            self.assertEqual(self.pay.call('secretary','post','/payments/reconciliation/check',json={'appointmentId':self.row['id']}).status_code,403)
            retrieve.assert_not_called()
        self.db.data['users']['secretary']['clinic'] = 'General Clinic'
        for actor in ('patient-a','doctor-a'):
            self.assertEqual(self.pay.call(actor,'post','/payments/reconciliation/check',json={'appointmentId':self.row['id']}).status_code,403)
        self.assertEqual(self.pay.call('patient-a','get','/payments/reconciliation').status_code,403)
        with patch('utils.auth.verify_token',return_value={'uid':'secretary','auth_time':int(time.time())-600}),\
             patch('services.paymongo_checkout.get_checkout') as retrieve:
            self.assertEqual(self.pay.call('secretary','post','/payments/reconciliation/check',json={'appointmentId':self.row['id']}).status_code,401)
            retrieve.assert_not_called()

    def test_fee_difference_is_explicit_and_resolves_only_after_verified_match(self):
        self.pay.paid();self.pay.webhook()
        self.db.data['appointment_payments']['pay_synthetic']['expectedFeeMinor']=200
        reconcile_booking(self.db,self.row['id'])
        self.assertIn('fee_difference',[r['code'] for r in reconciliation_status(self.db,{'uid':'secretary','role':'Secretary'})['exceptions']])
        self.attrs['fee']=200
        reconcile_booking(self.db,self.row['id'])
        self.assertNotIn('fee_difference',[r['code'] for r in reconciliation_status(self.db,{'uid':'secretary','role':'Secretary'})['exceptions']])

    def test_unmatched_signed_session_keeps_an_administrator_exception(self):
        self.pay.session['attributes']['reference_number']='f'*64
        self.assertEqual(self.pay.webhook().status_code,200)
        report = reconciliation_status(self.db,{'role':'Administrator'})
        self.assertEqual(report['exceptions'][0]['code'],'unmatched_event')
        self.assertFalse(self.db.data.get('appointment_payments'))

    def test_webhook_rotation_accepts_only_bounded_previous_test_secret(self):
        from services.appointment_payments import verify_signature
        stamp=str(int(time.time()));raw=b'{"synthetic":true}'
        digest=hmac.new(b'old-synthetic',stamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
        header=f't={stamp},te={digest},li='
        with patch.dict(os.environ,{'PAYMONGO_WEBHOOK_SECRET_PREVIOUS':'old-synthetic','PAYMONGO_WEBHOOK_SECRET_PREVIOUS_UNTIL':(now()+timedelta(hours=1)).isoformat()}):
            verify_signature(raw,header)
            for until in (now()-timedelta(seconds=1),now()+timedelta(days=2)):
                with patch.dict(os.environ,{'PAYMONGO_WEBHOOK_SECRET_PREVIOUS_UNTIL':until.isoformat()}):
                    with self.assertRaises(ClinicalError):verify_signature(raw,header)
            with self.assertRaises(ClinicalError):verify_signature(raw,f't={stamp},te=,li={digest}')


class PaymentReleaseTests(unittest.TestCase):
    def test_hosted_origins_and_secret_file_contract_fail_closed(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2]/'.cache') as folder:
            secret=Path(folder)/'synthetic-key';secret.write_text('sk_test_synthetic')
            env={'PAYMONGO_SECRET_KEY_FILE':str(secret)}
            self.assertEqual(payment_secret('PAYMONGO_SECRET_KEY',env),'sk_test_synthetic')
            validate_payment_environment(env)
            with self.assertRaises(RuntimeError):payment_secret('PAYMONGO_SECRET_KEY',{**env,'PAYMONGO_SECRET_KEY':'sk_test_other'})
            secret.write_text('sk_live_synthetic')
            with self.assertRaises(RuntimeError):validate_payment_environment(env)
        env={'APP_ENV':'production','PAYMENTS_SANDBOX_ENABLED':'true','PAYMENTS_RETURN_ORIGIN':'https://clinic.example','PAYMENTS_WEBHOOK_ORIGIN':'https://api.example'}
        validate_payment_environment(env)
        for origin in ('http://localhost:5173','https://api.example/path','https://user:pass@api.example','https://api.example?private=value'):
            with self.assertRaises(RuntimeError):validate_payment_environment({**env,'PAYMENTS_WEBHOOK_ORIGIN':origin})

    def test_forged_flags_and_escaping_evidence_cannot_enable_live_collection(self):
        report=assessment({'schemaVersion':1,'livePaymentsEnabled':True,'approvals':{'merchant_and_channels':{'status':'passed','reviewer':'synthetic','checkedAt':'2026-10-16','evidenceFile':'../../.env','sha256':'a'*64}}},Path(__file__).parent)
        self.assertFalse(report['livePaymentsEnabled']);self.assertFalse(report['evidenceComplete'])
        self.assertIn('approval:merchant_and_channels',report['missing'])
        with self.assertRaises(RuntimeError):validate_payment_environment({'PAYMENTS_MODE':'live'})

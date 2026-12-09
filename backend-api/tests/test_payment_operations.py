"""Phase 5 uses synthetic patients and provider resources only; no external payments."""
import copy
import unittest
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4
import test_appointment_payments as base
from services.appointment_billing import now


class PaymentOperationsTests(unittest.TestCase):
    def test_refund_id_survives_failed_ledger_application_without_another_provider_request(self):
        from services.clinical_contract import ClinicalError
        with patch('services.payment_operations.apply_refund', side_effect=ClinicalError('Synthetic unavailable ledger',503)):
            result = self.cancel()
        self.assertEqual(result.status_code,200,result.json)
        command_id = result.json['data']['refundIds'][0]
        command = self.db.data['appointment_refunds'][command_id]
        self.assertEqual(command['state'],'unconfirmed')
        self.assertTrue(command['providerRefundId'].startswith('ref_'))
        self.assertEqual(self.settle(command_id).status_code,200)
        self.assertEqual(self.create.call_count,1)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['refundedMinor'],25000)

    def test_classic_refund_update_event_applies_only_retrieved_provider_status(self):
        result = self.cancel();command_id = result.json['data']['refundIds'][0]
        command = self.db.data['appointment_refunds'][command_id]
        self.resources[command['providerRefundId']]['attributes']['status']='failed'
        event={'data':{'attributes':{'type':'payment.refund.updated','livemode':False,'data':{'id':command['providerRefundId'],'type':'refund','attributes':{'status':'succeeded'}}}}}
        self.assertEqual(self.pay.webhook(event=event).status_code,200)
        self.assertEqual(self.db.data['appointment_refunds'][command_id]['state'],'failed')
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic'].get('refundedMinor',0),0)

    def test_classic_payment_refunded_envelope_retrieves_its_refunds_and_settles_once(self):
        result=self.cancel();command_id=result.json['data']['refundIds'][0]
        provider_id=self.db.data['appointment_refunds'][command_id]['providerRefundId']
        self.resources[provider_id]['attributes']['status']='succeeded'
        payment={'id':'pay_synthetic','type':'payment','attributes':{'livemode':False,'refunds':[{'id':provider_id}]}}
        event={'data':{'attributes':{'type':'payment.refunded','livemode':False,'data':{'id':'pay_synthetic','type':'payment'}}}}
        with patch('services.paymongo_checkout.get_payment',return_value=payment):
            self.assertEqual(self.pay.webhook(event=event).status_code,200)
            self.assertEqual(self.pay.webhook(event=event).status_code,200)
        ledger=self.db.data['appointment_payments']['pay_synthetic']
        self.assertEqual((ledger['refundedMinor'],ledger['reservedRefundMinor']),(25000,0))

    def setUp(self):
        self.pay = base.AppointmentPaymentsTests()
        self.pay.setUp(); self.addCleanup(self.pay.doCleanups)
        self.db = self.pay.db
        self.row = self.pay.approve(self.pay.book())
        self.pay.checkout(self.row); self.pay.paid(); self.assertEqual(self.pay.webhook().status_code, 200)
        self.row = copy.deepcopy(self.db.data['appointments'][self.row['id']]) | {'id': self.row['id']}
        self.resources = {}
        from services.paymongo_checkout import create_refund
        self.real_create_refund = create_refund
        create = patch('services.paymongo_checkout.create_refund', side_effect=self.provider_refund)
        self.create = create.start(); self.addCleanup(create.stop)
        get = patch('services.paymongo_checkout.get_refund', side_effect=lambda key: copy.deepcopy(self.resources[key]))
        self.get = get.start(); self.addCleanup(get.stop)

    def call(self, actor, method, url, **kwargs):
        return self.pay.call(actor, method, url, **kwargs)

    def provider_refund(self, command):
        key = 'ref_' + command['id'][:16]
        row = {'id': key, 'type': 'refund', 'attributes': {'livemode': False, 'amount': command['amountMinor'],
               'currency': 'PHP', 'payment_id': command['paymentId'], 'notes': 'EHR sandbox refund ' + command['id'], 'status': 'pending'}}
        self.resources[key] = row
        return copy.deepcopy(row)

    def cancel(self, kind='patient_cancellation', **extra):
        preview = self.call('secretary', 'get', f"/payments/appointments/{self.row['id']}/refund-preview?kind={kind}")
        self.assertEqual(preview.status_code, 200, preview.json)
        quote = preview.json['data']
        return self.call('secretary', 'post', '/payments/refunds', json={'appointmentId': self.row['id'], 'kind': kind,
             'expectedRevision': quote['revision'], 'expectedRefundMinor': quote['amountMinor'], 'idempotencyKey': str(uuid4()),
             'reason': 'Synthetic billing request', **extra})

    def change_quote(self, amount=50000, **extra):
        from services.payment_setup import demo_policy
        policy = demo_policy(); policy['services'][0]['amountMinor'] = amount
        with patch('services.payment_setup.demo_policy', return_value=policy):
            result = self.call('secretary', 'post', f"/payments/appointments/{self.row['id']}/reschedule-quote", json={'date': '2099-11-04', 'time': '10:00', **extra})
        self.assertEqual(result.status_code, 201, result.json)
        return result.json['data']

    def change(self, quote, **extra):
        return self.call('secretary', 'post', '/payments/reschedules', json={'quoteId': quote['id'], 'idempotencyKey': str(uuid4()), 'patientConsentConfirmed': True, 'reason': 'Synthetic agreed schedule change', **extra})

    def settle(self, command_id, state='succeeded'):
        row = self.db.data['appointment_refunds'][command_id]
        self.resources[row['providerRefundId']]['attributes']['status'] = state
        return self.call('secretary', 'post', '/payments/refunds/' + command_id + '/refresh', json={})

    def pay_adjustment(self, amount):
        current = self.db.data['appointments'][self.row['id']] | {'id': self.row['id']}
        response = self.pay.checkout(current, acceptedPolicyVersion=current['feeQuote']['policyVersion'])
        self.assertEqual(response.status_code, 200, response.json)
        self.pay.paid(amount=amount)
        self.pay.session['attributes']['payments'][0]['id'] = 'pay_adjustment'
        event = {'data': {'id': 'evt_adjustment', 'attributes': {'type': 'checkout_session.payment.paid', 'livemode': False, 'data': {'id': 'cs_synthetic'}}}}
        return self.pay.webhook(event)

    def test_patient_change_window_and_ownership(self):
        path = '/payments/appointments/' + self.row['id']
        self.assertEqual(self.call('patient-b','get',path+'/refund-preview').status_code,403)
        self.assertEqual(self.call('patient-a','get',path+'/refund-preview?kind=clinic_cancellation').status_code,403)
        self.assertEqual(self.call('patient-a','get',path+'/refund-preview').status_code,200)
        booking = self.db.data['appointments'][self.row['id']]
        booking['startsAt'] = now() + timedelta(hours=47)  # inside the 48-hour notice
        late = self.call('patient-a','get',path+'/refund-preview')
        self.assertEqual(late.status_code,409)
        self.assertIn('late cancellation charges apply', late.json['message'])
        self.assertEqual(self.call('patient-a','post',path+'/reschedule-quote',json={'date':'2099-11-04','time':'10:00'}).status_code,409)
        staff_quote = self.change_quote()
        response = self.change(staff_quote)
        self.assertEqual(response.status_code, 200, response.json)

    def test_patient_can_confirm_own_paid_cancellation(self):
        path = f"/payments/appointments/{self.row['id']}/refund-preview"
        quote = self.call('patient-a', 'get', path).json['data']
        payload = {'appointmentId': self.row['id'], 'kind': 'patient_cancellation',
                   'expectedRevision': quote['revision'], 'expectedRefundMinor': quote['amountMinor'],
                   'idempotencyKey': str(uuid4()), 'reason': 'Synthetic patient cancellation'}
        self.assertEqual(self.call('patient-b', 'post', '/payments/refunds', json=payload).status_code, 403)
        from services.audit_events import audited_operation
        from test_phase1_access import memory_atomic
        def audited_memory(db, operation):
            return memory_atomic(db, audited_operation(db, operation))
        with patch('services.payment_operations.atomic', side_effect=audited_memory):
            response = self.call('patient-a', 'post', '/payments/refunds', json=payload)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['appointments'][self.row['id']]['status'], 'cancelled')
        self.assertEqual(self.create.call_count, 1)

    def test_patient_reference_and_status_do_not_expose_billing_reasons_or_provider_url(self):
        response = self.call('patient-a', 'get', '/payments/appointments/' + self.row['id'])
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['data']['paymentReferences'][0]['reference'], 'pay_synthetic')
        self.assertEqual(response.json['data']['totalPaidMinor'], 50000)
        self.assertNotIn('checkoutUrl', str(response.json))
        self.assertEqual(self.call('patient-b', 'get', '/payments/appointments/' + self.row['id']).status_code, 403)

    def test_secretary_worklist_is_financial_and_doctor_patient_access_is_denied(self):
        for actor in ('patient-a', 'doctor-a', 'hcw'):
            self.assertEqual(self.call(actor, 'get', '/payments/worklist').status_code, 403)
        response = self.call('secretary', 'get', '/payments/worklist')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(len(response.json['data']['items']), 1)
        self.assertNotIn('reason', response.json['data']['items'][0])

    def test_policy_partial_refund_is_reserved_until_provider_success_and_cancellation_frees_slot(self):
        response = self.cancel(); self.assertEqual(response.status_code, 200, response.json)
        refund_id = response.json['data']['refundIds'][0]
        self.assertEqual(self.db.data['appointments'][self.row['id']]['status'], 'cancelled')
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['reservedRefundMinor'], 25000)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic'].get('refundedMinor', 0), 0)
        self.assertEqual(self.settle(refund_id).status_code, 200)
        self.assertEqual(self.settle(refund_id).status_code, 200)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['refundedMinor'], 25000)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['reservedRefundMinor'], 0)

    def test_clinic_cancellation_refunds_full_verified_amount(self):
        response = self.cancel('clinic_cancellation')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['data']['amountMinor'], 50000)

    def test_duplicate_refund_confirmation_never_posts_twice_even_with_another_key(self):
        first = self.cancel()
        row = first.json['data']
        repeat = self.call('secretary', 'post', '/payments/refunds', json={'appointmentId': self.row['id'], 'kind': 'patient_cancellation', 'expectedRefundMinor':25000,
            'expectedRevision': 0, 'reason': 'Synthetic repeat', 'idempotencyKey': str(uuid4())})
        self.assertEqual(repeat.status_code, 200, repeat.json)
        self.assertEqual(repeat.json['data']['id'], row['id']); self.create.assert_called_once()

    def test_no_refund_for_missing_consent_stale_revision_or_spoofed_amount(self):
        self.assertEqual(self.cancel(expectedRevision=0).status_code, 409)
        self.assertEqual(self.cancel(expectedRefundMinor=50000).status_code, 409)
        self.assertEqual(self.cancel(reason='').status_code, 400)
        self.create.assert_not_called()

    def test_48_hour_notice_is_enforced_but_clinic_full_refund_is_possible(self):
        self.db.data['appointments'][self.row['id']]['startsAt'] = now() + timedelta(hours=47)
        self.assertEqual(self.call('secretary', 'get', f"/payments/appointments/{self.row['id']}/refund-preview").status_code, 409)
        self.assertEqual(self.cancel('clinic_cancellation').status_code, 200)

    def test_timeout_does_not_repeat_provider_refund_and_keeps_money_reserved(self):
        def lost(command):
            self.provider_refund(command); raise TimeoutError('Synthetic lost response')
        self.create.side_effect = lost
        response = self.cancel(); refund_id = response.json['data']['refundIds'][0]
        self.assertEqual(self.db.data['appointment_refunds'][refund_id]['state'], 'unconfirmed')
        self.call('secretary', 'post', '/payments/refunds/' + refund_id + '/refresh', json={})
        self.create.assert_called_once()
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['reservedRefundMinor'], 25000)
        key = next(iter(self.resources))
        self.assertEqual(self.call('secretary', 'post', '/payments/refunds/' + refund_id + '/refresh', json={'providerRefundId': key}).status_code, 200)

    def test_failed_refund_retries_with_new_command_only_after_provider_proof(self):
        response = self.cancel(); refund_id = response.json['data']['refundIds'][0]
        self.settle(refund_id, 'failed')
        response = self.call('secretary', 'post', '/payments/refunds/' + refund_id + '/retry', json={})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertNotEqual(response.json['data']['id'], refund_id)
        self.assertEqual(self.db.data['appointment_refunds'][refund_id]['state'], 'retried')
        self.call('secretary', 'post', '/payments/refunds/' + refund_id + '/retry', json={})
        self.assertEqual(self.create.call_count, 2)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['reservedRefundMinor'], 25000)

    def test_maya_same_day_partial_refund_is_deferred(self):
        self.db.data['appointment_payments']['pay_synthetic']['sourceMethod'] = 'paymaya'
        response = self.cancel(); refund_id = response.json['data']['refundIds'][0]
        self.assertEqual(self.db.data['appointment_refunds'][refund_id]['state'], 'queued')
        self.assertGreater(self.db.data['appointment_refunds'][refund_id]['availableAt'], now().isoformat())
        self.create.assert_not_called()

    def test_equal_price_reschedule_keeps_verified_credit_and_original_quote(self):
        quote = self.change_quote(); response = self.change(quote)
        self.assertEqual(response.status_code, 200, response.json)
        row = self.db.data['appointments'][self.row['id']]
        self.assertEqual((row['date'], row['time'], row['status']), ('2099-11-04', '10:00', 'confirmed'))
        self.assertEqual(row['originalFeeQuote']['amountMinor'], 50000)
        self.create.assert_not_called()

    def test_higher_fee_requires_only_difference_and_patient_acceptance_before_checkout(self):
        response = self.change(self.change_quote(60000)); self.assertEqual(response.status_code, 200, response.json)
        row = self.db.data['appointments'][self.row['id']] | {'id': self.row['id']}
        self.assertEqual(row['paymentDueMinor'], 10000)
        self.assertEqual(row['status'], 'awaiting_payment')
        self.assertEqual(self.pay.checkout(row).status_code, 400)
        result = self.pay_adjustment(10000); self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.db.data['appointments'][self.row['id']]['status'], 'confirmed')
        self.assertEqual(sum(value['amountMinor'] for value in self.db.data['appointment_payments'].values()), 60000)

    def test_lower_fee_creates_a_difference_refund_without_another_charge(self):
        response = self.change(self.change_quote(40000)); self.assertEqual(response.status_code, 200, response.json)
        refund_id = response.json['data']['refundIds'][0]
        self.assertEqual(self.db.data['appointment_refunds'][refund_id]['amountMinor'], 10000)
        self.assertEqual(self.db.data['appointments'][self.row['id']]['status'], 'confirmed')
        self.settle(refund_id)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['refundedMinor'], 10000)

    def test_subminimum_surcharge_is_disclosed_as_replacement_charge_and_credit_return(self):
        quote = self.change_quote(51000)
        self.assertTrue(quote['replacementCharge']); self.assertEqual((quote['chargeMinor'],quote['refundMinor']), (51000,50000))
        self.assertEqual(self.change(quote).status_code, 200)
        result = self.pay_adjustment(51000); self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(sum(row['amountMinor'] for row in self.db.data['appointment_refunds'].values()),50000)

    def test_stale_quote_or_target_conflict_leaves_original_booking_untouched(self):
        quote = self.change_quote(); self.db.data['appointments']['occupied'] = {**self.db.data['appointments'][self.row['id']], 'date':'2099-11-04','time':'10:00'}
        self.assertEqual(self.change(quote).status_code, 409)
        self.assertEqual(self.db.data['appointments'][self.row['id']]['date'], '2099-11-03')
        self.assertEqual(self.db.data['appointment_change_quotes'][quote['id']]['usedBy'],None)
        self.assertEqual(self.change(quote,patientConsentConfirmed=False).status_code,400)

    def test_provider_refund_amount_mode_and_reference_mismatches_cannot_settle(self):
        response = self.cancel(); refund_id = response.json['data']['refundIds'][0]
        original = copy.deepcopy(self.resources)
        for extra in ({'amount':1},{'livemode':True},{'currency':'USD'},{'payment_id':'pay_wrong'}):
            self.resources = copy.deepcopy(original)
            self.resources[next(iter(self.resources))]['attributes'].update(extra,status='succeeded')
            self.assertEqual(self.call('secretary','post','/payments/refunds/'+refund_id+'/refresh',json={}).status_code,409)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic'].get('refundedMinor',0),0)

    def test_cancelling_unpaid_surcharge_closes_checkout_before_refunding_old_credit(self):
        self.assertEqual(self.change(self.change_quote(60000)).status_code, 200)
        current = self.db.data['appointments'][self.row['id']] | {'id': self.row['id']}
        self.assertEqual(self.pay.checkout(current, acceptedPolicyVersion=current['feeQuote']['policyVersion']).status_code, 200)
        def expired(_):
            self.pay.session['attributes']['status'] = 'expired'
            return copy.deepcopy(self.pay.session)
        with patch('services.paymongo_checkout.expire_checkout', side_effect=expired) as expire:
            response = self.cancel('clinic_cancellation')
        self.assertEqual(response.status_code,200,response.json)
        expire.assert_called_once()
        self.assertEqual(response.json['data']['amountMinor'],50000)

    def test_processing_surcharge_blocks_cancellation_and_old_credit_refund(self):
        self.assertEqual(self.change(self.change_quote(60000)).status_code,200)
        current=self.db.data['appointments'][self.row['id']] | {'id':self.row['id']}
        self.pay.checkout(current,acceptedPolicyVersion=current['feeQuote']['policyVersion'])
        self.pay.session['attributes']['payments']=[{'id':'pay_processing','attributes':{'status':'processing'}}]
        result=self.cancel('clinic_cancellation')
        self.assertEqual(result.status_code,409,result.json)
        self.create.assert_not_called()
        self.assertEqual(self.db.data['appointments'][self.row['id']]['status'],'awaiting_payment')

    def test_refund_transport_sends_only_opaque_payment_fields_and_stable_key(self):
        command={'id':'a'*64,'amountMinor':25000,'paymentId':'pay_synthetic','reason':'Private billing reason','patientName':'Synthetic name'}
        with patch('services.paymongo_checkout.provider_request') as request:
            self.real_create_refund(command)
        args=request.call_args
        self.assertEqual(args.args[:2],('POST','/v1/refunds'))
        attrs=args.args[2]['data']['attributes']
        self.assertEqual(attrs,{'amount':25000,'payment_id':'pay_synthetic','reason':'others','notes':'EHR sandbox refund '+'a'*64})
        self.assertEqual(args.kwargs['idempotency_key'],'a'*64)

    def test_pre_submission_lookup_failure_requeues_without_duplicate_refund(self):
        from services.clinical_contract import ClinicalError
        self.db.data['appointment_payments']['pay_synthetic'].pop('sourceMethod',None)
        with patch('services.paymongo_checkout.get_payment',side_effect=ClinicalError('Synthetic lookup outage',503)):
            result=self.cancel()
        command_id=result.json['data']['refundIds'][0]
        command=self.db.data['appointment_refunds'][command_id]
        self.assertEqual(command['state'],'queued')
        self.assertEqual(self.create.call_count,0)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['reservedRefundMinor'],25000)
        # Retry waits for its scheduled backoff, then sends the same reserved command once.
        self.assertEqual(self.call('secretary','post','/payments/refunds/'+command_id+'/refresh',json={}).status_code,200)
        self.assertEqual(self.create.call_count,0)
        command['availableAt']=(now()-timedelta(seconds=1)).isoformat()
        command['nextPollAt']=command['availableAt']
        source={'attributes':{'livemode':False,'amount':50000,'currency':'PHP','source':{'type':'gcash'}}}
        with patch('services.paymongo_checkout.get_payment',return_value=source):
            response=self.call('secretary','post','/payments/refunds/'+command_id+'/refresh',json={})
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.create.call_count,1)
        self.assertEqual(self.settle(command_id).status_code,200)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['refundedMinor'],25000)
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['reservedRefundMinor'],0)

    def test_submission_timeout_remains_unconfirmed_and_cannot_be_resent(self):
        from services.clinical_contract import ClinicalError
        with patch('services.paymongo_checkout.create_refund',side_effect=ClinicalError('Synthetic POST timeout',503)) as submitted:
            result=self.cancel()
            command_id=result.json['data']['refundIds'][0]
            self.assertEqual(self.db.data['appointment_refunds'][command_id]['state'],'unconfirmed')
            self.call('secretary','post','/payments/refunds/'+command_id+'/refresh',json={})
            self.assertEqual(submitted.call_count,1)


if __name__ == '__main__':
    unittest.main()

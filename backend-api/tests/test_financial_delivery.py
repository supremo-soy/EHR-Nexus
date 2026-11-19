"""Synthetic outbox pagination, replay and refund progress contracts."""
import copy
import json
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import test_phase1_access as fixture
import test_appointment_payments as payments
import test_payment_operations as refunds
from services import appointment_notification_outbox as outbox
from services.payment_operations import process_pending_refunds


class PageQuery:
    def __init__(self, db, name, original, filters=(), cap=None, cursor=None, order=None):
        self.db,self.name,self.original,self.filters,self.cap,self.cursor,self.order=db,name,original,filters,cap,cursor,order
    def clone(self, **changes):
        values=dict(db=self.db,name=self.name,original=self.original,filters=self.filters,cap=self.cap,cursor=self.cursor,order=self.order)
        return PageQuery(**(values|changes))
    def document(self,key=None): return self.original(self.name).document(key)
    def where(self,field=None,op=None,value=None,filter=None):
        if filter is not None: field,op,value=filter.field_path,filter.op_string,filter.value
        return self.clone(filters=self.filters+((field,op,value),))
    def order_by(self,field): return self.clone(order=field)
    def limit(self,cap): return self.clone(cap=cap)
    def start_after(self,cursor): return self.clone(cursor=cursor['__name__'].id)
    def stream(self,transaction=None):
        def matches(row,field,op,value):
            own=row.get(field)
            if op=='==': return own==value
            if op=='in': return own in value
            if op=='<=': return own is not None and own<=value
            raise AssertionError('Unsupported synthetic query operator')
        rows=[fixture.Snapshot(key,row) for key,row in self.db.data.get(self.name,{}).items()
              if all(matches(row,*rule) for rule in self.filters)]
        rows.sort(key=lambda snap: (snap.to_dict().get(self.order),snap.id) if self.order and self.order!='__name__' else snap.id)
        if self.cursor: rows=[snap for snap in rows if snap.id>self.cursor]
        return iter(rows if self.cap is None else rows[:self.cap])


def install_queries(test):
    original=test.db.collection
    def collection(name):
        return PageQuery(test.db,name,original) if name in ('users',outbox.COLLECTION,'appointment_refunds') else original(name)
    dependency=patch.object(test.db,'collection',side_effect=collection)
    dependency.start();test.addCleanup(dependency.stop)
    dependency=patch.object(outbox,'atomic',side_effect=fixture.memory_atomic)
    dependency.start();test.addCleanup(dependency.stop)


class FinancialDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.pay=payments.AppointmentPaymentsTests();self.pay.setUp();self.addCleanup(self.pay.doCleanups)
        self.db=self.pay.db;install_queries(self)
    def paid_booking(self):
        booking=self.pay.approve(self.pay.book());self.pay.checkout(booking);self.pay.paid()
        return booking
    def drain(self):
        for _ in range(100):
            pending=[key for key,row in self.db.data.get(outbox.COLLECTION,{}).items() if row['state']=='pending']
            if not pending:return
            for key in pending:outbox.deliver_page(self.db,key,page_size=10)
        self.fail('Delivery did not finish')
    def notices(self,revision):
        return {key:row for key,row in self.db.data.get('notifications',{}).items() if row.get('appointmentRevision')==revision}
    def test_payment_records_despite_recipient_overflow_then_delivers_all_active_staff_in_pages(self):
        booking=self.paid_booking()
        for i in range(140):self.db.data['users'][f'inactive-{i:03}']={'role':'Secretary','isActive':False,'clinic':'General Clinic'}
        for i in range(35):self.db.data['users'][f'active-{i:03}']={'role':'Secretary','isActive':True,'clinic':'General Clinic'}
        self.db.data['users']['other-clinic']={'role':'Secretary','isActive':True,'clinic':'Other Clinic'}
        with patch('services.appointment_notifications.notification_plan',side_effect=RuntimeError('Synthetic notice failure')):
            response=self.pay.webhook()
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(len(self.db.data['appointment_payments']),1)
        self.assertEqual(sum(row.get('origin') != 'workflow' for row in self.db.data[outbox.COLLECTION].values()),1)
        revision=self.db.data['appointments'][booking['id']]['revision']
        self.assertFalse(self.notices(revision))
        self.drain()
        recipients={row['recipientId'] for row in self.notices(revision).values()}
        self.assertEqual(recipients,{'patient-a','doctor-a'}|{f'active-{i:03}' for i in range(35)})
        self.assertEqual(self.pay.webhook().status_code,200)
        self.drain();self.assertEqual(len(self.notices(revision)),37)
        self.assertNotIn('amountMinor',json.dumps(self.db.data[outbox.COLLECTION],default=str))
    def test_delivery_failure_retries_without_touching_payment_and_preserves_read_notices(self):
        booking=self.paid_booking();self.assertEqual(self.pay.webhook().status_code,200)
        key=next(key for key,row in self.db.data[outbox.COLLECTION].items() if row.get('state') == 'pending' and row.get('origin') != 'workflow')
        with patch.object(outbox,'context',side_effect=RuntimeError('Synthetic private recipient outage')):
            outbox.process_pending_notifications(self.db)
        job=self.db.data[outbox.COLLECTION][key]
        self.assertEqual(job['state'],'pending');self.assertEqual(job['failures'],1)
        self.assertNotIn('private',job['lastError'])
        self.assertEqual(self.db.data['appointments'][booking['id']]['paymentStatus'],'paid')
        job['nextAttemptAt']=datetime.now(timezone.utc)-timedelta(seconds=1)
        outbox.deliver_page(self.db,key)
        revision=self.db.data['appointments'][booking['id']]['revision']
        notice=next(iter(self.notices(revision).values()));notice['read']=True
        self.drain()
        self.assertTrue(notice['read'])
        self.assertEqual(self.pay.create.call_count,1)
    def test_missing_or_disabled_patient_does_not_receive_late_notice(self):
        booking=self.paid_booking();self.assertEqual(self.pay.webhook().status_code,200)
        self.db.data['users']['patient-a']['isActive']=False
        self.drain()
        revision=self.db.data['appointments'][booking['id']]['revision']
        self.assertNotIn('patient-a',{row['recipientId'] for row in self.notices(revision).values()})
    def test_failed_page_commit_leaves_no_delivery_or_cursor_then_retry_succeeds(self):
        self.paid_booking();self.assertEqual(self.pay.webhook().status_code,200)
        key=next(key for key,row in self.db.data[outbox.COLLECTION].items() if row.get('state') == 'pending' and row.get('origin') != 'workflow');before=copy.deepcopy(self.db.data)
        original=fixture.Document.set
        def fail(ref,data,**kwargs):
            if ref.collection_name==outbox.COLLECTION:raise RuntimeError('Synthetic commit failure')
            return original(ref,data,**kwargs)
        with patch.object(fixture.Document,'set',fail),self.assertRaises(RuntimeError):outbox.deliver_page(self.db,key)
        self.assertEqual(self.db.data,before)
        self.drain();self.assertEqual(self.db.data[outbox.COLLECTION][key]['state'],'complete')


    def test_completed_jobs_leave_due_query_and_archived_patients_are_excluded(self):
        booking=self.paid_booking();self.assertEqual(self.pay.webhook().status_code,200)
        self.db.data['patients']['record-a'].update(isDeleted=True,status='Archived')
        self.drain()
        revision=self.db.data['appointments'][booking['id']]['revision']
        self.assertEqual({row['recipientId'] for row in self.notices(revision).values()},{'doctor-a'})
        self.assertTrue(all('nextAttemptAt' not in row for row in self.db.data[outbox.COLLECTION].values()))
        before=copy.deepcopy(self.db.data['notifications'])
        outbox.process_pending_notifications(self.db)
        self.assertEqual(self.db.data['notifications'],before)

    def test_worker_delivery_failure_does_not_prevent_other_payment_stages(self):
        import worker
        stop=unittest.mock.MagicMock();stop.is_set.side_effect=[False,True]
        with patch('services.appointment_payments.expire_due_reservations') as expiry, \
             patch('services.payment_operations.process_pending_refunds') as refund, \
             patch('services.payment_reconciliation.process_pending_checkouts') as checkouts, \
             patch('services.payment_reconciliation.daily_reconciliation') as daily, \
             patch.object(outbox,'process_pending_notifications',side_effect=RuntimeError('Synthetic delivery outage')), \
             patch('services.workflow_notifications.process_pending_notifications') as workflow, \
             self.assertLogs(level='ERROR') as logs:
            worker.payment_loop(self.db,'synthetic-worker',stop)
            # Notifications run in their own loop; one failing kind must not stop the other.
            notice_stop=unittest.mock.MagicMock();notice_stop.is_set.side_effect=[False,True]
            worker.notification_loop(self.db,notice_stop)
        expiry.assert_called_once();refund.assert_called_once();checkouts.assert_called_once();daily.assert_called_once()
        workflow.assert_called_once()
        self.assertIn('payment_notification_delivery',' '.join(logs.output))


class RefundProgressTests(unittest.TestCase):
    def setUp(self):
        self.refunds=refunds.PaymentOperationsTests();self.refunds.setUp();self.addCleanup(self.refunds.doCleanups)
        self.db=self.refunds.db;install_queries(self)
    def test_unknown_entries_do_not_starve_a_later_recoverable_refund(self):
        old=datetime.now(timezone.utc)-timedelta(days=2)
        for i in range(20):self.db.data.setdefault('appointment_refunds',{})[f'unknown-{i:03}']={'state':'unconfirmed','nextPollAt':old.isoformat()}
        result=self.refunds.cancel();key=result.json['data']['refundIds'][0]
        command=self.db.data['appointment_refunds'][key];command['state']='unconfirmed'
        command['nextPollAt']=(old+timedelta(days=1)).isoformat()
        self.refunds.resources[command['providerRefundId']]['attributes']['status']='succeeded'
        process_pending_refunds(self.db)
        self.assertEqual(self.refunds.get.call_count,0)
        process_pending_refunds(self.db)
        self.assertEqual(self.db.data['appointment_refunds'][key]['state'],'succeeded')
        self.assertEqual(self.refunds.create.call_count,1)
        self.assertTrue(self.db.data['appointment_refunds']['unknown-000']['reconciliationRequired'])
        self.assertEqual(self.db.data['appointment_payments']['pay_synthetic']['reservedRefundMinor'],0)

    def test_one_provider_failure_does_not_stop_the_next_refund(self):
        old=datetime.now(timezone.utc)-timedelta(days=1)
        self.db.data.setdefault('appointment_refunds',{})['bad-reference']={'state':'pending','nextPollAt':old.isoformat(),'providerRefundId':'ref_missing'}
        result=self.refunds.cancel();key=result.json['data']['refundIds'][0]
        command=self.db.data['appointment_refunds'][key]
        command['nextPollAt']=(old+timedelta(hours=1)).isoformat()
        self.refunds.resources[command['providerRefundId']]['attributes']['status']='succeeded'
        process_pending_refunds(self.db)
        self.assertEqual(self.db.data['appointment_refunds'][key]['state'],'succeeded')
        self.assertGreater(self.db.data['appointment_refunds']['bad-reference']['nextPollAt'],old.isoformat())
        self.assertEqual(self.refunds.create.call_count,1)

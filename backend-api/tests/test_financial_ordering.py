"""Synthetic read-only chronological pages, including legacy and malformed dates."""
import copy
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import test_phase1_access as fixture
from services.financial_ordering import payment_time, refund_time, timestamp


class FinancialOrderingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture.Phase1AccessTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db; self.call = self.fixture.call
        self.db.data['appointments'] = {}; self.db.data['appointment_payments'] = {}; self.db.data['appointment_refunds'] = {}

    def booking(self, key, paid_at=None):
        self.db.data['appointments'][key] = {'paymentVersion':1,'patientName':key,'doctorName':'Synthetic Doctor','doctorId':'doctor-a','patientId':'record-a','date':'2099-12-01','time':'09:00','status':'confirmed','paymentStatus':'paid','updated_at':'2099-12-31T00:00:00Z'}
        if paid_at is not None:
            self.db.data['appointment_payments']['pay-'+key] = {'appointmentId':key,'amountMinor':50000,'currency':'PHP','paidAt':paid_at,'verifiedAt':'2099-11-01T00:00:00Z'}

    def page(self, cursor=None):
        url = '/payments/worklist' + ('?cursor='+cursor if cursor else '')
        response = self.call('secretary','get',url)
        self.assertEqual(response.status_code,200,response.json)
        return response.json['data']

    def test_newest_transactions_and_refund_requests_are_sorted_before_all_pages(self):
        start = datetime(2026,1,1,tzinfo=timezone.utc)
        for index in range(60): self.booking(f'book-{index:03}',(start+timedelta(days=index)).isoformat())
        self.booking('book-060',(start+timedelta(days=59)).isoformat())
        self.booking('missing-a'); self.booking('missing-b','bad date')
        self.db.data['appointment_payments']['pay-missing-b'].pop('verifiedAt')
        self.db.data['appointment_refunds']['refund-new']={'appointmentId':'book-000','amountMinor':100,'currency':'PHP','state':'queued','kind':'synthetic','createdAt':'2026-07-01T00:00:00Z','availableAt':'2099-01-01T00:00:00Z'}
        before=copy.deepcopy(self.db.data)
        first=self.page(); self.assertEqual([row['id'] for row in first['items'][:3]],['book-000','book-059','book-060'])
        rows=first['items']; cursor=first['nextCursor']
        while cursor:
            result=self.page(cursor); rows+=result['items']; cursor=result['nextCursor']
        self.assertEqual(len(rows),63); self.assertEqual(len({row['id'] for row in rows}),63)
        self.assertEqual([row['id'] for row in rows[-2:]],['missing-a','missing-b'])
        self.assertIsNone(rows[-1]['financialActivityAt'])
        self.assertEqual(self.db.data,before,'Reading and sorting must not mutate appointments or money ledgers')

    def test_individual_histories_use_original_transaction_and_refund_creation_dates(self):
        self.booking('one')
        for key,at in [('old','2026-01-01T00:00:00Z'),('new','2026-02-01T00:00:00Z'),('tie','2026-02-01T00:00:00Z'),('unknown','bad')]:
            self.db.data['appointment_payments'][key]={'appointmentId':'one','amountMinor':100,'currency':'PHP','paidAt':at,'updatedAt':'2099-01-01'}
            self.db.data['appointment_refunds'][key]={'appointmentId':'one','amountMinor':100,'currency':'PHP','createdAt':at,'availableAt':'2099-01-01T00:00:00Z','state':'queued','kind':'synthetic'}
        row=self.page()['items'][0]
        self.assertEqual([value['reference'] for value in row['paymentReferences']],['new','tie','old','unknown'])
        self.assertEqual([value['id'] for value in row['refunds']],['new','tie','old','unknown'])
        self.assertIsNone(row['paymentReferences'][-1]['transactionAt']);self.assertIsNone(row['refunds'][-1]['createdAt'])

    def test_next_page_reuses_financial_ordering_and_refresh_reads_new_activity(self):
        from services import financial_ordering
        for index in range(26):
            self.booking(f'book-{index:02}')
        with patch.object(financial_ordering, 'load_financial_activity', wraps=financial_ordering.load_financial_activity) as scan:
            first = self.page()
            self.assertEqual(len(self.page(first['nextCursor'])['items']), 1)
            self.assertEqual(scan.call_count, 1)
            self.booking('book-25', '2026-11-09T00:00:00Z')
            self.assertEqual(self.page()['items'][0]['id'], 'book-25')
            self.assertEqual(scan.call_count, 2)

    def test_timestamp_normalization_uses_utc_for_naive_legacy_dates(self):
        expected=datetime(2026,10,30,16,tzinfo=timezone.utc)
        for value in ['2026-10-31T00:00:00+08:00','2026-10-30T16:00:00Z',datetime(2026,10,30,16),expected]:
            self.assertEqual(timestamp(value),expected)
        for value in [None,False,100,'bad','2026-02-30T00:00:00Z']:
            self.assertIsNone(timestamp(value))
        self.assertEqual(payment_time({'paidAt':'bad','createdAt':'2026-10-31T00:00:00+08:00','verifiedAt':'2099-01-01'}),expected)
        self.assertIsNone(refund_time({'availableAt':'2099-01-01','updatedAt':'2099-02-01'}))

    def test_cursor_is_actor_bound_invalid_values_fail_and_deleted_anchor_can_continue(self):
        for index in range(30): self.booking(f'booking-{index:02}',f'2026-10-{index+1:02}T00:00:00Z')
        first=self.page(); anchor=first['items'][-1]['id']; del self.db.data['appointments'][anchor]
        self.assertEqual(len(self.page(first['nextCursor'])['items']),5)
        self.assertEqual(self.call('admin','get','/payments/worklist?cursor='+first['nextCursor']).status_code,400)
        for cursor in ['not-a-cursor','%%%','A'*2049]:
            self.assertEqual(self.call('secretary','get','/payments/worklist?cursor='+cursor).status_code,400)
        for actor in ('patient-a','doctor-a'):
            self.assertEqual(self.call(actor,'get','/payments/worklist').status_code,403)

    def test_metadata_read_failure_is_not_returned_as_an_empty_or_partially_sorted_page(self):
        self.booking('one','2026-10-31T00:00:00Z')
        original=self.db.collection
        def collection(name):
            if name=='appointment_refunds': raise RuntimeError('Synthetic metadata outage')
            return original(name)
        with patch.object(self.db,'collection',side_effect=collection):
            self.assertEqual(self.call('secretary','get','/payments/worklist').status_code,500)

if __name__=='__main__': unittest.main()

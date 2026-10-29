"""Synthetic query/transaction acceptance; dedicated demo emulator only."""
import os
from pathlib import Path
import sys
import unittest
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

if os.environ.get('FIRESTORE_EMULATOR_HOST') not in ('127.0.0.1:28089', '127.0.0.1:38089', '127.0.0.1:48089') or os.environ.get('GCLOUD_PROJECT') != 'demo-ehr-wide-audit':
    raise RuntimeError('Dedicated loopback wide-audit demo emulator required')
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client
from services.consultation_queue import consultation_queue
from services.clinical_context import assemble_context
from services.clinical_contract import atomic
from services import workflow_notifications as notices

DB = Client(project='demo-ehr-wide-audit', credentials=AnonymousCredentials())


class WideFirestoreTests(unittest.TestCase):
    def test_a_queue_queries_continue_after_unrelated_history(self):
        DB.collection('patients').document('patient').set({'name': 'Synthetic patient'})
        for start in range(0, 1200, 400):
            batch = DB.batch()
            for i in range(start, start+400):
                batch.set(DB.collection('appointments').document(f'old-{i:04}'), {'doctorId': 'other', 'date': '2020-01-01', 'status': 'completed'})
            batch.commit()
        for i in range(7):
            DB.collection('appointments').document(f'own-{i}').set({'patientId': 'patient', 'doctorId': 'doctor', 'date': '2026-10-26', 'status': 'confirmed'})
        DB.collection('appointments').document('legacy').set({'patientId': 'patient', 'doctorId': 'doctor', 'date': 'October 26, 2026', 'status': 'confirmed'})
        DB.collection('appointments').document('unassigned').set({'patientId': 'patient', 'date': '2026-10-26', 'status': 'pending'})
        now = datetime(2026, 10, 26, tzinfo=timezone.utc)
        params, ids = {'pageSize': 3}, []
        for _ in range(100):
            page = consultation_queue(DB, {'uid': 'doctor', 'role': 'Doctor'}, now, params)
            self.assertLessEqual(page['scanned'], 300)
            ids.extend(row['id'] for row in page['appointments'])
            if not page['hasMore']:
                break
            params['cursor'] = page['nextCursor']
        else:
            self.fail('Continuation did not terminate')
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {f'own-{i}' for i in range(7)} | {'legacy', 'unassigned'})

    def test_b_workflow_delivery_is_atomic_under_competing_workers(self):
        DB.collection('patients').document('patient').set({'uid': 'patient-user'})
        DB.collection('users').document('patient-user').set({'role': 'Patient', 'patientId': 'patient'})
        batch = DB.batch()
        for i in range(135):
            batch.set(DB.collection('users').document(f'inactive-{i:03}'), {'role': 'Secretary', 'isActive': False})
        for i in range(12):
            batch.set(DB.collection('users').document(f'staff-{i:03}'), {'role': 'Secretary', 'isActive': True})
        batch.commit()
        row = {'patientId': 'patient', 'type': 'Medical Records', 'revision': 1}
        plan = notices.prepare('request', row, 'request', 1, 'create')
        def create(tx):
            tx.create(DB.collection('requests').document('request'), row)
            notices.write_plan(DB, tx, plan)
        atomic(DB, create)
        self.assertEqual(list(DB.collection('notifications').stream()), [])
        key = plan[0].key
        for _ in range(100):
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(lambda _: notices.deliver_page(DB, key, page_size=10), range(2)))
            if DB.collection(notices.COLLECTION).document(key).get().to_dict()['state'] == 'complete':
                break
        else:
            self.fail('Delivery did not complete')
        delivered = list(DB.collection('notifications').stream())
        self.assertEqual(len(delivered), 13)
        ref = delivered[0].reference
        ref.update({'read': True})
        notices.deliver_page(DB, key, page_size=10)
        self.assertTrue(ref.get().to_dict()['read'])
        self.assertEqual(len(list(DB.collection('notifications').stream())), 13)

    def test_c_timestamped_amendment_enters_authorized_context(self):
        ref = DB.collection('consultations').document('signed')
        ref.set({'patientId': 'patient', 'doctorId': 'doctor', 'status': 'Finalized', 'soap': {'subjective': 'Original'}})
        before = assemble_context(DB, 'patient', {})
        from google.cloud.firestore import SERVER_TIMESTAMP
        ref.collection('addenda').document('correction').create({'text': 'Synthetic correction', 'authorId': 'doctor', 'signedAt': SERVER_TIMESTAMP})
        after = assemble_context(DB, 'patient', {})
        self.assertNotEqual(before, after)
        self.assertTrue(after[1][0]['addenda'][0]['signedAt'])
        self.assertEqual(ref.get().to_dict()['soap']['subjective'], 'Original')


if __name__ == '__main__':
    unittest.main()

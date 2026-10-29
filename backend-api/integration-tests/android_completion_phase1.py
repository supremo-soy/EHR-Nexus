"""Actual native JSON -> guarded local demo Firestore endpoints, no provider I/O."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if os.environ.get('FIRESTORE_EMULATOR_HOST') not in tuple(f'127.0.0.1:{port}' for port in (28089,38089,48089)) or os.environ.get('GCLOUD_PROJECT') != 'demo-ehr-nexus':
    raise RuntimeError('Owned local demo emulator required')
sys.path[:0] = [str(ROOT), str(ROOT/'backend-api')]
spec = importlib.util.spec_from_file_location('native_endpoint_fixture', ROOT/'backend-api/integration-tests/phase2_firestore.py')
base = importlib.util.module_from_spec(spec)
with patch('clinical_core.runtime_secrets.load_local_environment'):
    spec.loader.exec_module(base)


class NativeOrderEndpointTests(unittest.TestCase):
    setUp = base.RealFirestoreWorkflows.setUp
    call = base.RealFirestoreWorkflows.call

    def test_actual_native_json_creates_canonical_orders_and_replays_once(self):
        values = json.loads((ROOT/'security-tests/fixtures/android-order-contract.json').read_text(encoding='utf-8'))['orders']
        for item in values:
            command = item['request']
            response = self.call('/orders', command)
            self.assertEqual(response.status_code, 201, response.json)
            expected_id = hashlib.sha256(('doctor:'+command['idempotencyKey']).encode()).hexdigest()
            self.assertEqual(response.json['order']['id'], expected_id)
            self.assertEqual(response.json['order']['type'], command['type'])
            # A lost first response is reconciled by authoritative ID; explicit
            # same-command replay also returns the same record, never a duplicate.
            reloaded = self.call('/orders', {}, method='get')
            self.assertEqual(reloaded.status_code, 200, reloaded.json)
            self.assertIn(expected_id, [row['id'] for row in reloaded.json])
            replay = self.call('/orders', command)
            self.assertEqual(replay.json['order']['id'], expected_id)
        self.assertEqual(len(list(base.db.collection('orders').stream())), 3)

    def test_rejected_types_never_create_an_order_and_key_conflicts_preserve_original(self):
        command = {'patientId':'p', 'type':'Imaging / Radiology', 'details':'Synthetic rejected native label', 'idempotencyKey':'native-rejected-command'}
        self.assertEqual(self.call('/orders', command).status_code, 400)
        self.assertEqual(list(base.db.collection('orders').stream()), [])
        command['type'] = 'Imaging'
        created = self.call('/orders', command)
        self.assertEqual(created.status_code, 201, created.json)
        self.assertEqual(self.call('/orders', {**command, 'details':'Different clinical request'}).status_code, 409)
        self.assertEqual(base.db.collection('orders').document(created.json['order']['id']).get().to_dict()['details'], command['details'])

    def test_patient_cannot_use_doctor_order_creation(self):
        response = self.call('/orders', {'patientId':'p', 'type':'Imaging', 'details':'Synthetic unauthorized', 'idempotencyKey':'native-patient-command'}, 'patient')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(list(base.db.collection('orders').stream()), [])


if __name__ == '__main__':
    unittest.main()

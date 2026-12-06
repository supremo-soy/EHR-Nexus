"""Exercise real Flask endpoints with synthetic storage; never initialize Firebase."""
import copy
import hashlib
import importlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from firebase_admin import firestore
import firebase_config

import clinical_core.runtime_secrets as runtime_secrets

# Tests never read the operator's real .env or its external secrets file:
# results must not depend on (or expose) live configuration.
with patch.object(firebase_config, 'initialize_firebase'), patch.object(firestore, 'client', return_value=MagicMock()), \
        patch.object(runtime_secrets, 'load_local_environment', lambda service_dir: None):
    server = importlib.import_module('app')
    auth = importlib.import_module('utils.auth')
    runner = importlib.import_module('utils.async_runner')


def future_booking_day(offset=0):
    from services.clinical_contract import CLINIC_TZ
    day = datetime.now(CLINIC_TZ).date() + timedelta(days=7)
    return (day + timedelta(days=(-day.weekday()) % 7 + offset)).isoformat()


def pdf_bytes():
    import fitz
    with fitz.open() as document:
        document.new_page().insert_text((72,72),'Synthetic document')
        return document.tobytes()

class Snapshot:
    def __init__(self, key, value):
        self.id, self.value, self.exists = key, value, value is not None
    def to_dict(self):
        return copy.deepcopy(self.value)

def stored(value):
    if type(value).__name__ == 'Sentinel':
        return datetime.now(timezone.utc)
    if isinstance(value, dict):
        return {k: stored(v) for k, v in value.items()}
    if isinstance(value, list):
        return [stored(v) for v in value]
    return value

class Document:
    def __init__(self, db, collection, key):
        self.db, self.collection_name, self.id = db, collection, key
    @property
    def path(self):
        return f'{self.collection_name}/{self.id}'
    def get(self, transaction=None):
        return Snapshot(self.id, self.db.data.get(self.collection_name, {}).get(self.id))
    def collection(self, name):
        return Query(self.db, f'{self.collection_name}/{self.id}/{name}')
    def create(self, data):
        from google.api_core.exceptions import AlreadyExists
        if self.get().exists:
            raise AlreadyExists('Exists')
        self.set(data)
    def set(self, data, merge=False):
        collection = self.db.data.setdefault(self.collection_name, {})
        collection[self.id] = {**collection.get(self.id, {}), **stored(data)} if merge else stored(data)
    def update(self, data):
        self.db.data[self.collection_name][self.id].update(stored(data))
    def delete(self):
        self.db.data.setdefault(self.collection_name, {}).pop(self.id, None)

class Query:
    def __init__(self, db, name, filters=(), cap=None, fields=None):
        self.db, self.name, self.filters, self.cap = db, name, filters, cap
        self.fields = fields
    def document(self, key=None):
        if key is None:
            self.db.counter += 1
            key = f'auto-{self.db.counter}'
        return Document(self.db, self.name, key)
    def where(self, field=None, op=None, value=None, *, filter=None):
        if filter is not None: field, op, value = filter.field_path, filter.op_string, filter.value
        return Query(self.db, self.name, self.filters + ((field, op, value),), self.cap, self.fields)
    def order_by(self, *args, **kwargs):
        return self
    def limit(self, value):
        return Query(self.db, self.name, self.filters, value, self.fields)
    def select(self, fields):
        return Query(self.db, self.name, self.filters, self.cap, fields)
    def stream(self, transaction=None):
        def matches(row, field, op, value):
            actual = row.get(field)
            if op == '==':
                return actual == value
            if op == '>=':
                return actual is not None and actual >= value
            return actual in value
        docs = []
        for key, data in self.db.data.get(self.name, {}).items():
            if all(matches(data, field, op, value) for field, op, value in self.filters):
                docs.append(Snapshot(key, data if self.fields is None else {field: data[field] for field in self.fields if field in data}))
        return iter(docs if self.cap is None else docs[:self.cap])
    def get(self):
        return list(self.stream())
    def add(self, data):
        ref = self.document(f'synthetic-{len(self.db.data.get(self.name, {}))}')
        ref.set(data)
        return None, ref

class MemoryDB:
    def __init__(self, data):
        self.data = copy.deepcopy(data)
        self.counter = 0
    def collection(self, name):
        return Query(self, name)
    def get_all(self, refs, field_paths=None):
        snapshots = [ref.get() for ref in refs]
        if field_paths is None:
            return snapshots
        return [Snapshot(snap.id, {field: snap.to_dict()[field] for field in field_paths if field in snap.to_dict()} if snap.exists else None) for snap in snapshots]

class BufferedTransaction:
    def __init__(self):
        self.writes = []
    def set(self, ref, data, **kwargs):
        self.writes.append(lambda: ref.set(data, **kwargs))
    def update(self, ref, data):
        self.writes.append(lambda: ref.update(data))
    def create(self, ref, data):
        self.writes.append(lambda: ref.create(data))
    def delete(self, ref):
        self.writes.append(ref.delete)

def memory_atomic(db, operation):
    tx = BufferedTransaction()
    original = copy.deepcopy(db.data)
    result = operation(tx)
    try:
        for write in tx.writes:
            write()
    except Exception:
        db.data = original
        raise
    return result


class Phase1AccessTests(unittest.TestCase):
    def setUp(self):
        self.auth_time=int(datetime.now(timezone.utc).timestamp())
        self.session_key='11111111-1111-4111-8111-111111111111'
        self.db = MemoryDB({
            'users': {
                'patient-a': {'role': 'Patient', 'patientId': 'record-a'},
                'patient-b': {'role': 'Patient'},
                # Synthetic PRC numbers: activation requires one, and prescriptions cannot be signed without it.
                'doctor-a': {'role': 'Doctor', 'signatureUrl': 'private', 'prcNumber': 'SYN-PRC-0001', 'ptrNumber': 'SYN-PTR-0001'},
                'doctor-b': {'role': 'Doctor', 'prcNumber': 'SYN-PRC-0002', 'ptrNumber': 'SYN-PTR-0002'}, 'hcw': {'role': 'Healthcare Worker'},
                'secretary': {'role': 'Secretary'}, 'admin': {'role': 'Administrator'},
                'disabled': {'role': 'Doctor', 'isActive': False},
                'demoted': {'role': 'Patient'}, 'invalid-role': {'role': 'Superuser'},
            },
            'patients': {'record-a': {'uid': 'patient-a', 'name': 'Synthetic A'}, 'record-b': {'email': 'shared@example.test', 'name': 'Synthetic B'}},
            'consultations': {'a': {'patientId': 'record-a', 'soap': {}}, 'b': {'patientId': 'record-b', 'soap': {}}},
            'tasks': {'a': {'ownerId': 'doctor-a', 'patientId': 'record-a', 'status': 'SUCCESS', 'result': 'synthetic'}, 'legacy': {'status': 'SUCCESS'}},
            'ai_feedback_logs': {'a': {'doctorId': 'doctor-a', 'patientId': 'record-a'}, 'b': {'doctorId': 'doctor-b', 'patientId': 'record-b'}},
            'appointments': {'a': {'patientId': 'record-a', 'status': 'pending', 'date': '2026-11-01', 'time': '09:00'}},
        })
        self.patches = [patch('services.workflow_notifications.atomic', side_effect=memory_atomic), patch('services.appointment_notification_outbox.atomic', side_effect=memory_atomic), patch('services.operational_monitoring.atomic', side_effect=memory_atomic), patch('services.payment_reconciliation.atomic', side_effect=memory_atomic), patch('services.payment_operations.atomic', side_effect=memory_atomic), patch('services.appointment_payments.atomic', side_effect=memory_atomic), patch('services.clinical_contract.atomic', side_effect=memory_atomic),
            patch('services.task_queue.atomic', side_effect=memory_atomic),
            patch('routes.requests.atomic', side_effect=memory_atomic),
            patch('services.record_request_workflow.atomic', side_effect=memory_atomic),
            patch('services.request_drafts.atomic', side_effect=memory_atomic),
            patch('routes.notifications.atomic', side_effect=memory_atomic),
            patch('routes.admin.atomic', side_effect=memory_atomic),
            patch('routes.doctors.atomic', side_effect=memory_atomic),
            patch('routes.drafts.atomic', side_effect=memory_atomic),
            patch('services.encounters.atomic', side_effect=memory_atomic),
            patch('services.documents.atomic', side_effect=memory_atomic),
            patch('services.uploads.atomic', side_effect=memory_atomic),
            patch('services.lab_results.atomic', side_effect=memory_atomic),
            patch('services.patient_identity.atomic', side_effect=memory_atomic),
            patch('routes.appointments.atomic', side_effect=memory_atomic),
            patch('routes.consultations.atomic', side_effect=memory_atomic),
            patch('routes.profile.atomic', side_effect=memory_atomic),
            patch('routes.account.atomic', side_effect=memory_atomic),
            patch('routes.medications.atomic', side_effect=memory_atomic),
            patch.object(firestore, 'client', return_value=self.db),
            patch.object(auth, 'verify_token', side_effect=lambda token: {'uid': token, 'auth_time': self.auth_time, 'role': 'Administrator', 'patientId': 'record-b', 'email': 'shared@example.test'}),
            patch.object(server.AIEngine, 'summarize_notes', return_value=['synthetic summary'])]
        for name, module in list(sys.modules.items()):
            if (name == 'app' or name.startswith('routes.') or name.startswith('utils.')) and hasattr(module, 'db'):
                self.patches.append(patch.object(module, 'db', self.db))
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)
        client_patch=patch('firebase_admin.firestore.client',return_value=self.db)
        client_patch.start();self.addCleanup(client_patch.stop)
        server.app.config.update(TESTING=True, RATELIMIT_ENABLED=False)
        server.limiter.enabled = False
        self.client = server.app.test_client()
        self.client.environ_base['HTTP_X_WEB_SESSION']=self.session_key
        for uid in self.db.data['users']:Phase1AccessTests.seed_session(self,uid)
        test_tmp = os.path.join(os.path.dirname(__file__), '..', '.test-tmp')
        os.makedirs(test_tmp, exist_ok=True)
        self.directory = tempfile.TemporaryDirectory(dir=test_tmp)
        self.addCleanup(self.directory.cleanup)
        self.folder_patch = patch.dict(server.app.config, UPLOAD_FOLDER=self.directory.name)
        self.folder_patch.start()
        self.addCleanup(self.folder_patch.stop)
        # Most suites exercise clinical/auth behavior, not the scanner. Keep
        # that dependency explicit; phase-4 tests stop these mocks and exercise
        # the real clearance service with controlled scanner verdicts.
        from pathlib import Path
        from services import upload_clearance as clearance
        def cleared_bytes(db,name,tx=None,root=None,metadata=None):
            from flask import has_app_context,current_app
            base=root or (current_app.config['UPLOAD_FOLDER'] if has_app_context() else os.getenv('UPLOAD_FOLDER') or self.directory.name)
            path=Path(base)/name
            return path.read_bytes() if path.is_file() else b'%PDF synthetic dependency fixture'
        self.clearance_gate=patch.object(clearance,'require_clean',side_effect=cleared_bytes)
        self.inline_scan=patch.object(clearance,'scan_inline')
        self.scan_atomic=patch.object(clearance,'atomic',side_effect=memory_atomic)
        actual_store=clearance.store
        def store_and_scan(db,root,name,raw,metadata):
            row=actual_store(db,root,name,raw,metadata)
            clearance.process_one(db,name,root,scanner=lambda _: {'verdict':'clean','engine':'Synthetic test scanner','engineVersion':'fixture-v1','signatureVersion':'fixture','signatureUpdatedAt':datetime.now(timezone.utc)})
            return row
        self.clearance_store=patch.object(clearance,'store',side_effect=store_and_scan)
        for dependency in (self.clearance_gate,self.inline_scan,self.scan_atomic,self.clearance_store):
            dependency.start();self.addCleanup(dependency.stop)

    def call(self, user, method, url, **kwargs):
        if user in self.db.data.get('users',{}):Phase1AccessTests.seed_session(self,user)
        response = getattr(self.client, method)(f'/api/v1{url}', headers={'Authorization': f'Bearer {user}'}, **kwargs)
        # Existing notification assertions run with an explicit simulated worker.
        # Async delivery regressions disable this and invoke real pages themselves;
        # financial notification jobs never auto-drain here.
        if getattr(self, 'deliver_workflow_notifications', True):
            from workflow_notice_support import drain
            drain(self.db)
        return response

    def seed_session(self,uid,stamp=None,key=None,force=False):
        from services.account_settings import session_digest
        stamp=self.auth_time if stamp is None else stamp;key=key or self.session_key
        digest=session_digest(uid,key);rows=self.db.data.setdefault('accountSessions',{})
        if digest in rows and not force:return
        profile=self.db.data['users'][uid];expiry=self.auth_time+900
        profile['applicationSessionVersion']=1
        rows[digest]={'ownerId':uid,'authTime':stamp,'role':profile.get('role'),
            'accessRevision':profile.get('accessRevision',0),'expiresAt':expiry,
            'absoluteExpiresAt':stamp+28800,'revoked':False,'createdAt':self.auth_time,'lastSeenAt':self.auth_time,'label':'Synthetic fixture'}
        profile.setdefault('activeWebSessions',{})[digest]=expiry

    def quoted_booking(self, payload, actor='patient-a'):
        payload = {**payload, 'doctorId': payload.get('doctorId') or 'doctor-a', 'type': 'Consultation'}
        response = self.call(actor, 'post', '/payments/quotes', json={'patientId': payload['patientId'], 'doctorId': payload['doctorId'], 'clinicName': 'General Clinic'})
        self.assertEqual(response.status_code, 201, response.json)
        quote = response.json['data']
        return {**payload, 'quoteId': quote['id'], 'acceptedPolicyVersion': quote['policyVersion']}

    def test_unauthenticated_access_is_denied(self):
        self.assertEqual(self.client.post('/api/v1/ai/summarize', json={'patientId': 'record-a'}).status_code, 401)

    def test_cross_patient_summary_and_email_matching_are_denied(self):
        self.assertEqual(self.call('patient-a', 'post', '/ai/summarize', json={'patientId': 'record-b'}).status_code, 403)
        self.assertEqual(self.call('patient-a', 'post', '/ai/summarize', json={'patientId': 'record-a'}).status_code, 200)

    def test_consultation_and_cds_access_boundaries(self):
        self.assertEqual(self.call('patient-a', 'get', '/consultations/record-b').status_code, 403)
        self.assertEqual(len(self.call('patient-a', 'get', '/consultations/record-a').json), 1)
        self.assertEqual(self.call('secretary', 'get', '/consultations/record-a').status_code, 403)
        self.assertEqual(self.call('patient-a', 'post', '/cds-services/patient-view', json={'patientId': 'record-b'}).status_code, 403)

    def test_disabled_unknown_role_and_stale_claims(self):
        for user in ['disabled', 'invalid-role']:
            self.assertEqual(self.call(user, 'get', '/profile').status_code, 403)
        self.assertEqual(self.call('demoted', 'get', '/ai/feedback').status_code, 403)

    def test_permission_lookup_failure_fails_closed(self):
        with patch.object(auth, 'db') as broken:
            broken.collection.side_effect = RuntimeError('synthetic unavailable store')
            self.assertEqual(self.call('doctor-a', 'get', '/profile').status_code, 503)

    def test_task_owner_admin_other_doctor_and_legacy(self):
        for user, status in [('doctor-a', 200), ('admin', 200), ('doctor-b', 403), ('patient-a', 403)]:
            self.assertEqual(self.call(user, 'get', '/tasks/a').status_code, status)
        self.assertEqual(self.call('admin', 'get', '/tasks/legacy').status_code, 403)

    def test_demoted_task_owner_cannot_read_clinical_result(self):
        self.db.data['tasks']['a']['ownerId'] = 'demoted'
        self.assertEqual(self.call('demoted', 'get', '/tasks/a').status_code, 403)

    def test_submission_binds_task_to_current_identity(self):
        with patch.object(runner.AsyncTaskRunner, 'submit_task', return_value='synthetic-task') as submit:
            response = self.call('doctor-a', 'post', '/ai/correlate', json={'patient': {'id': 'record-a'}})
            self.assertEqual(response.status_code, 202)
            self.assertEqual(submit.call_args.kwargs, {'owner_id': 'doctor-a', 'patient_id': 'record-a', 'request_id': None})
        self.assertEqual(self.call('patient-a', 'post', '/ai/correlate', json={'patient': {'id': 'record-a'}}).status_code, 403)

    def test_task_runner_persists_owner_context_before_execution(self):
        task_runner = object.__new__(runner.AsyncTaskRunner)
        task_runner.db = self.db
        def correlate_diagnostics(): return 'synthetic'
        key = task_runner.submit_task(correlate_diagnostics, owner_id='doctor-a', patient_id='record-a')
        self.assertEqual(self.db.data['tasks'][key]['ownerId'], 'doctor-a')
        self.assertEqual(self.db.data['tasks'][key]['patientId'], 'record-a')
        self.assertEqual(self.db.data['tasks'][key]['status'], 'PENDING')
        self.assertIn(key, self.db.data['task_payloads'])

    def test_feedback_private_to_clinician_and_admin(self):
        own = self.call('doctor-a', 'get', '/ai/feedback').json['feedback']
        self.assertEqual([item['doctorId'] for item in own], ['doctor-a'])
        self.assertEqual(self.call('admin', 'get', '/ai/feedback').json['count'], 2)
        for user in ['patient-a', 'secretary']:
            self.assertEqual(self.call(user, 'get', '/ai/feedback').status_code, 403)
            self.assertEqual(self.call(user, 'post', '/ai/feedback', json={'patientId': 'record-a', 'condition': 'synthetic', 'action': 'accepted'}).status_code, 403)

    def test_feedback_actor_cannot_be_spoofed(self):
        response = self.call('doctor-a', 'post', '/ai/feedback', json={'patientId': 'record-a', 'condition': 'synthetic', 'action': 'accepted', 'doctorId': 'doctor-b'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.db.data['ai_feedback_logs'][response.json['id']]['doctorId'], 'doctor-a')

    def test_drafts_private_to_owner_and_patient(self):
        payload = {'formData': {'subjective': 'synthetic draft'}, 'ownerId': 'doctor-b'}
        self.assertEqual(self.call('doctor-a', 'put', '/patients/record-a/draft', json=payload).status_code, 200)
        own = self.call('doctor-a', 'get', '/patients/record-a/draft').json['draft']
        self.assertEqual(own['formData'], payload['formData'])
        for user in ['doctor-b']:
            self.assertIsNone(self.call(user, 'get', '/patients/record-a/draft').json['draft'])
        self.assertEqual(self.call('admin', 'get', '/patients/record-a/draft').status_code, 403)
        self.assertIsNone(self.call('doctor-a', 'get', '/patients/record-b/draft').json['draft'])
        self.assertEqual(self.call('patient-a', 'get', '/patients/record-a/draft').status_code, 403)
        self.call('doctor-b', 'delete', '/patients/record-a/draft?expectedRevision=1')
        self.assertIsNotNone(self.call('doctor-a', 'get', '/patients/record-a/draft').json['draft'])
        self.call('doctor-a', 'delete', '/patients/record-a/draft?expectedRevision=1')
        self.assertIsNone(self.call('doctor-a', 'get', '/patients/record-a/draft').json['draft'])

    def test_draft_expiry_and_size_limit(self):
        self.call('doctor-a', 'put', '/patients/record-a/draft', json={'formData': {'subjective': 'synthetic'}})
        key = hashlib.sha256(json.dumps(['doctor-a', 'record-a'], separators=(',', ':')).encode()).hexdigest()
        self.db.data['clinical_drafts'][key]['expiresAt'] = datetime.now(timezone.utc) - timedelta(days=1)
        self.assertIsNone(self.call('doctor-a', 'get', '/patients/record-a/draft').json['draft'])
        self.assertEqual(self.call('doctor-a', 'put', '/patients/record-a/draft', json={'formData': {'subjective': 'x' * (129 * 1024)}}).status_code, 400)

    def test_patient_cannot_spoof_booking_or_approve(self):
        booking = {'patientId': 'record-b', 'patientName': 'Synthetic B', 'date': '2026-11-01', 'time': '09:00', 'type': 'Consultation'}
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=booking).status_code, 403)
        booking['patientId'] = 'record-a'
        booking['time'] = '10:00'
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json={**booking, 'status': 'approved'}).status_code, 403)
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=self.quoted_booking({**booking, 'date': future_booking_day()})).status_code, 201)
        self.assertEqual(self.call('patient-a', 'put', '/appointments/a', json={'status': 'approved'}).status_code, 403)
        self.assertEqual(self.call('patient-a', 'put', '/appointments/a', json={'doctorId': 'doctor-b'}).status_code, 403)
        self.assertEqual(self.call('patient-a', 'put', '/appointments/a', json={'status': 'cancelled', 'expectedRevision': self.db.data['appointments']['a'].get('revision', 0)}).status_code, 200)

    def test_file_prefix_is_not_authorization(self):
        filename = 'patient-a_report.pdf'
        with open(os.path.join(self.directory.name, filename), 'wb') as file:
            file.write(b'%PDF-synthetic')
        self.assertEqual(self.call('patient-a', 'get', f'/upload/{filename}').status_code, 403)
        self.db.data['orders'] = {'a': {'patientId': 'record-a', 'pdfUrl': f'/api/v1/upload/{filename}'}}
        response = self.call('patient-a', 'get', f'/upload/{filename}')
        self.assertEqual(response.status_code, 200)
        response.close()
        self.assertEqual(self.call('patient-b', 'get', f'/upload/{filename}').status_code, 403)

    def test_upload_records_owner_and_only_owner_can_read(self):
        response = self.call('patient-a', 'post', '/upload/', data={'file': (io.BytesIO(pdf_bytes()), 'synthetic.pdf')})
        self.assertEqual(response.status_code, 201)
        url = f"/upload/{response.json['filename']}"
        own = self.call('patient-a', 'get', url)
        self.assertEqual(own.status_code, 200)
        own.close()
        self.assertEqual(self.call('patient-b', 'get', url).status_code, 403)

    def test_doctor_directory_omits_private_fields_and_disabled_accounts(self):
        directory = self.call('patient-a', 'get', '/doctors/').json['data']
        self.assertNotIn('disabled', [item['id'] for item in directory])
        for item in directory:
            self.assertNotIn('signatureUrl', item)
            self.assertNotIn('email', item)

    def test_admin_role_changes_revoke_sessions_and_apply_immediately(self):
        admin = importlib.import_module('routes.admin')
        with patch.object(admin.firebase_auth, 'get_user', return_value=MagicMock(custom_claims={})), patch.object(admin.firebase_auth, 'update_user'), patch.object(admin.firebase_auth, 'set_custom_user_claims'), patch.object(admin.firebase_auth, 'revoke_refresh_tokens') as revoke:
            self.assertEqual(self.call('admin', 'patch', '/admin/users/doctor-a', json={'role': 'Patient', 'expectedRevision': 0}).status_code, 200)
            revoke.assert_called_once_with('doctor-a')
        self.assertEqual(self.call('doctor-a', 'get', '/ai/feedback').status_code, 401)

    def test_role_matrix_allows_assistance_but_reserves_consultation_signing(self):
        for user in ['doctor-a']:
            self.assertEqual(self.call(user, 'put', '/patients/record-a/draft', json={'formData': {'subjective': 'synthetic'}}).status_code, 200)
        self.assertEqual(self.call('admin', 'put', '/patients/record-a/draft', json={'formData': {}}).status_code, 403)
        for user in ['hcw', 'admin', 'secretary', 'patient-a']:
            self.assertEqual(self.call(user, 'post', '/consultations/', json={}).status_code, 403)
            self.assertEqual(self.call(user, 'post', '/consultations/a/finalize', json={}).status_code, 403)

    def test_retired_healthcare_role_cannot_access_any_portal_or_be_assigned(self):
        for path in ['/profile', '/account', '/patients', '/laboratory', '/orders', '/appointments/']:
            self.assertEqual(self.call('hcw', 'get', path).status_code, 403, path)
        self.assertEqual(self.call('hcw', 'put', '/patients/record-a/draft', json={'formData': {}}).status_code, 403)
        self.assertEqual(self.call('admin', 'post', '/admin/users', json={'role': 'Healthcare Worker'}).status_code, 400)
        self.assertEqual(self.call('admin', 'patch', '/admin/users/doctor-a', json={'role': 'Healthcare Worker'}).status_code, 400)

    def test_profile_update_cannot_restore_captured_stale_role(self):
        self.assertEqual(self.call('doctor-a', 'post', '/profile', json={'name': 'Synthetic doctor', 'role': 'Administrator', 'isActive': False, 'patientId': 'record-b'}).status_code, 409)
        self.assertEqual(self.call('doctor-a', 'post', '/profile', json={'name': 'Synthetic doctor'}).status_code, 409)
        account = self.call('doctor-a','get','/account').json
        self.assertEqual(self.call('doctor-a','put','/account',json={'name':'Synthetic doctor','expectedRevision':account['revision']}).status_code,200)
        profile = self.db.data['users']['doctor-a']
        self.assertEqual(profile['role'], 'Doctor')
        self.assertNotIn('patientId', profile)
        self.assertNotIn('isActive', profile)

    def test_token_verification_checks_revocation(self):
        with patch.object(firebase_config.auth, 'verify_id_token', return_value={'uid': 'synthetic'}) as verify:
            firebase_config.verify_token('synthetic-token')
            verify.assert_called_once_with('synthetic-token', check_revoked=True, clock_skew_seconds=10)

    def test_linked_patient_profile_and_uid_route_resolve_safe_identity(self):
        profile = self.call('patient-a', 'get', '/profile').json
        self.assertEqual(profile['patientIds'], ['patient-a', 'record-a'])
        response = self.call('patient-a', 'get', '/patients/patient-a')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['id'], 'record-a')
        self.assertEqual(self.call('patient-a', 'get', '/patients/record-b').status_code, 403)

    def test_draft_namespace_is_unambiguous_for_colons_in_ids(self):
        self.db.data['users']['doctor-a:x'] = {'role': 'Doctor'}
        self.call('doctor-a:x', 'put', '/patients/record-a/draft', json={'formData': {'subjective': 'synthetic first'}})
        self.call('doctor-a', 'put', '/patients/x:record-a/draft', json={'formData': {'subjective': 'synthetic second'}})
        self.assertEqual(self.call('doctor-a:x', 'get', '/patients/record-a/draft').json['draft']['formData']['subjective'], 'synthetic first')
        self.assertEqual(self.call('doctor-a', 'get', '/patients/x:record-a/draft').json['draft']['formData']['subjective'], 'synthetic second')

    def test_gateway_uses_secret_and_reports_fallback_without_payloads(self):
        gateway = importlib.import_module('services.ai.ai_client')
        response = MagicMock(status=200)
        response.__enter__.return_value = response
        response.read.return_value = b'{"status":"success","conflicts":[]}'
        with patch.object(gateway, 'INTERNAL_SECRET', 'synthetic-secret'), patch.object(gateway.urllib.request, 'urlopen', return_value=response) as send:
            self.assertEqual(gateway.monitor_medications([], [], []), [])
            self.assertEqual(send.call_args.args[0].get_header('X-internal-secret'), 'synthetic-secret')
        with patch.object(gateway, 'INTERNAL_SECRET', ''), patch.object(gateway.urllib.request, 'urlopen') as send, self.assertLogs(gateway.logger, level='WARNING') as logs:
            gateway.monitor_medications(['synthetic medication'], [], [])
            send.assert_not_called()
            self.assertIn('local fallback', logs.output[0])
            self.assertNotIn('synthetic medication', logs.output[0])


if __name__ == '__main__':
    unittest.main()

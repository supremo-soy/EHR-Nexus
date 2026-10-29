"""Append audit metadata in the SAME transaction as resource changes.

No clinical values, request bodies, authentication headers or emails are logged.
The wrapper covers transaction callers without duplicating their business logic.
"""
from flask import has_request_context, request, g
from firebase_admin import firestore

def event(actor, action, resources, reason=None):
    row = {'schemaVersion': 3, 'userId': actor.get('uid'), 'actorId': actor.get('uid'),
           'role': actor.get('role'), 'action': action, 'resources': resources,
           'resource': resources[0] if resources else '', 'timestamp': firestore.SERVER_TIMESTAMP}
    if has_request_context():
        row['requestId'] = getattr(g, 'request_id', None)
    if reason:
        row['reason'] = reason
    return row

class AuditedTransaction:
    def __init__(self, transaction, db):
        self.transaction, self.db, self.resources = transaction, db, []

    def __getattr__(self, name):
        return getattr(self.transaction, name)

    def _write(self, operation, ref, data=None, **kwargs):
        if ref.path.startswith('auditLogs/') and operation != 'create':
            from services.clinical_contract import ClinicalError
            raise ClinicalError('Audit entries are append-only', 403)
        if not ref.path.startswith('auditLogs/'):
            self.resources.append(ref.path)
        elif isinstance(data, dict):
            actor = getattr(request, 'user', {}) if has_request_context() else {}
            data = {**event(actor, data.get('action', 'MUTATION'), [data.get('resource') or data.get('resourceId') or ref.path]), **data}
            data.setdefault('userId', data.get('actorId'))
            data.setdefault('actorId', data.get('userId'))
        method = getattr(self.transaction, operation)
        return method(ref, **kwargs) if data is None else method(ref, data, **kwargs)

    def create(self, ref, data): return self._write('create', ref, data)
    def set(self, ref, data, **kwargs): return self._write('set', ref, data, **kwargs)
    def update(self, ref, data): return self._write('update', ref, data)
    def delete(self, ref): return self._write('delete', ref)

    def finish(self):
        if any(path.split('/')[0] in ('patients', 'appointments', 'consultations', 'laboratory', 'orders', 'medications') for path in self.resources):
            self.transaction.set(self.db.collection('operations').document('dashboard_generation'),
                                 {'generation': firestore.Increment(1)}, merge=True)
        actor = getattr(request, 'user', {}) if has_request_context() else {}
        if self.resources and actor.get('uid'):
            action = f'{request.method}:{request.endpoint}'
            self.transaction.create(self.db.collection('auditLogs').document(),
                                    event(actor, action, list(dict.fromkeys(self.resources))))

def audited_operation(db, operation):
    def run(transaction):
        if has_request_context():
            from services.access_security import assert_current_sensitive_actor
            assert_current_sensitive_actor(db,getattr(request,'user',{}),transaction)
            from services.clinical_permissions import MUTATIONS, assert_current_doctor
            if request.endpoint in MUTATIONS:
                assert_current_doctor(db, request.user, transaction)
        wrapper = AuditedTransaction(transaction, db)
        result = operation(wrapper)
        wrapper.finish()
        return result
    return run

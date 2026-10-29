"""Admin-only aggregate operational signals; no task payloads or patient rows."""
import logging
import shutil
from datetime import datetime, timezone, timedelta
from flask import Blueprint, current_app, jsonify, request
from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from utils.auth import requires_auth, requires_role
from services.runtime import readiness
from services.clinical_contract import clinical_errors

operations_bp = Blueprint('operations', __name__)

@operations_bp.get('/operations/alerts')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def operational_alerts():
    from services.operational_monitoring import inbox
    return jsonify(status='success',data=inbox(firestore.client()))

@operations_bp.post('/operations/alerts/<code>/acknowledge')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def acknowledge_alert(code):
    from services.operational_monitoring import acknowledge
    return jsonify(status='success',data=acknowledge(firestore.client(),request.user,code,request.get_json(silent=True)))

def queue_count(db, status, field=None, cutoff=None):
    query = db.collection('tasks').where(filter=FieldFilter('status', '==', status))
    if field:
        query = query.where(filter=FieldFilter(field, '<=' if field != 'updated_at' else '>=', cutoff))
    return int(query.count().get(timeout=3)[0][0].value)

@operations_bp.get('/operations')
@requires_auth
@requires_role(['Administrator'])
def operational_status():
    now = datetime.now(timezone.utc)
    try:
        db = firestore.client()
        checks = readiness(db, now)
    except Exception:
        return jsonify(status='error', message='Operational telemetry is unavailable'), 503
    queue, errors = {}, {}
    for name, status, field, cutoff in (
        ('pending', 'PENDING', None, None),
        ('olderThan60Seconds', 'PENDING', 'created_at', now - timedelta(minutes=1)),
        ('expiredLeases', 'RUNNING', 'leaseUntil', now),
        ('failedLast15Minutes', 'FAILED', 'updated_at', now - timedelta(minutes=15)),
    ):
        try:
            queue[name] = queue_count(db, status, field, cutoff)
        except Exception as exc:
            queue[name] = None
            missing_index = type(exc).__name__ == 'FailedPrecondition' and 'index' in str(exc).lower()
            errors[name] = 'missing_index' if missing_index else 'unavailable'
            logging.getLogger('operations').warning('telemetry_count_unavailable metric=%s cause=%s exception_type=%s', name, errors[name], type(exc).__name__)
    free_percent = None
    try:
        space = shutil.disk_usage(current_app.config['UPLOAD_FOLDER'])
        free_percent = round(space.free / space.total * 100, 1)
    except Exception:
        checks['uploadStorage'] = False
    return jsonify(status='success', checkedAt=now.isoformat(), readiness=checks,
                   queue=queue, queueErrors=errors, uploadStorage={'freePercent': free_percent}), 200

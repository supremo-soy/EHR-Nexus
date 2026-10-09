"""Admin-only aggregate operational signals; no task payloads or patient rows."""
import shutil
from datetime import datetime, timezone, timedelta
from flask import Blueprint, current_app, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role
from services.runtime import readiness

operations_bp = Blueprint('operations', __name__)

@operations_bp.get('/operations')
@requires_auth
@requires_role(['Administrator'])
def operational_status():
    db, now = firestore.client(), datetime.now(timezone.utc)
    try:
        def count(query): return query.count().get(timeout=3)[0][0].value
        tasks = db.collection('tasks')
        pending = count(tasks.where('status', '==', 'PENDING'))
        overdue = count(tasks.where('status', '==', 'PENDING').where('created_at', '<=', now - timedelta(minutes=1)))
        abandoned = count(tasks.where('status', '==', 'RUNNING').where('leaseUntil', '<=', now))
        failed = count(tasks.where('status', '==', 'FAILED').where('updated_at', '>=', now - timedelta(minutes=15)))
        space = shutil.disk_usage(current_app.config['UPLOAD_FOLDER'])
        return jsonify(status='success', checkedAt=now.isoformat(), readiness=readiness(db, now),
            queue={'pending': pending, 'olderThan60Seconds': overdue, 'expiredLeases': abandoned, 'failedLast15Minutes': failed},
            uploadStorage={'freePercent': round(space.free / space.total * 100, 1)}), 200
    except Exception:
        return jsonify(status='error', message='Operational telemetry is unavailable'), 503

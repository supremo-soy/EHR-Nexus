"""Startup guard and dependency readiness; no secrets or patient payloads."""
import os
from urllib.parse import urlsplit
from datetime import datetime, timezone, timedelta
from google.cloud.firestore_v1.base_query import FieldFilter

def validate_production():
    if os.getenv('APP_ENV') != 'production': return
    origins = [value.strip() for value in os.getenv('ALLOWED_ORIGINS', '').split(',') if value.strip()]
    def valid_origin(value):
        try:
            url=urlsplit(value)
            return url.scheme=='https' and bool(url.hostname) and not url.username and not url.password and not url.query and not url.fragment and url.path=='' and '*' not in value and url.port != 0
        except ValueError: return False
    if not origins or not all(valid_origin(value) for value in origins):
        raise RuntimeError('Production ALLOWED_ORIGINS must contain explicit HTTPS origins')
    if not os.getenv('RATELIMIT_STORAGE_URI', '').startswith(('redis://', 'rediss://')):
        raise RuntimeError('Production rate limits require a shared Redis store')
    if not os.getenv('INTERNAL_AI_SECRET') and not os.getenv('INTERNAL_AI_SECRET_FILE'):
        raise RuntimeError('Production internal AI authentication is required')
    if os.getenv('FIRESTORE_EMULATOR_HOST') or os.getenv('FIREBASE_AUTH_EMULATOR_HOST'):
        raise RuntimeError('Production must not use Firebase emulators')
    if os.getenv('TENANCY_MODE','single-clinic') != 'single-clinic':
        raise RuntimeError('Only a single-clinic security boundary is supported; multi-tenant deployment requires a scoped-data migration')

def readiness(db, now=None):
    now = now or datetime.now(timezone.utc)
    checks = {'database': False, 'worker': False, 'rateLimiter': False, 'uploadStorage': False}
    try:
        db.collection('operations').document('readiness').get(timeout=3)
        checks['database'] = True
        workers = db.collection('worker_heartbeats').where(filter=FieldFilter('at','>=',now-timedelta(seconds=150))).where(filter=FieldFilter('at','<=',now)).limit(1).stream(timeout=3)
        checks['worker'] = any(workers)
    except Exception: pass
    if os.getenv('PAYMENTS_SANDBOX_ENABLED', 'false').lower() == 'true':
        checks['payments'] = False
        try:
            checks['payments'] = any(db.collection('payment_worker_heartbeats')
                .where(filter=FieldFilter('at','>=',now-timedelta(seconds=150))).where(filter=FieldFilter('at','<=',now)).limit(1).stream(timeout=3))
        except Exception: pass
    if os.getenv('DASHBOARD_MATERIALIZED', 'false').lower() == 'true':
        checks['reports'] = False
        try:
            snap = db.collection('operations').document('dashboard_projection').get(timeout=3)
            stamp = (snap.to_dict() or {}).get('publishedAt') if snap.exists else None
            checks['reports'] = bool(stamp and 0 <= (now - stamp).total_seconds() <= 300)
        except Exception: pass
    try:
        uri = os.getenv('RATELIMIT_STORAGE_URI', 'memory://')
        if uri != 'memory://':
            import redis
            checks['rateLimiter'] = bool(redis.Redis.from_url(uri, socket_timeout=2, socket_connect_timeout=2).ping())
        else:
            checks['rateLimiter'] = os.getenv('APP_ENV') != 'production'
    except Exception: pass
    folder = os.getenv('UPLOAD_FOLDER')
    checks['uploadStorage'] = bool(folder and os.path.isdir(folder) and os.access(folder, os.W_OK))
    return checks

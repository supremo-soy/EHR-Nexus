"""Startup guard and dependency readiness; no secrets or patient payloads."""
import os
from datetime import datetime, timezone, timedelta

def validate_production():
    if os.getenv('APP_ENV') != 'production': return
    origins = [value.strip() for value in os.getenv('ALLOWED_ORIGINS', '').split(',') if value.strip()]
    if not origins or any(not value.startswith('https://') or '*' in value for value in origins):
        raise RuntimeError('Production ALLOWED_ORIGINS must contain explicit HTTPS origins')
    if not os.getenv('RATELIMIT_STORAGE_URI', '').startswith(('redis://', 'rediss://')):
        raise RuntimeError('Production rate limits require a shared Redis store')
    if not os.getenv('INTERNAL_AI_SECRET') and not os.getenv('INTERNAL_AI_SECRET_FILE'):
        raise RuntimeError('Production internal AI authentication is required')
    if os.getenv('FIRESTORE_EMULATOR_HOST'):
        raise RuntimeError('Production must not use the Firestore emulator')

def readiness(db, now=None):
    now = now or datetime.now(timezone.utc)
    checks = {'database': False, 'worker': False, 'rateLimiter': False, 'uploadStorage': False}
    try:
        db.collection('operations').document('readiness').get(timeout=3)
        checks['database'] = True
        workers = db.collection('worker_heartbeats').where('at', '>=', now - timedelta(seconds=150)).limit(1).stream(timeout=3)
        checks['worker'] = any(workers)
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

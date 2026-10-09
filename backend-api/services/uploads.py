"""Reclaim unlinked uploads after an explicit metadata claim prevents attachment."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from werkzeug.utils import secure_filename
from firebase_admin import firestore
from services.clinical_contract import atomic, read, ClinicalError

def filename_from_url(url):
    prefix = '/api/v1/upload/'
    if not isinstance(url, str) or not url.startswith(prefix):
        raise ClinicalError('fileUrl must identify a server upload')
    name = url[len(prefix):]
    if not name or secure_filename(name) != name:
        raise ClinicalError('Invalid attachment filename')
    return name

def remove_unattached(db, folder, filename, user):
    if secure_filename(filename) != filename:
        raise ClinicalError('Invalid filename')
    ref = db.collection('uploaded_files').document(filename)
    def claim(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Upload metadata not found', 404)
        row = snap.to_dict()
        if user['role'] != 'Administrator' and row.get('ownerId') != user['uid']:
            raise ClinicalError('Upload belongs to another uploader', 403)
        if row.get('state') == 'linked' or row.get('resultId') or row.get('orderId'):
            raise ClinicalError('Linked documents must be retained', 409)
        url = f'/api/v1/upload/{filename}'
        for collection, field in [('orders', 'pdfUrl'), ('orders', 'resultUrl'), ('laboratory', 'fileUrl'), ('laboratories', 'fileUrl'), ('requests', 'fileUrl')]:
            if any(db.collection(collection).where(field, '==', url).limit(1).stream(transaction=tx)):
                raise ClinicalError('Historical linked documents must be retained', 409)
        tx.update(ref, {'state': 'deleting', 'updated_at': firestore.SERVER_TIMESTAMP})
    atomic(db, claim)
    root = Path(folder).resolve()
    target = root / filename
    if target.is_symlink() or target.resolve().parent != root:
        raise ClinicalError('Unsafe upload path')
    target.unlink(missing_ok=True)
    ref.delete()

def expired_unattached(db):
    now = datetime.now(timezone.utc)
    candidates = []
    for snap in db.collection('uploaded_files').stream():
        row = snap.to_dict()
        created = row.get('created_at')
        expires = row.get('expiresAt') or (created + timedelta(days=7) if isinstance(created, datetime) else None)
        if not row.get('resultId') and not row.get('orderId') and row.get('state') != 'linked' and isinstance(expires, datetime) and expires < now:
            candidates.append(snap.id)
        if len(candidates) >= 100:
            break
    return candidates

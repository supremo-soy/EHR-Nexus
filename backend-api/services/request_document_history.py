"""Private snapshots and explicit integrity declarations for superseded request files."""
import hashlib
import re
from datetime import datetime
from pathlib import Path
from flask import current_app
from services.clinical_contract import ClinicalError, CLINIC_TZ, read
from services.uploads import filename_from_url
from services.upload_clearance import safe_path

FIELDS = ('status', 'draftFileUrl', 'draftDigest', 'draftSource', 'finalFileUrl', 'finalDigest', 'approval')


def prepare_archive(db, tx, ref, old, actor, reason, revision, kind):
    archive = ref.collection('document_recoveries').document()
    stamp = datetime.now(CLINIC_TZ).isoformat()
    row = {key: old.get(key) for key in FIELDS}
    row.update(schemaVersion=1, kind=kind, requestId=ref.id, actorId=actor['uid'], actorRole=actor['role'],
               reason=reason or 'Previous document superseded during preparation.', at=stamp, revision=revision,
               attachmentExceptions={})
    updates = []
    root = Path(current_app.config['UPLOAD_FOLDER']).resolve()
    seen = set()
    for url_field, hash_field in (('draftFileUrl', 'draftDigest'), ('finalFileUrl', 'finalDigest')):
        url, expected = old.get(url_field), old.get(hash_field)
        if not url or not isinstance(expected, str) or not re.fullmatch(r'[a-f0-9]{64}', expected): continue
        name = filename_from_url(url)
        if name in seen: continue
        seen.add(name)
        metadata = db.collection('uploaded_files').document(name)
        stored = read(metadata, tx).to_dict() or {}
        if stored.get('state') != 'linked' or stored.get('requestId') != ref.id:
            continue  # Unexplained legacy links still fail the strict backup checks.
        hashes = []
        for location in (root, root / '.quarantine'):
            path = safe_path(location, name)
            try:
                if path.exists():
                    if not path.is_file(): raise ClinicalError('Historical attachment needs storage review.', 409)
                    hashes.append(hashlib.sha256(path.read_bytes()).hexdigest())
            except OSError as error:
                raise ClinicalError('Historical attachment integrity could not be checked. Retry recovery.', 503) from error
        if expected in hashes: continue
        state = 'changed' if hashes else 'missing'
        detail = {'state': state, 'expectedSha256': expected}
        row['attachmentExceptions'][name] = detail
        updates.append((metadata, {'historicalIntegrity': {**detail, 'requestId': ref.id,
            'recoveryPath': archive.path, 'declaredAt': stamp}}))
    return archive, row, updates

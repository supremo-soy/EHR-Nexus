"""Encrypted quiesced backup with typed Firestore values and attachment hashes.

This captures Firestore and the gateway's local upload volume. Firebase Auth,
IAM, deployed rules/indexes and external object stores need separate backups.
"""
import base64
import hashlib
import io
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b'ENX5'
MAX_LOCAL_BYTES = 256 * 1024 * 1024

def encode(value):
    if isinstance(value, datetime):
        if not value.tzinfo: raise ValueError('Naive database timestamp requires review')
        return {'type': 'timestamp', 'value': value.rfc3339() if hasattr(value, 'rfc3339') else value.astimezone(timezone.utc).isoformat()}
    if isinstance(value, bytes): return {'type': 'bytes', 'value': base64.b64encode(value).decode()}
    if hasattr(value, 'latitude') and hasattr(value, 'longitude'):
        return {'type': 'geopoint', 'value': [value.latitude, value.longitude]}
    if hasattr(value, 'path') and hasattr(value, 'get'):
        return {'type': 'reference', 'value': value.path}
    if isinstance(value, dict): return {'type': 'map', 'value': {key: encode(item) for key, item in value.items()}}
    if isinstance(value, list): return {'type': 'array', 'value': [encode(item) for item in value]}
    if value is None or type(value) in (str, int, float, bool): return {'type': 'scalar', 'value': value}
    raise ValueError('Unsupported Firestore backup value')

def decode(value, db=None):
    kind, item = value['type'], value['value']
    if kind == 'timestamp':
        from google.api_core.datetime_helpers import DatetimeWithNanoseconds
        return DatetimeWithNanoseconds.from_rfc3339(item.replace('+00:00', 'Z'))
    if kind == 'bytes': return base64.b64decode(item, validate=True)
    if kind == 'map': return {key: decode(val, db) for key, val in item.items()}
    if kind == 'array': return [decode(val, db) for val in item]
    if kind == 'reference':
        if db is None: return item
        return db.document(item)
    if kind == 'geopoint':
        from google.cloud.firestore_v1 import GeoPoint
        return GeoPoint(*item)
    if kind == 'scalar': return item
    raise ValueError('Unsupported backup type')

def snapshot(db):
    records = {}
    used = 0
    def collect(collection):
        nonlocal used
        for ref in collection.list_documents():
            doc = ref.get()
            if doc.exists:
                value=encode(doc.to_dict());used+=len(json.dumps(value,allow_nan=False).encode())
                if used>MAX_LOCAL_BYTES:raise ValueError('Local snapshot exceeds the memory budget')
                records[ref.path]=value
            for nested in ref.collections(): collect(nested)
    for collection in db.collections(): collect(collection)
    return records

def validate_path(path, document=False):
    parts = PurePosixPath(path).parts
    if not parts or path.startswith('/') or '\\' in path or any(part in ('.', '..', '') for part in path.split('/')) or '\x00' in path:
        raise ValueError('Unsafe backup path')
    if document and len(parts) % 2: raise ValueError('Invalid document path')
    if not document and not (len(parts)==1 or len(parts)==2 and parts[0]=='.quarantine'): raise ValueError('Unsafe attachment directory')
    if not document and any(character in path for character in ':<>"|?*'): raise ValueError('Unsafe attachment filename')

def validate_links(records, files):
    rows = {}
    for path, encoded in records.items():
        validate_path(path, document=True)
        rows[path] = decode(encoded)
    active = set()
    for path, row in rows.items():
        if path.count('/') != 1 or path.startswith('uploaded_files/'): continue
        for field in ('draftFileUrl', 'finalFileUrl', 'fileUrl', 'pdfUrl', 'resultUrl', 'signatureUrl', 'avatarUrl', 'photoURL'):
            value = row.get(field)
            if isinstance(value, str): active.add(value)
    exceptions = []
    for path, row in rows.items():
        if path.startswith('uploaded_files/') and path.count('/') == 1 and row.get('state') == 'linked':
            name = path.split('/')[-1]
            contents = [files[key] for key in (name, '.quarantine/' + name) if key in files]
            marker = row.get('historicalIntegrity') or {}
            expected = marker.get('expectedSha256') or row.get('sourceSha256')
            changed = bool(contents and expected and not any(hashlib.sha256(raw).hexdigest() == expected for raw in contents))
            if not contents or changed:
                recovery_path = marker.get('recoveryPath', '')
                audit = rows.get(recovery_path, {})
                request_id = row.get('requestId')
                expected_path = f'requests/{request_id}/document_recoveries/'
                detail = {'state': 'changed' if contents else 'missing', 'expectedSha256': expected}
                import re
                original_matches = any(audit.get(url) == '/api/v1/upload/' + name and audit.get(digest) == expected
                    for url, digest in (('draftFileUrl', 'draftDigest'), ('finalFileUrl', 'finalDigest')))
                valid = (isinstance(expected, str) and bool(re.fullmatch(r'[a-f0-9]{64}', expected))
                    and marker.get('requestId') == request_id and request_id is not None
                    and recovery_path.startswith(expected_path) and recovery_path.count('/') == 3
                    and audit.get('schemaVersion') == 1 and audit.get('requestId') == request_id
                    and audit.get('kind') in ('unavailable-document', 'document-replacement')
                    and audit.get('actorRole') in ('Secretary', 'Administrator') and bool(audit.get('actorId'))
                    and bool(audit.get('reason')) and bool(audit.get('at'))
                    and (audit.get('attachmentExceptions') or {}).get(name) == detail
                    and marker.get('state') == detail['state'] and original_matches
                    and '/api/v1/upload/' + name not in active)
                if not valid:
                    raise ValueError('Backup has unexplained missing or changed attachments; reconcile before recovery')
                exceptions.append({'filename': name, 'recoveryPath': recovery_path, **detail})
        collection = path.split('/')[0]
        if collection in ('consultations', 'orders', 'laboratory', 'medications', 'appointments') and row.get('patientId'):
            if 'patients/' + row['patientId'] not in records: raise ValueError('Backup has missing clinical references')
        if row.get('consultationId') and collection in ('orders', 'medications', 'laboratory'):
            if 'consultations/' + row['consultationId'] not in records: raise ValueError('Backup has missing encounter references')
    return {'complete': not exceptions, 'exceptions': sorted(exceptions, key=lambda item: item['filename'])}

def create_bundle(records, upload_dir, project, key, context=None):
    if len(key) != 32: raise ValueError('A separate 32-byte backup key is required')
    root = Path(upload_dir)
    if root.is_symlink() or not root.is_dir(): raise ValueError('Upload source must be a real directory')
    files = {}
    for path in root.rglob('*'):
        if path.is_symlink(): raise ValueError('Upload backup cannot include symlinks')
        if path.is_dir():
            if path.relative_to(root).as_posix()!='.quarantine':raise ValueError('Unexpected upload directory')
            continue
        if not path.is_file():raise ValueError('Upload backup requires regular files')
        name=path.relative_to(root).as_posix()
        validate_path(name)
        if path.stat().st_size+sum(len(data) for data in files.values())>MAX_LOCAL_BYTES:raise ValueError('Attachments exceed the local backup budget')
        files[name] = path.read_bytes()
    attachment_integrity = validate_links(records, files)
    manifest = {'version': 5, 'project': project, 'capturedAt': datetime.now(timezone.utc).isoformat(),
                'quiesced': True, 'records': records, 'attachmentIntegrity': attachment_integrity,
                'files': {name: {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)} for name, data in files.items()}}
    if context is not None: manifest['recoveryContext'] = context
    serialized = json.dumps(manifest, allow_nan=False)
    if len(serialized.encode()) + sum(len(data) for data in files.values()) > MAX_LOCAL_BYTES:
        raise ValueError('Local backup exceeds the 256 MiB memory budget; use a reviewed larger-scale backup process')
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('manifest.json', serialized)
        for name, data in files.items(): archive.writestr('uploads/' + name, data)
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, output.getvalue(), MAGIC)

def verify_bundle(bundle, key):
    if not bundle.startswith(MAGIC): raise ValueError('Unsupported backup format')
    if len(bundle) > MAX_LOCAL_BYTES: raise ValueError('Local backup exceeds the verification budget')
    decrypted = AESGCM(key).decrypt(bundle[4:16], bundle[16:], MAGIC)
    with zipfile.ZipFile(io.BytesIO(decrypted)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(entries) > 20000 or len(set(names)) != len(names) or sum(entry.file_size for entry in entries) > MAX_LOCAL_BYTES:
            raise ValueError('Backup container exceeds limits or has duplicate entries')
        manifest = json.loads(archive.read('manifest.json'))
        if manifest.get('version') != 5 or manifest.get('quiesced') is not True: raise ValueError('Unreviewed backup format')
        if set(names) != {'manifest.json', *('uploads/' + name for name in manifest['files'])}:
            raise ValueError('Unlisted backup entries require review')
        files = {}
        for name, info in manifest['files'].items():
            validate_path(name)
            content = archive.read('uploads/' + name)
            if len(content) != info['bytes'] or hashlib.sha256(content).hexdigest() != info['sha256']:
                raise ValueError('Attachment checksum failed')
            files[name] = content
        integrity = validate_links(manifest['records'], files)
        if manifest.get('attachmentIntegrity', {'complete': True, 'exceptions': []}) != integrity:
            raise ValueError('Backup attachment completeness declaration does not match its records')
    return manifest, files

def restore_empty(db, bundle, key, upload_dir):
    """Restore only into an empty isolated target; preflight precedes any write."""
    manifest, files = verify_bundle(bundle, key)
    root = Path(upload_dir)
    if root.is_symlink(): raise ValueError('Restore upload directory cannot be a symlink')
    if getattr(db, 'project', None) == manifest.get('project') and not str(db.project).startswith('demo-'):
        raise ValueError('Restore requires a separate isolated project')
    # list_documents includes missing parents with surviving subcollections.
    if any(next(iter(collection.list_documents(page_size=1)), None) is not None for collection in db.collections()):
        raise ValueError('Restore target database must be empty')
    if root.exists() and any(root.iterdir()): raise ValueError('Restore target upload directory must be empty')
    root.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        target=root/name;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        target.write_bytes(content)
    items = list(manifest['records'].items())
    for start in range(0, len(items), 300):
        batch = db.batch()
        for path, row in items[start:start + 300]: batch.create(db.document(path), decode(row, db))
        batch.commit()
    return {'documents': len(items), 'attachments': len(files),
            'attachmentsComplete': manifest.get('attachmentIntegrity', {}).get('complete', True),
            'declaredAttachmentExceptions': len(manifest.get('attachmentIntegrity', {}).get('exceptions', []))}


def verify_restored(db, bundle, key, upload_dir, auth_uids=None, configuration_fingerprints=None):
    """Read back every typed value and attachment. Return counts/codes, never PHI."""
    manifest, files = verify_bundle(bundle, key)
    root = Path(upload_dir)
    if root.is_symlink() or not root.is_dir(): raise ValueError('Restore verification requires a real upload directory')
    current = snapshot(db)
    documents_match = current == manifest['records']
    actual = list(root.rglob('*'))
    files_match = (all(not path.is_symlink() and (path.is_file() or path.relative_to(root).as_posix()=='.quarantine') for path in actual)
                   and {path.relative_to(root).as_posix() for path in actual if path.is_file()} == set(files)
                   and all(hashlib.sha256((root / name).read_bytes()).digest() == hashlib.sha256(data).digest() for name, data in files.items()))
    links = None
    if auth_uids is not None:
        known = set(auth_uids)
        users = {path.split('/')[1] for path in current if path.startswith('users/') and path.count('/') == 1}
        patient_uids = {decode(row).get('uid') for path, row in current.items() if path.startswith('patients/') and path.count('/') == 1 and decode(row).get('uid')}
        links = users.issubset(known) and patient_uids.issubset(known)
    expected=manifest.get('recoveryContext',{}).get('configurationFingerprints')
    config_match=expected==configuration_fingerprints if expected and configuration_fingerprints is not None else None
    complete = manifest.get('attachmentIntegrity', {}).get('complete', True)
    return {'documentsMatch': documents_match, 'attachmentsMatch': files_match,
            'attachmentsComplete': complete,
            'declaredAttachmentExceptions': len(manifest.get('attachmentIntegrity', {}).get('exceptions', [])),
            'bundleIntegrityPassed': documents_match and files_match and links is not False,
            'documents': len(current), 'attachments': len(actual), 'authLinksMatch': links,
            'integrityPassed': documents_match and files_match and links is not False and complete,
            'localChecksComplete': documents_match and files_match and links is True and config_match is True and complete,
            'configurationMatch': config_match,
            'capturedAt': manifest.get('capturedAt')}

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
    def collect(collection):
        for ref in collection.list_documents():
            doc = ref.get()
            if doc.exists: records[ref.path] = encode(doc.to_dict())
            for nested in ref.collections(): collect(nested)
    for collection in db.collections(): collect(collection)
    return records

def validate_path(path, document=False):
    parts = PurePosixPath(path).parts
    if not parts or path.startswith('/') or '\\' in path or any(part in ('.', '..', '') for part in path.split('/')) or '\x00' in path:
        raise ValueError('Unsafe backup path')
    if document and len(parts) % 2: raise ValueError('Invalid document path')
    if not document and len(parts) != 1: raise ValueError('Attachments must have flat filenames')
    if not document and any(character in path for character in ':<>"|?*'): raise ValueError('Unsafe attachment filename')

def validate_links(records, files):
    missing = []
    for path, encoded in records.items():
        validate_path(path, document=True)
        row = decode(encoded)
        if path.startswith('uploaded_files/') and row.get('state') == 'linked' and path.split('/')[-1] not in files:
            missing.append('attachment')
        collection = path.split('/')[0]
        if collection in ('consultations', 'orders', 'laboratory', 'medications', 'appointments') and row.get('patientId'):
            if 'patients/' + row['patientId'] not in records: missing.append('patient-reference')
        if row.get('consultationId') and collection in ('orders', 'medications', 'laboratory'):
            if 'consultations/' + row['consultationId'] not in records: missing.append('encounter-reference')
    if missing: raise ValueError('Backup has missing attachments or clinical references; reconcile before recovery')

def create_bundle(records, upload_dir, project, key):
    if len(key) != 32: raise ValueError('A separate 32-byte backup key is required')
    root = Path(upload_dir)
    files = {}
    for path in root.iterdir():
        if path.is_symlink() or not path.is_file(): raise ValueError('Upload backup requires flat regular files')
        validate_path(path.name)
        files[path.name] = path.read_bytes()
    validate_links(records, files)
    manifest = {'version': 5, 'project': project, 'capturedAt': datetime.now(timezone.utc).isoformat(),
                'quiesced': True, 'records': records,
                'files': {name: {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)} for name, data in files.items()}}
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('manifest.json', json.dumps(manifest, allow_nan=False))
        for name, data in files.items(): archive.writestr('uploads/' + name, data)
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, output.getvalue(), MAGIC)

def verify_bundle(bundle, key):
    if not bundle.startswith(MAGIC): raise ValueError('Unsupported backup format')
    decrypted = AESGCM(key).decrypt(bundle[4:16], bundle[16:], MAGIC)
    with zipfile.ZipFile(io.BytesIO(decrypted)) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        if manifest.get('version') != 5 or manifest.get('quiesced') is not True: raise ValueError('Unreviewed backup format')
        files = {}
        for name, info in manifest['files'].items():
            validate_path(name)
            content = archive.read('uploads/' + name)
            if len(content) != info['bytes'] or hashlib.sha256(content).hexdigest() != info['sha256']:
                raise ValueError('Attachment checksum failed')
            files[name] = content
        validate_links(manifest['records'], files)
    return manifest, files

def restore_empty(db, bundle, key, upload_dir):
    """Restore only into an empty isolated target; preflight precedes any write."""
    manifest, files = verify_bundle(bundle, key)
    root = Path(upload_dir)
    # list_documents includes missing parents with surviving subcollections.
    if any(next(iter(collection.list_documents(page_size=1)), None) is not None for collection in db.collections()):
        raise ValueError('Restore target database must be empty')
    if root.exists() and any(root.iterdir()): raise ValueError('Restore target upload directory must be empty')
    root.mkdir(parents=True, exist_ok=True)
    for name, content in files.items(): (root / name).write_bytes(content)
    items = list(manifest['records'].items())
    for start in range(0, len(items), 300):
        batch = db.batch()
        for path, row in items[start:start + 300]: batch.create(db.document(path), decode(row, db))
        batch.commit()
    return {'documents': len(items), 'attachments': len(files)}

"""Several photos or PDFs of one lab report, joined into a single PDF for reading and review.

Every part is an ordinary upload that already passed the security scan and is not attached to anything. The joined
file is stored as a new upload and scanned again before it can be used. Page order is the order given.
"""
from io import BytesIO
import hashlib
from datetime import datetime, timedelta, timezone
from firebase_admin import firestore
from services.clinical_contract import ClinicalError

MAXIMUM_PARTS = 10
MAXIMUM_PAGES = 20
MAXIMUM_BYTES = 15 * 1024 * 1024
PAGE_WIDTH = 595
PART_TYPES = ('pdf', 'png', 'jpg', 'jpeg', 'jfif', 'webp', 'bmp')
# Longest side and JPEG quality, from the first choice down, until the joined file fits.
SIZES = ((3000, 90), (2600, 85), (2200, 80), (1800, 75))


def _image_page(document, raw, longest, quality):
    from PIL import Image, ImageOps
    with Image.open(BytesIO(raw)) as original:
        if original.width * original.height > 16_000_000 or getattr(original, 'n_frames', 1) > 1:
            raise ClinicalError('One of the images is too large to join')
        image = ImageOps.exif_transpose(original).convert('RGB')
    if max(image.size) > longest:
        image.thumbnail((longest, longest), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, format='JPEG', quality=quality)
    page = document.new_page(width=PAGE_WIDTH, height=round(PAGE_WIDTH * image.height / image.width))
    page.insert_image(page.rect, stream=buffer.getvalue())


def join(parts):
    """PDF bytes of (extension, bytes) parts, in order."""
    import fitz
    for longest, quality in SIZES:
        with fitz.open() as document:
            for extension, raw in parts:
                if extension == 'pdf':
                    with fitz.open(stream=raw, filetype='pdf') as source:
                        if source.is_encrypted:
                            raise ClinicalError('A password-protected PDF cannot be joined')
                        document.insert_pdf(source, annots=False)
                else:
                    _image_page(document, raw, longest, quality)
                if len(document) > MAXIMUM_PAGES:
                    raise ClinicalError(f'A report can have at most {MAXIMUM_PAGES} pages')
            output = document.tobytes(garbage=4, deflate=True)
        if len(output) <= MAXIMUM_BYTES:
            return output
    raise ClinicalError('The pages are too large to join. Upload fewer pages, or smaller photos.')


def join_uploads(db, user, folder, names):
    """(upload row, name) of one new PDF made from the user's own cleared, unattached uploads."""
    from werkzeug.utils import secure_filename
    from services.upload_clearance import require_clean, store
    if not isinstance(names, list) or not 2 <= len(names) <= MAXIMUM_PARTS or len(set(map(str, names))) != len(names):
        raise ClinicalError(f'Choose 2 to {MAXIMUM_PARTS} different pages')
    if any(not isinstance(name, str) or not name or len(name) > 240 or secure_filename(name) != name
           or name.rsplit('.', 1)[-1].lower() not in PART_TYPES for name in names):
        raise ClinicalError('Each page must be an uploaded PDF or image')
    # The same pages in the same order always give the same name, so a repeated request cannot make a second copy.
    identity = hashlib.sha256('\n'.join([user['uid'], *names]).encode()).hexdigest()
    joined = f'pages_{identity}.pdf'
    existing = db.collection('uploaded_files').document(joined).get()
    if existing.exists:
        row = existing.to_dict()
        if row.get('ownerId') != user['uid'] or row.get('state') == 'deleting':
            raise ClinicalError('These pages are unavailable. Upload them again.', 409)
        return row, joined
    parts, titles = [], []
    for name in names:
        snap = db.collection('uploaded_files').document(name).get()
        row = snap.to_dict() if snap.exists else {}
        if row.get('ownerId') != user['uid'] or row.get('state') != 'unattached' or row.get('resultId') or row.get('orderId'):
            raise ClinicalError('A page is unavailable or already attached. Upload it again.', 403)
        parts.append((name.rsplit('.', 1)[-1].lower(), require_clean(db, name, root=folder, metadata=row)))
        titles.append(row.get('originalFilename') or 'page')
    raw = join(parts)
    from services.upload_safety import safe_document
    if not safe_document(raw, 'pdf'):
        raise ClinicalError('These pages could not be joined safely. Upload them separately.')
    store(db, folder, joined, raw, {
        'ownerId': user['uid'], 'ownerRole': user['role'], 'state': 'unattached',
        'originalFilename': f'{titles[0].rsplit(".", 1)[0][:80]}_{len(names)}_pages.pdf',
        'contentValidation': 'structural-v1', 'contentType': 'application/pdf', 'sizeBytes': len(raw),
        'joinedFrom': [{'filename': name, 'sha256': hashlib.sha256(part).hexdigest()} for name, (_, part) in zip(names, parts)],
        'expiresAt': datetime.now(timezone.utc) + timedelta(days=7), 'created_at': firestore.SERVER_TIMESTAMP})
    # The single pages are now inside the joined file. A page that cannot be removed expires on its own.
    from services.uploads import remove_unattached
    for name in names:
        try:
            remove_unattached(db, folder, name, user)
        except (ClinicalError, OSError):
            pass
    return db.collection('uploaded_files').document(joined).get().to_dict() or {}, joined

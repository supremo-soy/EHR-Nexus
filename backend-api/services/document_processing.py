"""Durable, source-linked OCR drafts. No automatic clinical verification."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from services.clinical_contract import ClinicalError, atomic, read, object_payload

ROTATION_RETRIES_PER_REPORT = 6
ROTATION_RETRY_TIMEOUT_SECONDS = 8
ALTERNATE_ROTATIONS = (90, 180, 270)

def create_read_job(tx, db, report, report_id, generation=1, now=None):
    from services.upload_clearance import require_clean
    require_clean(db,report['filename'],tx)
    now = now or datetime.now(timezone.utc)
    key = 'lab-read-' + hashlib.sha256(f'{report_id}:{generation}'.encode()).hexdigest()
    tx.create(db.collection('task_payloads').document(key), {
        'schemaVersion': 4, 'args': {'0': report['filename']}, 'expiresAt': now + timedelta(days=7)})
    tx.create(db.collection('tasks').document(key), {
        'schemaVersion': 3, 'kind': 'lab-read', 'reportId': report_id,
        'ownerId': report['uploadedBy'], 'patientId': report['patientId'],
        'generation': generation, 'observationRevision': report.get('observationRevision', 0),
        'status': 'PENDING', 'attempts': 0, 'availableAt': now, 'leaseUntil': None, 'leaseId': None,
        'created_at': now, 'updated_at': now, 'expiresAt': now + timedelta(days=7), 'result': None, 'error': None})
    return key

def report_for_task(db, tx, task):
    if task.get('kind') != 'lab-read' or not task.get('reportId'):
        return None, {}
    ref = db.collection('laboratory').document(task['reportId'])
    snap = read(ref, tx)
    return ref, snap.to_dict() if snap.exists else {}

def current_read(task, report):
    return bool(report and report.get('processingGeneration') == task.get('generation')
                and report.get('observationRevision', 0) == task.get('observationRevision', 0)
                and report.get('state') != 'verified' and not report.get('replacedBy')
                and report.get('documentReviewState') != 'replacement-requested')

def processing_change(db, tx, ref, report, task, state, message=None):
    if ref and current_read(task, report):
        from services.document_notifications import notification_plan, write_notifications
        notifications = notification_plan(db, tx, report, ref.id, 'reading-failed') if state == 'failed' and report.get('processingState') != 'failed' else []
        tx.update(ref, {'processingState': state, 'processingMessage': message})
        if notifications:
            write_notifications(db, tx, notifications)

def publish_read(tx, ref, report, task, result):
    if not ref or not current_read(task, report):
        return False
    from services.lab_results import observations
    rows = observations(result['biomarkers'])
    state = result['processingState']
    tx.update(ref, {'biomarkers': rows, 'ocrProvenance': result['ocrProvenance'],
                    'sourceIdentityReview':result.get('sourceIdentityReview') or {'requiresSourceComparison':True},
                    'processingState': state, 'processingMessage': None,
                    'state': 'extracted' if rows else 'submitted',
                    'observationVerificationState': 'unverified',
                    'revision': (report.get('revision') or 0) + 1})
    return True

def retry_read(db, user, report_id, data):
    payload = object_payload(data, {'expectedRevision'})
    expected = payload.get('expectedRevision')
    if type(expected) is not int or expected < 0:
        raise ClinicalError('expectedRevision must be a non-negative integer')
    ref = db.collection('laboratory').document(report_id)
    def retry(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Report not found', 404)
        row = snap.to_dict()
        if row.get('revision', 0) != expected:
            raise ClinicalError('Report changed; reload before retrying', 409)
        if not row.get('filename') or not row.get('patientId') or row.get('documentCategory', 'laboratory') != 'laboratory':
            raise ClinicalError('An assigned laboratory report is required')
        if row.get('state') == 'verified' or row.get('replacedBy') or row.get('documentReviewState') == 'replacement-requested':
            raise ClinicalError('This report is verified or awaiting replacement', 409)
        if row.get('processingState', 'not-started') not in ('failed', 'not-started', 'partially-extracted'):
            raise ClinicalError('This report is already being read or has completed extraction', 409)
        generation = row.get('processingGeneration', 0) + 1
        key = create_read_job(tx, db, row, report_id, generation)
        tx.update(ref, {'processingGeneration': generation, 'processingState': 'queued', 'processingMessage': None,
                        'processingTaskId': key, 'revision': expected + 1})
    atomic(db, retry)
    from services.lab_results import lab_view
    return lab_view(ref.get().to_dict(), ref.id)

def positioned_rows(words):
    """Combine column blocks by their page geometry, allowing modest page tilt."""
    if not words:
        return ''
    heights = sorted(w['h'] for w in words if w['h'] > 0)
    height = heights[len(heights)//2] if heights else 10
    rows = []
    for word in sorted(words, key=lambda w: w['y']):
        center = word.get('center', word['y'] + word['h']/2)
        row = next((row for row in rows if abs(row['y']-center) <= height*.6), None)
        if row is None:
            row = {'y': center, 'words': []}; rows.append(row)
        row['words'].append(word)
        row['y'] = sum(w.get('center', w['y']+w['h']/2) for w in row['words'])/len(row['words'])
    output = []
    for row in sorted(rows, key=lambda r:r['y']):
        ordered = sorted(row['words'], key=lambda w:w['x'])
        output.append(''.join(('\t' if word['x']-ordered[i-1]['x']-ordered[i-1]['w'] > height*1.5 else ' ') + word['text'] if i else word['text'] for i,word in enumerate(ordered)))
    return '\n'.join(output)

def ocr_image(image, *, timeout=60):
    recognized_text = None
    engine_identity=None
    command = os.getenv('TESSERACT_CMD') or shutil.which('tesseract')
    if command:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = command
        data = pytesseract.image_to_data(image, config='--psm 3 -c preserve_interword_spaces=1',
                                        output_type=pytesseract.Output.DICT, timeout=timeout)
        language=Path(os.getenv('TESSDATA_PREFIX') or Path(command).parent/'tessdata')/'eng.traineddata'
        language_hash=None
        if language.is_file():
            with language.open('rb') as stream:language_hash=hashlib.file_digest(stream,'sha256').hexdigest()
        engine_identity={'implementation':'native-tesseract','version':str(pytesseract.get_tesseract_version()),'languageSha256':language_hash}
        words = [{'text': token, 'x': data['left'][i], 'y': data['top'][i], 'w': data['width'][i],
                  'h': data['height'][i], 'confidence': float(data['conf'][i])}
                 for i, token in enumerate(data['text']) if token.strip()]
        grouped = {}
        for i, token in enumerate(data['text']):
            if token.strip():
                grouped.setdefault((data['block_num'][i],data['par_num'][i],data['line_num'][i]),[]).append(
                    {'x':data['left'][i],'y':data['top'][i],'h':data['height'][i]})
        slopes = []
        heights = sorted(w['h'] for w in words if w['h'] > 0)
        height = heights[len(heights)//2] if heights else 10
        for line in grouped.values():
            ordered = sorted(line,key=lambda w:w['x'])
            first,last = ordered[0],ordered[-1]
            if last['x']-first['x'] > height*15:
                slope = (last['y']+last['h']/2-first['y']-first['h']/2)/(last['x']-first['x'])
                if abs(slope)<.15:
                    slopes.append((sum(w['y']+w['h']/2 for w in line)/len(line),slope))
        for word in words:
            y = word['y']+word['h']/2
            nearby = sorted(slope for _,slope in sorted(slopes,key=lambda line:abs(line[0]-y))[:5])
            word['center'] = y-(nearby[len(nearby)//2] if nearby else 0)*(word['x']+word['w']/2)
    else:
        # Local Windows checkout can reuse its installed browser OCR package.
        # Production uses the native engine bundled in the Docker image.
        node = os.getenv('NODE_EXECUTABLE') or shutil.which('node')
        if not node:
            raise RuntimeError('OCR engine is unavailable')
        with tempfile.TemporaryDirectory(prefix='ehr-ocr-') as folder:
            source = Path(folder)/'page.png'; image.save(source)
            run = subprocess.run([node, str(Path(__file__).with_name('document_ocr.cjs')), str(source)],
                                 capture_output=True, timeout=65, check=True)
            data = json.loads(run.stdout)
            words = data['words']
            recognized_text = data.get('text')
            engine_identity=data.get('engineIdentity')
    numeric = [w for w in words if any(c.isdigit() for c in w['text'])]
    confidence = round(sum(w['confidence'] for w in words)/len(words)) if words else 0
    return recognized_text if recognized_text is not None else positioned_rows(words), {'confidence': confidence,
        'engineIdentity':engine_identity,
        'lowConfidenceNumericTokens': sum(w['confidence'] < 70 for w in numeric),
        'quality': 'unclear' if confidence < 65 else 'needs-review' if any(w['confidence'] < 70 for w in numeric) else 'review-required'}

def read_image_page(image, remaining_retries):
    from services.ai.ocr import parse_and_extract_lab_document

    text, metadata = ocr_image(image)
    engine = metadata.get('engineIdentity') or {}
    retry_count = len(ALTERNATE_ROTATIONS)
    if (remaining_retries < retry_count or engine.get('implementation') != 'native-tesseract'
            or len(text) > 200000 or parse_and_extract_lab_document(text)['biomarkers']):
        return text, metadata, remaining_retries

    # Read each alternate orientation before choosing. Confidence alone cannot
    # establish which value is correct when two orientations produce results.
    candidates = {}
    remaining_retries -= retry_count
    for angle in ALTERNATE_ROTATIONS:
        try:
            with image.rotate(angle, expand=True, fillcolor='white') as rotated:
                candidate, reading = ocr_image(rotated, timeout=ROTATION_RETRY_TIMEOUT_SECONDS)
        except RuntimeError:
            return text, metadata, remaining_retries
        if len(candidate) > 200000:
            continue
        if parse_and_extract_lab_document(candidate)['biomarkers']:
            candidates.setdefault(candidate, (angle, reading))

    if len(candidates) == 1:
        candidate, (angle, reading) = next(iter(candidates.items()))
        if reading.get('quality') == 'review-required':
            return candidate, {**reading, 'rotationDegrees': angle}, remaining_retries
    if len(candidates) > 1:
        metadata = {**metadata, 'quality': 'needs-review', 'orientationAmbiguous': True}
    return text, metadata, remaining_retries

def read_saved_document(filename, cleared_source=None):
    """Runs in the bounded worker child, never in an HTTP request or a browser."""
    from PIL import Image, ImageOps
    import fitz
    from services.ai.ocr import parse_and_extract_lab_document
    from firebase_admin import firestore
    from services.upload_clearance import require_clean
    raw=require_clean(firestore.client(),filename) if cleared_source is None else cleared_source
    folder = Path(os.getenv('UPLOAD_FOLDER') or Path(__file__).resolve().parents[1]/'uploads').resolve()
    path = (folder/filename).resolve()
    if path.parent != folder or not path.is_file() or path.stat().st_size > 15*1024*1024:
        raise ValueError('Original document is unavailable')
    def source_hash():
        with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
    checksum=hashlib.sha256(raw).hexdigest()
    pages, chunks = [], []
    remaining_retries = ROTATION_RETRIES_PER_REPORT
    if path.suffix.lower() == '.pdf':
        with fitz.open(stream=raw,filetype='pdf') as document:
            if document.is_encrypted or not 0 < len(document) <= 20:
                raise ValueError('Unreadable or oversized PDF')
            for n, page in enumerate(document):
                words = page.get_text('words')
                text = positioned_rows([{'text':w[4], 'x':w[0], 'y':w[1], 'w':w[2]-w[0], 'h':w[3]-w[1]} for w in words])
                if len(text.replace(' ', '')) >= 30 and sum(token.isalpha() for token in text.split()) >= 3:
                    metadata = {'method':'pdf-text', 'confidence':None, 'quality':'review-required'}
                else:
                    import math
                    if not all(math.isfinite(v) and v>0 for v in (page.rect.width,page.rect.height)):raise ValueError('Invalid PDF page geometry')
                    scale = min(3, 2000/max(page.rect.width, page.rect.height))
                    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                    with Image.frombytes('RGB', (pix.width,pix.height), pix.samples) as image:
                        text, metadata, remaining_retries = read_image_page(image, remaining_retries)
                    del pix
                    metadata['method'] = 'scanned-pdf-ocr'
                chunks.append(f'--- Page {n+1} ---\n{text}')
                pages.append({'page':n+1, **metadata})
    else:
        from io import BytesIO
        with Image.open(BytesIO(raw)) as original:
            if original.width*original.height > 16_000_000:
                raise ValueError('Image is too large to process')
            original.draft('RGB',(2000,2000))
            image = ImageOps.exif_transpose(original).convert('RGB')
            scale = min(3000/max(image.size), max(1,1600/image.width))
            with image:
                resized = image.resize((max(1,round(image.width*scale)),max(1,round(image.height*scale))), Image.Resampling.LANCZOS)
                with resized:
                    text, metadata, _ = read_image_page(resized, remaining_retries)
            chunks.append('--- Page 1 ---\n'+text)
            pages.append({'page':1, 'method':'image-ocr', **metadata})
    text = '\n\n'.join(chunks)
    if len(text) > 200000:
        raise ValueError('Document text exceeds the processing limit')
    parsed = parse_and_extract_lab_document(text)
    from clinical_core.document_identity import source_identity
    identity={**source_identity(text),'sourceSha256':checksum}
    if source_hash()!=checksum:raise ValueError('Source changed during extraction')
    rows = [{key:row.get(key) for key in ('name','value','unit','referenceRange','status','sourceText')}
            | {'source':f"Page {row.get('sourcePage',1)}, line {row.get('sourceLine','unknown')}"}
            for row in parsed['biomarkers'][:300]]
    partial = (identity['multiplePatients'] or not rows or bool(parsed.get('unresolvedLines')) or len(parsed['biomarkers']) > 300
               or any(row.get('reviewIssues') for row in parsed['biomarkers'])
               or any(page.get('quality') in ('unclear','needs-review') for page in pages))
    return {'biomarkers':rows, 'processingState':'partially-extracted' if partial else 'extracted',
            'sourceIdentityReview':identity,
            'ocrProvenance':{'engine':'server-local-tesseract', 'parserVersion':parsed['parserVersion'],
                'sourceFilename':filename, 'pages':pages, 'warnings':parsed.get('warnings',[]),
                'unresolvedLines':parsed.get('unresolvedLines',[]),
                'reviewIssues':[{'index':i,'issues':row.get('reviewIssues',[])} for i,row in enumerate(parsed['biomarkers'][:300]) if row.get('reviewIssues')],
                'extractedAt':datetime.now(timezone.utc).isoformat(), 'verification':'pending-clinical-verification'}}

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
from services.ai.ocr import AGREEMENT_VERSION  # also places clinical_core on the import path

ROTATION_RETRIES_PER_REPORT = 6
ROTATION_RETRY_TIMEOUT_SECONDS = 8
ALTERNATE_ROTATIONS = (90, 180, 270)
# Extra Tesseract readings for rows still held back, in the order they are tried: (preparation, page layout).
# Layout 4 reads columns of rows and 11 sparse text, for skipped columns; thinned strokes help bold text, where
# decimal points vanish; an enlarged page helps small photos.
EXTRA_READINGS = (('enlarged', None), ('thin', None), ('plain', 4), ('thin', 4), ('plain', 11))
ENLARGED_WIDTH = 2600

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
    # Wake a local worker now. If the transaction is still committing, the woken worker polls
    # again within seconds and finds the job.
    from services.worker_wake import notify
    notify()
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

AUTOMATIC_REVIEWER = 'system:document-reader'

def automatic_verification(db, tx, report, result):
    """Check whether a read is ready for one-click verification by the doctor.

    Ready means both readers agreed and the patient name on the report matches the assigned record.
    Nothing is verified here: the doctor always verifies. Returns (summary, None); the second value
    is kept for callers. Performs reads only.
    """
    acceptance = result.get('automaticAcceptance') or {}
    summary = {'method': acceptance.get('method'), 'version': acceptance.get('version'),
               'heldBack': acceptance.get('heldBack') or [], 'acceptedCount': 0}
    def skipped(reason):
        return {'automaticVerification': {**summary, 'status': 'not-applied', 'reason': reason}}, None
    if db is None or not acceptance.get('eligible'):
        return skipped('Automatic reading could not confirm enough results; review the original.')
    if report.get('documentCategory', 'laboratory') != 'laboratory' or not report.get('patientId'):
        return skipped('Assign this report to a patient to enable automatic verification.')
    from clinical_core.document_identity import labels_match_patient
    from services.clinical_contract import canonical_patient_id
    try:
        _, patient = canonical_patient_id(db, report['patientId'], tx)
    except ClinicalError:
        return skipped('The assigned patient record could not be confirmed.')
    labels = acceptance.get('patientNameLabels') or []
    if not labels:
        return skipped('No patient name was found on the report.')
    if not labels_match_patient(labels, patient):
        return skipped('The patient name on the report does not match the assigned patient.')
    from services.lab_results import observations
    rows = observations(acceptance.get('rows') or [])
    if not rows:
        return skipped('No results were confirmed by both readings.')
    # Human in the loop: matching results are pre-filled and marked ready, but they enter the chart
    # only when a doctor checks them against the original and verifies them.
    return {'automaticVerification': {**summary, 'status': 'ready', 'acceptedCount': len(rows)}}, None

def publish_read(tx, ref, report, task, result, db=None):
    if not ref or not current_read(task, report):
        return False
    from services.lab_results import observations
    rows = observations(result['biomarkers'])
    state = result['processingState']
    automatic, _ = automatic_verification(db, tx, report, result)
    acceptance = result.get('automaticAcceptance') or {}
    if acceptance.get('method') == 'two-reading-agreement' and acceptance.get('rows'):
        # Offer the rows both engines agreed on for the doctor's review instead of a single engine's reading.
        rows = observations(acceptance['rows'])
    provenance = dict(result['ocrProvenance'])
    changes = {'biomarkers': rows, 'ocrProvenance': provenance,
               'sourceIdentityReview':result.get('sourceIdentityReview') or {'requiresSourceComparison':True},
               'processingState': state, 'processingMessage': None,
               'state': 'extracted' if rows else 'submitted',
               'observationVerificationState': 'unverified',
               'revision': (report.get('revision') or 0) + 1, **automatic}
    # The patient is notified when a doctor shares the results (services.lab_automatic).
    tx.update(ref, changes)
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
        # Unverified reports can be read again, for example after a reader update.
        if row.get('processingState', 'not-started') not in ('failed', 'not-started', 'partially-extracted', 'extracted'):
            raise ClinicalError('This report is already being read or has completed extraction', 409)
        generation = row.get('processingGeneration', 0) + 1
        from services.clinical_contract import canonical_patient_id
        from services.subscriptions import patient_clinic_id, require_writable, reserve_use
        _, patient = canonical_patient_id(db, row['patientId'], tx, allow_archived=True)
        clinic_id = patient_clinic_id(patient)
        if row.get('processingTaskId'):
            require_writable(db, clinic_id, tx)  # already counted: reading again is free
            count_read = lambda: None
        else:
            count_read = reserve_use(db, tx, clinic_id, 'labReads')
        key = create_read_job(tx, db, row, report_id, generation)
        count_read()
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

def ocr_image(image, *, timeout=60, layout=None):
    """`layout`: Tesseract page segmentation mode (None = automatic; 4 = columns of rows; 11 = sparse text)."""
    recognized_text = None
    if layout not in (None, 4, 6, 11):
        raise ValueError('Unsupported OCR layout mode')
    engine_identity=None
    command = os.getenv('TESSERACT_CMD') or shutil.which('tesseract')
    if command:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = command
        data = pytesseract.image_to_data(image, config=f'--psm {layout or 3} -c preserve_interword_spaces=1',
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
                                 capture_output=True, timeout=timeout + 5, check=True,
                                 env={**os.environ, 'OCR_PSM': str(layout or '')})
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

def preprocess_for_ocr(image):
    """Even out lighting and straighten small tilts before the primary OCR pass."""
    import numpy as np
    from PIL import Image, ImageFilter
    gray = image.convert('L')
    # Background estimate on a reduced copy: a max filter removes dark text,
    # blurring smooths it, and dividing by it removes shadows and gradients.
    factor = max(1, round(max(gray.size) / 800))
    small = gray.reduce(factor) if factor > 1 else gray
    background = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6)).resize(gray.size, Image.Resampling.BILINEAR)
    pixels = np.asarray(gray, dtype='float32')
    normalized = np.clip(pixels / np.maximum(np.asarray(background, dtype='float32'), 1) * 255, 0, 255).astype('uint8')
    result = Image.fromarray(normalized)
    ink = (np.asarray(result.reduce(2) if min(result.size) > 400 else result) < 160)
    angle = skew_angle(ink)
    if abs(angle) >= 0.2:
        result = result.rotate(angle, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)
    if result.width < 2000:
        scale = 2000 / result.width
        result = result.resize((2000, max(1, round(result.height * scale))), Image.Resampling.LANCZOS)
    # Crisp edges keep decimal points apart from their digits.
    return result.filter(ImageFilter.UnsharpMask(radius=2, percent=250, threshold=2)).convert('RGB')

def enlarge(image):
    """A larger copy of a small page, before preparation."""
    from PIL import Image
    scale = ENLARGED_WIDTH / image.width
    return image.resize((ENLARGED_WIDTH, max(1, round(image.height * scale))), Image.Resampling.BICUBIC) if scale > 1.05 else image.copy()

def thin_strokes(image):
    """Thin dark strokes by one pixel (3x3 maximum filter) so bold digits and decimal points separate."""
    from PIL import ImageFilter
    with image.convert('L') as gray:
        return gray.filter(ImageFilter.MaxFilter(3)).convert('RGB')

def skew_angle(ink):
    """Small-angle deskew by maximizing the row projection variance of ink pixels."""
    import numpy as np
    from PIL import Image
    if not ink.any():
        return 0.0
    mask = Image.fromarray((ink * 255).astype('uint8'))
    best, best_score = 0.0, -1.0
    for step in range(-20, 21):
        angle = step * 0.2
        rows = np.asarray(mask.rotate(angle, resample=Image.Resampling.NEAREST), dtype='float32').sum(axis=1)
        score = float(rows.var())
        if score > best_score:
            best, best_score = angle, score
    return best

_SECOND_ENGINE = None

def second_engine():
    """The RapidOCR engine (PaddleOCR models, bundled and offline), started once."""
    global _SECOND_ENGINE
    try:
        if _SECOND_ENGINE is None:
            import logging
            from rapidocr import RapidOCR
            logging.getLogger('RapidOCR').setLevel(logging.WARNING)
            _SECOND_ENGINE = RapidOCR()
    except Exception as error:
        raise RuntimeError('Second OCR engine is unavailable') from error
    return _SECOND_ENGINE

def find_lines(image):
    """Corner boxes of the text lines on a page; nothing is read."""
    import numpy as np
    result = second_engine()(np.asarray(image.convert('RGB')), use_det=True, use_cls=False, use_rec=False)
    return list(result.boxes) if getattr(result, 'boxes', None) is not None else []

def read_line(image):
    """(text, score) of one cut-out line, read as it lies. Used only to tell which way up a page is."""
    import numpy as np
    result = second_engine()(np.asarray(image.convert('RGB')), use_det=False, use_cls=False, use_rec=True)
    texts, scores = result.txts or [], result.scores or []
    return (texts[0] or '', float(scores[0])) if texts and scores else ('', 0.0)

def upright_page(image):
    """(page, details): a photographed sheet cut out, flattened and turned the right way up. Unsure steps change nothing."""
    from services.document_imaging import flatten_page, page_turn, text_boxes
    details, page = {}, image
    try:
        boxes = text_boxes(image, find_lines)
        angle = page_turn(image, boxes, read_line)
        page, flattened = flatten_page(image, boxes)
        if flattened:
            details['pageFlattened'] = True
        if angle:
            turned = page.rotate(angle, expand=True, fillcolor='white')
            if page is not image:
                page.close()
            page = turned
            details['turnedDegrees'] = angle
    except Exception as error:  # geometry is an aid; the page is still read as it came
        import logging
        logging.getLogger('operations').warning('page_geometry_skipped exception_type=%s', type(error).__name__)
    return page, details

def reading_size(image):
    """Enlarge small photos and reduce very large ones before reading."""
    from PIL import Image
    scale = min(3000 / max(image.size), max(1, 1600 / image.width))
    if abs(scale - 1) < .01:
        return image
    return image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.Resampling.LANCZOS)

def page_scale(page):
    """Zoom for drawing a scanned PDF page: the resolution of its picture, within limits."""
    longest = max(page.rect.width, page.rect.height)
    low, high = min(3, 2000 / longest), 3000 / longest
    try:
        pictures = [page.get_image_rects(item[0]) for item in page.get_images(full=True)]
        native = [item[2] / rects[0].width for item, rects in zip(page.get_images(full=True), pictures)
                  if rects and rects[0].width > .6 * page.rect.width and rects[0].height > .6 * page.rect.height]
    except (RuntimeError, ValueError, IndexError, ZeroDivisionError):
        native = []
    return min(high, max([low, *native]))

def second_reading(image):
    """Independent OCR engine (PaddleOCR models via RapidOCR, bundled and offline)."""
    import numpy as np
    # The engine remembers the switches of its last call, so every call names all three.
    result = second_engine()(np.asarray(image.convert('RGB')), use_det=True, use_cls=True, use_rec=True)
    words = []
    for box, token, score in zip(result.boxes if result.boxes is not None else [], result.txts or [], result.scores or []):
        token = (token or '').strip()
        if not token:
            continue
        xs, ys = box[:, 0], box[:, 1]
        left, right = (box[0] + box[3]) / 2, (box[1] + box[2]) / 2
        words.append({'text': token, 'x': float(xs.min()), 'y': float(ys.min()), 'w': float(xs.max() - xs.min()),
                      'h': float(np.linalg.norm(box[3] - box[0])), 'confidence': float(score) * 100,
                      'left': (float(left[0]), float(left[1])),
                      'slope': float((right[1] - left[1]) / max(1.0, right[0] - left[0]))})
    slopes = sorted(w['slope'] for w in words if w['w'] > 4 * w['h'])
    slope = slopes[len(slopes) // 2] if slopes else 0.0
    for word in words:
        word['center'] = word['left'][1] - slope * word['left'][0]
    import importlib.metadata
    try:
        version = importlib.metadata.version('rapidocr')
    except importlib.metadata.PackageNotFoundError:
        version = None
    return positioned_rows(words), {'engineIdentity': {'implementation': 'rapidocr', 'version': version}}

def read_image_page(image, remaining_retries):
    from services.ai.ocr import parse_and_extract_lab_document

    prepared = preprocess_for_ocr(image)
    text, metadata = ocr_image(prepared)
    engine = metadata.get('engineIdentity') or {}
    retry_count = len(ALTERNATE_ROTATIONS)
    if (remaining_retries < retry_count or engine.get('implementation') not in ('native-tesseract', 'tesseract.js')
            or len(text) > 200000 or parse_and_extract_lab_document(text)['biomarkers']):
        return text, metadata, remaining_retries

    # Read each alternate orientation before choosing. Confidence alone cannot
    # establish which value is correct when two orientations produce results.
    candidates = {}
    remaining_retries -= retry_count
    for angle in ALTERNATE_ROTATIONS:
        try:
            with prepared.rotate(angle, expand=True, fillcolor='white') as rotated:
                candidate, reading = ocr_image(rotated, timeout=ROTATION_RETRY_TIMEOUT_SECONDS)
        except (RuntimeError, subprocess.SubprocessError):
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

def read_both_engines(image, page_number, remaining_retries):
    """Readings of one image page by two different OCR engines, then row agreement."""
    from services.ai.ocr import parse_and_extract_lab_document, accept_readings
    text, metadata, remaining_retries = read_image_page(image, remaining_retries)
    marker = f'--- Page {page_number} ---\n'
    angle = metadata.get('rotationDegrees')
    oriented = image.rotate(angle, expand=True, fillcolor='white') if angle else image
    try:
        second_text, second_meta = second_reading(oriented)
    except RuntimeError:
        return text, {**metadata, 'secondReading': 'unavailable'}, remaining_retries, None, None
    finally:
        if oriented is not image:
            oriented.close()
    if len(second_text) > 200000:
        return text, {**metadata, 'secondReading': 'unavailable'}, remaining_retries, None, None
    readings = [parse_and_extract_lab_document(marker + text), parse_and_extract_lab_document(marker + second_text)]
    engines = ['tesseract', 'rapidocr']
    def settled(rows):
        return {(row.get('sourcePage', row.get('page', 1)), row['name']) for row in rows}
    accepted, held = accept_readings(readings, engines)
    # Rows still held back get more Tesseract readings, one at a time, only while one could settle something: the
    # engines disagree, or RapidOCR found a row that Tesseract missed. (A row only Tesseract found still needs
    # RapidOCR.) These readings only add: rows confirmed above stay confirmed, every added row needs both engines to
    # agree, and a reading that finds a different value keeps its row held back.
    rapid_rows = {(row.get('sourcePage', 1), row['name']) for row in readings[1]['biomarkers']}
    def unsettled():
        return any(row['reason'].startswith('The readings disagree') or (row.get('page', 1), row['name']) in rapid_rows for row in held)
    prepared = {}
    try:
        for preparation, layout in EXTRA_READINGS:
            if not unsettled():
                break
            if not prepared:
                prepared['page'] = image.rotate(angle, expand=True, fillcolor='white') if angle else image.copy()
                prepared['plain'] = preprocess_for_ocr(prepared['page'])
            if preparation == 'enlarged' and 'enlarged' not in prepared:
                with enlarge(prepared['page']) as larger:
                    prepared['enlarged'] = preprocess_for_ocr(larger)
            if preparation == 'thin' and 'thin' not in prepared:
                prepared['thin'] = thin_strokes(prepared['plain'])
            try:
                extra_text, _ = ocr_image(prepared[preparation], timeout=ROTATION_RETRY_TIMEOUT_SECONDS * 2, layout=layout)
            except (RuntimeError, subprocess.SubprocessError, ValueError):
                continue
            if len(extra_text) > 200000:
                continue
            readings.append(parse_and_extract_lab_document(marker + extra_text)); engines.append('tesseract')
            more, more_held = accept_readings(readings, engines)
            confirmed = settled(accepted)
            accepted = accepted + [row for row in more if (row.get('sourcePage', 1), row['name']) not in confirmed]
            confirmed = settled(accepted)
            held = [row for row in more_held if (row.get('page', 1), row['name']) not in confirmed]
    finally:
        for picture in prepared.values():
            picture.close()
    return text, {**metadata, 'secondReading': second_meta['engineIdentity']}, remaining_retries, (accepted, held), second_text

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
    pages, chunks, second_chunks, second_pages = [], [], [], []
    accepted, held, automatic = [], [], True
    remaining_retries = ROTATION_RETRIES_PER_REPORT
    def collect(agreement):
        nonlocal automatic
        if agreement is None:
            automatic = False
        else:
            accepted.extend(agreement[0]); held.extend(agreement[1])
    if path.suffix.lower() == '.pdf':
        with fitz.open(stream=raw,filetype='pdf') as document:
            if document.is_encrypted or not 0 < len(document) <= 20:
                raise ValueError('Unreadable or oversized PDF')
            for n, page in enumerate(document):
                words = page.get_text('words')
                text = positioned_rows([{'text':w[4], 'x':w[0], 'y':w[1], 'w':w[2]-w[0], 'h':w[3]-w[1]} for w in words])
                if len(text.replace(' ', '')) >= 30 and sum(token.isalpha() for token in text.split()) >= 3:
                    metadata = {'method':'pdf-text', 'confidence':None, 'quality':'review-required'}
                    from services.ai.ocr import accept_single_reading
                    collect(accept_single_reading(parse_and_extract_lab_document(f'--- Page {n+1} ---\n{text}')) if len(text) <= 200000 else None)
                    second_pages.append(f'--- Page {n+1} ---\n{text}')
                else:
                    import math
                    if not all(math.isfinite(v) and v>0 for v in (page.rect.width,page.rect.height)):raise ValueError('Invalid PDF page geometry')
                    scale = page_scale(page)
                    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                    with Image.frombytes('RGB', (pix.width,pix.height), pix.samples) as image:
                        upright, geometry = upright_page(image)
                        with upright:
                            text, metadata, remaining_retries, agreement, second_text = read_both_engines(upright, n+1, remaining_retries)
                    metadata = {**metadata, **geometry}
                    collect(agreement)
                    if second_text: second_chunks.append(second_text)
                    second_pages.append(f'--- Page {n+1} ---\n{second_text or text}')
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
            with image:
                upright, geometry = upright_page(image)
                with reading_size(upright) as resized:
                    text, metadata, _, agreement, second_text = read_both_engines(resized, 1, remaining_retries)
            metadata = {**metadata, **geometry}
            collect(agreement)
            if second_text: second_chunks.append(second_text)
            second_pages.append('--- Page 1 ---\n'+(second_text or text))
            chunks.append('--- Page 1 ---\n'+text)
            pages.append({'page':1, 'method':'image-ocr', **metadata})
    text = '\n\n'.join(chunks)
    if len(text) > 200000:
        raise ValueError('Document text exceeds the processing limit')
    parsed = parse_and_extract_lab_document(text)
    from clinical_core.document_identity import source_identity
    # The second reading of each page (a text page is exact, so it stands for both).
    identity={**source_identity(text, '\n\n'.join(second_pages)),'sourceSha256':checksum}
    if source_hash()!=checksum:raise ValueError('Source changed during extraction')
    rows = [{key:row.get(key) for key in ('name','value','unit','referenceRange','status','sourceText')}
            | {'source':f"Page {row.get('sourcePage',1)}, line {row.get('sourceLine','unknown')}"}
            for row in parsed['biomarkers'][:300]]
    partial = (identity['multiplePatients'] or not rows or bool(parsed.get('unresolvedLines')) or len(parsed['biomarkers']) > 300
               or any(row.get('reviewIssues') for row in parsed['biomarkers'])
               or any(page.get('quality') in ('unclear','needs-review') for page in pages))
    def stored(row):
        return ({key:row.get(key) for key in ('name','value','unit','referenceRange','status','sourceText')}
                | {'source':f"Page {row.get('sourcePage',1)}, line {row.get('sourceLine','unknown')}"})
    from clinical_core.document_identity import patient_name_labels
    automatic_rows = [stored(row) | {'method': 'two-reading-agreement'} for row in accepted]
    # Transient: used once by publish_read to match the assigned patient, never stored.
    acceptance = {'eligible': automatic and bool(automatic_rows) and len(automatic_rows) <= 300 and not identity['multiplePatients'],
                  'rows': automatic_rows[:300], 'heldBack': held[:100],
                  'patientNameLabels': sorted(set(patient_name_labels(text)) | set(patient_name_labels('\n'.join(second_chunks)))),
                  'method': 'two-reading-agreement', 'version': AGREEMENT_VERSION}
    return {'biomarkers':rows, 'processingState':'partially-extracted' if partial else 'extracted',
            'automaticAcceptance': acceptance,
            'sourceIdentityReview':identity,
            'ocrProvenance':{'engine':'server-local-tesseract', 'parserVersion':parsed['parserVersion'],
                'sourceFilename':filename, 'pages':pages, 'warnings':parsed.get('warnings',[]),
                'unresolvedLines':parsed.get('unresolvedLines',[]),
                'reviewIssues':[{'index':i,'issues':row.get('reviewIssues',[])} for i,row in enumerate(parsed['biomarkers'][:300]) if row.get('reviewIssues')],
                'extractedAt':datetime.now(timezone.utc).isoformat(), 'verification':'pending-clinical-verification'}}

from services.operations import bounded_rows
import logging
from flask import Blueprint, jsonify, request, send_file
from io import BytesIO
from firebase_admin import firestore
import datetime
import hashlib
import json
from utils.auth import requires_auth, requires_role, patient_ids_for, STAFF_ROLES
from utils.audit import log_action
from utils.validators import validate_schema
from services.clinical_contract import ClinicalError, clinical_errors
from routes.pdf_generator import generate_prescription_pdf
from services.clinic_registration import require_patient_clinic, require_patient_reference, scoped_patient_rows

orders_bp = Blueprint('orders', __name__)

@orders_bp.route('', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES + ['Patient'])
@clinical_errors
def get_orders():
    """Fetch all clinical orders."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        db = firestore.client()
        patient_filter = request.args.get('patientId')
        if patient_filter:
            from utils.auth import patient_access_error
            denied = patient_access_error(patient_filter)
            if denied: return denied
        from services.worklist_pages import paged, worklist
        if paged(request.args):
            result = worklist(db, user, 'orders', request.args, patient_filter)
            log_action(uid, user.get('email'), role, 'READ_ORDERS', 'orders')
            return jsonify(result), 200
        if patient_filter: raise ClinicalError('Use cursor paging with a patient order filter')
        orders_ref = db.collection('orders')

        if role == 'Patient':
            # Collect all patient IDs that could be associated with this user:
            # 1. Their Firebase auth uid
            # 2. Their Firestore patients doc ID (if different from uid)
            patient_ids = patient_ids_for(user)

            # Fetch orders for all known patient IDs
            orders = []
            seen_ids = set()
            for pid in patient_ids:
                pid_docs = bounded_rows(orders_ref.where('patientId', '==', pid))
                for doc in pid_docs:
                    if doc.id not in seen_ids:
                        seen_ids.add(doc.id)
                        order_data = doc.to_dict()
                        order_data['id'] = doc.id
                        orders.append(order_data)

        elif role == 'Doctor':
            # Doctors see orders assigned to them PLUS all unassigned/pending clinic orders
            docs_assigned = list(bounded_rows(orders_ref.where('doctorId', '==', uid)))
            # Legacy missing fields are normalized by normalize_order_assignments.py.
            # Each query uses the doctor's assignment index, never clinic history.
            docs_unassigned = [doc for value in (None, '', 'unknown', 'None')
                               for doc in bounded_rows(orders_ref.where('doctorId', '==', value))]
            seen_ids = set()
            orders = []
            for doc in docs_assigned + docs_unassigned:
                if doc.id not in seen_ids:
                    seen_ids.add(doc.id)
                    order_data = doc.to_dict()
                    order_data['id'] = doc.id
                    orders.append(order_data)
        else:
            docs = bounded_rows(orders_ref)
            orders = []
            for doc in docs:
                order_data = doc.to_dict()
                order_data['id'] = doc.id
                orders.append(order_data)

        log_action(uid, user.get('email'), role, 'READ_ORDERS', 'orders')

        _, visible = scoped_patient_rows(db, user)
        from services.clinician_names import fill_missing_clinician_names
        allowed = [{key: value for key, value in row.items() if key != 'commandFingerprint'} for row in orders if visible(row)]
        for row in allowed:
            if hasattr(row.get('created_at'), 'isoformat'):
                row['createdAt'] = row['created_at'].isoformat()
        return jsonify(fill_missing_clinician_names(db, allowed)), 200
    except ClinicalError:
        raise
    except Exception:

        logging.getLogger('operations').error('operation_failed')
        return jsonify(status='error', message='Orders could not be loaded. Please retry.'), 503

from services.clinical_contract import (ClinicalError, clinical_errors, canonical_patient_id, object_payload, text, atomic, read, CLINIC_TZ)
from services.lab_results import submit_result

def order_view(row, order_id):
    return {**{key: value for key, value in row.items() if key not in ('commandFingerprint', 'created_at', 'updated_at')}, 'id': order_id}

@orders_bp.route('/<order_id>', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES + ['Patient'])
@clinical_errors
def get_order(order_id):
    from services.clinical_contract import document_id
    document_id(order_id, 'orderId')
    row = firestore.client().collection('orders').document(order_id).get()
    if not row.exists: raise ClinicalError('Order not found', 404)
    data = row.to_dict(); user = request.user
    require_patient_reference(firestore.client(), user, data.get('patientId'))
    if user['role'] == 'Patient' and data.get('patientId') not in patient_ids_for(user): raise ClinicalError('Access denied', 403)
    if user['role'] == 'Doctor' and data.get('doctorId') not in (None, '', 'unknown', 'None', user['uid']): raise ClinicalError('Access denied', 403)
    log_action(user['uid'], None, user['role'], 'READ_ORDER', 'orders/'+order_id)
    return jsonify(status='success', order={**order_view(data, row.id), 'revision':data.get('revision') or 0}), 200

@orders_bp.route('', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def create_order():
    data = object_payload(request.get_json(silent=True), {'patientId', 'patient', 'consultationId', 'type', 'details', 'priority', 'status', 'medications', 'idempotencyKey'})
    if str(data.get('type', '')).strip().lower() in ('prescription', 'medication') or data.get('medications'):
        raise ClinicalError('Prescriptions are issued by the signed encounter completion command')
    kind = text(data.get('type'), 'Order type', True).lower()
    kind = {'laboratory request': 'Laboratory Request', 'laboratory': 'Laboratory Request', 'lab': 'Laboratory Request',
            'lab test': 'Laboratory Request', 'imaging': 'Imaging', 'radiology': 'Imaging', 'imaging request': 'Imaging',
            'referral': 'Referral', 'specialist referral': 'Referral'}.get(kind)
    if not kind:
        raise ClinicalError('Choose a laboratory request, imaging request, or referral')
    priority = data.get('priority', 'Routine')
    if priority not in ('Routine', 'Urgent', 'STAT'):
        raise ClinicalError('Choose Routine, Urgent, or STAT priority')
    key = data.get('idempotencyKey')
    if key is not None and (not isinstance(key, str) or not 8 <= len(key) <= 160):
        raise ClinicalError('Invalid order request key')
    command = {'patientId': text(data.get('patientId'), 'patientId', True), 'type': kind, 'priority': priority,
               'details': text(data.get('details', ''), 'Order details', True),
               'consultationId': text(data.get('consultationId', ''), 'consultationId')}
    if '/' in command['consultationId']:
        raise ClinicalError('Invalid consultationId')
    fingerprint = hashlib.sha256(json.dumps(command, sort_keys=True).encode()).hexdigest()
    db = firestore.client()
    order_id = hashlib.sha256((request.user['uid'] + ':' + key).encode()).hexdigest() if key else None
    ref = db.collection('orders').document(order_id) if order_id else db.collection('orders').document()
    def create(tx):
        existing = read(ref, tx)
        if existing.exists:
            row = existing.to_dict()
            require_patient_reference(db, request.user, row.get('patientId'), tx)
            if row.get('commandFingerprint') != fingerprint:
                raise ClinicalError('This request key was already used for different order details', 409)
            return row
        pid, patient = canonical_patient_id(db, command['patientId'], tx)
        require_patient_clinic(db, request.user, patient, tx)
        if command['consultationId']:
            snap = read(db.collection('consultations').document(command['consultationId']), tx)
            if not snap.exists or snap.to_dict().get('patientId') != pid:
                raise ClinicalError('Order encounter does not belong to this patient')
        name = patient.get('name') or ' '.join(patient.get(part) or '' for part in ('f_name', 'm_name', 'l_name')).strip()
        row = {**command, 'patientId': pid, 'patient': name, 'doctorId': request.user['uid'],
               'status': 'pending', 'revision': 1, 'schemaVersion': 2, 'commandFingerprint': fingerprint,
               'date': datetime.datetime.now(CLINIC_TZ).date().isoformat(), 'created_at': firestore.SERVER_TIMESTAMP}
        tx.create(ref, row)
        from services.workflow_notifications import prepare as order_notice, write_plan
        write_plan(db, tx, order_notice('order', row, ref.id, 1, 'issued', request.user['uid']))
        return row
    row = atomic(db, create)
    return jsonify(status='success', order=order_view(row, ref.id)), 201

@orders_bp.route('/<order_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def update_order(order_id):
    data = object_payload(request.get_json(silent=True), {'status', 'expectedRevision'})
    if data.get('status') not in ('cancelled', 'processing'):
        raise ClinicalError('Submit and verify laboratory results through the result workflow')
    expected = data.get('expectedRevision')
    if type(expected) is not int or expected < 0:
        raise ClinicalError('Refresh this order and send its expectedRevision')
    db = firestore.client()
    ref = db.collection('orders').document(order_id)
    def update(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Order not found', 404)
        row = snap.to_dict()
        require_patient_reference(db, request.user, row.get('patientId'), tx)
        if request.user['role'] == 'Doctor' and row.get('doctorId') not in (None, '', 'unknown', 'None', request.user['uid']):
            raise ClinicalError('This order belongs to another doctor', 403)
        if str(row.get('type', '')).strip().lower() in ('prescription', 'medication'):
            raise ClinicalError('Review issued medication changes in the patient chart', 409)
        revision = row.get('revision') if row.get('revision') is not None else 0
        if revision != expected:
            raise ClinicalError('This order changed. Reload orders before updating it.', 409)
        if str(row.get('status', '')).strip().lower() not in ('pending', 'processing') or row.get('resultId') or row.get('resultUrl'):
            raise ClinicalError('This request cannot change status here. Reload orders to review its latest state.', 409)
        changes = {'status': data['status'], 'revision': expected + 1, 'updated_at': firestore.SERVER_TIMESTAMP}
        tx.update(ref, changes)
        if data['status'] == 'cancelled':
            from services.workflow_notifications import prepare as order_notice, write_plan
            write_plan(db, tx, order_notice('order', row, ref.id, expected + 1, 'cancelled', request.user['uid']))
        return {**row, **changes}
    row = atomic(db, update)
    return jsonify(status='success', order=order_view(row, ref.id)), 200

@orders_bp.route('/<order_id>/results', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Administrator', 'Patient'])
@clinical_errors
def result(order_id):
    row = submit_result(firestore.client(), request.user, request.get_json(silent=True), order_id)
    if request.user['role'] == 'Patient':
        from services.lab_results import patient_lab_view
        row = patient_lab_view(row, row['id'])
    return jsonify(status='success', lab=row), 201

@orders_bp.route('/<order_id>/document', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Administrator'])
@clinical_errors
def generate_document(order_id):
    from services.documents import generate_document_job
    return jsonify(status='success', document=generate_document_job(firestore.client(), request.user, order_id)), 200


@orders_bp.get('/<order_id>/prescription-preview.pdf')
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def prescription_preview(order_id):
    db = firestore.client()
    order = db.collection('orders').document(order_id).get().to_dict()
    if not order or order.get('type') != 'Prescription':
        raise ClinicalError('Prescription not found', 404)
    require_patient_reference(db, request.user, order.get('patientId'))
    uid = request.user['uid']
    if order.get('doctorId') != uid:
        raise ClinicalError('Only the signing doctor can open this preview', 403)
    job = db.collection('document_jobs').document(order_id).get().to_dict() or {}
    prescription = job.get('prescription') or {}
    if (job.get('doctorId') != uid or not order.get('patientId') or job.get('patientId') != order['patientId']
            or not order.get('consultationId') or prescription.get('consultationId') != order['consultationId']):
        raise ClinicalError('The signed prescription details are unavailable', 404)
    doctor = dict(job.get('doctor') or {})
    signature = request.account_profile.get('signatureUrl')
    if isinstance(signature, str) and signature.startswith('data:image/'):
        doctor['signatureUrl'] = signature
    output = BytesIO()
    generate_prescription_pdf(prescription, job.get('clinic') or {}, doctor, {**(job.get('patient') or {}), 'name': (job.get('patient') or {}).get('name') or order.get('patient')},
                              preview_output=output)
    log_action(uid, None, 'Doctor', 'READ_PRESCRIPTION_PREVIEW', 'orders/' + order_id)
    output.seek(0)
    return send_file(output, mimetype='application/pdf', download_name='prescription-preview.pdf', max_age=0)


@orders_bp.get('/<order_id>/lab-request.pdf')
@requires_auth
@requires_role(STAFF_ROLES + ['Patient'])
@clinical_errors
def lab_request_pdf(order_id):
    """Printable Laboratory Request for a signed lab order (and the visit's other tests)."""
    from services.clinical_contract import document_id
    from services.lab_request_pdf import render
    document_id(order_id, 'orderId')
    db = firestore.client()
    snap = db.collection('orders').document(order_id).get()
    if not snap.exists: raise ClinicalError('Laboratory request not found', 404)
    order = snap.to_dict(); user = request.user
    if order.get('type') not in ('Laboratory Request', 'Imaging'): raise ClinicalError('Laboratory request not found', 404)
    require_patient_reference(db, user, order.get('patientId'))
    if user['role'] == 'Patient' and order.get('patientId') not in patient_ids_for(user): raise ClinicalError('Access denied', 403)
    if user['role'] == 'Doctor' and order.get('doctorId') not in (None, '', 'unknown', 'None', user['uid']): raise ClinicalError('Access denied', 403)
    output = render(db, order)
    log_action(user['uid'], None, user['role'], 'READ_LAB_REQUEST', 'orders/' + order_id)
    name = 'imaging-request.pdf' if order.get('type') == 'Imaging' else 'laboratory-request.pdf'
    return send_file(output, mimetype='application/pdf', download_name=name, max_age=0)


@orders_bp.post('/prescription-draft.pdf')
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def prescription_draft_preview():
    """Unsigned preview in the same layout as the signed prescription PDF. Nothing is stored."""
    from services.lab_request_pdf import clinic_for
    from services.clinical_contract import patient_view
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise ClinicalError('The request must be a JSON object.')
    patient_id = data.get('patientId')
    medications = data.get('medications')
    if not isinstance(patient_id, str) or not patient_id or not isinstance(medications, list) or not medications or len(medications) > 50:
        raise ClinicalError('Add at least one medicine to preview the prescription', 400)
    db = firestore.client()
    require_patient_reference(db, request.user, patient_id)
    snapshot = db.collection('patients').document(patient_id).get().to_dict() or {}
    view = patient_view(snapshot, patient_id) if snapshot else {}
    patient = {'name': view.get('name') or ' '.join(str(snapshot.get(key) or '').strip() for key in ('firstName', 'lastName')).strip() or None,
               'age': view.get('age'), 'gender': view.get('gender') or snapshot.get('sex'), 'mrn': view.get('mrn')}
    fields = ('name', 'genericName', 'dosage', 'frequency', 'duration', 'quantity', 'sig', 'instructions')
    meds = [{key: item.get(key) for key in fields if item.get(key) not in (None, '')} for item in medications if isinstance(item, dict)]
    profile = dict(request.account_profile or {})
    doctor = {key: profile.get(key, '') for key in ('name', 'credentials', 'specialty', 'prcNumber', 'ptrNumber', 'license')}  # unsigned: no signature
    output = BytesIO()
    try:
        generate_prescription_pdf({'medications': meds, 'date': datetime.datetime.now(CLINIC_TZ).date().isoformat()},
                                  clinic_for(db, profile), doctor, patient, preview_output=output)
    except ClinicalError:
        raise
    except Exception:
        raise ClinicalError('The prescription preview could not be prepared. Try again.', 503)
    output.seek(0)
    return send_file(output, mimetype='application/pdf', download_name='prescription-draft.pdf', max_age=0)

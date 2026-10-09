from services.operations import bounded_rows
import logging
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role, patient_ids_for, STAFF_ROLES
from utils.audit import log_action
from utils.validators import validate_schema
from routes.pdf_generator import generate_prescription_pdf

orders_bp = Blueprint('orders', __name__)

@orders_bp.route('', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES + ['Patient'])
def get_orders():
    """Fetch all clinical orders."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        db = firestore.client()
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
            docs_all = list(bounded_rows(orders_ref))
            docs_unassigned = [d for d in docs_all if not d.to_dict().get('doctorId') or d.to_dict().get('doctorId') in ['unknown', 'None', '']]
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

        return jsonify(orders), 200
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": str(e)}), 500

from services.clinical_contract import (ClinicalError, clinical_errors, canonical_patient_id, object_payload, text, atomic, read)
from services.lab_results import submit_result

@orders_bp.route('', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
@clinical_errors
def create_order():
    data = object_payload(request.get_json(silent=True), {'patientId', 'patient', 'consultationId', 'type', 'details', 'priority', 'status', 'medications'})
    if str(data.get('type', '')).strip().lower() in ('prescription', 'medication') or data.get('medications'):
        raise ClinicalError('Prescriptions are issued by the signed encounter completion command')
    db = firestore.client()
    pid, patient = canonical_patient_id(db, data.get('patientId'))
    if data.get('consultationId'):
        snap = db.collection('consultations').document(data['consultationId']).get()
        if not snap.exists or snap.to_dict().get('patientId') != pid:
            raise ClinicalError('Order encounter does not belong to this patient')
    ref = db.collection('orders').document()
    row = {**data, 'patientId': pid, 'patient': patient.get('name'), 'doctorId': request.user['uid'],
           'details': text(data.get('details', ''), 'Order details', True), 'status': 'pending', 'schemaVersion': 2,
           'created_at': firestore.SERVER_TIMESTAMP}
    atomic(db, lambda tx: tx.create(ref, row))
    return jsonify(status='success', order={**{k: v for k, v in row.items() if k != 'created_at'}, 'id': ref.id}), 201

@orders_bp.route('/<order_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
@clinical_errors
def update_order(order_id):
    data = object_payload(request.get_json(silent=True), {'status'})
    if data.get('status') not in ('cancelled', 'processing'):
        raise ClinicalError('Submit and verify laboratory results through the result workflow')
    db = firestore.client()
    ref = db.collection('orders').document(order_id)
    def update(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Order not found', 404)
        row = snap.to_dict()
        if row.get('status') in ('completed', 'cancelled'):
            raise ClinicalError('Order is closed', 409)
        tx.update(ref, {**data, 'updated_at': firestore.SERVER_TIMESTAMP})
    atomic(db, update)
    return jsonify(status='success'), 200

@orders_bp.route('/<order_id>/results', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator', 'Patient'])
@clinical_errors
def result(order_id):
    row = submit_result(firestore.client(), request.user, request.get_json(silent=True), order_id)
    return jsonify(status='success', lab=row), 201

@orders_bp.route('/<order_id>/document', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Administrator'])
@clinical_errors
def generate_document(order_id):
    from services.documents import generate_document_job
    return jsonify(status='success', document=generate_document_job(firestore.client(), request.user, order_id)), 200

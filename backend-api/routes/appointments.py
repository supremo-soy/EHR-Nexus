from services.operations import bounded_rows
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role, patient_ids_for, patient_access_error
from utils.audit import log_action
from utils.validators import validate_schema, whitelist_fields

appointments_bp = Blueprint('appointments', __name__)
db = firestore.client()

@appointments_bp.route('/', methods=['GET'])
@requires_auth
def get_appointments():
    """Retrieve appointments for a doctor or patient."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        date_filter = request.args.get('date')
        
        appointments_ref = db.collection('appointments')

        if role == 'Patient':
            docs = []
            for patient_id in patient_ids_for(user):
                docs.extend(bounded_rows(appointments_ref.where('patientId', '==', patient_id)))
        elif role == 'Doctor':
            # Doctors see their assigned appointments + unassigned clinic appointments
            docs_assigned = list(bounded_rows(appointments_ref.where('doctorId', '==', uid)))
            docs_all = list(bounded_rows(appointments_ref))
            docs_unassigned = [d for d in docs_all if not d.to_dict().get('doctorId') or d.to_dict().get('doctorId') in ['unknown', 'None', '']]
            seen_ids = set()
            docs = []
            for d in docs_assigned + docs_unassigned:
                if d.id not in seen_ids:
                    seen_ids.add(d.id)
                    docs.append(d)
        else:
            docs = list(bounded_rows(appointments_ref))

        if date_filter:
            docs = [d for d in docs if d.to_dict().get('date') == date_filter]
            
        appointments = []
        for doc in docs:
            app_data = doc.to_dict()
            app_data['id'] = doc.id
            appointments.append(app_data)
            
        log_action(uid, user.get('email'), role, 'READ_APPOINTMENTS', 'appointments')
            
        return jsonify(appointments), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

from services.clinical_contract import atomic, read, ClinicalError, clinical_errors, canonical_patient_id
from services.scheduling import normalize, prepare_booking, write_locks, FIELDS

@appointments_bp.route('/', methods=['POST'])
@requires_auth
@clinical_errors
def create_appointment():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ClinicalError('Payload must be an object')
    denied = patient_access_error(data.get('patientId'), clinical=False)
    if denied:
        return denied
    user = request.user
    if user['role'] == 'Patient' and data.get('status', 'pending') != 'pending':
        raise ClinicalError('Patients may only request pending appointments', 403)
    if data.get('status') == 'completed':
        raise ClinicalError('Complete an appointment by signing its consultation')
    ref = db.collection('appointments').document()
    def book(tx):
        pid = data['patientId']
        if user['role'] == 'Patient' and pid == user['uid'] and user.get('patientId'):
            pid = user['patientId']
        pid, patient = canonical_patient_id(db, pid, tx)
        row = normalize({**data, 'patientId': pid})
        row.update(patientName=patient.get('name'), patient=patient.get('name'), revision=1,
                   createdBy=user['uid'], created_at=firestore.SERVER_TIMESTAMP)
        locks = prepare_booking(db, tx, row, ref.id)
        tx.create(ref, row)
        write_locks(tx, locks)
        return {k: v for k, v in row.items() if k != 'created_at'}
    row = atomic(db, book)
    return jsonify(status='success', appointment={**row, 'id': ref.id}), 201

@appointments_bp.route('/<appointment_id>', methods=['PUT', 'DELETE'])
@requires_auth
@clinical_errors
def update_appointment(appointment_id):
    user = request.user
    data = request.get_json(silent=True) or {}
    if request.method == 'DELETE':
        if user['role'] not in ('Administrator', 'Secretary'):
            raise ClinicalError('Access denied', 403)
        data = {'status': 'cancelled'}
    ref = db.collection('appointments').document(appointment_id)
    authorized_ids = patient_ids_for(user) if user['role'] == 'Patient' else set()
    def update(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Appointment not found', 404)
        old = snap.to_dict()
        if user['role'] == 'Patient':
            if old.get('patientId') not in authorized_ids:
                raise ClinicalError('Access denied', 403)
            if set(data) - {'date', 'time', 'reason', 'notes', 'symptoms', 'status', 'expectedRevision'}:
                raise ClinicalError('Patients may only reschedule or cancel their own booking', 403)
            if 'status' in data and data['status'] != 'cancelled':
                raise ClinicalError('Patients cannot approve appointments', 403)
        elif user['role'] == 'Doctor' and old.get('doctorId') not in (None, '', user['uid']):
            raise ClinicalError('Access denied to another doctor booking', 403)
        if old.get('status') in ('completed', 'cancelled', 'declined'):
            if data == {'status': old['status']}:
                return old
            raise ClinicalError('Closed bookings cannot be edited; create a new booking', 409)
        if data.get('status') == 'completed':
            raise ClinicalError('Complete an appointment by signing its consultation')
        if data.get('expectedRevision', old.get('revision', 0)) != old.get('revision', 0):
            raise ClinicalError('Appointment was changed; reload before retrying', 409)
        if 'patientId' in data and data['patientId'] != old.get('patientId'):
            raise ClinicalError('Patient assignment cannot be changed')
        row = normalize(data, old)
        if user['role'] == 'Patient' and row['status'] != 'cancelled' and any(field in data for field in ('date', 'time')):
            row['status'] = 'pending'
        row.update(revision=old.get('revision', 0) + 1, updated_at=firestore.SERVER_TIMESTAMP)
        locks = prepare_booking(db, tx, row, ref.id, old)
        tx.set(ref, row)
        write_locks(tx, locks)
        return {k: v for k, v in row.items() if k not in ('created_at', 'updated_at')}
    row = atomic(db, update)
    return jsonify(status='success', appointment={**row, 'id': ref.id}), 200

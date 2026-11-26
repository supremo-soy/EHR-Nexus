"""Sandbox quotes, hosted checkout, payment status and verified callbacks."""
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth
from services.payment_setup import payment_preview
from services.clinical_contract import clinical_errors
from services.appointment_billing import create_quote
from services.appointment_payments import start_checkout, payment_status, process_webhook, reconcile_checkout
from services import payment_operations as finance

payments_bp = Blueprint('payments', __name__)
db = firestore.client()


@payments_bp.route('/preview', methods=['GET'])
@requires_auth
def preview():
    allowed = {'doctorId', 'clinicName', 'serviceId'}
    if set(request.args) - allowed or any(len(request.args.getlist(k)) != 1 for k in request.args):
        return jsonify(status='error', message='Unsupported fee selection'), 400
    doctor_id = request.args.get('doctorId', '')
    clinic = request.args.get('clinicName', '')
    if not doctor_id or '/' in doctor_id or len(doctor_id) > 240 or not clinic or len(clinic) > 200:
        return jsonify(status='error', message='Choose a valid doctor and clinic'), 400
    doctor = db.collection('users').document(doctor_id).get()
    row = doctor.to_dict() if doctor.exists else {}
    if row.get('role') != 'Doctor' or row.get('isActive', True) is not True:
        return jsonify(status='error', message='Doctor is unavailable'), 404
    affiliations = row.get('affiliations') or []
    clinics = [a.get('name') for a in affiliations if isinstance(a, dict)] if affiliations else [row.get('clinic') or 'General Clinic']
    if clinic not in clinics:
        return jsonify(status='error', message='This doctor is not available at the selected clinic'), 400
    service = request.args.get('serviceId', 'consultation')
    if service != 'consultation':
        return jsonify(status='error', message='Unknown consultation service'), 400
    return jsonify(status='success', data=payment_preview(doctor_id, clinic, service))


@payments_bp.route('/quotes', methods=['POST'])
@requires_auth
@clinical_errors
def quote():
    return jsonify(status='success', data=create_quote(db, request.user, request.get_json(silent=True))), 201


@payments_bp.route('/checkout', methods=['POST'])
@requires_auth
@clinical_errors
def checkout():
    return jsonify(status='success', data=start_checkout(db, request.user, request.get_json(silent=True)))


@payments_bp.route('/reconcile', methods=['POST'])
@requires_auth
@clinical_errors
def reconcile():
    return jsonify(status='success', data=reconcile_checkout(db, request.user, request.get_json(silent=True)))


@payments_bp.post('/appointments/<appointment_id>/refresh')
@requires_auth
@clinical_errors
def refresh_status(appointment_id):
    from services.appointment_payments import refresh_patient_payment
    return jsonify(status='success', data=refresh_patient_payment(db, request.user, appointment_id))


@payments_bp.route('/appointments/<appointment_id>', methods=['GET'])
@requires_auth
@clinical_errors
def status(appointment_id):
    return jsonify(status='success', data=payment_status(db, request.user, appointment_id))


@payments_bp.route('/worklist', methods=['GET'])
@requires_auth
@clinical_errors
def worklist():
    return jsonify(status='success', data=finance.worklist(db, request.user, request.args.get('cursor')))


@payments_bp.get('/reconciliation')
@requires_auth
@clinical_errors
def reconciliation_status():
    from services.payment_reconciliation import reconciliation_status as load
    return jsonify(status='success', data=load(db, request.user))


@payments_bp.post('/reconciliation/check')
@requires_auth
@clinical_errors
def check_saved_checkout():
    from services.payment_reconciliation import reconcile_saved_checkout
    return jsonify(status='success', data=reconcile_saved_checkout(db, request.user, request.get_json(silent=True)))


@payments_bp.route('/appointments/<appointment_id>/refund-preview', methods=['GET'])
@requires_auth
@clinical_errors
def refund_preview(appointment_id):
    return jsonify(status='success', data=finance.cancellation_preview(db, request.user, appointment_id, request.args.get('kind', 'patient_cancellation')))


@payments_bp.route('/refunds', methods=['POST'])
@requires_auth
@clinical_errors
def request_refund():
    return jsonify(status='success', data=finance.cancel_and_refund(db, request.user, request.get_json(silent=True)))


@payments_bp.route('/refunds/<refund_id>/refresh', methods=['POST'])
@requires_auth
@clinical_errors
def refresh_refund(refund_id):
    from services.clinical_contract import object_payload
    payload = object_payload(request.get_json(silent=True) or {}, {'providerRefundId'})
    return jsonify(status='success', data=finance.refresh_refund(db, request.user, refund_id, payload.get('providerRefundId')))


@payments_bp.route('/refunds/<refund_id>/retry', methods=['POST'])
@requires_auth
@clinical_errors
def retry_refund(refund_id):
    return jsonify(status='success', data=finance.retry_refund(db, request.user, refund_id))


@payments_bp.route('/appointments/<appointment_id>/reschedule-quote', methods=['POST'])
@requires_auth
@clinical_errors
def reschedule_quote(appointment_id):
    return jsonify(status='success', data=finance.create_reschedule_quote(db, request.user, appointment_id, request.get_json(silent=True))), 201


@payments_bp.route('/reschedules', methods=['POST'])
@requires_auth
@clinical_errors
def reschedule_paid():
    return jsonify(status='success', data=finance.reschedule_paid(db, request.user, request.get_json(silent=True)))


@payments_bp.route('/webhook', methods=['POST'])
@clinical_errors
def webhook():
    if request.content_length is None or request.content_length > 256 * 1024:
        return jsonify(status='error', message='Invalid webhook size'), 413
    return jsonify(status='success', **process_webhook(db, request.get_data(cache=False), request.headers.get('Paymongo-Signature', '')))


@payments_bp.route('/appointments/<appointment_id>/receipt', methods=['GET'])
@requires_auth
@clinical_errors
def payment_receipt(appointment_id):
    """PDF receipt of the verified payments for one appointment."""
    from io import BytesIO
    from flask import send_file
    from services.payment_receipts import receipt_pdf
    data, name = receipt_pdf(db, request.user, appointment_id)
    return send_file(BytesIO(data), mimetype='application/pdf', as_attachment=True, download_name=name, max_age=0)

"""Clinic administrator portal, and the public clinic registration form."""
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from flask_limiter.util import get_remote_address
from services.clinical_contract import ClinicalError, clinical_errors, object_payload
from utils.auth import CLINIC_ADMIN, requires_auth, requires_role

clinic_bp = Blueprint('clinic', __name__)
db = firestore.client()


# ---- public: no account needed ---------------------------------------------------------------------------------

@clinic_bp.post('/registrations')
@clinical_errors
def register_clinic():
    from services.clinic_applications import submit
    return jsonify(status='success', data=submit(db, request.get_json(silent=True), get_remote_address())), 201


@clinic_bp.post('/administrator/check-setup')
@clinical_errors
def check_clinic_admin_setup():
    from services.secretary_invitations import check_staff_setup
    return jsonify(status='success', data=check_staff_setup(db, request.get_json(silent=True), CLINIC_ADMIN))


@clinic_bp.post('/administrator/activate')
@clinical_errors
def activate_clinic_admin():
    from routes.doctors import activate_staff_invitation
    return activate_staff_invitation(CLINIC_ADMIN)


# ---- clinic administrator --------------------------------------------------------------------------------------

@clinic_bp.route('/details', methods=['GET', 'PUT'])
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def details():
    from services.clinic_portal import overview, update_details
    if request.method == 'GET':
        return jsonify(data=overview(db, request.user))
    return jsonify(data=update_details(db, request.user, request.get_json(silent=True)))


@clinic_bp.get('/activity')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def activity():
    from services.clinic_activity import activity as counts
    return jsonify(data=counts(db, request.user))


@clinic_bp.get('/patient-accounts')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def patient_accounts():
    from services.clinic_portal import patient_names
    page = request.args.get('page', '1')
    if not page.isascii() or not page.isdecimal() or len(page) > 6 or int(page) < 1:
        raise ClinicalError('Choose a valid directory page')
    return jsonify(data=patient_names(db, request.user, int(page)))


@clinic_bp.get('/subscription')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def subscription():
    from services.subscription_payments import overview
    return jsonify(data=overview(db, request.user))


@clinic_bp.get('/subscription/payments/<payment_id>/receipt')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def subscription_receipt(payment_id):
    from io import BytesIO
    from flask import send_file
    from services.clinic_registration import admin_clinic
    from services.subscription_payments import PAYMENTS
    from services.appointment_billing import reference, instant
    from services.clinical_contract import CLINIC_TZ
    from reportlab.pdfgen.canvas import Canvas
    key, _ = admin_clinic(db, request.user)
    row = db.collection(PAYMENTS).document(reference(payment_id, 'payment')).get().to_dict() or {}
    if row.get('clinicId') != key:
        raise ClinicalError('Receipt unavailable', 404)
    output = BytesIO()
    pdf = Canvas(output)
    pdf.setTitle('EHR Nexus subscription receipt')
    pdf.setFont('Helvetica-Bold', 18)
    pdf.drawString(48, 780, 'EHR Nexus | Subscription payment receipt')
    pdf.setFont('Helvetica', 11)
    lines = [row['clinicName'], f"Plan: {row['plan'].title()} ({row['interval']})",
             f"Total paid: {row['currency']} {row['amountMinor']/100:,.2f}",
             f"Paid on: {instant(row['paidAt']).astimezone(CLINIC_TZ):%Y-%m-%d %H:%M} (Asia/Manila)",
             f"PayMongo reference: {payment_id}"]
    if row.get('mode') == 'sandbox':
        lines.append('Test payment: no money was transferred.')
    for i, line in enumerate(lines):
        pdf.drawString(48, 738-i*24, line)
    pdf.save()
    output.seek(0)
    response = send_file(output, mimetype='application/pdf', as_attachment=True, download_name=f'subscription-{payment_id}.pdf')
    response.cache_control.no_store = True
    return response


@clinic_bp.post('/subscription/checkout')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def subscription_checkout():
    from services.subscription_payments import start_checkout
    return jsonify(data=start_checkout(db, request.user, request.get_json(silent=True)))


@clinic_bp.post('/subscription/check-payment')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def subscription_check_payment():
    from services.subscription_payments import check_payment
    return jsonify(data=check_payment(db, request.user, request.get_json(silent=True)))


@clinic_bp.get('/team')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def team():
    from services.clinic_portal import team as members
    from services.invitation_mail import configuration
    try: configuration(); configured = True
    except ClinicalError: configured = False
    return jsonify(data=members(db, request.user), emailConfigured=configured)


@clinic_bp.patch('/team/<uid>')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def update_staff_access(uid):
    from routes.admin import apply_access_change
    from services.clinic_portal import access_authorization
    data = object_payload(request.get_json(silent=True), {'isActive', 'expectedRevision'})
    if type(data.get('isActive')) is not bool or type(data.get('expectedRevision')) is not int or data['expectedRevision'] < 0:
        raise ClinicalError('Refresh the team list before changing access')
    authorize = access_authorization(db, request.user, uid, data['isActive'])
    key = authorize(None)
    if data['isActive']:
        from services.clinic_registration import admin_clinic
        from services.subscriptions import require_seat
        role = (db.collection('users').document(uid).get().to_dict() or {}).get('role')
        require_seat(db, key, admin_clinic(db, request.user)[1]['name'], role)
    return apply_access_change(uid, {'isActive': data['isActive'], 'accessDisabledByClinic': None if data['isActive'] else key},
                               data['expectedRevision'], authorize)


@clinic_bp.post('/team/<uid>/remove')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def remove_doctor(uid):
    from services.clinic_portal import remove_doctor as remove
    remove(db, request.user, uid, request.get_json(silent=True))
    return jsonify(status='success')


@clinic_bp.route('/doctor-invitations', methods=['GET', 'POST'])
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def doctor_invitations():
    return invitations('Doctor')


@clinic_bp.post('/doctor-invitations/<key>/actions')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def manage_doctor_invitation(key):
    return manage_invitation(key, 'Doctor')


@clinic_bp.route('/secretary-invitations', methods=['GET', 'POST'])
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def secretary_invitations():
    return invitations('Secretary')


@clinic_bp.post('/secretary-invitations/<key>/actions')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def manage_secretary_invitation(key):
    return manage_invitation(key, 'Secretary')


def invitations(role):
    from services.secretary_invitations import create_invitation, list_invitations
    if request.method == 'GET':
        return jsonify(data=list_invitations(db, request.user, role=role))
    return jsonify(data=create_invitation(db, request.user, request.get_json(silent=True), role=role)), 201


def manage_invitation(key, role):
    from services.secretary_invitations import manage
    return jsonify(data=manage(db, request.user, key, request.get_json(silent=True), role=role))


@clinic_bp.route('/doctor-requests', methods=['GET', 'POST'])
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def doctor_requests():
    from services.clinic_portal import ask_doctor, clinic_requests
    if request.method == 'GET':
        return jsonify(data=clinic_requests(db, request.user))
    return jsonify(data=ask_doctor(db, request.user, request.get_json(silent=True))), 201


@clinic_bp.post('/doctor-requests/<key>/cancel')
@requires_auth
@requires_role([CLINIC_ADMIN])
@clinical_errors
def cancel_doctor_request(key):
    from services.clinic_portal import cancel_request
    return jsonify(data=cancel_request(db, request.user, key))

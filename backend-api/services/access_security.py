"""Recent-sign-in boundaries and payload-free security events."""
import logging
import time
from flask import request, g, jsonify

RECENT_SECONDS = 300
ADMIN = ('Administrator',)
FINANCE = ('Secretary', 'Administrator')
CLINIC = ('ClinicAdmin',)
SENSITIVE = {
    'admin.create_user': ADMIN, 'admin.update_user': ADMIN,
    'admin.manage_doctor_invitation': ADMIN, 'admin.assign_doctor_clinic': ADMIN,
    'admin.review_clinic_registration': ADMIN, 'admin.invite_clinic_admin': ADMIN,
    'admin.manage_clinic_admin_invitation': ADMIN,
    'clinic.manage_doctor_invitation': CLINIC, 'clinic.manage_secretary_invitation': CLINIC,
    'clinic.subscription_checkout': CLINIC, 'admin.change_subscription': ADMIN,
    'clinic.update_staff_access': CLINIC, 'clinic.remove_doctor': CLINIC,
    'admin.reconcile_account': ADMIN, 'admin.export_audit_logs': ADMIN,
    'payments.reconcile': FINANCE, 'payments.check_saved_checkout': FINANCE, 'payments.retry_refund': FINANCE,
    'payments.request_refund': FINANCE + ('Patient',),
    'patients.delete_patient': ADMIN, 'patients.identity_link': ADMIN, 'patients.merge_patient': ADMIN,
    # Resend can recover an unconfirmed account and rotates activation credentials.
    'doctors.manage_secretary_invitation': ('Doctor','Administrator'),
    'patients.portal_invitation': ('Doctor','Secretary','Administrator'),
}

def sensitive_roles():
    roles = SENSITIVE.get(request.endpoint)
    if request.method == 'POST' and request.endpoint in ('admin.clinics', 'admin.doctor_invitations'):
        roles = ADMIN
    if request.method == 'POST' and request.endpoint in ('clinic.doctor_invitations', 'clinic.secretary_invitations'):
        roles = CLINIC
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    if request.endpoint == 'payments.refresh_refund' and data.get('providerRefundId'):
        roles = FINANCE
    if request.endpoint == 'upload.cleanup_uploads' and data.get('dryRun') is False:
        roles = ADMIN
    return roles

def assert_current_sensitive_actor(db, actor, transaction):
    """Read before transaction writes so concurrent access changes abort commit."""
    from services.clinical_contract import read,ClinicalError
    roles=sensitive_roles()
    if not roles:return
    profile=read(db.collection('users').document(actor['uid']),transaction).to_dict() or {}
    original=getattr(request,'account_profile',{})
    if (actor.get('role') not in roles or profile.get('role') != actor.get('role')
        or profile.get('isActive',True) is not True or profile.get('pendingInvitationId')
        or profile.get('accessRevision',0) != original.get('accessRevision',0)
        or actor.get('auth_time') in profile.get('revokedWebAuthTimes',[])):
        raise ClinicalError('Account access changed. Sign in again before continuing.',403)

def security_event(reason, status, role=None):
    # Never include request paths/queries, credentials, identifiers, bodies or PHI.
    g.security_denial_recorded=True
    logging.getLogger('security').warning('access_denied reason=%s status=%s endpoint=%s role=%s request_id=%s',
        reason, status, request.endpoint or 'unmatched', role if role in ('Doctor','Secretary','Administrator','Patient','ClinicAdmin') else 'unknown',
        getattr(g, 'request_id', ''))

def deny(message, status, reason, role=None):
    security_event(reason, status, role)
    return jsonify(status='error', message=message), status

def recent_sign_in(user):
    roles = sensitive_roles()
    if not roles or user.get('role') not in roles:
        return None
    stamp = user.get('auth_time')
    if type(stamp) is int and -10 <= time.time() - stamp <= RECENT_SECONDS:
        return None
    security_event('recent_sign_in_required', 428, user.get('role'))
    # Issued before the handler: the refused action has not performed any IO.
    return jsonify(status='error', code='RECENT_AUTH_REQUIRED', message='Confirm your password to continue this sensitive action.'), 428

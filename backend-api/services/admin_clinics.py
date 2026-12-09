"""One clinic as the EHR Nexus administrator sees it: profile, subscription, payments and its accounts.

Accounts are listed with account details only (name, email, role, access). No patient record or
clinical information is returned.
"""
from services import clinic_registration as registration
from services.clinic_portal import works_here
from services.clinical_contract import ClinicalError
from services.operations import bounded_rows

ROLES = ('Doctor', 'ClinicAdmin', 'Secretary', 'Patient')


def _iso(value):
    return value.isoformat() if hasattr(value, 'isoformat') else value


def account_view(uid, user):
    row = {'id': uid, 'role': user.get('role') or 'Patient', 'name': user.get('name') or '', 'email': user.get('email') or '',
           'isActive': user.get('isActive', True) is True, 'invitationPending': bool(user.get('pendingInvitationId')),
           'accessRevision': user.get('accessRevision', 0), 'createdAt': _iso(user.get('createdAt'))}
    if row['role'] == 'Doctor':
        row['specialty'] = user.get('specialty') or ''
    return row


def accounts(db, key, clinic):
    """Doctors, clinic administrators, secretaries and patient accounts of one clinic."""
    rows = []
    for role in ('Doctor', 'Secretary'):
        for snap in bounded_rows(db.collection('users').where('role', '==', role)):
            user = snap.to_dict()
            if works_here(user, key, clinic):
                rows.append(account_view(snap.id, user))
    for snap in bounded_rows(db.collection('users').where('role', '==', 'ClinicAdmin')):
        user = snap.to_dict()
        if user.get('clinicAdminOf') == key or snap.id == clinic.get('clinicAdminId'):
            rows.append(account_view(snap.id, user))
    # Patient accounts are linked from the clinic's patient records; only the account is shown.
    scope, linked = {key, clinic['name']}, set()
    fields = ['uid', 'mergedInto', 'clinic', 'clinicId', 'clinicName']
    for field, value in (('clinicId', key), ('clinic', clinic['name']), ('clinicName', clinic['name'])):
        for snap in bounded_rows(db.collection('patients').where(field, '==', value).select(fields)):
            patient = snap.to_dict()
            uid = patient.get('uid')
            if isinstance(uid, str) and uid and '/' not in uid and not patient.get('mergedInto') and registration.patient_in_clinics(patient, scope):
                linked.add(uid)
    users = db.collection('users')
    for snap in db.get_all([users.document(uid) for uid in sorted(linked)]) if linked else []:
        user = snap.to_dict() or {}
        if snap.exists and user.get('role') == 'Patient':
            rows.append(account_view(snap.id, user))
    return sorted(rows, key=lambda row: (ROLES.index(row['role']), row['name'].casefold(), row['id']))


def detail(db, actor, key):
    registration.require_admin(db, actor)
    if not isinstance(key, str) or not key or '/' in key or len(key) > 128:
        raise ClinicalError('Registered clinic was not found', 404)
    snap = registration.clinic_ref(db, key).get()
    clinic = snap.to_dict() if snap.exists else None
    if not clinic or clinic.get('pendingDoctorInvitation'):
        raise ClinicalError('Registered clinic was not found', 404)
    phone, email = registration.split_contact(clinic)
    from services import subscriptions
    from services.subscription_payments import PAYMENTS
    payments = [{'id': row.id, **{field: row.to_dict().get(field) for field in ('plan', 'interval', 'amountMinor', 'currency', 'paidAt', 'periodEnd')}}
                for row in bounded_rows(db.collection(PAYMENTS).where('clinicId', '==', key))]
    for row in payments:
        row['paidAt'], row['periodEnd'] = _iso(row['paidAt']), _iso(row['periodEnd'])
    payments.sort(key=lambda row: str(row['paidAt']), reverse=True)
    return {'clinic': {'id': key, 'name': clinic['name'], 'address': clinic.get('address') or '', 'phone': phone, 'email': email,
                       'registeredAt': _iso(clinic.get('verifiedAt') or clinic.get('registeredAt')),
                       'businessPermitNumber': clinic.get('businessPermitNumber') or '', 'dohLicenseNumber': clinic.get('dohLicenseNumber') or '',
                       'hours': {'startTime': clinic['startTime'], 'endTime': clinic['endTime']} if clinic.get('startTime') and clinic.get('endTime') else None,
                       'clinicAdmin': registration.clinic_admin_view(db, clinic)},
            'subscription': subscriptions.view(db, key, clinic['name'], subscriptions.record(db, key)),
            'payments': payments,
            'accounts': accounts(db, key, clinic)}

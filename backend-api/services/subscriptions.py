"""Clinic subscriptions: plan limits, trial, grace period and read-only mode.

A clinic without a subscription record (every clinic that existed before subscriptions) has no limits.
Read-only never hides a record: staff and patients keep reading, exporting and finishing open consultations,
and allergy and interaction warnings never depend on a plan.
"""
import calendar
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from firebase_admin import firestore
from services import clinic_registration as registration
from services.appointment_billing import instant, now
from services.audit_events import event
from services.clinical_contract import CLINIC_TZ, ClinicalError, atomic, object_payload, read
from services.operations import bounded_rows

PLAN_FILE = Path(__file__).resolve().parents[1] / 'config' / 'subscription_plans.json'
COLLECTION = 'clinic_subscriptions'
PAID = ('basic', 'pro')
INTERVALS = {'monthly': 1, 'yearly': 12}
LIMITS = ('doctors', 'secretaries', 'labReads', 'aiUses')
USAGE_LABEL = {'aiUses': 'AI-assisted analyses', 'labReads': 'lab reports'}


def catalog():
    data = json.loads(PLAN_FILE.read_text(encoding='utf-8'))
    plans = {plan['id']: plan for plan in data['plans']}
    if data.get('schemaVersion') != 1 or data.get('demo') is not True or data.get('currency') != 'PHP' or set(plans) != {'trial', *PAID}:
        raise ValueError('Invalid subscription plans')
    for key, low, high in (('trialDays', 1, 90), ('graceDays', 0, 30)):
        if type(data.get(key)) is not int or not low <= data[key] <= high:
            raise ValueError('Invalid subscription rule')
    for plan in data['plans']:
        if any(type(plan.get(field)) is not int or plan[field] < 1 for field in LIMITS):
            raise ValueError('Invalid subscription limit')
        if plan['id'] in PAID and any(type(plan.get(f'{name}Minor')) is not int or not 2000 <= plan[f'{name}Minor'] <= 10000000 for name in INTERVALS):
            raise ValueError('Invalid subscription price')
    return {**data, 'plans': plans}


def price(plan_id, interval):
    rules = catalog()
    if plan_id not in PAID or interval not in INTERVALS:
        raise ClinicalError('Choose a plan and monthly or yearly billing')
    return rules['plans'][plan_id][f'{interval}Minor']


def subscription_ref(db, clinic_id):
    return db.collection(COLLECTION).document(clinic_id)


def record(db, clinic_id, tx=None):
    return read(subscription_ref(db, clinic_id), tx).to_dict() if clinic_id else None


def status_of(row, at=None):
    """trial, active, grace or read-only."""
    at = at or now()
    end = instant(row['periodEnd'])
    if at < end:
        return 'trial' if row['plan'] == 'trial' else 'active'
    return 'grace' if at < end + timedelta(days=catalog()['graceDays']) else 'read-only'


def read_only_on(row):
    return instant(row['periodEnd']) + timedelta(days=catalog()['graceDays'])


def limits_of(row):
    return {field: catalog()['plans'][row['plan']][field] for field in LIMITS}


def trial_record(at=None):
    at = at or now()
    return {'plan': 'trial', 'interval': None, 'periodStart': at.isoformat(), 'periodEnd': (at + timedelta(days=catalog()['trialDays'])).isoformat(),
            'monthlyMinor': 0, 'revision': 0, 'mode': 'sandbox'}


# ---- which clinic pays for an action ---------------------------------------------------------------------------

def patient_clinic_id(patient):
    if isinstance(patient.get('clinicId'), str) and len(patient['clinicId']) == 64:
        return patient['clinicId']
    name = patient.get('clinic') or patient.get('clinicName')
    return registration.clinic_key({'name': name}) if isinstance(name, str) and name else None


def blocked(db, clinic_id, tx=None):
    """The reason new work is stopped for this clinic, or None."""
    row = record(db, clinic_id, tx)
    if row and status_of(row) == 'read-only':
        return 'This clinic’s subscription has ended, so it is read-only. Records can still be viewed and open consultations finished. The clinic administrator can renew it.'
    return None


def require_writable(db, clinic_id, tx=None):
    reason = blocked(db, clinic_id, tx)
    if reason:
        raise ClinicalError(reason, 403)


# ---- use in 30-day periods -------------------------------------------------------------------------------------

USAGE_PERIOD = timedelta(days=30)


def usage_period(row, at=None):
    """(start, end) of the 30-day period a paid plan is counting, measured from the subscription start."""
    at = at or now()
    start = instant(row.get('periodStart')) or at
    index = max(0, (at - start) // USAGE_PERIOD)
    return start + index * USAGE_PERIOD, start + (index + 1) * USAGE_PERIOD


def usage_key(clinic_id, row, at=None):
    """The free trial (30 days) counts once; a paid plan counts every 30 days from its start."""
    if row['plan'] == 'trial':
        return f"{clinic_id}-trial"
    return f"{clinic_id}-{usage_period(row, at)[0].astimezone(CLINIC_TZ):%Y%m%d%H%M%S}"


def usage(db, clinic_id, row, tx=None):
    data = read(db.collection('clinic_usage').document(usage_key(clinic_id, row)), tx).to_dict() or {}
    result = {field: data.get(field, 0) for field in ('labReads', 'aiUses')}
    if row['plan'] != 'trial':
        result['resetsOn'] = usage_period(row)[1].isoformat()
    return result


def reserve_use(db, tx, clinic_id, kind, unit=None):
    """Check the plan and return a function that records one use (call it after every read of the transaction).

    `unit` identifies a repeatable request: the same unit is counted once.
    """
    nothing = lambda: None
    row = record(db, clinic_id, tx)
    if not row:
        return nothing
    if status_of(row) == 'read-only':
        raise ClinicalError(blocked(db, clinic_id, tx), 403)
    unit_ref = db.collection('clinic_usage_units').document(hashlib.sha256(json.dumps([clinic_id, kind, unit]).encode()).hexdigest()) if unit else None
    if unit_ref is not None and read(unit_ref, tx).exists:
        return nothing
    ref = db.collection('clinic_usage').document(usage_key(clinic_id, row))
    used = (read(ref, tx).to_dict() or {}).get(kind, 0)
    limit = limits_of(row)[kind]
    if used >= limit:
        period = 'the free trial' if row['plan'] == 'trial' else 'this 30-day period'
        raise ClinicalError(f'The clinic has used all {limit} of its {USAGE_LABEL[kind]} for {period}. The clinic administrator can change the plan.', 403)

    def write():
        tx.set(ref, {'clinicId': clinic_id, kind: used + 1}, merge=True)
        if unit_ref is not None:
            tx.set(unit_ref, {'expiresAt': now() + timedelta(days=60)})
    return write


def count_use(db, clinic_id, kind, unit=None):
    if not record(db, clinic_id):
        return
    atomic(db, lambda tx: reserve_use(db, tx, clinic_id, kind, unit)())


# ---- seats -----------------------------------------------------------------------------------------------------

def seats(db, clinic_id, clinic_name, exclude=None):
    """Active accounts plus open invitations of each role."""
    from services.clinic_portal import works_here
    from services.secretary_invitations import collection
    result = {}
    for role, field in (('Doctor', 'doctors'), ('Secretary', 'secretaries')):
        active = sum(1 for snap in bounded_rows(db.collection('users').where('role', '==', role))
                     if snap.to_dict().get('isActive', True) is True and not snap.to_dict().get('pendingInvitationId')
                     and works_here(snap.to_dict(), clinic_id, {'name': clinic_name}))
        query = db.collection(collection(role))
        query = query.where('clinicId', '==', clinic_id) if role == 'Doctor' else query.where('clinic', '==', clinic_name)
        waiting = 0
        for snap in bounded_rows(query):
            row = snap.to_dict()
            if snap.id != exclude and (row.get('state') == 'awaiting-approval' or row.get('state') in ('preparing', 'pending', 'needs-review') and row['expiresAt'] > now()):
                waiting += 1
        result[field] = active + waiting
    return result


def require_seat(db, clinic_id, clinic_name, role, exclude=None):
    row = record(db, clinic_id)
    if not row:
        return
    require_writable(db, clinic_id)
    field = 'doctors' if role == 'Doctor' else 'secretaries'
    limit = limits_of(row)[field]
    if seats(db, clinic_id, clinic_name, exclude)[field] >= limit:
        label = catalog()['plans'][row['plan']]['label']
        raise ClinicalError(f'The {label} plan allows {limit} {field if limit != 1 else ("doctor" if role == "Doctor" else "secretary")}, including open invitations. Change the plan to add more.', 403)


# ---- periods ---------------------------------------------------------------------------------------------------

def add_months(start, months):
    local = start.astimezone(CLINIC_TZ)
    index = local.year * 12 + local.month - 1 + months
    year, month = divmod(index, 12)
    return local.replace(year=year, month=month + 1, day=min(local.day, calendar.monthrange(year, month + 1)[1])).astimezone(start.tzinfo)


def paid_period(row, plan_id, interval, at=None):
    """Changes to the subscription record for one verified payment.

    The same plan extends from its end (also during the grace period). Changing between paid plans converts the
    remaining paid days by price, so nothing paid is lost and nothing is gained. Trial days have no price.
    """
    at = at or now()
    monthly = catalog()['plans'][plan_id]['monthlyMinor']
    base, start = at, at
    if row and row['plan'] == plan_id and status_of(row, at) != 'read-only':
        base = instant(row['periodEnd'])
        start = instant(row['periodStart'])
    elif row and row['plan'] in PAID and instant(row['periodEnd']) > at:
        remaining = instant(row['periodEnd']) - at
        base = at + remaining * (row['monthlyMinor'] / monthly)
    return {'plan': plan_id, 'interval': interval, 'periodStart': start.isoformat(), 'periodEnd': add_months(base, INTERVALS[interval]).isoformat(),
            'monthlyMinor': monthly, 'revision': (row or {}).get('revision', -1) + 1, 'mode': 'sandbox'}


def view(db, clinic_id, clinic_name, row):
    if not row:
        return {'clinicId': clinic_id, 'clinicName': clinic_name, 'status': 'not-started', 'plan': None, 'revision': 0}
    return {'clinicId': clinic_id, 'clinicName': clinic_name, 'status': status_of(row), 'plan': row['plan'],
            'planLabel': catalog()['plans'][row['plan']]['label'], 'interval': row.get('interval'), 'periodEnd': row['periodEnd'],
            'readOnlyOn': read_only_on(row).isoformat(), 'revision': row['revision'], 'limits': limits_of(row)}


def staff_notices(db, actor):
    """Clinics of a doctor or secretary that need attention. Amounts and payments are never included."""
    names = [name for name in registration.patient_clinics(db, actor) or () if isinstance(name, str) and not (len(name) == 64 and name.isalnum())]
    result = []
    for name in dict.fromkeys(names):
        row = record(db, registration.clinic_key({'name': name}))
        if row and status_of(row) in ('grace', 'read-only'):
            result.append({'clinicName': name, 'status': status_of(row), 'readOnlyOn': read_only_on(row).isoformat()})
    return result


# ---- EHR Nexus administrator -----------------------------------------------------------------------------------

def admin_list(db, actor):
    registration.require_admin(db, actor)
    records = {snap.id: snap.to_dict() for snap in bounded_rows(db.collection(COLLECTION))}
    clinics = [view(db, snap.id, snap.to_dict()['name'], records.get(snap.id)) for snap in bounded_rows(db.collection('clinics'))
               if not snap.to_dict().get('pendingDoctorInvitation')]
    payments = [{'id': snap.id, **{field: snap.to_dict().get(field) for field in ('clinicId', 'clinicName', 'plan', 'interval', 'amountMinor', 'paidAt', 'periodEnd')}}
                for snap in bounded_rows(db.collection('subscription_payments'))]
    payments.sort(key=lambda row: str(row['paidAt']), reverse=True)
    return {'clinics': sorted(clinics, key=lambda row: row['clinicName'].casefold()), 'payments': payments,
            'plans': list(catalog()['plans'].values()), 'demo': True}


def admin_action(db, actor, clinic_id, payload):
    """Start a trial for an existing clinic, or add days with a reason. Never shortens or cancels a paid period."""
    data = object_payload(payload, {'action', 'days', 'reason', 'expectedRevision'})
    if data.get('action') not in ('start-trial', 'extend'):
        raise ClinicalError('Choose start trial or extend')
    if type(data.get('expectedRevision')) is not int:
        raise ClinicalError('Refresh subscriptions before changing one', 409)
    from services.account_settings import bounded_text
    reason = bounded_text(data.get('reason') or '', 'Reason', 300, data['action'] == 'extend')
    if data['action'] == 'extend' and (type(data.get('days')) is not int or not 1 <= data['days'] <= 90):
        raise ClinicalError('Add between 1 and 90 days')
    clinic_ref, ref = registration.clinic_ref(db, clinic_id), subscription_ref(db, clinic_id)

    def change(tx):
        registration.require_admin(db, actor, tx)
        clinic = read(clinic_ref, tx).to_dict()
        row = read(ref, tx).to_dict()
        if not clinic:
            raise ClinicalError('Registered clinic was not found', 404)
        if (row or {}).get('revision', 0) != data['expectedRevision']:
            raise ClinicalError('This subscription changed. Refresh the list.', 409)
        if data['action'] == 'start-trial':
            if row:
                raise ClinicalError('This clinic already has a subscription.', 409)
            row = trial_record()
            tx.create(ref, row)
        else:
            if not row:
                raise ClinicalError('Start the trial first.', 409)
            base = max(now(), instant(row['periodEnd']))
            row = {**row, 'periodEnd': (base + timedelta(days=data['days'])).isoformat(), 'revision': row['revision'] + 1}
            tx.set(ref, row)
        tx.create(db.collection('auditLogs').document(), event(actor, 'SUBSCRIPTION_' + data['action'].upper().replace('-', '_'), [ref.path], reason or 'trial'))
        return view(db, clinic_id, clinic['name'], row)
    return atomic(db, change)


# ---- daily reminders -------------------------------------------------------------------------------------------

def reminder(row, at):
    """(stage, message) due today, or None. Only the closest stage is sent, so a missed day sends one notice."""
    rules = catalog()
    end, stop = instant(row['periodEnd']), read_only_on(row)
    label = rules['plans'][row['plan']]['label']
    day = lambda moment: f'{moment.astimezone(CLINIC_TZ):%B} {moment.astimezone(CLINIC_TZ).day}, {moment.astimezone(CLINIC_TZ).year}'
    if at >= stop:
        return 'read-only', f'Your {label} subscription ended. The clinic is now read-only. Records can still be viewed. Renew to continue.'
    if at >= end:
        return 'grace', f'Your {label} subscription ended. Everything works until {day(stop)}, then the clinic becomes read-only.'
    left = (end - at).total_seconds() / 86400
    for days in sorted(rules['reminderDays']):
        if left <= days:
            return f'{days}-day', f'Your {label} subscription ends on {day(end)}. Renew to keep working without interruption.'
    return None


def daily_maintenance(db):
    """Send due reminders and recover payments whose callback was lost. One run per day across workers."""
    today = now().astimezone(CLINIC_TZ).date().isoformat()
    ref = db.collection('operations').document('subscription_maintenance')

    def claim(tx):
        row = read(ref, tx).to_dict() or {}
        if row.get('date') == today:
            return False
        tx.set(ref, {'date': today, 'at': now()})
        return True
    if not atomic(db, claim):
        return {'state': 'complete', 'sent': 0}
    sent = 0
    for snap in bounded_rows(db.collection(COLLECTION)):
        due = reminder(snap.to_dict(), now())
        if due and remind(db, snap.id, snap.to_dict(), *due):
            sent += 1
    from services.subscription_payments import recover_pending
    recover_pending(db)
    return {'state': 'complete', 'sent': sent}


def remind(db, clinic_id, row, stage, message):
    notice = db.collection('notifications').document(hashlib.sha256(json.dumps(['subscription', clinic_id, row['periodEnd'], stage]).encode()).hexdigest())
    clinic_ref = registration.clinic_ref(db, clinic_id)

    def create(tx):
        clinic = read(clinic_ref, tx).to_dict() or {}
        if not clinic.get('clinicAdminId') or read(notice, tx).exists:
            return None
        user = read(db.collection('users').document(clinic['clinicAdminId']), tx).to_dict() or {}
        if user.get('isActive') is not True:
            return None
        tx.create(notice, {'recipientId': clinic['clinicAdminId'], 'kind': 'subscription', 'category': 'system', 'title': 'Clinic subscription',
                           'message': message, 'href': '/clinic/subscription', 'read': False, 'timestamp': firestore.SERVER_TIMESTAMP})
        return user.get('email'), clinic.get('name')
    target = atomic(db, create)
    if not target:
        return False
    try:
        from services import invitation_mail
        invitation_mail.send_subscription_notice(target[0], target[1], message, invitation_mail.configuration())
    except Exception:
        pass  # the in-app notice was saved; email is best effort
    return True

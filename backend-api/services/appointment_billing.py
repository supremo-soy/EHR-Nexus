"""Immutable sandbox quotes and booking holds. No provider IO in transactions."""
from datetime import datetime, timezone, timedelta
import hashlib
import uuid
from services.clinical_contract import ClinicalError, read, object_payload, canonical_patient_id
from services.payment_setup import payment_preview


# Patients may book any future time, and pay until the visit starts.
PATIENT_BOOKING_NOTICE = timedelta(0)
# A patient cancels or reschedules a booking themselves at least this long before the visit.
PATIENT_CHANGE_NOTICE = timedelta(hours=48)
LATE_CANCELLATION = 'Cancellations must be made at least 48 hours (2 days) before the consultation. Within 48 hours, cancellations are not accepted and the no-show or late cancellation charges apply.'
LEGACY_HOLD = timedelta(minutes=15)


def patient_booking_cutoff(starts_at):
    return starts_at - PATIENT_BOOKING_NOTICE


def now():
    return datetime.now(timezone.utc)


def instant(value):
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)
        except ValueError:
            pass
    return None


def reference(value, label='reference'):
    if not isinstance(value, str) or not value or '/' in value or len(value) > 240:
        raise ClinicalError(f'Invalid {label}')
    return value


def clinic_selection(db, doctor_id, clinic, tx=None):
    reference(doctor_id, 'doctor')
    if not isinstance(clinic, str) or not clinic or len(clinic) > 200:
        raise ClinicalError('Choose a valid clinic')
    doc = read(db.collection('users').document(doctor_id), tx)
    doctor = doc.to_dict() if doc.exists else {}
    if doctor.get('role') != 'Doctor' or doctor.get('isActive', True) is not True:
        raise ClinicalError('Doctor is unavailable', 404)
    affiliations = doctor.get('affiliations') or []
    names = [a.get('name') for a in affiliations if isinstance(a, dict)] if affiliations else [doctor.get('clinic') or 'General Clinic']
    if clinic not in names:
        raise ClinicalError('Doctor is not available at this clinic')
    # Canonical snapshot namespace; no client-supplied price or arbitrary clinic ID.
    return 'clinic-' + hashlib.sha256(clinic.encode()).hexdigest()[:24]


def require_booking_record_clinic(db, actor, patient, clinic, tx=None):
    # Patients book only at the clinic where their record is registered.
    registered = patient.get('clinicName') or patient.get('clinic') or 'General Clinic'
    if clinic != registered:
        raise ClinicalError(f'Appointments can only be booked at the clinic where you are registered ({registered}).', 409)


def create_quote(db, actor, payload):
    data = object_payload(payload, {'doctorId', 'clinicName', 'serviceId', 'patientId'})
    if actor['role'] != 'Patient':
        raise ClinicalError('Patient account required', 403)
    from utils.auth import patient_ids_for
    pid = data.get('patientId') or actor.get('patientId') or actor['uid']
    if not isinstance(pid, str) or pid not in patient_ids_for(actor):
        raise ClinicalError('Access denied', 403)
    pid, patient = canonical_patient_id(db, pid)
    clinic_id = clinic_selection(db, data.get('doctorId'), data.get('clinicName'))
    require_booking_record_clinic(db, actor, patient, data['clinicName'])
    if data.get('serviceId', 'consultation') != 'consultation':
        raise ClinicalError('Unsupported consultation service')
    row = payment_preview(data['doctorId'], data['clinicName'])
    row.update(estimateOnly=False, patientId=pid, ownerId=actor['uid'], clinicId=clinic_id,
               amountMinor=row['service']['amountMinor'], competitiveBooking=row['paymentDue'] == 'at_booking',
               createdAt=now().isoformat(),
               expiresAt=(now() + timedelta(minutes=15)).isoformat(), usedBy=None)
    ref = db.collection('appointment_quotes').document(uuid.uuid4().hex)
    ref.create(row)
    return {**row, 'id': ref.id}


def accept_quote(db, tx, actor, row, data, appointment_id):
    """All reads happen before caller writes the quote usage and booking."""
    quote_id = reference(data.get('quoteId'), 'fee quote')
    ref = db.collection('appointment_quotes').document(quote_id)
    snap = read(ref, tx)
    quote = snap.to_dict() if snap.exists else {}
    if not quote or quote.get('ownerId') != actor['uid'] or quote.get('patientId') != row['patientId']:
        raise ClinicalError('Fee quote is unavailable for this account', 403)
    if quote.get('usedBy') or not instant(quote.get('expiresAt')) or instant(quote['expiresAt']) <= now():
        raise ClinicalError('Fee quote expired or was used. Review the current fee again.', 409)
    if quote.get('doctorId') != row.get('doctorId') or quote['service']['appointmentType'] != row.get('type'):
        raise ClinicalError('Fee quote does not match this visit', 409)
    if data.get('acceptedPolicyVersion') != quote['policyVersion']:
        raise ClinicalError('Accept the current demo appointment policy')
    clinic_selection(db, row['doctorId'], quote['clinicName'], tx)
    _, patient = canonical_patient_id(db, row['patientId'], tx)
    require_booking_record_clinic(db, actor, patient, quote['clinicName'], tx)
    if patient_booking_cutoff(row['startsAt']) < now():
        raise ClinicalError('Choose a future time for the consultation', 409)
    pay_first = quote.get('paymentDue') == 'at_booking'
    competitive = pay_first and quote.get('competitiveBooking') is True
    hold = (patient_booking_cutoff(row['startsAt']) if competitive else
            min(now() + (LEGACY_HOLD if pay_first else timedelta(hours=24)), row['startsAt']))
    row.update(paymentVersion=1, quoteId=quote_id, feeQuote={k: quote[k] for k in (
        'amountMinor', 'currency', 'policyVersion', 'clinicId', 'clinicName', 'doctorId', 'service',
        'paymentDeadlineHours', 'cancellationNoticeDays', 'refundPercent', 'noShowRefundPercent')},
        acceptedPolicyVersion=quote['policyVersion'], policyAcceptedAt=now().isoformat(),
        paymentStatus='unpaid', bookingStatus='under_review', paymentMode='sandbox',
        reservationExpiresAt=hold.isoformat(), expiryCheckAt=hold.isoformat(), paymentDueAt=None)
    if pay_first:
        row.update(status='awaiting_payment', bookingStatus='awaiting_payment', payFirst=True,
                   competitiveBooking=competitive, paymentDueAt=None if competitive else hold.isoformat())
    return ref, {**quote, 'usedBy': appointment_id}


def orphaned_checkout(attempt):
    """A checkout PayMongo never returned an ID for. No payment link reached anyone, so it cannot be
    paid and a fresh checkout is safe. A creation still in flight (under a minute old) is left alone."""
    if not attempt or attempt.get('sessionId') or attempt.get('state') not in ('creating', 'unconfirmed'):
        return False
    if attempt['state'] == 'unconfirmed':
        return True
    started = instant(attempt.get('createdAt'))
    return bool(started and now() - started > timedelta(minutes=1))


def apply_payment_transition(row, old, data, checkout_closed=False):
    """checkout_closed: the patient's unpaid checkout was expired at the provider before this change."""
    if old.get('paymentVersion') != 1:
        return
    status = old.get('status')
    if status in ('expired', 'payment_review'):
        raise ClinicalError('This reservation requires a new booking or payment reconciliation', 409)
    financial = (old.get('checkoutAttemptId') and not checkout_closed) or old.get('paymentStatus') == 'paid' or old.get('paidCreditMinor', 0) > 0
    changing = any(key in data and data[key] != old.get(key) for key in ('date', 'time', 'doctorId', 'durationMinutes', 'type'))
    if (changing or row.get('status') == 'confirmed') and row.get('startsAt') and row['startsAt'] <= now() and old.get('paymentStatus') != 'paid':
        raise ClinicalError('Choose a future visit time before approval or rescheduling', 409)
    if any(key in data and data[key] != old.get(key) for key in ('doctorId', 'type')):
        raise ClinicalError('Changing doctor or service requires a new accepted quote', 409)
    closing = row.get('status') in ('cancelled', 'declined')
    if old.get('payFirst') and old.get('paymentStatus') == 'paid' and status == 'pending' and row.get('status') == 'confirmed' and not changing:
        # The patient already paid; the clinic's confirmation completes the booking.
        row.update(bookingStatus='confirmed', clinicApprovedAt=now().isoformat())
        return
    moved_only = changing and not any(key in data and data[key] != old.get(key) for key in ('durationMinutes', 'doctorId', 'type'))
    if old.get('paymentStatus') == 'paid' and moved_only and not closing:
        # A paid visit keeps its payment when only its date or time moves: the fee depends on the
        # service and its length, which stay the same. The booking keeps its status and payment.
        return
    if financial and changing and old.get('paymentStatus') == 'paid':
        raise ClinicalError('The visit length cannot change after payment. Keep the same duration when rescheduling.', 409)
    if closing and old.get('paymentStatus') == 'paid':
        raise ClinicalError('This visit is paid. Cancel it from Payments & Refunds so the refund is handled.', 409)
    if financial and (changing or closing):
        raise ClinicalError('This booking has a payment in progress. Wait until the payment finishes or expires, then try again.', 409)
    expiry = instant(old.get('reservationExpiresAt'))
    if old.get('paymentStatus') != 'paid' and expiry and expiry <= now():
        raise ClinicalError('Reservation deadline passed. Refresh appointments.', 409)
    if row.get('status') == 'confirmed' and old.get('paymentStatus') != 'paid':
        if status == 'awaiting_payment':
            row.update(status='awaiting_payment', bookingStatus='awaiting_payment')
            return
        row.update(status='awaiting_payment', bookingStatus='awaiting_payment', paymentStatus='unpaid')
        due = min(now() + timedelta(hours=old['feeQuote']['paymentDeadlineHours']), row['startsAt'])
        row.update(paymentDueAt=due.isoformat(), reservationExpiresAt=due.isoformat(), expiryCheckAt=due.isoformat())
    elif closing:
        row['bookingStatus'] = row['status']
    elif changing:
        row.update(status='pending', bookingStatus='under_review', paymentDueAt=None,
                   reservationExpiresAt=min(now() + timedelta(hours=24), row['startsAt']).isoformat(),
                   expiryCheckAt=min(now() + timedelta(hours=24), row['startsAt']).isoformat())
    elif row.get('status') != status:
        raise ClinicalError('Unsupported payment booking transition', 409)

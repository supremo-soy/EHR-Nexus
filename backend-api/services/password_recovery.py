"""Private, bounded recovery delivery using Firebase-managed reset codes."""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
import hashlib
from pathlib import Path
import re
from uuid import uuid4
from firebase_admin import auth
from google.cloud.firestore_v1.base_query import FieldFilter
from services.clinical_contract import ClinicalError, object_payload, read, atomic
from services import invitation_mail

RESPONSE = 'If this email has an account, a password reset link has been requested. Check your inbox and spam folder.'
QUEUE = 'password_recovery_delivery'


def reserve_delivery(db, email, address):
    at = datetime.now(timezone.utc)
    hour = int(at.timestamp()) // 3600
    # Persistent budgets work across workers/restarts. No raw addresses/emails.
    budgets = [('email:'+email, 3), ('address:'+address, 15), ('global', 100)]
    refs = [(db.collection('password_recovery_limits').document(hashlib.sha256(f'{key}:{hour}'.encode()).hexdigest()), maximum) for key, maximum in budgets]
    job = db.collection(QUEUE).document(uuid4().hex)
    def reserve(tx):
        rows = [(ref, maximum, read(ref, tx).to_dict() or {}) for ref, maximum in refs]
        if any(row.get('count', 0) >= maximum for _, maximum, row in rows): return False
        previous = rows[0][2].get('lastAt')
        if previous and (at-previous).total_seconds() < 60: return False
        for ref, _, row in rows:
            tx.set(ref, {'count': row.get('count', 0)+1, 'lastAt': at, 'expiresAt': at+timedelta(days=2)})
        tx.create(job, {'email': email, 'availableAt': at, 'expiresAt': at+timedelta(minutes=30)})
        return True
    reserved = atomic(db, reserve)
    if reserved:
        from services.worker_wake import notify
        notify()  # send the email now instead of at the worker's next idle poll
    return reserved


def recover(db, payload, address):
    data = object_payload(payload, {'email'})
    email = data.get('email')
    if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email.strip()):
        raise ClinicalError('Enter a valid account email address.')
    email = email.strip().lower()
    # Configuration failure is independent of the existence of an account.
    try: invitation_mail.configuration()
    except Exception:
        raise ClinicalError('Password recovery is temporarily unavailable. Please try again later.', 503) from None
    reserve_delivery(db, email, address)
    return RESPONSE


def process_pending_delivery(db, limit=2):
    """Lease a bounded batch. Only the worker reads recipient addresses."""
    at = datetime.now(timezone.utc)
    query = db.collection(QUEUE).where(filter=FieldFilter('availableAt', '<=', at))
    found_work = False
    for snap in query.order_by('availableAt').limit(limit).stream():
        found_work = True
        ref = db.collection(QUEUE).document(snap.id)
        token = uuid4().hex
        def claim(tx):
            row = read(ref, tx).to_dict()
            if not row or row['availableAt'] > at:
                return None
            if row['expiresAt'] <= at:
                tx.delete(ref)
                return None
            tx.update(ref, {'availableAt': at+timedelta(minutes=5), 'lease': token})
            return row['email']
        # Check configuration before claiming so a missing SMTP configuration
        # does not consume an attempt. Expired entries can still be removed.
        config = invitation_mail.configuration() if snap.to_dict()['expiresAt'] > at else None
        email = atomic(db, claim)
        if not email:
            continue
        deliver(email, config)
        def finish(tx):
            row = read(ref, tx).to_dict() or {}
            if row.get('lease') == token:
                tx.delete(ref)
        atomic(db, finish)
    return found_work


def deliver(email, config):
    try:
        record = auth.get_user_by_email(email)
        if record.disabled: return RESPONSE
        link = auth.generate_password_reset_link(email)
        source = (Path(__file__).resolve().parents[1] / 'assets/email-templates/firebase-password-reset.html').read_text(encoding='utf-8')
        html = source.replace('%EMAIL%', escape(email, quote=True)).replace('%LINK%', escape(link, quote=True))
        message = EmailMessage()
        message['From'], message['To'] = formataddr(('EHR Nexus', config['sender'])), email
        message['Subject'] = 'Reset your EHR Nexus password'
        message.set_content('Reset your EHR Nexus password\n\nWe received a password-reset request for your account. Choose a new password using this private link:\n'+link+'\n\nIf you did not request this, ignore this email. Your password stays unchanged unless you complete the reset. Never share this link. If it has expired, request a new one from EHR Nexus.')
        message.add_alternative(html, subtype='html')
        invitation_mail.deliver_message(message, config)
    except Exception:
        # Unknown accounts and ambiguous provider/SMTP results have the same
        # public reply. Never automatically retry mail or expose reset links.
        pass

"""Private invitation delivery. No links, passwords or message bodies are logged."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from html import escape
from urllib.parse import urlsplit, parse_qs, urlencode
from services.payment_setup import payment_secret
from services.clinical_contract import ClinicalError

def configuration():
    if os.getenv('STAFF_INVITATIONS_ENABLED') != 'true':
        raise ClinicalError('Secretary invitation email is not enabled. Ask the administrator to configure email delivery.', 503)
    origin = os.getenv('STAFF_INVITATION_ORIGIN', '').rstrip('/')
    try:
        url = urlsplit(origin)
        safe = (url.scheme == 'https' or os.getenv('APP_ENV', 'development') == 'development' and url.scheme == 'http' and url.hostname in ('localhost', '127.0.0.1'))
        if not safe or not url.hostname or url.port == 0 or '*' in origin or url.username or url.password or url.path or url.query or url.fragment:
            raise ValueError()
        host, sender = os.getenv('INVITATION_SMTP_HOST', ''), os.getenv('INVITATION_MAIL_FROM', '')
        port = int(os.getenv('INVITATION_SMTP_PORT', '465'))
        if not host or any(c in host for c in '\r\n/ ') or not sender or any(c in sender for c in '\r\n') or '@' not in sender or port not in (465, 587):
            raise ValueError()
        if os.getenv('INVITATION_SMTP_USER', '').strip() and not payment_secret('INVITATION_SMTP_PASSWORD'):
            raise ValueError()
        return {'origin': origin, 'host': host, 'port': port, 'sender': sender}
    except (ValueError, TypeError, RuntimeError):
        raise ClinicalError('Secretary invitation email is not configured. Ask the administrator to configure secure email delivery.', 503) from None

def direct_setup_url(link, activation_url):
    codes = parse_qs(urlsplit(link).query).get('oobCode', [])
    if len(codes) != 1 or not 1 <= len(codes[0]) <= 2048:
        raise ValueError('Password setup code is unavailable')
    return activation_url + '&' + urlencode({'oobCode': codes[0]})

PASSWORD_RULES = 'at least 8 characters, with a letter and a number, and not the same as your email'


def setup_checklist(account_kind, solo=False):
    """What the person should have ready before opening the link: everything the setup page asks for."""
    if account_kind == 'doctor':
        items = ['Your specialty', 'Your PRC number', 'Your PTR number', 'Your mobile number',
                 'A way to sign on screen (finger or mouse); your signature is needed to sign prescriptions']
        if solo:
            items += ['Your practice name and address', 'Your practice phone number or email address']
        return items
    if account_kind in ('secretary', 'clinic'):
        return ['Your mobile number']
    return ['Your date of birth, as recorded by the clinic']


def send_invitation(recipient, link, activation_url, account_kind='secretary', solo=False):
    if account_kind not in ('secretary', 'patient', 'doctor', 'clinic'): raise ValueError('Unsupported invitation kind')
    config = configuration()
    message = EmailMessage()
    message['From'], message['To'] = config['sender'], recipient
    label = 'clinic administrator' if account_kind == 'clinic' else account_kind
    message['Subject'] = f'Set up your EHR Nexus {label} account'
    instructions = ('Choose your password and submit your professional details for clinic approval.'
                    if account_kind == 'doctor' else 'Choose your password to activate your account.')
    title = f'Set up your {label} account'
    items = setup_checklist(account_kind, solo)
    where = ("Open the link on a computer or in your phone's web browser." if account_kind in ('secretary', 'clinic')
             else 'Open the link on your phone (it opens in the EHR Nexus app if installed) or on a computer.')
    message.set_content('\n'.join([
        ('Your clinic registration was approved.' if account_kind == 'clinic' else 'Your clinic invited you to EHR Nexus.')+' Do not forward this private email.', '',
        instructions, '',
        'Before you start, have ready:', *[f'- {item}' for item in items], '',
        f'Your new password needs {PASSWORD_RULES}.', '',
        where, activation_url, '',
        'Your invitation and password setup link expire. If you did not expect this invitation, ignore this email.']))
    checklist = ''.join(f'<li style="margin:4px 0">{escape(item)}</li>' for item in items)
    message.add_alternative(f'''<!doctype html><html lang="en"><body style="margin:0;padding:24px;background:#f1f5f9;font-family:Arial,sans-serif;color:#0f172a"><div style="max-width:560px;margin:auto;background:white;border-radius:16px;overflow:hidden"><div style="padding:24px;background:#134e4a;color:white;font-weight:bold;font-size:20px">EHR Nexus</div><div style="padding:28px"><h1>{title}</h1><p>Your clinic has invited you to EHR Nexus. {instructions}</p><p style="margin-bottom:4px"><strong>Before you start, have ready:</strong></p><ul style="margin-top:4px;padding-left:20px">{checklist}</ul><p>Your new password needs {PASSWORD_RULES}.</p><p><a href="{escape(activation_url, quote=True)}" style="display:inline-block;padding:15px 24px;border-radius:10px;background:#2563eb;color:white;text-decoration:none;font-weight:bold">Set up my account</a></p><p style="color:#64748b;font-size:13px">{escape(where)} This invitation is private and expires. If you did not expect it, ignore this email.</p></div></div></body></html>''', subtype='html')
    deliver_message(message, config)


def send_subscription_notice(recipient, clinic, text_message, config):
    message = EmailMessage()
    message['From'], message['To'] = config['sender'], recipient
    message['Subject'] = 'Your EHR Nexus clinic subscription'
    message.set_content(f"{clinic}\n\n{text_message}\n\nOpen the subscription page: {config['origin']}/clinic/subscription")
    deliver_message(message, config)


def send_registration_refusal(recipient, clinic, reason, config):
    message = EmailMessage()
    message['From'], message['To'] = config['sender'], recipient
    message['Subject'] = 'Your EHR Nexus clinic registration'
    message.set_content(
        f'The registration of {clinic} on EHR Nexus was not approved.\n\nReason: {reason}\n\n'
        'You can correct the details and register again from the sign-in page. '
        'Ignore this message if you did not register a clinic.'
    )
    deliver_message(message, config)


def send_patient_clinic_link(recipient, activation_url, clinic, config):
    message = EmailMessage()
    message['From'], message['To'] = config['sender'], recipient
    message['Subject'] = 'Connect a clinic to your EHR Nexus account'
    message.set_content(
        f'{clinic} invited you to connect your clinic record to your EHR Nexus account.\n\n'
        f'Sign in with your current password and accept the request here:\n{activation_url}\n\n'
        'The clinic must verify your identity before you can accept. This link expires in 48 hours. '
        'Keep the link private and ignore this message if you did not expect it.'
    )
    deliver_message(message, config)


def deliver_message(message, config):
    """Shared TLS transport; callers never log message content or credentials."""
    context = ssl.create_default_context()
    connection = smtplib.SMTP_SSL(config['host'], config['port'], timeout=15, context=context) if config['port'] == 465 else smtplib.SMTP(config['host'], config['port'], timeout=15)
    with connection as smtp:
        if config['port'] == 587:
            smtp.ehlo(); smtp.starttls(context=context); smtp.ehlo()
        username = os.getenv('INVITATION_SMTP_USER', '')
        if username:
            smtp.login(username, payment_secret('INVITATION_SMTP_PASSWORD'))
        if smtp.send_message(message):
            raise RuntimeError('Invitation delivery was not confirmed')

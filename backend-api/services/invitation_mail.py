"""Private invitation delivery. No links, passwords or message bodies are logged."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from html import escape
from urllib.parse import urlsplit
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

def send_invitation(recipient, link, activation_url, account_kind='secretary'):
    if account_kind not in ('secretary', 'patient', 'doctor'): raise ValueError('Unsupported invitation kind')
    config = configuration()
    message = EmailMessage()
    message['From'], message['To'] = config['sender'], recipient
    message['Subject'] = f'Set up your EHR Nexus {account_kind} account'
    if account_kind == 'doctor':
        message.set_content('Your clinic invited you to EHR Nexus. Do not forward this private email.\n\n'
            'Set your password and submit your professional details for administrator approval:\n'
            + activation_url + '\n\nYour invitation and password setup link expire. '
            'If you did not expect this invitation, ignore this email.')
        message.add_alternative(f'''<!doctype html><html lang="en"><body style="margin:0;padding:24px;background:#f1f5f9;font-family:Arial,sans-serif;color:#0f172a"><div style="max-width:560px;margin:auto;background:white;border-radius:16px;overflow:hidden"><div style="padding:24px;background:#134e4a;color:white;font-weight:bold;font-size:20px">EHR Nexus</div><div style="padding:28px"><h1>Set up your doctor account</h1><p>Your clinic has invited you to EHR Nexus. Choose your password and submit your professional details for administrator approval.</p><p><a href="{escape(activation_url, quote=True)}" style="display:inline-block;padding:15px 24px;border-radius:10px;background:#2563eb;color:white;text-decoration:none;font-weight:bold">Set up my account</a></p><p style="color:#64748b;font-size:13px">This invitation is private and expires. If you did not expect it, ignore this email.</p></div></div></body></html>''', subtype='html')
        deliver_message(message, config)
        return
    next_step = 'Submit your professional details for administrator approval' if account_kind == 'doctor' else 'Activate your account'
    action_label = 'Continue setup' if account_kind == 'doctor' else 'Activate my account'
    message.set_content('Your clinic invited you to EHR Nexus. Do not forward this private email.\n\n1. Set your own password using this Firebase setup link:\n'+link+'\n\n2. '+next_step+':\n'+activation_url+'\n\nThe clinic invitation expires after 48 hours; Firebase password links may expire sooner. Ask the clinic to resend if needed. If you were not expecting this invitation, ignore it.')
    local_setup = urlsplit(activation_url).hostname in ('localhost', '127.0.0.1')
    local_note = ('<p style="margin:20px 0 0;padding:14px;background:#fff7ed;border-radius:10px;color:#9a3412;font-size:14px;line-height:1.6"><strong>Local testing</strong><br>Complete activation on the computer running EHR Nexus. The activation link will not work on your phone.</p>' if local_setup else '')
    if local_setup:
        message.set_content(message.get_content() + '\nLocal testing: complete activation on the computer running EHR Nexus. The activation link will not work on your phone.\n')
    message.add_alternative(f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#0f172a">
<div style="display:none;max-height:0;overflow:hidden">Your clinic invitation is ready. Set your password, then activate your account.</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;background:#ffffff;border:1px solid #e2e8f0;border-radius:16px">
<tr><td style="padding:26px 24px;background:#134e4a;border-radius:16px 16px 0 0;color:#ffffff"><p style="margin:0;font-size:20px;font-weight:bold">EHR Nexus</p><p style="margin:6px 0 0;font-size:13px;color:#ccfbf1">Your clinic workspace</p></td></tr>
<tr><td style="padding:28px 24px"><h1 style="margin:0 0 12px;font-size:26px;line-height:1.25">You're invited to join your clinic</h1>
<p style="margin:0 0 24px;color:#475569;font-size:16px;line-height:1.6">Your clinic has invited you to create a {account_kind} account. Complete these two steps to get started.</p>
<h2 style="margin:0 0 8px;font-size:18px">1. Choose your password</h2><p style="margin:0 0 16px;color:#475569;font-size:15px;line-height:1.6">Create a private password using our secure sign-in service.</p>
<table role="presentation" cellspacing="0" cellpadding="0"><tr><td bgcolor="#2563eb" style="border-radius:10px"><a href="{escape(link, quote=True)}" style="display:inline-block;padding:15px 24px;color:#ffffff;text-decoration:none;font-size:16px;font-weight:bold">Set my password</a></td></tr></table>
<h2 style="margin:28px 0 8px;font-size:18px">2. {next_step}</h2><p style="margin:0 0 16px;color:#475569;font-size:15px;line-height:1.6">After saving your password, return to this email to continue your clinic setup.</p>
<table role="presentation" cellspacing="0" cellpadding="0"><tr><td bgcolor="#0f766e" style="border-radius:10px"><a href="{escape(activation_url, quote=True)}" style="display:inline-block;padding:15px 24px;color:#ffffff;text-decoration:none;font-size:16px;font-weight:bold">{action_label}</a></td></tr></table>
{local_note}
<p style="margin:24px 0 0;padding-top:20px;border-top:1px solid #e2e8f0;color:#64748b;font-size:13px;line-height:1.7">Your clinic invitation expires after 48 hours. The password setup link may expire sooner; contact your clinic for a new invitation if needed.</p>
<p style="margin:14px 0 0;color:#64748b;font-size:13px;line-height:1.7">This invitation is private. Do not forward it. If you weren't expecting it, you can ignore this email.</p>
</td></tr></table><p style="max-width:520px;margin:18px 0 0;color:#64748b;font-size:12px">EHR Nexus &middot; Clinic account invitation</p>
</td></tr></table></body></html>''', subtype='html')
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

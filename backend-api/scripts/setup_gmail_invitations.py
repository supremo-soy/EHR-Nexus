"""Interactive local Gmail setup; never print or pass credentials as arguments."""
import getpass
import os
from pathlib import Path
import re
import smtplib
import ssl
import tempfile

from dotenv import dotenv_values


def atomic_write(path, value):
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix='.gmail-setup-')
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(value)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    root = Path(__file__).resolve().parents[2]
    pointer = dotenv_values(root / 'backend-api' / '.env').get('NEXUS_ENV_FILE')
    if not pointer:
        raise ValueError('Private environment pointer is missing.')
    environment = Path(pointer)
    if not environment.is_absolute() or not environment.is_file() or root in environment.resolve().parents:
        raise ValueError('A private environment file outside the repository is required.')
    sender = 'ehrnexus.portal@gmail.com'
    print('Gmail invitation setup for ' + sender)
    print('Paste your Google App Password below. It will not be displayed.')
    password = re.sub(r'\s+', '', getpass.getpass('App Password: '))
    if not re.fullmatch(r'[A-Za-z]{16}', password):
        raise ValueError('Enter the 16-letter Google App Password, not your Gmail password.')
    print('Checking Gmail authentication (no email will be sent)...')
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=20, context=ssl.create_default_context()) as smtp:
        smtp.login(sender, password)
    secret = environment.parent / 'invitation-gmail.key'
    existing_origin = dotenv_values(environment).get('STAFF_INVITATION_ORIGIN') or 'http://localhost:5173'
    settings = {
        'STAFF_INVITATIONS_ENABLED': 'true',
        'STAFF_INVITATION_ORIGIN': existing_origin,
        'INVITATION_SMTP_HOST': 'smtp.gmail.com',
        'INVITATION_SMTP_PORT': '465',
        'INVITATION_SMTP_USER': sender,
        'INVITATION_MAIL_FROM': sender,
        'INVITATION_SMTP_PASSWORD_FILE': secret.as_posix(),
    }
    original = environment.read_text(encoding='utf-8-sig')
    keys = set(settings) | {'INVITATION_SMTP_PASSWORD'}
    lines = [line for line in original.splitlines()
             if not re.match(r'^\s*(?:export\s+)?(' + '|'.join(keys) + r')\s*=', line)]
    atomic_write(secret, password)
    atomic_write(environment, '\n'.join(lines) + '\n' + '\n'.join(f'{key}="{value}"' for key, value in settings.items()) + '\n')
    print('Gmail authenticated. Private configuration saved.')
    print('Restart EHR Nexus, then refresh Staff management.')
    print('Invitation links use the existing STAFF_INVITATION_ORIGIN; check it for your deployment.')


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt):
        print('Setup did not finish. Check the private file permissions, internet connection,')
        print('and App Password for ehrnexus.portal@gmail.com, then try again.')
        raise SystemExit(1)

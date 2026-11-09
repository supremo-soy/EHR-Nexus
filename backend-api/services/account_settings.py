"""Self-service account preferences and browser-session boundaries."""
import hashlib
import uuid
from services.clinical_contract import ClinicalError, object_payload, text

DEFAULT_PREFERENCES = {'screenTimeoutMinutes': 15, 'theme': 'system', 'textSize': 'normal', 'density': 'comfortable',
                       'documents': True, 'appointments': True, 'system': True, 'reminders': True}

def preferences(value):
    value = object_payload(value, DEFAULT_PREFERENCES)
    result = {**DEFAULT_PREFERENCES, **value}
    for name, choices in {'theme': ('system', 'light', 'dark'), 'textSize': ('normal', 'large', 'larger'), 'density': ('comfortable', 'compact')}.items():
        if result[name] not in choices: raise ClinicalError('Unsupported appearance preference')
    if type(result['screenTimeoutMinutes']) is not int or result['screenTimeoutMinutes'] not in (0, 5, 10, 15):
        raise ClinicalError('Screen timeout must be 5, 10 or 15 minutes, or disabled (0).')
    for name in ('documents', 'appointments', 'system', 'reminders'):
        if type(result[name]) is not bool: raise ClinicalError('Notification preferences must be true or false')
    return result

def account_view(row):
    stored = row.get('preferences') or {}
    safe = {key: stored.get(key, default) for key, default in DEFAULT_PREFERENCES.items()}
    return {'name': row.get('name', ''), 'phone': row.get('phone') or row.get('contactNumber') or row.get('mobileNumber') or '',
            'photoDataUrl': row.get('photoDataUrl', ''), 'preferences': safe, 'revision': row.get('settingsRevision', 0)}

def session_digest(uid, key):
    try:
        parsed = uuid.UUID(key)
        if parsed.version != 4 or str(parsed) != key: raise ValueError()
    except (ValueError, TypeError, AttributeError): raise ClinicalError('Invalid browser session', 401)
    return hashlib.sha256(f'{uid}:{key}'.encode()).hexdigest()

def bounded_text(value, label, maximum, required=False):
    value = text(value, label, required)
    if len(value) > maximum: raise ClinicalError(f'{label} is too long')
    return value

def client_label(agent):
    agent = agent or ''
    browser = 'Edge' if 'Edg/' in agent else 'Chrome' if 'Chrome/' in agent else 'Firefox' if 'Firefox/' in agent else 'Safari' if 'Safari/' in agent else 'Browser'
    platform = 'Android' if 'Android' in agent else 'iPhone / iPad' if any(part in agent for part in ('iPhone', 'iPad')) else 'Windows' if 'Windows' in agent else 'macOS' if 'Macintosh' in agent else 'Linux' if 'Linux' in agent else 'device'
    return f'{browser} on {platform}'

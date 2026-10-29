"""Small public error vocabulary; exception text is never a default message."""
import re
import uuid

def request_id(value=None):
    return value if isinstance(value,str) and re.fullmatch(r'[a-f0-9]{32}',value) else uuid.uuid4().hex

def generic_message(status):
    return {400:'Review the request details and try again.',401:'Please sign in again.',403:'Access denied.',
        404:'The requested record or page was not found.',405:'This request method is not supported.',
        409:'The record changed. Refresh before trying again.',413:'The request exceeds the allowed size.',
        415:'This file or request format is not supported.',422:'Review the required fields and accepted values.',
        428:'Confirm your sign-in before continuing.',429:'Too many requests. Wait before trying again.',500:'Service unavailable. Please retry.'}.get(status,
        'Service unavailable. Refresh records before retrying; a submitted change may already have completed.' if status>=500 else 'The request could not be completed.')

def safe_expected(message,status=400):
    if not isinstance(message,str) or not message.strip() or len(message)>600 or re.search(
        r'-----BEGIN |(?:sk|pk)_(?:test|live)_|whsk_|Bearer\s|https?://|(?:[A-Z]:[\\/]|/(?:home|tmp|var|Users)/)|Traceback|\b(?:password|secret|token)\s*[=:]',message,re.I):
        return generic_message(status)
    return message

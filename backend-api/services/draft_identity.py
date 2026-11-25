"""Stable owner-scoped private draft identity, shared by routes and worklists."""
import hashlib
import json


def draft_open(draft, at):
    """A saved, unexpired draft: a consultation in progress."""
    expires = draft.get('expiresAt')
    return bool(draft.get('formData')) and hasattr(expires, 'tzinfo') and expires > at


def draft_key(owner, patient_id):
    return hashlib.sha256(json.dumps([owner, patient_id], separators=(',', ':')).encode()).hexdigest()

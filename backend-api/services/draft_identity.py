"""Stable owner-scoped private draft identity, shared by routes and worklists."""
import hashlib
import json


def draft_key(owner, patient_id):
    return hashlib.sha256(json.dumps([owner, patient_id], separators=(',', ':')).encode()).hexdigest()

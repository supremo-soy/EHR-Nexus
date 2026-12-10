"""A clear answer when Firestore's daily free quota is used up.

Firestore raises ResourceExhausted (HTTP 429) once the day's reads or writes run out. Many routes
turn database errors into a generic "Service unavailable"; Python keeps the original error on
__cause__/__context__, so this looks through that chain and answers with one plain message instead.
The free quota resets at midnight US Pacific time, which is 4:00 PM in the Philippines.
"""
from flask import jsonify

CODE = 'DAILY_LIMIT'
MESSAGE = "EHR Nexus has reached today's usage limit. Service resumes at 4:00 PM (Philippine time)."


def exhausted(error):
    try:
        from google.api_core.exceptions import ResourceExhausted
    except ImportError:  # pragma: no cover - the backend always installs google-api-core
        return False
    seen = set()
    while error is not None and id(error) not in seen and len(seen) < 10:
        if isinstance(error, ResourceExhausted):
            return True
        seen.add(id(error))
        error = error.__cause__ or error.__context__
    return False


def response():
    return jsonify(status='error', message=MESSAGE, code=CODE), 429

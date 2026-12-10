"""Short reuse of the account and session documents for read-only page loads (Firestore read quota).

Every request re-reads users/{uid} and the application session document: two reads, even when a
page fires several requests at once. For GET requests outside the account endpoints, this keeps a
copy for AUTH_CACHE_SECONDS (0 = off, the default) inside one server process. All checks still run
on every request (disabled account, role, revocation, session lease and expiry); only the two
document reads are reused. Any request that is not cacheable (every change, every account endpoint)
clears all copies in its process, so changes apply at once there. The other server process can
keep a copy for at most AUTH_CACHE_SECONDS.
"""
import copy
import os
import threading
import time

_lock = threading.Lock()
_entries = {}
MAX_ENTRIES = 2000
UNCACHED_PREFIXES = ('account.',)


def seconds():
    try:
        value = float(os.getenv('AUTH_CACHE_SECONDS', '0'))
    except ValueError:
        return 0
    return value if 0 < value <= 300 else 0


def cacheable(method, endpoint):
    return seconds() > 0 and method == 'GET' and isinstance(endpoint, str) and not endpoint.startswith(UNCACHED_PREFIXES)


def get(uid, key):
    if not key:
        return None
    with _lock:
        entry = _entries.get((uid, key))
        if not entry:
            return None
        if entry[0] <= time.monotonic():
            _entries.pop((uid, key), None)
            return None
        # Copies, so a request that edits its profile dict cannot change the shared one.
        return copy.deepcopy(entry[1]), copy.deepcopy(entry[2])


def put(uid, key, profile, session):
    ttl = seconds()
    if not ttl or not key:
        return
    with _lock:
        if len(_entries) >= MAX_ENTRIES:
            now = time.monotonic()
            for item in [item for item, entry in _entries.items() if entry[0] <= now]:
                _entries.pop(item, None)
            if len(_entries) >= MAX_ENTRIES:
                _entries.clear()
        _entries[(uid, key)] = (time.monotonic() + ttl, copy.deepcopy(profile), copy.deepcopy(session))


def forget(uid):
    with _lock:
        for item in [item for item in _entries if item[0] == uid]:
            _entries.pop(item, None)


def clear():
    with _lock:
        _entries.clear()

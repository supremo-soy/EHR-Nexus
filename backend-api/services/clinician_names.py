"""Resolve missing clinician labels without guessing or changing clinical records."""
import logging
import re
from services.operations import record_reads


def clinician_name(profile, uid):
    if not isinstance(profile, dict) or profile.get('role') != 'Doctor':
        return None
    parts = ' '.join(str(profile.get(field) or '').strip() for field in ('f_name', 'm_name', 'l_name', 'suffix')).strip()
    for value in (profile.get('name'), parts, profile.get('displayName')):
        if not isinstance(value, str):
            continue
        value = ' '.join(value.split())
        if (value and value != uid and '@' not in value and not re.fullmatch(r'[A-Za-z0-9_-]{20,}', value)
                and value.casefold() not in ('unknown', 'none', 'user', 'unknown doctor', 'clinician not recorded', 'doctor not recorded')):
            return value
    return None


def has_clinician_name(row):
    for field in ('doctorName', 'doctor', 'clinicianName', 'providerName', 'prescribedBy'):
        value = row.get(field)
        if not isinstance(value, str):
            continue
        value = value.strip()
        if (value and value != row.get('doctorId') and '@' not in value and not re.fullmatch(r'[A-Za-z0-9_-]{20,}', value)
                and value.casefold() not in ('unknown', 'none', 'user', 'unknown doctor', 'clinician not recorded', 'doctor not recorded')):
            return True
    return False


def fill_missing_clinician_names(db, rows):
    ids = sorted({row.get('doctorId') for row in rows if isinstance(row.get('doctorId'), str)
                  and 0 < len(row['doctorId']) <= 240 and '/' not in row['doctorId']
                  and row['doctorId'] not in ('.', '..', 'unknown', 'None') and not has_clinician_name(row)})
    if not ids:
        return rows
    try:
        snapshots = db.get_all([db.collection('users').document(uid) for uid in ids],
                               field_paths=['role', 'name', 'displayName', 'f_name', 'm_name', 'l_name', 'suffix'])
        doctors = {snap.id: clinician_name(snap.to_dict(), snap.id) for snap in snapshots if snap.exists}
    except Exception:
        logging.getLogger('operations').warning('clinician_name_lookup_unavailable')
        return rows
    record_reads(len(ids))
    for row in rows:
        name = doctors.get(row.get('doctorId'))
        if name and not has_clinician_name(row):
            row['doctorName'] = name
            row['doctorNameSource'] = 'current-profile'
    return rows

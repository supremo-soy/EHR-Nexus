"""Explicit administrative identity links and reviewed, non-destructive merges."""
from firebase_admin import firestore
from services.clinical_contract import ClinicalError, atomic, read, canonical_patient_id, patient_input, object_payload, text


def retained_patient_context(db, patient_id, transaction=None):
    """Read identity for settlement/notices only; this never authorizes clinical writes."""
    try:
        pid, row = canonical_patient_id(db, patient_id, transaction, allow_archived=True)
    except ClinicalError as error:
        if error.status not in (404, 409): raise
        return None, {}, False
    from services.dashboard_metrics import visible_patient
    return pid, row, visible_patient(row)

def record_ids(db, patient_id, transaction=None, allow_archived=False):
    pid, _ = canonical_patient_id(db, patient_id, transaction, allow_archived=allow_archived)
    ids = {pid}
    pending = [pid]
    while pending:
        target = pending.pop()
        for snap in db.collection('patients').where('mergedInto', '==', target).limit(101).stream(transaction=transaction):
            if snap.id not in ids:
                ids.add(snap.id)
                pending.append(snap.id)
                if len(ids) > 100:
                    raise ClinicalError('Patient merge history needs administrative review', 409)
    return ids

def link_account(db, patient_id, account_id, actor_id):
    text(account_id, 'accountId', True)
    user_ref = db.collection('users').document(account_id)
    def link(tx):
        pid, patient = canonical_patient_id(db, patient_id, tx)
        user = read(user_ref, tx)
        if not user.exists or user.to_dict().get('role') != 'Patient':
            raise ClinicalError('Select a registered patient account')
        profile = user.to_dict()
        if profile.get('patientId') not in (None, '', pid) or patient.get('uid') not in (None, '', account_id):
            raise ClinicalError('An existing identity link requires reviewed reconciliation', 409)
        linked_profiles = db.collection('users').where('patientId', '==', pid).stream(transaction=tx)
        if any(snap.id != account_id and snap.to_dict().get('role') == 'Patient' for snap in linked_profiles):
            raise ClinicalError('Another protected account already points to this patient', 409)
        for linked_patient in db.collection('patients').where('uid', '==', account_id).stream(transaction=tx):
            if canonical_patient_id(db, linked_patient.id, tx)[0] != pid:
                raise ClinicalError('This account has another clinical identity; review duplicates first', 409)
        tx.update(user_ref, {'patientId': pid, 'identityLinkedBy': actor_id, 'identityLinkedAt': firestore.SERVER_TIMESTAMP})
        tx.update(db.collection('patients').document(pid), {'uid': account_id})
        return pid
    return atomic(db, link)

def merge_patients(db, source_id, target_id, payload, actor_id):
    payload = object_payload(payload, {'reason', 'reviewedPatient', 'expectedSourceVersion', 'expectedTargetVersion'})
    reason = text(payload.get('reason'), 'Merge review reason', True)
    if source_id == target_id:
        raise ClinicalError('Select distinct patient records')
    source_ref = db.collection('patients').document(source_id)
    def merge(tx):
        source = read(source_ref, tx)
        if not source.exists:
            raise ClinicalError('Source record not found', 404)
        old = source.to_dict()
        if old.get('mergedInto'):
            if old['mergedInto'] == target_id:
                return target_id
            raise ClinicalError('Source was already merged', 409)
        target_id_resolved, target = canonical_patient_id(db, target_id, tx)
        if target_id_resolved == source_id:
            raise ClinicalError('Merge would create a cycle')
        # Patient identities do not grant access across clinics. Require a
        # shared, non-conflicting clinic before merging registered records.
        def clinic_parts(row):
            return (str(row.get('clinicId') or '').strip(),
                    str(row.get('clinic') or row.get('clinicName') or '').strip().casefold())
        source_id_scope, source_name = clinic_parts(old)
        target_id_scope, target_name = clinic_parts(target)
        mismatched = ((source_id_scope and target_id_scope and source_id_scope != target_id_scope)
                      or (source_name and target_name and source_name != target_name))
        matched = ((source_id_scope and source_id_scope == target_id_scope)
                   or (source_name and source_name == target_name))
        unpartitioned = (not any((source_id_scope, source_name, target_id_scope, target_name))
                         and not any(db.collection('clinics').limit(1).stream(transaction=tx)))
        if mismatched or not (matched or unpartitioned):
            raise ClinicalError('Patient records must belong to the same clinic before merging', 409)
        if old.get('uid') and target.get('uid') and old['uid'] != target['uid']:
            raise ClinicalError('Different account identities require separate identity review', 409)
        account_ids = {value for value in (old.get('uid'), target.get('uid')) if value}
        for pid in (source_id, target_id_resolved):
            for profile in db.collection('users').where('patientId', '==', pid).stream(transaction=tx):
                if profile.to_dict().get('role') == 'Patient':
                    account_ids.add(profile.id)
        if len(account_ids) > 1:
            raise ClinicalError('Multiple protected account links require separate identity review', 409)
        from services.clinical_contract import patient_version
        if (payload.get('expectedSourceVersion') != patient_version(old)
                or payload.get('expectedTargetVersion') != patient_version(target)):
            raise ClinicalError('Patient information changed. Reload both records and review the merge again.', 409)
        changes = patient_input(payload.get('reviewedPatient', {}), target)
        from services.clinical_permissions import enforce_patient_changes, assert_merge_clinical_compatibility
        enforce_patient_changes('Administrator', target, changes)
        assert_merge_clinical_compatibility(old, {**target, **changes})
        uid = next(iter(account_ids), None)
        account_ref = db.collection('users').document(uid) if uid else None
        account = read(account_ref, tx) if account_ref else None
        if account and account.exists and account.to_dict().get('patientId') not in (None, source_id, target_id_resolved):
            raise ClinicalError('Account points to another record', 409)
        # Historical references, including signed encounters, are retained exactly.
        tx.update(source_ref, {'mergedInto': target_id_resolved, 'directoryStatus': 'merged', 'mergeReason': reason,
                             'mergedBy': actor_id, 'mergedAt': firestore.SERVER_TIMESTAMP})
        if 'email' in changes:  # keep the case-insensitive email key in step (duplicate-email checks use it)
            changes['emailKey'] = str(changes.get('email') or '').strip().casefold() or None
        tx.update(db.collection('patients').document(target_id_resolved), {**changes, **({'uid': uid} if uid else {}),
                    'updated_at': firestore.SERVER_TIMESTAMP})
        if account and account.exists:
            tx.update(account_ref, {'patientId': target_id_resolved})
        tx.create(db.collection('patient_merge_reviews').document(), {'sourceId': source_id, 'targetId': target_id_resolved,
                  'sourceSnapshot': old, 'targetSnapshot': target, 'reviewedPatient': changes, 'reason': reason,
                  'actorId': actor_id, 'created_at': firestore.SERVER_TIMESTAMP})
        return target_id_resolved
    return atomic(db, merge)

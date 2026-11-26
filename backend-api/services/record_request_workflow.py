"""Transactional request states and approval bound to an exact uploaded document."""
from datetime import datetime
from pathlib import Path
import hashlib
from flask import current_app
from firebase_admin import firestore
from services.clinical_contract import ClinicalError, CLINIC_TZ, atomic, read, text, object_payload
from services.uploads import filename_from_url

# A lab report is signed by a doctor like a certificate; only a medical records copy goes out unsigned.
COPY_TYPES = {'Medical Records'}
def needs_doctor(row):
    return row.get('type') not in COPY_TYPES

def history_entry(status, actor, profile, reason=''):
    return {'status': status, 'actorId': actor['uid'], 'actorName': profile.get('name') or actor['role'],
            'role': actor['role'], 'at': datetime.now(CLINIC_TZ).isoformat(), 'reason': reason}

def digest(url):
    filename = filename_from_url(url)
    root = Path(current_app.config['UPLOAD_FOLDER']).resolve()
    path = root / filename
    if path.is_symlink() or path.resolve().parent != root or not path.is_file():
        raise ClinicalError('The document is unavailable. Upload it again.', 409)
    return hashlib.sha256(path.read_bytes()).hexdigest()

def transition(db, actor, request_id, payload, legacy=False):
    data = object_payload(payload, {'action', 'expectedRevision', 'fileUrl', 'fileName', 'doctorId', 'reason', 'signedAcknowledged', 'dueDate', 'sourceType', 'sourceId', 'sourceFingerprint', 'profileFingerprint', 'clinicianStatement', 'expectedDraftDigest'})
    action = data.get('action')
    if data.get('fileUrl') and action not in ('prepare', 'approve') and not (legacy and action == 'release'):
        raise ClinicalError('Documents can only be attached during preparation or approval')
    expected = data.get('expectedRevision', 0)
    if isinstance(expected, bool) or not isinstance(expected, int) or expected < 0:
        raise ClinicalError('Invalid request revision')
    ref = db.collection('requests').document(request_id)
    def change(tx):
        snap = read(ref, tx)
        if not snap.exists: raise ClinicalError('Request not found', 404)
        old = snap.to_dict()
        from services.clinic_registration import require_patient_reference
        require_patient_reference(db, actor, old.get('patientId'), tx)
        revision = old.get('revision') or 0
        # Validate attachment ownership before replaying a legacy release.
        file_ref, file = None, {}
        if data.get('fileUrl'):
            file_ref = db.collection('uploaded_files').document(filename_from_url(data['fileUrl']))
            file_snap = read(file_ref, tx)
            file = file_snap.to_dict() if file_snap.exists else {}
            if file.get('ownerId') != actor['uid'] or file.get('state') != 'unattached':
                raise ClinicalError('The attachment is unavailable to this actor', 403)
            from services.upload_clearance import require_clean
            require_clean(db,filename_from_url(data['fileUrl']),tx,metadata=file)
        if expected != revision:
            raise ClinicalError('Request changed. Reload it before continuing.', 409)
        if old.get('status') in ('Released', 'Declined'):
            raise ClinicalError('This request is closed. Reload its details.', 409)
        profile_snap = read(db.collection('users').document(actor['uid']), tx)
        profile = profile_snap.to_dict() if profile_snap.exists else {}
        if profile.get('role') != actor['role'] or profile.get('isActive', True) is not True:
            raise ClinicalError('Account permissions changed. Sign in again before continuing.', 403)
        staff = actor['role'] in ('Secretary', 'Administrator')
        assigned = actor['role'] == 'Doctor' and old.get('assignedDoctorId') == actor['uid']
        if (assigned or staff and action=='decline') and action in ('approve','return','decline') and 'expectedDraftDigest' in data and (not isinstance(data['expectedDraftDigest'],str) or len(data['expectedDraftDigest'])!=64 or data['expectedDraftDigest']!=old.get('draftDigest')):
            raise ClinicalError('Prepared document changed. Reload and review it again.',409)
        status = old.get('status') or 'Pending Review'
        reason = text(data.get('reason', ''), 'Reason')
        if len(reason) > 3000: raise ClinicalError('Reason must be 3,000 characters or fewer')
        changes = {}
        recovery = None
        superseded = False
        if action == 'due':
            from services.request_tracking import due_date
            if not staff: raise ClinicalError('Only the front desk can change a target date', 403)
            changes['dueDate'] = due_date(data.get('dueDate'))
            reason = text(reason, 'Reason for changing the target date', True)
        elif action == 'start':
            if not staff: raise ClinicalError('Only the front desk can start processing', 403)
            reopen = status == 'Approved' and ((needs_doctor(old) and not old.get('approval')) or (not needs_doctor(old) and not old.get('finalFileUrl')))
            if status not in ('Pending Review', 'Pending') and not reopen:
                raise ClinicalError('This request is already being processed', 409)
            status = 'Processing'
        elif action == 'recover':
            if not staff: raise ClinicalError('Only the front desk can recover document preparation', 403)
            if status not in ('Awaiting Doctor Approval', 'Approved'):
                raise ClinicalError('Only an unreleased prepared document can be recovered', 409)
            reason = text(reason, 'Reason for document recovery', True)
            url = old.get('finalFileUrl') if status == 'Approved' else old.get('draftFileUrl')
            expected_digest = old.get('finalDigest') if status == 'Approved' else old.get('draftDigest')
            unavailable = not url
            if url:
                try:
                    unavailable = digest(url) != expected_digest
                    if not unavailable:
                        from services.upload_clearance import require_clean
                        require_clean(db, filename_from_url(url), tx)
                except ClinicalError as error:
                    if error.status not in (404, 409, 423): raise
                    unavailable = True
            if not unavailable:
                raise ClinicalError('The document is available. Use normal review and release actions.', 409)
            recovery = {key: old.get(key) for key in ('status', 'draftFileUrl', 'draftDigest', 'draftSource',
                'finalFileUrl', 'finalDigest', 'approval')}
            status = 'Processing'
            changes.update(assignedDoctorId=None, assignedDoctorName=None, draftSource=None,
                draftFileUrl=None, draftFileName=None, draftDigest=None, approval=None,
                finalFileUrl=None, finalFileName=None, finalDigest=None)
        elif action == 'reopen':
            if not staff: raise ClinicalError('Only the front desk can reopen reviewer preparation', 403)
            if status != 'Awaiting Doctor Approval':
                raise ClinicalError('Only an unapproved request awaiting its reviewer can be reopened', 409)
            reviewer_id = old.get('assignedDoctorId')
            reviewer = read(db.collection('users').document(reviewer_id or 'missing'), tx)
            reviewer_profile = reviewer.to_dict() if reviewer.exists else {}
            if (reviewer_profile.get('role') == 'Doctor' and reviewer_profile.get('isActive', True) is True
                    and not reviewer_profile.get('pendingInvitationId')):
                raise ClinicalError('The assigned doctor is active. Ask them to return the document for changes.', 409)
            reason = text(reason, 'Reason for reopening reviewer preparation', True)
            status = 'Processing'
            changes.update(assignedDoctorId=None, assignedDoctorName=None, draftSource=None,
                           approval=None, finalFileUrl=None, finalFileName=None, finalDigest=None)
        elif action == 'decline':
            if not (staff or assigned): raise ClinicalError('You cannot decline this request', 403)
            if status == 'Approved': raise ClinicalError('An approved document cannot be declined through this workflow', 409)
            reason = text(reason, 'Decline reason', True)
            status = 'Declined'; changes['declineReason'] = reason
        elif action == 'prepare':
            if not staff: raise ClinicalError('Only the front desk can prepare a request', 403)
            if status != 'Processing': raise ClinicalError('Start processing before preparing the document', 409)
            if not file_ref: raise ClinicalError('Attach the document for review')
            superseded = bool(old.get('draftFileUrl') and old.get('draftFileUrl') != data['fileUrl'])
            changes.update(draftSource=None, approval=None, finalFileUrl=None, finalFileName=None, finalDigest=None)
            if data.get('sourceId'):
                from services.request_drafts import load_source
                source = load_source(db, old, data.get('sourceType'), data['sourceId'], tx)
                if source['fingerprint'] != data.get('sourceFingerprint'):
                    raise ClinicalError('Source record changed. Generate a new draft.', 409)
                if data.get('sourceType') == 'consultation' and needs_doctor(old) and source.get('doctorId') != data.get('doctorId'):
                    raise ClinicalError('Select the doctor who finalized the source consultation')
                changes['draftSource'] = {'type': data['sourceType'], 'id': data['sourceId'], 'fingerprint': source['fingerprint'], 'date': source['date']}
            changes.update(draftFileUrl=data['fileUrl'], draftFileName=file.get('originalFilename') or data.get('fileName') or 'Document', draftDigest=digest(data['fileUrl']))
            if needs_doctor(old):
                doctor_id = text(data.get('doctorId'), 'Reviewing doctor', True)
                doctor_snap = read(db.collection('users').document(doctor_id), tx)
                doctor = doctor_snap.to_dict() if doctor_snap.exists else {}
                if doctor.get('role') != 'Doctor' or doctor.get('isActive', True) is not True:
                    raise ClinicalError('Select an active reviewing doctor')
                changes.update(assignedDoctorId=doctor_id, assignedDoctorName=doctor.get('name') or 'Doctor')
                status = 'Awaiting Doctor Approval'
            else:
                changes.update(finalFileUrl=data['fileUrl'], finalFileName=changes['draftFileName'], finalDigest=changes['draftDigest'])
                status = 'Approved'
        elif action in ('approve', 'return'):
            if not assigned: raise ClinicalError('Only the assigned doctor can review this request', 403)
            if status != 'Awaiting Doctor Approval': raise ClinicalError('This request is not awaiting doctor review', 409)
            if action == 'approve' and digest(old.get('draftFileUrl')) != old.get('draftDigest'):
                raise ClinicalError('The review document changed. Ask the front desk to prepare it again.', 409)
            if action == 'return':
                reason = text(reason, 'Reason for changes', True)
                status = 'Processing'
            else:
                if old.get('draftSource'):
                    from services.request_drafts import load_source
                    provenance = old['draftSource']
                    source = load_source(db, old, provenance['type'], provenance['id'], tx)
                    if source['fingerprint'] != provenance['fingerprint']:
                        raise ClinicalError('Source record changed. Return the request for a new draft.', 409)
                if not file_ref or not data['fileUrl'].lower().endswith('.pdf'):
                    raise ClinicalError('Upload the signed final PDF for approval')
                if data.get('signedAcknowledged') is not True:
                    raise ClinicalError('Confirm that you reviewed and signed the final document')
                if not profile.get('name') or not profile.get('signatureUrl') or not (profile.get('prcNumber') or profile.get('license')):
                    raise ClinicalError('Complete your doctor name, license number and saved signature in your profile before approving', 409)
                if data.get('profileFingerprint'):
                    from services.request_drafts import profile_fingerprint
                    if data['profileFingerprint'] != profile_fingerprint(profile):
                        raise ClinicalError('Your signature profile changed. Generate the final document again.', 409)
                file_digest = digest(data['fileUrl'])
                changes.update(finalFileUrl=data['fileUrl'], finalFileName=file.get('originalFilename') or data.get('fileName') or 'Signed document', finalDigest=file_digest,
                    approval={'doctorId': actor['uid'], 'doctorName': profile['name'], 'license': profile.get('prcNumber') or profile.get('license'),
                              'signatureSnapshot': profile['signatureUrl'], 'at': datetime.now(CLINIC_TZ).isoformat(), 'fileDigest': file_digest,
                              'signedAcknowledged': True})
                status = 'Approved'
                if data.get('clinicianStatement'):
                    changes['approval']['clinicianStatement'] = text(data['clinicianStatement'], 'Clinician statement', True)
        elif action == 'release':
            if not staff: raise ClinicalError('Only the front desk can release a request', 403)
            if legacy and not needs_doctor(old) and old.get('workflowVersion', 0) < 2 and file_ref:
                changes.update(finalFileUrl=data['fileUrl'], finalFileName=file.get('originalFilename') or data.get('fileName') or 'Document', finalDigest=digest(data['fileUrl']))
            elif status != 'Approved':
                raise ClinicalError('The document must be prepared and approved before release', 409)
            final_url = changes.get('finalFileUrl') or old.get('finalFileUrl')
            final_digest = changes.get('finalDigest') or old.get('finalDigest')
            if not final_url or digest(final_url) != final_digest:
                raise ClinicalError('The final document is unavailable or changed. Release blocked.', 409)
            from services.upload_clearance import require_clean
            require_clean(db,filename_from_url(final_url),tx)
            if needs_doctor(old) and (not old.get('approval') or old['approval'].get('fileDigest') != final_digest):
                raise ClinicalError('Doctor approval of this exact signed document is required', 409)
            changes.update(fileUrl=final_url, fileName=changes.get('finalFileName') or old.get('finalFileName'), releasedAt=datetime.now(CLINIC_TZ).isoformat())
            status = 'Released'
        else:
            raise ClinicalError('Unsupported request action')
        history = list(old.get('history') or [])
        if len(history) >= 200: raise ClinicalError('Request history needs administrative review', 409)
        history.append(history_entry(status, actor, profile, reason))
        if recovery is not None:
            history[-1].update(event='Unavailable document returned to preparation', previousStatus=old.get('status'))
        if action == 'reopen':
            history[-1].update(event='Reopened after reviewer became unavailable', previousDoctorId=old.get('assignedDoctorId'))
        if action == 'due': history[-1].update(event='Target date changed', dueDate=changes['dueDate'])
        if status in ('Released', 'Declined'): changes['closedAt'] = datetime.now(CLINIC_TZ).isoformat()
        changes.update(status=status, history=history, revision=revision + 1, workflowVersion=2, updated_at=firestore.SERVER_TIMESTAMP)
        from services.request_tracking import notification_plan, write_notifications
        plan = notification_plan(db, tx, {**old, **changes}, request_id, revision + 1, 'generate' if data.get('sourceId') else action)
        archive = None
        if recovery is not None or superseded:
            from services.request_document_history import prepare_archive
            archive = prepare_archive(db, tx, ref, old, actor, reason, revision,
                'unavailable-document' if recovery is not None else 'document-replacement')
        # All reads and file checks finish before the first transactional write.
        if archive is not None:
            archive_ref, archive_row, metadata_updates = archive
            tx.create(archive_ref, archive_row)
            for metadata_ref, metadata_changes in metadata_updates: tx.update(metadata_ref, metadata_changes)
        tx.update(ref, changes)
        if file_ref:
            tx.update(file_ref, {'state': 'linked', 'requestId': request_id, 'patientId': old.get('patientId')})
        write_notifications(db, tx, plan)
        return {**old, **{k: v for k, v in changes.items() if k != 'updated_at'}}
    return atomic(db, change)

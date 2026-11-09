"""Assigned Doctor readers; exact prepared/released bytes, no preparation authority."""
import hashlib
from services.clinical_contract import ClinicalError, document_id
from services.request_drafts import load_source, profile_fingerprint


def assigned(db, actor, key):
    document_id(key, 'requestId')
    snap=db.collection('requests').document(key).get()
    if not snap.exists:raise ClinicalError('Request not found',404)
    row=snap.to_dict()
    profile=db.collection('users').document(actor['uid']).get().to_dict() or {}
    if actor['role']!='Doctor' or profile.get('role')!='Doctor' or profile.get('isActive',True) is not True or row.get('assignedDoctorId')!=actor['uid']:
        raise ClinicalError('This request is unavailable to this doctor',403)
    from services.clinic_registration import require_patient_reference
    require_patient_reference(db, actor, row.get('patientId'))
    return row,profile


def review(db, actor, key):
    from routes.requests import request_view
    row,profile=assigned(db,actor,key)
    source=None;source_available=False
    if row.get('draftSource') and row.get('status')=='Awaiting Doctor Approval':
        provenance=row['draftSource']
        try:
            source=load_source(db,row,provenance.get('type'),provenance.get('id'))
            source_available=source['fingerprint']==provenance.get('fingerprint')
        except ClinicalError as error:
            if error.status not in (400,403,404,409):raise
    visible=request_view(row,key)
    if isinstance(visible.get('approval'),dict):visible['approval']={k:v for k,v in visible['approval'].items() if k!='signatureSnapshot'}
    return {'status':'success','request':visible,
            'profileFingerprint':profile_fingerprint(profile),
            'signer':{'name':profile.get('name'),'license':profile.get('prcNumber') or profile.get('license'),'signatureAvailable':bool(profile.get('signatureUrl'))},
            'source':source,'sourceCurrent':source_available,'canGenerateFinal':bool(row.get('draftSource')) and source_available}


def document(db, actor, key, version):
    from services.uploads import filename_from_url
    from services.upload_clearance import require_clean
    row,_=assigned(db,actor,key)
    if version not in ('draft','final'):raise ClinicalError('Choose draft or final document')
    url=row.get(version+'FileUrl');expected=row.get(version+'Digest')
    if not url or not expected:raise ClinicalError('This document version is unavailable',409)
    raw=require_clean(db,filename_from_url(url))
    if hashlib.sha256(raw).hexdigest()!=expected:raise ClinicalError('Document changed. Return it for preparation or contact the front desk.',409)
    if version=='final' and (row.get('approval') or {}).get('fileDigest')!=expected:
        raise ClinicalError('The final document has no matching approval',409)
    return raw,filename_from_url(url)

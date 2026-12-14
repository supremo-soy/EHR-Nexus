"""Atomic, repeatable encounter completion. No external IO in transactions."""
from datetime import datetime
import hashlib
import json
from firebase_admin import firestore
from services.clinical_contract import (ClinicalError, atomic, read, object_payload,
    canonical_patient_id, patient_input, patient_view, soap_input, text, CLINIC_TZ)
from services.scheduling import normalize, prepare_booking, write_locks


def prescriber_registration(profile):
    """The prescriber's PRC number (or license / registration), or '' when none is recorded."""
    for key in ('prcNumber', 'license'):
        value = profile.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ''

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def order_rows(patient_id, patient, doctor, encounter_id, medications, labs):
    if not isinstance(medications, list) or not isinstance(labs, list) or len(medications) + len(labs) > 100:
        raise ClinicalError('Orders must be lists with at most 100 entries')
    from services.prescription_contract import proposed
    meds = proposed(medications, complete=True)
    base = {'patientId': patient_id, 'patient': patient.get('name'), 'doctorId': doctor['uid'],
            'doctorName': doctor.get('name') or doctor.get('email'), 'consultationId': encounter_id,
            'schemaVersion': 2, 'status': 'pending', 'date': datetime.now(CLINIC_TZ).date().isoformat(),
            'created_at': firestore.SERVER_TIMESTAMP}
    rows = []
    if meds:
        rows.append((f'{encounter_id}-rx', {**base, 'type': 'Prescription', 'medications': meds,
                     'details': '; '.join(m['name'] for m in meds), 'prescriptionId': f'RX-{encounter_id}',
                     'documentStatus': 'pending'}))
    for index, lab in enumerate(labs):
        lab = object_payload(lab, {'id', 'name', 'priority', 'printImpression', 'printRecentResults'})
        # The doctor's choice of what the printed request shows (diagnosis; earlier verified results).
        for option in ('printImpression', 'printRecentResults'):
            if option in lab and type(lab[option]) is not bool:
                raise ClinicalError(f'{option} must be true or false')
        rows.append((f'{encounter_id}-lab-{index}', {**base, 'type': 'Laboratory Request',
                     'details': text(lab.get('name'), 'Lab test', True), 'priority': lab.get('priority', 'Routine'),
                     'printImpression': lab.get('printImpression', False), 'printRecentResults': lab.get('printRecentResults', False)}))
    return rows

def complete_encounter(db, user, payload, consultation_id=None):
    payload = object_payload(payload, {'idempotencyKey', 'consultationId', 'patientId', 'soap',
        'finalDiagnosis', 'aiData', 'appointmentId', 'expectedRevision', 'patientUpdate',
        'medications', 'labs', 'followUp', 'medicationReview'})
    key = text(payload.get('idempotencyKey'), 'idempotencyKey', True)
    if len(json.dumps(payload).encode()) > 256 * 1024:
        raise ClinicalError('Completion request exceeds 256 KB')
    if 'aiData' in payload and not isinstance(payload['aiData'], dict):
        raise ClinicalError('aiData must be an object')
    if len(key) > 128:
        raise ClinicalError('idempotencyKey exceeds 128 characters')
    command_id = digest([user['uid'], key])
    try:
        fingerprint = digest(payload)
    except (ValueError, TypeError):
        raise ClinicalError('Completion contains unsupported or nonfinite values') from None
    consultation_id = consultation_id or payload.get('consultationId') or command_id[:32]
    ref = db.collection('consultations').document(consultation_id)
    receipt_ref = db.collection('encounter_commands').document(command_id)
    def commit(tx):
        receipt = read(receipt_ref, tx)
        if receipt.exists:
            if receipt.to_dict()['fingerprint'] != fingerprint or receipt.to_dict()['consultationId'] != consultation_id:
                raise ClinicalError('This completion key was already used for different content', 409)
            return receipt.to_dict()['outcome']
        snap = read(ref, tx)
        old = snap.to_dict() if snap.exists else {}
        if old and old.get('doctorId') != user['uid']:
            raise ClinicalError('Only the encounter doctor may sign', 403)
        if old.get('status') == 'Finalized':
            raise ClinicalError('Encounter is already signed; reload its completion receipt', 409)
        if old and payload.get('expectedRevision') != old.get('revision', 0):
            raise ClinicalError('Consultation changed; reload before signing', 409)
        requested_pid = payload.get('patientId', old.get('patientId'))
        pid, patient = canonical_patient_id(db, requested_pid, tx)
        from services.clinic_registration import require_patient_clinic
        require_patient_clinic(db, user, patient, tx)
        if not old:
            from services.subscriptions import blocked, patient_clinic_id
            reason = blocked(db, patient_clinic_id(patient), tx)
            if reason:
                # Read-only: only a consultation that was already open can be finished.
                from services.draft_identity import draft_key, draft_open
                from services.patient_identity import record_ids
                from services.appointment_billing import now
                drafts = [read(db.collection('clinical_drafts').document(draft_key(user['uid'], alias)), tx).to_dict() or {}
                          for alias in sorted({pid, requested_pid, *record_ids(db, pid, tx)})]
                if not any(draft_open(draft, now()) for draft in drafts):
                    raise ClinicalError(reason, 403)
        if old and canonical_patient_id(db, old.get('patientId'), tx)[0] != pid:
            raise ClinicalError('Encounter patient cannot be changed')
        soap = soap_input(payload.get('soap', old.get('soap', {})), complete=True)
        diagnosis = text(payload.get('finalDiagnosis', old.get('finalDiagnosis', '')), 'Final diagnosis', True)
        update = patient_input(payload.get('patientUpdate', {}), patient)
        # Demographics are edited independently; signing accepts only current clinical findings.
        if set(payload.get('patientUpdate', {})) - {'vitals', 'allergies', 'allergyStatus', 'allergyDetails', 'activeProblems', 'chronicConditions', 'cardiovascularInputs', 'sexAtBirth', 'isPregnant', 'bloodType'}:
            raise ClinicalError('Encounter patientUpdate accepts clinical findings only')
        appointment_id = payload.get('appointmentId', old.get('appointmentId'))
        appointment_ref = None
        appointment_clinic = ''
        appointment_locks = []
        if old.get('appointmentId') and appointment_id != old['appointmentId']:
            raise ClinicalError('Encounter appointment cannot be changed')
        if appointment_id:
            appointment_ref = db.collection('appointments').document(appointment_id)
            appointment = read(appointment_ref, tx)
            row = appointment.to_dict() if appointment.exists else {}
            if not row.get('patientId') or canonical_patient_id(db, row.get('patientId'), tx)[0] != pid or row.get('doctorId') != user['uid']:
                raise ClinicalError('Appointment must belong to this patient and doctor', 409)
            if row.get('status') not in ('pending', 'confirmed', 'approved'):
                raise ClinicalError('Appointment is not open for this encounter', 409)
            if row.get('paymentVersion') == 1 and row.get('paymentStatus') != 'paid':
                raise ClinicalError('The appointment payment has not been verified', 409)
            appointment_clinic = (row.get('feeQuote') or {}).get('clinicName') or row.get('clinicName') or ''
            # Completion retains the reservation; no scheduling query is needed.
        rows = order_rows(pid, patient, user, ref.id, payload.get('medications', []), payload.get('labs', []))
        reviewed = None
        if payload.get('medications'):
            from services.prescribing import build_review, require_review
            report, medication_lock, medication_revision = build_review(db, pid, payload['medications'], payload.get('patientUpdate'), tx)
            reviewed = require_review(report, payload.get('medicationReview'))
        doctor_doc = read(db.collection('users').document(user['uid']), tx)
        doctor_snapshot = doctor_doc.to_dict() or {}
        # A prescription must identify a licensed prescriber (same rule as certificates).
        if any(order.get('type') == 'Prescription' for _, order in rows):
            missing = [label for label, ok in (('PRC number', prescriber_registration(doctor_snapshot)),
                                               ('PTR number', str(doctor_snapshot.get('ptrNumber') or '').strip())) if not ok]
            if missing:
                raise ClinicalError(f"Add your {' and '.join(missing)} in Settings > Professional details before signing a prescription.", 409)
        follow = payload.get('followUp')
        follow_ref = None
        if follow:
            follow = object_payload(follow, {'date', 'time', 'durationMinutes', 'reason'})
            follow_ref = db.collection('appointments').document(f'{ref.id}-followup')
            follow = normalize({**follow, 'patientId': pid, 'patientName': patient.get('name'),
                                'doctorId': user['uid'], 'type': 'Follow-up', 'status': 'confirmed'})
            appointment_locks = prepare_booking(db, tx, follow, follow_ref.id)
        from services.appointment_notifications import notification_plan, write_notifications
        follow_notifications = notification_plan(db, tx, {**follow, 'revision': 1}, follow_ref.id, user['uid']) if follow_ref else []
        now = firestore.SERVER_TIMESTAMP
        # Keep current-visit measurements distinct from previously recorded vitals.
        # The patient profile retains fields that were not measured in this visit.
        snapshot = {key: {**patient, **update}.get(key) for key in ('allergies', 'allergyDetails', 'allergyStatus', 'activeProblems', 'chronicConditions', 'cardiovascularInputs', 'sexAtBirth', 'isPregnant', 'bloodType')}
        snapshot['vitals'] = dict(update.get('vitals') or {})
        from flask import current_app
        clinic_snapshot = dict(current_app.config.get('CLINIC_DOCUMENT_INFO') or {'name': 'Clinic details not recorded', 'address': '', 'contact': ''})
        selected_clinic = appointment_clinic or patient.get('clinicName') or patient.get('clinic') or ''
        managed_ids = doctor_snapshot.get('managedClinicIds') or []
        matched_registered = False
        for clinic_id in managed_ids:
            from services.clinic_registration import clinic_ref
            registered = read(clinic_ref(db, clinic_id), tx)
            clinic_row = registered.to_dict() if registered.exists else {}
            if not clinic_row.get('pendingDoctorInvitation') and ((selected_clinic and selected_clinic in (clinic_row.get('name'), clinic_id)) or (not selected_clinic and len(managed_ids) == 1)):
                clinic_snapshot = {field: clinic_row.get(field, '') for field in ('name', 'address', 'contact')}
                matched_registered = True
                break
        if not matched_registered and isinstance(selected_clinic, str) and selected_clinic.strip():
            name = selected_clinic.strip()
            if str(clinic_snapshot.get('name') or '').strip().casefold() != name.casefold():
                clinic_snapshot = {'name': name, 'address': '', 'contact': ''}
        prescription_snapshot = {'doctor': {field: doctor_snapshot.get(field, '') for field in
                                 ('name', 'credentials', 'specialty', 'prcNumber', 'ptrNumber', 'license', 'signatureUrl')},
                                 'patient': {field: patient_view(snapshot, pid).get(field) for field in ('name', 'age', 'ageProvenance', 'gender', 'mrn')}, 'clinic': clinic_snapshot}
        person = prescription_snapshot['patient']
        if not person.get('name'):
            person['name'] = ' '.join(str(snapshot.get(key) or '').strip() for key in ('firstName', 'lastName')).strip() or None
        if not person.get('gender') and snapshot.get('sex'):
            person['gender'] = snapshot.get('sex')
        for _, order in rows:
            if order['type'] == 'Prescription':
                order['prescriptionSnapshot'] = prescription_snapshot
        if 'temp' not in snapshot['vitals']:
            snapshot['vitals'].pop('temperatureUnit', None)
        record_update = dict(update)
        if 'email' in record_update:  # keep the case-insensitive email key in step
            record_update['emailKey'] = str(record_update.get('email') or '').strip().casefold() or None
        if 'vitals' in update:
            record_update['vitals'] = {**(patient.get('vitals') or {}), **snapshot['vitals']}
        outcome = {'consultationId': ref.id, 'status': 'Finalized', 'orderIds': [key for key, _ in rows],
                   'followUpId': follow_ref.id if follow_ref else None,
                   'documentStatus': 'pending' if payload.get('medications') else 'not-required',
                   'revision': old.get('revision', 0) + 1}
        signed = {**old, 'schemaVersion': 2, 'patientId': pid, 'doctorId': user['uid'], 'encounterDate': datetime.now(CLINIC_TZ).date().isoformat(),
                  'soap': soap, 'finalDiagnosis': diagnosis, 'status': 'Finalized', 'date': old.get('date', now),
                  'doctorName': text(doctor_snapshot.get('name', ''), 'Doctor name'),
                  'aiData': payload.get('aiData', old.get('aiData', {})), 'appointmentId': appointment_id,
                  'encounterAge': patient_view(patient, pid)['age'], 'ageProvenance': patient_view(patient, pid)['ageProvenance'],
                  'finalizedBy': user['uid'], 'finalizedAt': now, 'updated_at': now,
                  'clinicalSnapshot': snapshot,
                  'vitalSnapshotSource': 'current-encounter-entry',
                  'clinicalSnapshotReviewedBy': user['uid'], 'clinicalSnapshotReviewedAt': now,
                  'prescribingReviewId': ref.id if reviewed else None,
                  'revision': outcome['revision'], 'completion': outcome, 'completionKey': command_id}
        tx.set(ref, signed)
        tx.update(db.collection('patients').document(pid), {**record_update, 'lastVisit': datetime.now(CLINIC_TZ).date().isoformat(), 'updated_at': now})
        if appointment_ref:
            tx.update(appointment_ref, {'status': 'completed', 'bookingStatus': 'completed', 'consultationId': ref.id, 'completed_at': now})
        if follow_ref:
            tx.create(follow_ref, {**follow, 'created_at': now, 'createdBy': user['uid'], 'revision': 1})
        write_notifications(db, tx, follow_notifications)
        write_locks(tx, appointment_locks)
        if reviewed:
            tx.set(medication_lock, {'revision': medication_revision + 1, 'updated_at': now})
            tx.create(db.collection('prescribing_reviews').document(ref.id), {**reviewed, 'doctorId': user['uid'], 'consultationId': ref.id, 'reviewedAt': now})
        if rows:
            # One notice for the whole visit (prescription and tests together), to the patient only.
            from services.workflow_notifications import prepare as order_notice, write_plan
            write_plan(db, tx, order_notice('order', {**rows[0][1], 'patientId': pid}, rows[0][0], 1, 'issued', user['uid']))
        for order_id, row in rows:
            tx.create(db.collection('orders').document(order_id), row)
            if row['type'] == 'Prescription':
                for index, med in enumerate(row['medications']):
                    tx.create(db.collection('medications').document(f'{order_id}-{index}'), {
                        **med, 'patientId': pid, 'consultationId': ref.id, 'prescriptionId': row['prescriptionId'],
                        'status': 'Active', 'created_at': now, 'startDate': row['date'],
                        'doctorId': user['uid'], 'prescribedBy': text(doctor_snapshot.get('name', ''), 'Prescriber name'),
                        'orderId': order_id})
                tx.create(db.collection('document_jobs').document(order_id), {
                    'orderId': order_id, 'patientId': pid, 'doctorId': user['uid'], 'status': 'pending',
                    'prescription': {k: v for k, v in row.items() if k != 'created_at'},
                    'doctor': doctor_snapshot, 'patient': prescription_snapshot['patient'],
                    'clinic': clinic_snapshot, 'created_at': now})
        tx.create(receipt_ref, {'fingerprint': fingerprint, 'consultationId': ref.id, 'outcome': outcome, 'created_at': now})
        tx.create(db.collection('auditLogs').document(), {'action': 'FINALIZE_CONSULTATION', 'userId': user['uid'], 'role': user['role'],
                  'resource': f'consultations/{ref.id}', 'timestamp': now, 'commandId': command_id})
        return outcome
    return atomic(db, commit)

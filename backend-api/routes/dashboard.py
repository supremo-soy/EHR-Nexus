import os
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, STAFF_ROLES
from services.dashboard_metrics import metrics, visible_patient
from services.operations import bounded_rows

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES)
def get_dashboard_stats():
    try:
        db = firestore.client()
        from services.clinic_registration import patient_in_clinics, scoped_patient_rows
        clinics, visible = scoped_patient_rows(db, request.user)
        profile = db.collection('users').document(request.user['uid']).get()
        clinic_id = (profile.to_dict() or {}).get('clinicId') if profile.exists else None
        clinic_id = clinic_id or os.getenv('CLINIC_ID')
        if os.getenv('DASHBOARD_MATERIALIZED', 'false').lower() == 'true':
            from services.dashboard_reports import read_report
            report = read_report(db, request.user, clinic_id)
            if clinics is not None:
                for field in ('upNext', 'recentPatients', 'alerts'):
                    report[field] = [row for row in report.get(field, []) if visible({'patientId': row.get('patientId') or row.get('id')})]
            return jsonify(report), 200
        def rows(collection, doctor_scope=False):
            query = db.collection(collection)
            if clinic_id:
                query = query.where('clinicId', '==', clinic_id)
            if doctor_scope and request.user['role'] == 'Doctor':
                query = query.where('doctorId', '==', request.user['uid'])
            return [{**doc.to_dict(), 'id': doc.id} for doc in bounded_rows(query)]
        # Canonical results only; legacy results must be reviewed/migrated first.
        appointments, consultations, orders = rows('appointments', True), rows('consultations', True), rows('orders', True)
        if request.user['role'] == 'Doctor':
            cohort = sorted({row['patientId'] for row in appointments + consultations + orders if row.get('patientId')})
            if len(cohort) > int(os.getenv('LEGACY_QUERY_LIMIT', '1000')):
                raise ValueError('Dashboard cohort requires an aggregate migration')
            patients = [{**doc.to_dict(), 'id': doc.id} for doc in db.get_all([db.collection('patients').document(pid) for pid in cohort]) if doc.exists] if cohort else []
            # Resolve only this doctor's referenced merge chains, in bounded batches.
            known = {row['id'] for row in patients}
            for _ in range(32):
                missing = sorted({row.get('mergedInto') for row in patients if row.get('mergedInto')} - known)
                if not missing:
                    break
                if len(known) + len(missing) > int(os.getenv('LEGACY_QUERY_LIMIT', '1000')):
                    raise ValueError('Dashboard identity cohort requires an aggregate migration')
                known.update(missing)
                patients.extend({**doc.to_dict(), 'id': doc.id} for doc in db.get_all([db.collection('patients').document(pid) for pid in missing]) if doc.exists)
            # Fetch reverse merge links in batches rather than re-reading every
            # patient and issuing a separate query for each identity.
            roots = [row['id'] for row in patients if visible_patient(row) and (not clinic_id or row.get('clinicId') == clinic_id)]
            owners = {pid: pid for pid in roots}
            counts = {pid: 1 for pid in roots}
            pending = roots
            expanded = set()
            while pending:
                targets = sorted(set(pending) - expanded)
                pending = []
                expanded.update(targets)
                for start in range(0, len(targets), 30):
                    query = db.collection('patients').where('mergedInto', 'in', targets[start:start + 30])
                    for doc in bounded_rows(query):
                        row = {**doc.to_dict(), 'id': doc.id}
                        owner = owners[row['mergedInto']]
                        if doc.id not in owners:
                            owners[doc.id] = owner
                            counts[owner] += 1
                            if counts[owner] > 100:
                                raise ValueError('Patient merge history needs administrative review')
                        if doc.id not in expanded:
                            pending.append(doc.id)
                        if doc.id not in known:
                            known.add(doc.id)
                            if len(known) > int(os.getenv('LEGACY_QUERY_LIMIT', '1000')):
                                raise ValueError('Dashboard identity cohort requires an aggregate migration')
                            patients.append(row)
            cohort = sorted(known)
            labs = []
            for start in range(0, len(cohort), 30):
                query = db.collection('laboratory').where('patientId', 'in', cohort[start:start + 30])
                if clinic_id: query = query.where('clinicId', '==', clinic_id)
                labs.extend({**doc.to_dict(), 'id': doc.id} for doc in bounded_rows(query))
                if len(labs) > int(os.getenv('LEGACY_QUERY_LIMIT', '1000')): raise ValueError('Dashboard review workload requires an aggregate migration')
        else:
            patients, labs = rows('patients'), rows('laboratory')
        if clinics is not None:
            if request.user['role'] == 'Doctor':
                # The cohort above already loaded these patient documents.
                # Resolve their clinic from that request-local snapshot instead
                # of fetching the same patient once more for every record.
                by_id = {row['id']: row for row in patients}
                check_visible = visible
                def visible(row):
                    pid = row.get('patientId') or row.get('patient_id')
                    seen = set()
                    for _ in range(10):
                        if not isinstance(pid, str) or pid not in by_id or pid in seen:
                            return check_visible(row)
                        seen.add(pid)
                        patient = by_id[pid]
                        if not patient_in_clinics(patient, clinics):
                            return False
                        if not patient.get('mergedInto'):
                            return patient_in_clinics(patient, clinics)
                        pid = patient['mergedInto']
                    return check_visible(row)
            patients = [row for row in patients if patient_in_clinics(row, clinics)]
            appointments, consultations, labs, orders = (
                [row for row in collection if visible(row)] for collection in (appointments, consultations, labs, orders))
        return jsonify(metrics(patients, appointments, consultations, labs, orders, request.user, clinic_id)), 200
    except Exception:
        return jsonify(status='error', message='Dashboard records are unavailable. Please retry.'), 503

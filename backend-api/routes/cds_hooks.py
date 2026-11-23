"""Read-only CDS cards backed by the same limited medication screening rules."""
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, CLINICAL_ROLES, patient_access_error
from services.prescribing import build_review
from services.clinical_contract import ClinicalError, canonical_patient_id, clinical_errors, patient_view
from clinical_core.safety import medication_review

cds_hooks_bp = Blueprint('cds_hooks', __name__)
db = firestore.client()

@cds_hooks_bp.route('/patient-view', methods=['POST'])
@requires_auth
@requires_role(CLINICAL_ROLES)
@clinical_errors
def patient_view_hook():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise ClinicalError('The request must be a JSON object.')
    patient_id = data.get('patientId')
    if not patient_id:
        return jsonify(cards=[]), 200
    denied = patient_access_error(patient_id)
    if denied:
        return denied
    report, _, _ = build_review(db, patient_id, [])
    _, patient = canonical_patient_id(db, patient_id)
    patient = patient_view(patient, report['patientId'])
    review = medication_review(report['activeMedications'], [], (patient.get('allergies') or []) + (patient.get('allergyDetails') or []))
    cards = [{'summary': c['title'], 'detail': c['description'] + ' ' + c['recommendation'],
              'indicator': 'critical' if c['severity'] == 'CRITICAL' else 'warning',
              'source': {'label': 'Limited ingredient screening ' + review['ruleVersion']}} for c in review['conflicts']]
    cards.append({'summary': 'Medication screening requires clinical review', 'detail': review['coverage'],
                  'indicator': 'info', 'source': {'label': review['ruleVersion']}})
    return jsonify(cards=cards), 200

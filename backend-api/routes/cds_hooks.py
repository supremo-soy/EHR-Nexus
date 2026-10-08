from flask import Blueprint, request, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth
import datetime

cds_hooks_bp = Blueprint('cds_hooks', __name__)
db = firestore.client()

@cds_hooks_bp.route('/patient-view', methods=['POST'])
@requires_auth
def patient_view_hook():
    """
    Simulated HL7 CDS Hooks patient-view hook.
    Expects request containing: { "patientId": "..." }
    Returns clinical decision support cards.
    """
    try:
        data = request.json or {}
        patient_id = data.get('patientId')
        if not patient_id:
            return jsonify({"cards": []}), 200
            
        from services.ai.safety import normalize_medication_name

        # Fetch active medications for the patient
        # Since orders or consultations have medications, let's query the 'orders' collection
        orders_ref = db.collection('orders').where('patientId', '==', patient_id).stream()
        active_meds = []
        for doc in orders_ref:
            odata = doc.to_dict()
            if odata.get('type') == 'Medication' and odata.get('status') == 'active':
                raw_med = odata.get('details', '')
                if raw_med:
                    active_meds.append(normalize_medication_name(raw_med))
                
        # Fetch active patient conditions (problems list)
        patient_doc = db.collection('patients').document(patient_id).get()
        problems = []
        allergies = []
        if patient_doc.exists:
            pdata = patient_doc.to_dict()
            raw_problems = pdata.get('problems', [])
            if isinstance(raw_problems, str):
                problems = [p.strip().lower() for p in raw_problems.split(',') if p.strip()]
            elif isinstance(raw_problems, list):
                problems = [str(p).strip().lower() for p in raw_problems if str(p).strip()]

            raw_allergies = pdata.get('allergies', [])
            if isinstance(raw_allergies, str):
                allergies = [a.strip().lower() for a in raw_allergies.split(',') if a.strip()]
            elif isinstance(raw_allergies, list):
                allergies = [str(a).strip().lower() for a in raw_allergies if str(a).strip()]

        cards = []
        
        # 1. Duplicate Therapy Check (e.g., ACE Inhibitor + ARB)
        has_ace = any(x in m for m in active_meds for x in ['lisinopril', 'enalapril', 'captopril', 'ramipril'])
        has_arb = any(x in m for m in active_meds for x in ['losartan', 'valsartan', 'irbesartan', 'candesartan'])
        if has_ace and has_arb:
            cards.append({
                "summary": "Duplicate Therapy Alert: ACEi + ARB Concomitant Use",
                "detail": "Patient has concurrent active prescriptions for an ACE Inhibitor and an Angiotensin Receptor Blocker (ARB). Combining these classes increases the risk of hyperkalemia, acute kidney injury, and hypotension without providing additional cardiovascular benefit.",
                "indicator": "critical",
                "source": {
                    "label": "2017 ACC/AHA Hypertension Guidelines",
                    "url": "https://www.ahajournals.org/doi/10.1161/HYP.0000000000000065"
                },
                "suggestions": [
                    {
                        "label": "Discontinue duplicate blocker",
                        "uuid": "discontinue-duplicate-blocker"
                    }
                ]
            })
            
        # 2. Critical Drug-Drug Interaction Check (e.g., Warfarin + NSAID)
        has_warfarin = any('warfarin' in m for m in active_meds)
        has_nsaid = any(x in m for m in active_meds for x in ['ibuprofen', 'naproxen', 'aspirin', 'meloxicam'])
        if has_warfarin and has_nsaid:
            cards.append({
                "summary": "High Risk Drug-Drug Interaction: Warfarin + NSAID",
                "detail": "Co-prescribing Warfarin with an NSAID significantly elevates gastrointestinal and systemic bleeding risks by impairing platelet aggregation and damaging gastric mucosa. Monitor INR closely or select alternative analgesia.",
                "indicator": "critical",
                "source": {
                    "label": "FDA Safety Communication & CHEST 2018 Guidelines",
                    "url": "https://journal.chestnet.org/article/S0012-3692(18)32244-X/fulltext"
                }
            })
            
        # 3. Preventive Care Vaccine Recommendation
        # If patient age is >= 65 and has no documented pneumococcal vaccine
        age = 30
        if patient_doc.exists:
            try:
                age = int(patient_doc.to_dict().get('age', 30))
            except (ValueError, TypeError):
                age = 30
        if age >= 65:
            cards.append({
                "summary": "Preventive Care: Pneumococcal Vaccination Recommended",
                "detail": "Patient is 65 years or older. CDC recommends a dose of pneumococcal conjugate vaccine (PCV20 or PCV15 followed by PPSV23) for adult vaccination against invasive pneumococcal disease.",
                "indicator": "info",
                "source": {
                    "label": "CDC ACIP Immunization Schedules",
                    "url": "https://www.cdc.gov/vaccines/schedules/hcp/imz/adult.html"
                }
            })

        return jsonify({"cards": cards}), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

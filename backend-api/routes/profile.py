from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role

profile_bp = Blueprint('profile', __name__)

@profile_bp.route('', methods=['GET'])
@profile_bp.route('/', methods=['GET'])
@requires_auth
def get_profile():
    """Fetch the authenticated user's profile."""
    try:
        user = request.user
        uid = user.get('uid')
            
        db = firestore.client()
        user_ref = db.collection('users').document(uid)
        doc = user_ref.get()
        
        profile = None
        if doc.exists:
            profile = doc.to_dict()
            profile['id'] = doc.id
            
        if not profile:
            # Return template based on decoded token if document not found
            profile = {
                "id": uid,
                "email": user.get('email'),
                "role": user.get('role', 'Patient'),
                "name": "Unknown User"
            }
            
        return jsonify(profile), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@profile_bp.route('', methods=['POST'])
@profile_bp.route('/', methods=['POST'])
@requires_auth
def update_profile():
    """Update or create the user's profile."""
    try:
        data = request.json
        user = request.user
        uid = user.get('uid')
            
        db = firestore.client()
        user_ref = db.collection('users').document(uid)
        doc = user_ref.get()
        
        profile_data = {
            "email": user.get('email'),
            "role": user.get('role', 'Patient'),
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        # Only update name if provided, otherwise keep existing or use default for new
        if 'name' in data:
            profile_data['name'] = data['name']
        elif not doc.exists:
            profile_data['name'] = 'Unknown User'
        
        # Add other optional fields
        patient_fields = [
            'firstName', 'middleName', 'lastName', 'suffixName', 'birthdate', 
            'civilStatus', 'gender', 'mobileNumber', 'bloodType', 
            'allergies', 'chronicDiseases', 'occupation', 'guardianName', 'isPregnant'
        ]
        doctor_fields = ['specialty', 'license', 'extension', 'phone', 'availability', 'affiliations', 'prcNumber', 'ptrNumber', 'signatureUrl']
        for field in doctor_fields + patient_fields:
            if field in data:
                profile_data[field] = data[field]
        
        if doc.exists:
            # Update existing
            user_ref.update(profile_data)
            profile_data['id'] = uid
        else:
            # Create new
            profile_data['created_at'] = firestore.SERVER_TIMESTAMP
            user_ref.set(profile_data)
            profile_data['id'] = uid
            
        # Sync to patients collection if role is Patient
        if user.get('role', 'Patient') == 'Patient':
            patient_ref = db.collection('patients').document(uid)
            if patient_ref.get().exists:
                patient_update = {}
                if 'firstName' in data: patient_update['f_name'] = data['firstName']
                if 'middleName' in data: patient_update['m_name'] = data['middleName']
                if 'lastName' in data: patient_update['l_name'] = data['lastName']
                if 'name' in data: 
                    patient_update['name'] = data['name']
                    patient_update['name_lowercase'] = data['name'].lower()
                if 'birthdate' in data:
                    try:
                        from datetime import datetime
                        bdate = datetime.strptime(data['birthdate'], '%Y-%m-%d')
                        today = datetime.today()
                        patient_update['age'] = today.year - bdate.year - ((today.month, today.day) < (bdate.month, bdate.day))
                        patient_update['birthdate'] = data['birthdate']
                    except Exception: 
                        pass
                if 'gender' in data: patient_update['gender'] = data['gender']
                if 'mobileNumber' in data: patient_update['contactNumber'] = data['mobileNumber']
                if 'bloodType' in data: patient_update['bloodType'] = data['bloodType']
                if 'allergies' in data: 
                    if isinstance(data['allergies'], str):
                        patient_update['allergies'] = [a.strip() for a in data['allergies'].split(',') if a.strip()]
                    elif isinstance(data['allergies'], list):
                        patient_update['allergies'] = data['allergies']
                if 'chronicDiseases' in data: patient_update['chronicDiseases'] = data['chronicDiseases']
                if 'occupation' in data: patient_update['occupation'] = data['occupation']
                if 'guardianName' in data: patient_update['guardianName'] = data['guardianName']
                if 'isPregnant' in data: patient_update['isPregnant'] = data['isPregnant']
                if 'civilStatus' in data: patient_update['civilStatus'] = data['civilStatus']
                if 'suffixName' in data: patient_update['suffixName'] = data['suffixName']
                
                if patient_update:
                    patient_ref.update(patient_update)
            
        response_data = profile_data.copy()
        response_data.pop('created_at', None)
        response_data.pop('updated_at', None)
            
        return jsonify({
            "status": "success",
            "message": "Profile updated successfully",
            "profile": response_data
        }), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action
from utils.validators import validate_schema, whitelist_fields

patients_bp = Blueprint('patients', __name__)
db = firestore.client()

@patients_bp.route('/', methods=['GET'])
@requires_auth
@requires_role(['Doctor', 'Secretary', 'Administrator'])
def get_patients():
    """Retrieve all patients, optionally filtered by search term or status, with cursor-based pagination."""
    try:
        search_query = request.args.get('search', '').lower()
        status_filter = request.args.get('status')
        page_size_arg = request.args.get('pageSize')
        start_after_id = request.args.get('startAfter')
        paginate_flag = request.args.get('paginate')
        
        is_paginated = (paginate_flag == 'true') or bool(start_after_id) or (page_size_arg is not None)
        
        try:
            page_size = int(page_size_arg) if page_size_arg else 50
        except ValueError:
            page_size = 50
            
        page_size = min(max(1, page_size), 100)
        
        patients_ref = db.collection('patients')
        query = patients_ref
        
        if search_query:
            # Native prefix matching using name_lowercase
            query = query.where('name_lowercase', '>=', search_query)\
                         .where('name_lowercase', '<=', search_query + '\uf8ff')
        
        if status_filter:
            query = query.where('status', '==', status_filter)
            
        if start_after_id:
            start_after_doc = patients_ref.document(start_after_id).get()
            if start_after_doc.exists:
                query = query.start_after(start_after_doc)
                
        # Fetch 1 extra to determine has_more when paginated
        fetch_limit = page_size + 1 if is_paginated else 50
        docs = list(query.limit(fetch_limit).stream())
        
        has_more = False
        if is_paginated and len(docs) > page_size:
            has_more = True
            docs = docs[:page_size]
            
        patients = []
        for doc in docs:
            patient_data = doc.to_dict()
            if patient_data.get('isDeleted') and request.args.get('includeArchived') != 'true':
                continue
            patient_data['id'] = doc.id
            patients.append(patient_data)
            
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'READ_ALL_PATIENTS', 'patients')
            
        if is_paginated:
            next_cursor = patients[-1]['id'] if (patients and has_more) else None
            return jsonify({
                "patients": patients,
                "hasMore": has_more,
                "nextCursor": next_cursor,
                "pageSize": page_size
            }), 200
            
        return jsonify(patients), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Secretary', 'Administrator'])
def create_patient():
    """Create a new patient."""
    try:
        data = request.json
        
        is_valid, error_msg = validate_schema(
            data=data,
            required_fields=['f_name', 'l_name', 'age', 'gender'],
            type_map={'f_name': str, 'm_name': str, 'l_name': str, 'name': str, 'age': int, 'gender': str, 'contactNumber': str, 'allergies': list}
        )
        if not is_valid:
            # Fallback for old tests / frontend calls that might still use 'name'
            if 'name' in data and not ('f_name' in data and 'l_name' in data):
                parts = data['name'].split()
                data['f_name'] = parts[0] if parts else ""
                data['l_name'] = parts[-1] if len(parts) > 1 else ""
                data['m_name'] = " ".join(parts[1:-1]) if len(parts) > 2 else ""
            else:
                return jsonify({"status": "error", "message": error_msg}), 400
                
        f_name = data.get('f_name', '').strip()
        m_name = data.get('m_name', '').strip()
        l_name = data.get('l_name', '').strip()
        
        name_parts = [f_name]
        if m_name: name_parts.append(m_name)
        name_parts.append(l_name)
        full_name = " ".join(name_parts)
            
        new_patient = {
            "f_name": f_name,
            "m_name": m_name,
            "l_name": l_name,
            "name": full_name,  # Backwards compatibility
            "name_lowercase": full_name.lower(),
            "age": data.get('age'),
            "gender": data.get('gender'),
            "contactNumber": data.get('contactNumber', ''),
            "status": data.get('status', 'Active'),
            "lastVisit": "Never",
            "created_at": firestore.SERVER_TIMESTAMP,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        # If an explicit ID is provided, check for existing document to prevent silent overwrite
        patient_id = data.get('id')
        if patient_id:
            existing_doc = db.collection('patients').document(patient_id).get()
            if existing_doc.exists:
                return jsonify({"status": "error", "message": f"Patient with ID '{patient_id}' already exists."}), 409
            db.collection('patients').document(patient_id).set(new_patient)
            new_patient['id'] = patient_id
        else:
            update_time, doc_ref = db.collection('patients').add(new_patient)
            new_patient['id'] = doc_ref.id
            
        # Prevent JSON serialization error for Sentinel object
        response_data = new_patient.copy()
        response_data.pop('created_at', None)
        response_data.pop('updated_at', None)
            
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_PATIENT', f"patients/{new_patient['id']}")

        return jsonify({"status": "success", "patient": response_data}), 201
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
def get_patient(patient_id):
    """Get a specific patient by ID."""
    try:
        user = request.user
        role = user.get('role')
        uid = user.get('uid', user.get('user_id', 'unknown'))
        
        if role == 'Patient' and uid != patient_id:
            return jsonify({"status": "error", "message": "Access denied. Insufficient permissions."}), 403

        doc_ref = db.collection('patients').document(patient_id)
        doc = doc_ref.get()
        if doc.exists:
            patient_data = doc.to_dict()
            patient_data['id'] = doc.id
            
            user = request.user
            uid = user.get('uid', user.get('user_id', 'unknown'))
            log_action(uid, user.get('email'), user.get('role'), 'READ_PATIENT', f"patients/{patient_id}")
            
            return jsonify(patient_data), 200
        else:
            # Fallback: Check if they are a registered user without a clinical record yet
            user_doc = db.collection('users').document(patient_id).get()
            if user_doc.exists:
                user_data = user_doc.to_dict()
                if user_data.get('role') == 'Patient':
                    # Auto-initialize clinical record
                    patient_data = {
                        "f_name": user_data.get('f_name', ''),
                        "m_name": user_data.get('m_name', ''),
                        "l_name": user_data.get('l_name', ''),
                        "name": user_data.get('name', 'Unknown Patient'),
                        "email": user_data.get('email', ''),
                        "age": 30,
                        "gender": "Unknown",
                        "contactNumber": "",
                        "allergies": ["None Known"],
                        "status": "active"
                    }
                    db.collection('patients').document(patient_id).set(patient_data)
                    patient_data['id'] = patient_id
                    return jsonify(patient_data), 200
            
            return jsonify({"status": "error", "message": "Patient not found"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/<patient_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor', 'Secretary', 'Administrator'])
def update_patient(patient_id):
    """Update a specific patient."""
    try:
        data = request.json
        
        is_valid, error_msg = validate_schema(
            data=data,
            type_map={'name': str, 'age': int, 'gender': str, 'contactNumber': str, 'allergies': list, 'status': str}
        )
        if not is_valid:
            return jsonify({"status": "error", "message": error_msg}), 400
            
        if 'vitals' in data:
            from utils.validators import validate_vitals
            is_vitals_valid, vitals_err = validate_vitals(data['vitals'])
            if not is_vitals_valid:
                return jsonify({"status": "error", "message": vitals_err}), 400
            
        allowed_patient_fields = [
            'name', 'name_lowercase', 'age', 'gender', 'dob', 'contact', 
            'email', 'address', 'vitals', 'allergies', 'chronicConditions', 
            'bloodType', 'status', 'emergencyContact', 'notes', 'medicalHistory'
        ]
        sanitized_data = whitelist_fields(data, allowed_patient_fields)
        if not sanitized_data and 'vitals' not in data:
            return jsonify({"status": "error", "message": "No valid patient fields to update"}), 400

        sanitized_data['updated_at'] = firestore.SERVER_TIMESTAMP
        if 'name' in sanitized_data:
            sanitized_data['name_lowercase'] = sanitized_data['name'].lower()
        
        doc_ref = db.collection('patients').document(patient_id)
        if doc_ref.get().exists:
            doc_ref.update(sanitized_data)
            
            user = request.user
            uid = user.get('uid', user.get('user_id', 'unknown'))
            log_action(uid, user.get('email'), user.get('role'), 'UPDATE_PATIENT', f"patients/{patient_id}")
            
            return jsonify({"status": "success", "message": "Patient updated successfully"}), 200
        else:
            return jsonify({"status": "error", "message": "Patient not found"}), 404
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/<patient_id>', methods=['DELETE'])
@requires_auth
@requires_role(['Administrator'])
def delete_patient(patient_id):
    """Soft delete a patient to preserve clinical records and HIPAA retention rules."""
    try:
        doc_ref = db.collection('patients').document(patient_id)
        if not doc_ref.get().exists:
            return jsonify({"status": "error", "message": "Patient not found"}), 404

        doc_ref.update({
            "isDeleted": True,
            "status": "Archived",
            "deleted_at": firestore.SERVER_TIMESTAMP
        })
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'DELETE_PATIENT', f"patients/{patient_id}")
        return jsonify({"status": "success", "message": "Patient archived successfully"}), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

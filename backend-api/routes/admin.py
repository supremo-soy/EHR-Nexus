from services.clinical_contract import atomic
from flask import Blueprint, jsonify, request
from firebase_admin import auth as firebase_auth, firestore
from utils.auth import requires_auth, requires_role, KNOWN_ROLES
from datetime import datetime

admin_bp = Blueprint('admin', __name__)
db = firestore.client()

@admin_bp.route('/users', methods=['GET'])
@requires_auth
@requires_role(['Administrator'])
def get_users():
    try:
        # Fetch from Firestore 'users' collection to get roles and info
        users_ref = db.collection('users')
        from services.operations import bounded_rows
        docs = bounded_rows(users_ref)
        
        users_list = []
        for doc in docs:
            user_data = doc.to_dict()
            user_data['id'] = doc.id
            # Handle non-serializable datetimes
            if 'createdAt' in user_data and hasattr(user_data['createdAt'], 'timestamp'):
                user_data['createdAt'] = user_data['createdAt'].timestamp() * 1000
            elif 'createdAt' in user_data:
                user_data['createdAt'] = str(user_data['createdAt'])
                
            users_list.append(user_data)
            
        return jsonify({
            "status": "success",
            "data": users_list
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@admin_bp.route('/users', methods=['POST'])
@requires_auth
@requires_role(['Administrator'])
def create_user():
    data = request.json
    try:
        email = data.get('email')
        password = data.get('password')
        role = data.get('role')
        if role not in KNOWN_ROLES:
            return jsonify({'status': 'error', 'message': 'Invalid role'}), 400
        
        f_name = data.get('f_name', '').strip()
        m_name = data.get('m_name', '').strip()
        l_name = data.get('l_name', '').strip()
        
        # Build backwards-compatible name
        legacy_name = data.get('name', '')
        if legacy_name:
            legacy_name = legacy_name.strip()
        if f_name and l_name:
            name_parts = [f_name]
            if m_name: name_parts.append(m_name)
            name_parts.append(l_name)
            name = " ".join(name_parts)
        elif legacy_name:
            name = legacy_name
            parts = name.split()
            f_name = parts[0] if parts else ""
            l_name = parts[-1] if len(parts) > 1 else ""
            m_name = " ".join(parts[1:-1]) if len(parts) > 2 else ""
        else:
            name = None
        
        if not all([email, password, role, name, f_name, l_name]):
            return jsonify({"status": "error", "message": "Missing required fields (email, password, role, f_name, l_name)"}), 400
            
        # Create user in Firebase Auth
        user_record = firebase_auth.create_user(
            email=email,
            password=password,
            display_name=name
        )
        
        # Set custom claims (optional but good practice)
        firebase_auth.set_custom_user_claims(user_record.uid, {'role': role})
        
        # Add to Firestore
        user_data = {
            'uid': user_record.uid,
            'email': email,
            'f_name': f_name,
            'm_name': m_name,
            'l_name': l_name,
            'name': name,  # For backwards compatibility with older system modules
            'role': role,
            'createdAt': firestore.SERVER_TIMESTAMP,
            'isActive': True
        }
        
        if role == 'Patient':
            patient_data = {
                'f_name': f_name,
                'm_name': m_name,
                'l_name': l_name,
                'name': name,
                'name_lowercase': name.lower() if name else "",
                'email': email,
                'status': 'Active',
                'age': None,
                'gender': 'unknown',
                'contactNumber': '',
                'lastVisit': None,
                'created_at': firestore.SERVER_TIMESTAMP,
                'updated_at': firestore.SERVER_TIMESTAMP
            }
            from services.clinical_contract import patient_input
            patient_data = {**patient_data, **patient_input({'f_name': f_name, 'm_name': m_name, 'l_name': l_name, 'email': email}, create=True)}
            user_data['patientId'] = user_record.uid
        def persist(tx):
            tx.create(db.collection('users').document(user_record.uid), user_data)
            if role == 'Patient': tx.create(db.collection('patients').document(user_record.uid), patient_data)
        try:
            atomic(db, persist)
        except Exception:
            # Compensate an Auth account created before its audited DB profile.
            firebase_auth.delete_user(user_record.uid)
            raise
        
        user_data['id'] = user_record.uid
        user_data['createdAt'] = None # Remove non-serializable object for JSON response
        
        return jsonify({
            "status": "success",
            "message": f"User {email} created successfully",
            "data": user_data
        }), 201
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@admin_bp.route('/users/<uid>', methods=['PATCH'])
@requires_auth
@requires_role(['Administrator'])
def update_user(uid):
    data = request.json
    try:
        updates = {}
        if 'role' in data and data['role'] not in KNOWN_ROLES:
            return jsonify({'status': 'error', 'message': 'Invalid role'}), 400
        if 'isActive' in data and not isinstance(data['isActive'], bool):
            return jsonify({'status': 'error', 'message': 'isActive must be boolean'}), 400
        if 'isActive' in data:
            updates['isActive'] = data['isActive']
            # Also disable/enable in Firebase Auth
            firebase_auth.update_user(uid, disabled=not data['isActive'])
            
        if 'role' in data:
            updates['role'] = data['role']
            firebase_auth.set_custom_user_claims(uid, {'role': data['role']})
            
        if updates:
            atomic(db, lambda tx: tx.update(db.collection('users').document(uid), updates))
            firebase_auth.revoke_refresh_tokens(uid)
            
        return jsonify({"status": "success", "message": "User updated successfully"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@admin_bp.route('/audit-logs', methods=['GET'])
@requires_auth
@requires_role(['Administrator'])
def get_audit_logs():
    try:
        user_id = request.args.get('userId')
        action = request.args.get('action')
        limit = min(max(int(request.args.get('limit', 50)), 1), 100)
        
        logs_ref = db.collection('auditLogs')
        
        query = logs_ref
        if user_id:
            query = query.where('userId', '==', user_id)
        if action:
            query = query.where('action', '==', action)
            
        query = query.order_by('timestamp', direction=firestore.Query.DESCENDING).limit(limit)
        docs = query.stream()
        
        logs = []
        for doc in docs:
            log_data = doc.to_dict()
            log_data['id'] = doc.id
            if 'timestamp' in log_data and hasattr(log_data['timestamp'], 'isoformat'):
                log_data['timestamp'] = log_data['timestamp'].isoformat()
            elif 'timestamp' in log_data:
                log_data['timestamp'] = str(log_data['timestamp'])
            logs.append(log_data)
            
        return jsonify({
            "status": "success",
            "data": logs
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

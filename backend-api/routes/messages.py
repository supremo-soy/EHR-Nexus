from flask import Blueprint, request, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

messages_bp = Blueprint('messages', __name__)
db = firestore.client()

@messages_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Patient', 'Doctor'])
def send_message():
    """Send a message between Patient and Doctor."""
    try:
        data = request.json
        required_fields = ['receiverId', 'content']
        if not all(k in data for k in required_fields):
            return jsonify({"status": "error", "message": "Missing required fields"}), 400

        sender_user = request.user
        sender_uid = sender_user.get('uid', sender_user.get('user_id'))
        sender_role = sender_user.get('role')
        
        receiver_id = data['receiverId']
        content = data['content']

        # Enforce rule: Patient can only message a doctor if they had an appointment
        if sender_role == 'Patient':
            docs2 = db.collection('appointments').where('patientId', '==', sender_uid).stream()
            has_any = len(list(docs2)) > 0
            if not has_any:
                 return jsonify({"status": "error", "message": "You must have a prior appointment to message a doctor."}), 403

        new_message = {
            "senderId": sender_uid,
            "senderName": sender_user.get('name', sender_user.get('email', 'Unknown')),
            "senderRole": sender_role,
            "receiverId": receiver_id,
            "content": content,
            "timestamp": firestore.SERVER_TIMESTAMP,
            "read": False
        }

        update_time, doc_ref = db.collection('messages').add(new_message)
        new_message['id'] = doc_ref.id
        
        # log_action(sender_uid, sender_user.get('email'), sender_role, 'SEND_MESSAGE', f"messages/{doc_ref.id}")

        new_message.pop('timestamp', None)
        return jsonify({"status": "success", "message": new_message}), 201

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@messages_bp.route('/<user_id>', methods=['GET'])
@requires_auth
def get_messages(user_id):
    """Get conversation between logged-in user and user_id"""
    try:
        current_user = request.user
        current_uid = current_user.get('uid', current_user.get('user_id'))
        
        # Messages where current is sender and user_id is receiver
        sent_docs = db.collection('messages') \
            .where('senderId', '==', current_uid) \
            .where('receiverId', '==', user_id) \
            .stream()
            
        # Messages where current is receiver and user_id is sender
        received_docs = db.collection('messages') \
            .where('senderId', '==', user_id) \
            .where('receiverId', '==', current_uid) \
            .stream()
            
        messages = []
        for doc in sent_docs:
            msg = doc.to_dict()
            msg['id'] = doc.id
            messages.append(msg)
            
        for doc in received_docs:
            msg = doc.to_dict()
            msg['id'] = doc.id
            messages.append(msg)
            
        # Sort by timestamp
        messages.sort(key=lambda x: x.get('timestamp', 0).timestamp() if hasattr(x.get('timestamp'), 'timestamp') else 0)
        
        for m in messages:
             m.pop('timestamp', None)
             
        return jsonify(messages), 200

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

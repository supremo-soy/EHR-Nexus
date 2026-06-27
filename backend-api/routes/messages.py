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
        data = request.json or {}
        # Support both 'content' (legacy) and 'text' (frontend)
        content = data.get('content', data.get('text'))
        receiver_id = data.get('receiverId')
        
        if not receiver_id or not content:
            return jsonify({"status": "error", "message": "Missing required fields (receiverId and content/text)"}), 400

        sender_user = request.user
        sender_uid = sender_user.get('uid', sender_user.get('user_id'))
        sender_role = sender_user.get('role')
        
        # Enforce rule: Patient can only message a doctor if they had an appointment together
        if sender_role == 'Patient':
            # Strict verification of prior appointment with the specific doctor, optimized via .limit(1)
            docs2 = db.collection('appointments') \
                      .where('patientId', '==', sender_uid) \
                      .where('doctorId', '==', receiver_id) \
                      .limit(1).stream()
            if not list(docs2):
                 return jsonify({"status": "error", "message": "You must have a prior appointment with this specific doctor to message them."}), 403

        # Deterministic chatId matching frontend alphabetical sort
        chat_id = "_".join(sorted([sender_uid, receiver_id]))

        new_message = {
            "chatId": chat_id,
            "text": content,
            "content": content, # Backwards compatibility
            "sender": sender_user.get('name', sender_user.get('email', 'Unknown')),
            "senderId": sender_uid,
            "senderRole": sender_role,
            "receiverId": receiver_id,
            "createdAt": firestore.SERVER_TIMESTAMP,
            "timestamp": firestore.SERVER_TIMESTAMP, # Backwards compatibility
            "read": False
        }

        update_time, doc_ref = db.collection('messages').add(new_message)
        new_message['id'] = doc_ref.id
        
        # Restore audit log
        log_action(sender_uid, sender_user.get('email'), sender_role, 'SEND_MESSAGE', f"messages/{doc_ref.id}")

        new_message.pop('createdAt', None)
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
        
        # Deterministic chatId matching frontend alphabetical sort
        chat_id = "_".join(sorted([current_uid, user_id]))
        
        docs = db.collection('messages').where('chatId', '==', chat_id).stream()
            
        messages = []
        for doc in docs:
            msg = doc.to_dict()
            msg['id'] = doc.id
            
            # Subfield compatibility mappings
            if 'text' in msg and 'content' not in msg:
                msg['content'] = msg['text']
            elif 'content' in msg and 'text' not in msg:
                msg['text'] = msg['content']
                
            messages.append(msg)
            
        # Sort by createdAt or timestamp
        messages.sort(key=lambda x: x.get('createdAt', x.get('timestamp', 0)).timestamp() 
                      if hasattr(x.get('createdAt', x.get('timestamp', 0)), 'timestamp') else 0)
        
        # Serialize Timestamps for JSON response
        for m in messages:
            for field in ['createdAt', 'timestamp']:
                if field in m and hasattr(m[field], 'timestamp'):
                    m[field] = m[field].timestamp() * 1000 # ms timestamp
             
        return jsonify(messages), 200

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

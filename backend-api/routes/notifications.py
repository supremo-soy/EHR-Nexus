from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from utils.auth import requires_auth
from utils.audit import log_action

notifications_bp = Blueprint('notifications', __name__)
db = firestore.client()

@notifications_bp.route('', methods=['GET'])
@requires_auth
def get_notifications():
    """Retrieve notifications for the current authenticated user."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        notifications_ref = db.collection('notifications')

        # Patients see their notifications, clinical staff see their notifications
        docs = notifications_ref.where(filter=FieldFilter('recipientId', '==', uid)).stream()

        notifications = []
        for doc in docs:
            n_data = doc.to_dict()
            n_data['id'] = doc.id
            notifications.append(n_data)

        # Sort by timestamp descending
        notifications.sort(key=lambda x: x.get('timestamp', 0).timestamp() if hasattr(x.get('timestamp'), 'timestamp') else 0, reverse=True)

        return jsonify(notifications), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@notifications_bp.route('/<notification_id>/read', methods=['PUT'])
@requires_auth
def mark_read(notification_id):
    """Mark a specific notification as read."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))

        doc_ref = db.collection('notifications').document(notification_id)
        doc = doc_ref.get()

        if doc.exists:
            n_data = doc.to_dict()
            if n_data.get('recipientId') != uid:
                return jsonify({"status": "error", "message": "Unauthorized"}), 403

            doc_ref.update({"read": True})
            return jsonify({"status": "success", "message": "Notification marked as read"}), 200
        else:
            return jsonify({"status": "error", "message": "Notification not found"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@notifications_bp.route('/read-all', methods=['PUT'])
@requires_auth
def mark_all_read():
    """Mark all unread notifications for user as read."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))

        notifications_ref = db.collection('notifications')
        unread_docs = notifications_ref.where(filter=FieldFilter('recipientId', '==', uid)).where(filter=FieldFilter('read', '==', False)).stream()

        batch = db.batch()
        count = 0
        for doc in unread_docs:
            batch.update(doc.reference, {"read": True})
            count += 1

        if count > 0:
            batch.commit()

        return jsonify({"status": "success", "message": f"{count} notifications marked as read"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

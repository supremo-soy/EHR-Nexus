from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from utils.auth import requires_auth
from services.clinical_contract import atomic, read, ClinicalError, clinical_errors, document_id
from services.operations import record_reads

notifications_bp = Blueprint('notifications', __name__)
db = firestore.client()

@notifications_bp.route('', methods=['GET'])
@requires_auth
@clinical_errors
def get_notifications():
    """Read a bounded, newest-first page owned by the current account."""
    try:
        uid = request.user['uid']
        newer_than = request.args.get('newerThan')
        paginated = 'pageSize' in request.args or 'cursor' in request.args or 'newerThan' in request.args
        try:
            size = int(request.args.get('pageSize', 50 if paginated else 200))
            if not 1 <= size <= 200: raise ValueError()
        except (ValueError, TypeError):
            raise ClinicalError('pageSize must be between 1 and 200')
        collection = db.collection('notifications')
        query = collection.where(filter=FieldFilter('recipientId', '==', uid)).order_by('timestamp', direction=firestore.Query.DESCENDING).order_by('__name__', direction=firestore.Query.DESCENDING)
        cursor = request.args.get('cursor')
        if newer_than and cursor:
            raise ClinicalError('Choose either newer notifications or a history page.', 400)
        if newer_than:
            document_id(newer_than, 'notification anchor')
            anchor = collection.document(newer_than).get()
            if not anchor.exists or anchor.to_dict().get('recipientId') != uid:
                raise ClinicalError('Notification page is unavailable. Refresh notifications.', 400)
            record_reads(1)
            query = query.end_before(anchor)
        if cursor:
            document_id(cursor, 'cursor')
            snapshot = collection.document(cursor).get()
            if not snapshot.exists or snapshot.to_dict().get('recipientId') != uid:
                raise ClinicalError('Notification page is unavailable. Refresh notifications.', 400)
            query = query.start_after(snapshot)
        docs = list(query.limit(size + 1).stream())
        record_reads(len(docs))
        notifications = [{**doc.to_dict(), 'id': doc.id} for doc in docs[:size]]
        if paginated:
            return jsonify(notifications=notifications, nextCursor=docs[size - 1].id if len(docs) > size else None), 200
        return jsonify(notifications), 200
    except ClinicalError:
        raise
    except Exception:
        raise ClinicalError('Notifications could not be loaded. Please retry.', 503)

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
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@notifications_bp.route('/read-all', methods=['PUT'])
@requires_auth
def mark_all_read():
    """Mark all unread notifications for user as read."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))

        count = 0
        # SDK write batches are capped; finish each bounded transaction before the next.
        for _ in range(25):
            def mark(tx):
                docs = list(db.collection('notifications').where(filter=FieldFilter('recipientId', '==', uid)).where(filter=FieldFilter('read', '==', False)).limit(400).stream(transaction=tx))
                for doc in docs: tx.update(db.collection('notifications').document(doc.id), {'read': True})
                return len(docs)
            changed = atomic(db, mark)
            count += changed
            if changed < 400: break
        else:
            return jsonify(status='error', message='Some notifications were marked read. Refresh and repeat to finish the remaining history.'), 409
        return jsonify(status='success', message=f'{count} notifications marked as read'), 200
    except Exception as e:
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

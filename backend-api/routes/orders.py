from flask import Blueprint, jsonify, request
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

orders_bp = Blueprint('orders', __name__)

@orders_bp.route('', methods=['GET'])
@requires_auth
def get_orders():
    """Fetch all clinical orders."""
    try:
        db = firestore.client()
        orders_ref = db.collection('orders')
        docs = orders_ref.stream()
        
        orders = []
        for doc in docs:
            order_data = doc.to_dict()
            order_data['id'] = doc.id
            orders.append(order_data)
            
        return jsonify(orders), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@orders_bp.route('', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
def create_order():
    """Create a new clinical order."""
    try:
        data = request.json
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400
            
        db = firestore.client()
        
        # Format the date nicely for the UI if not provided
        current_date = datetime.datetime.now().strftime("%b %d, %Y")
        
        new_order = {
            "patient": data.get('patient', 'Unknown Patient'),
            "patientId": data.get('patientId', ''),
            "type": data.get('type', 'General Request'),
            "details": data.get('details', ''),
            "priority": data.get('priority', 'Routine'),
            "status": "pending",
            "date": current_date,
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        # Add to Firestore
        update_time, doc_ref = db.collection('orders').add(new_order)
        new_order['id'] = doc_ref.id
        
        response_data = new_order.copy()
        response_data.pop('created_at', None)
        
        user = request.user
        log_action(user['uid'], user.get('email'), user.get('role'), 'CREATE_ORDER', f"orders/{doc_ref.id}")
        
        return jsonify({
            "status": "success",
            "message": "Order created successfully",
            "order": response_data
        }), 201
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@orders_bp.route('/<order_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
def update_order(order_id):
    """Update an order's status (e.g. to completed)"""
    try:
        data = request.json
        db = firestore.client()
        order_ref = db.collection('orders').document(order_id)
        
        if not order_ref.get().exists:
            return jsonify({"status": "error", "message": "Order not found"}), 404
            
        update_data = {
            "status": data.get('status', 'completed'),
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        order_ref.update(update_data)
        
        user = request.user
        log_action(user['uid'], user.get('email'), user.get('role'), 'UPDATE_ORDER', f"orders/{order_id}")
        
        return jsonify({
            "status": "success",
            "message": f"Order {order_id} updated successfully"
        }), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

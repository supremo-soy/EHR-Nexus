from flask import Blueprint, jsonify, request
from firebase_admin import firestore
import datetime
import traceback
from utils.auth import requires_auth, requires_role

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/', methods=['GET'])
@requires_auth
@requires_role(['Doctor', 'Secretary', 'Administrator'])
def get_dashboard_stats():
    """Aggregate statistics for the dashboard from multiple collections."""
    try:
        db = firestore.client()
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')
        
        # 1. Active Patients (Using aggregation count for performance)
        patients_ref = db.collection('patients')
        patients_count = patients_ref.count().get()[0][0].value
        
        # 2. Appointments / Consultations (Pending)
        appointments_ref = db.collection('appointments')
        appointments_query = appointments_ref.where('status', 'in', ['pending', 'confirmed'])
        completed_query = appointments_ref.where('status', '==', 'completed')
        
        if role == 'Doctor':
            appointments_query = appointments_query.where('doctorId', '==', uid)
            completed_query = completed_query.where('doctorId', '==', uid)
            
        appointments_count = appointments_query.count().get()[0][0].value
        completed_appointments_count = completed_query.count().get()[0][0].value
        
        # 4. Clinical Orders (Pending)
        orders_ref = db.collection('orders')
        orders_count = orders_ref.where('status', '==', 'pending').count().get()[0][0].value
        
        # 5. Lab Results (New/Ready) - sum from both collections
        labs_ref = db.collection('laboratory')
        labs_count_1 = labs_ref.where('status', '==', 'ready').count().get()[0][0].value
        labs_count_2 = db.collection('laboratories').where('status', '==', 'ready').count().get()[0][0].value
        labs_count = labs_count_1 + labs_count_2
        
        # Fetch actual patients for "Recent Patients"
        patients_list = list(patients_ref.limit(5).stream())
        
        recent_patients = []
        for doc in patients_list:
            pdata = doc.to_dict()
            recent_patients.append({
                "id": doc.id,
                "name": pdata.get("name", "Unknown"),
                "initials": "".join([n[0] for n in pdata.get("name", "U N").split()[:2]])
            })
            
        # Fetch actual patients for "Up Next" queue from confirmed appointments
        confirmed_query = appointments_ref.where('status', '==', 'confirmed')
        if role == 'Doctor':
            confirmed_query = confirmed_query.where('doctorId', '==', uid)
        confirmed_apps = list(confirmed_query.stream())
        up_next = []
        for i, app_doc in enumerate(confirmed_apps):
            if i >= 5: break
            app_data = app_doc.to_dict()
            p_id = app_data.get('patientId')
            if p_id:
                p_doc = patients_ref.document(p_id).get()
                if p_doc.exists:
                    pdata = p_doc.to_dict()
                    up_next.append({
                        "id": p_doc.id,
                        "name": pdata.get("name", "Unknown"),
                        "age": pdata.get("age", ""),
                        "gender": pdata.get("gender", ""),
                        "reason": app_data.get("type", "General Checkup"),
                        "time": app_data.get("time", "Waiting")
                    })

        # Simulate some trend data for the chart
        chart_data = [
            {"name": "Mon", "patients": max(0, patients_count - 5)},
            {"name": "Tue", "patients": max(0, patients_count - 3)},
            {"name": "Wed", "patients": max(0, patients_count - 1)},
            {"name": "Thu", "patients": patients_count},
            {"name": "Fri", "patients": patients_count + 2},
            {"name": "Sat", "patients": patients_count + 1},
            {"name": "Sun", "patients": patients_count}
        ]
        
        # Fetch actual pending orders and ready labs for alerts
        pending_orders_query = orders_ref.where('status', '==', 'pending')
        if role == 'Doctor':
            pending_orders_query = pending_orders_query.where('doctorId', '==', uid)
        pending_orders = list(pending_orders_query.limit(5).stream())
        
        ready_labs = list(labs_ref.where('status', '==', 'ready').limit(5).stream())
        
        alerts = []
        
        for doc in ready_labs:
            lab_data = doc.to_dict()
            alerts.append({
                "id": f"lab-{doc.id}",
                "type": "warning",
                "title": "New Lab Result",
                "patient": lab_data.get("patient", "Unknown Patient"),
                "message": f"{lab_data.get('type', 'Laboratory Test')} is ready for review.",
                "time": "Just now"
            })
            
        for doc in pending_orders:
            order_data = doc.to_dict()
            alerts.append({
                "id": f"order-{doc.id}",
                "type": "critical",
                "title": "Pending Order",
                "patient": order_data.get("patient", "Unknown Patient"),
                "message": f"{order_data.get('type', 'Order')}: {order_data.get('details', '')}",
                "time": "Recent"
            })
            
        if len(alerts) == 0:
            alerts.append({
                "id": "alert-0",
                "type": "success",
                "title": "All Caught Up",
                "patient": "N/A",
                "message": "No active alerts at this time.",
                "time": "Just now"
            })

        return jsonify({
            "stats": {
                "appointments": {"value": str(appointments_count + completed_appointments_count), "trend": "up", "trendValue": "+10%"},
                "consultations": {"value": str(appointments_count), "trend": "down", "trendValue": "-2"},
                "labResults": {"value": str(labs_count), "trend": "up", "trendValue": "+3"},
                "activePatients": {"value": str(patients_count), "trend": "up", "trendValue": "+5%"}
            },
            "chartData": chart_data,
            "alerts": alerts,
            "upNext": up_next,
            "recentPatients": recent_patients
        }), 200
        
    except Exception as e:
        print(f"Dashboard Error: {traceback.format_exc()}")
        return jsonify({"status": "error", "message": str(e)}), 500

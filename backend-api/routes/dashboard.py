from flask import Blueprint, jsonify, request
from firebase_admin import firestore
import datetime
import traceback
from utils.auth import requires_auth, requires_role

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/', methods=['GET'])
@requires_auth
def get_dashboard_stats():
    """Aggregate statistics for the dashboard from multiple collections."""
    try:
        db = firestore.client()
        
        # In a production app, we would use aggregations or cache these counts.
        # For this demo, we'll stream and count them.
        
        # 1. Active Patients
        patients_ref = db.collection('patients')
        patients_count = len(list(patients_ref.stream()))
        
        # 2. Appointments / Consultations (Pending)
        appointments_ref = db.collection('appointments')
        appointments_count = len(list(appointments_ref.where('status', 'in', ['pending', 'confirmed']).stream()))
        
        # 3. Total Consultations (Completed Appointments)
        completed_appointments_count = len(list(appointments_ref.where('status', '==', 'completed').stream()))
        
        # 4. Clinical Orders (Pending)
        orders_ref = db.collection('orders')
        orders_count = len(list(orders_ref.where('status', '==', 'pending').stream()))
        
        # 4. Lab Results (New/Ready)
        labs_ref = db.collection('laboratory')
        labs_count = len(list(labs_ref.where('status', '==', 'ready').stream()))
        
        # Fetch actual patients for "Up Next" queue and "Recent Patients"
        # We will just fetch up to 5 patients to simulate the waiting room queue
        patients_list = list(patients_ref.limit(5).stream())
        
        up_next = []
        recent_patients = []
        for i, doc in enumerate(patients_list):
            pdata = doc.to_dict()
            if i < 3:
                up_next.append({
                    "id": doc.id,
                    "name": pdata.get("name", "Unknown"),
                    "age": pdata.get("age", ""),
                    "gender": pdata.get("gender", ""),
                    "reason": pdata.get("activeProblems", ["Follow up"])[0] if pdata.get("activeProblems") else "General Checkup",
                    "time": "Waiting"
                })
            recent_patients.append({
                "id": doc.id,
                "name": pdata.get("name", "Unknown"),
                "initials": "".join([n[0] for n in pdata.get("name", "U N").split()[:2]])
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
        
        # Simulate some clinical alerts based on actual data
        alerts = []
        if labs_count > 0:
            alerts.append({
                "id": "alert-1",
                "type": "warning",
                "title": "New Lab Results",
                "patient": "Multiple Patients",
                "message": f"You have {labs_count} unreviewed lab results.",
                "time": "Just now"
            })
            
        if orders_count > 0:
            alerts.append({
                "id": "alert-2",
                "type": "critical",
                "title": "Pending Orders",
                "patient": "Multiple Patients",
                "message": f"You have {orders_count} orders waiting for your signature.",
                "time": "1 hr ago"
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

        # Add AI Insight
        alerts.insert(0, {
            "id": "insight-1",
            "type": "insight",
            "title": "High Confidence Match",
            "patient": up_next[0]["name"] if up_next else "Patient",
            "message": "AI Engine has a 88% confidence prediction ready for review.",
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

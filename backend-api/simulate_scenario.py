import os
import requests
import json
import time

# Configuration
# Firebase web API key comes from the environment; never hardcode it.
API_KEY = os.environ['FIREBASE_WEB_API_KEY']
# Demo account password comes from the environment; never hardcode it.
DEMO_PASSWORD = os.environ['DEMO_ACCOUNT_PASSWORD']
BASE_URL = "http://localhost:5000/api"

def login(email, password):
    print(f"[*] Logging in as {email}...")
    auth_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}"
    payload = {"email": email, "password": password, "returnSecureToken": True}
    res = requests.post(auth_url, json=payload)
    if res.status_code != 200:
        print(f"[!] Login failed for {email}: {res.text}")
        return None
    return res.json().get("idToken")

def api_request(method, endpoint, token, data=None):
    url = f"{BASE_URL}{endpoint}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    if method.upper() == 'GET':
        res = requests.get(url, headers=headers)
    elif method.upper() == 'POST':
        res = requests.post(url, headers=headers, json=data)
    else:
        raise ValueError("Unsupported method")
    
    if res.status_code not in [200, 201]:
        print(f"[!] API Request Failed: {method} {url} - {res.status_code} - {res.text}")
        return None
    return res.json()

def run_simulation():
    print("="*50)
    print("EHR NEXUS AUTOMATED SIMULATION STARTING")
    print("="*50)

    # 1. Secretary Logs In
    sec_token = login("secretary@ehrnexus.com", DEMO_PASSWORD)
    if not sec_token: return

    # 2. Get Patients & Doctors
    print("\n[*] Secretary fetching patients and doctors...")
    patients_res = api_request("GET", "/patients/", sec_token)
    doctors_res = api_request("GET", "/doctors/", sec_token)
    
    if not patients_res or not doctors_res: return
    
    patients = patients_res.get("data", patients_res) if isinstance(patients_res, dict) else patients_res
    doctors = doctors_res.get("data", [])

    if not patients or not doctors:
        print("[!] Need at least 1 patient and 1 doctor in the system to run simulation.")
        return

    test_patient = patients[0]
    test_doctor = doctors[0]
    print(f"    Selected Patient: {test_patient.get('name')}")
    print(f"    Selected Doctor: {test_doctor.get('name')}")

    # 3. Secretary Books an Appointment
    print("\n[*] Secretary booking a walk-in appointment...")
    new_appointment_data = {
        "patientId": test_patient.get("id"),
        "patientName": test_patient.get("name"),
        "doctorId": test_doctor.get("id"),
        "doctorName": test_doctor.get("name"),
        "date": "2026-06-25",
        "time": "10:00 AM",
        "type": "Walk-in",
        "status": "confirmed"
    }
    app_res = api_request("POST", "/appointments/", sec_token, new_appointment_data)
    if not app_res: return
    print(f"    Success! Appointment Created: ID {app_res.get('appointment', {}).get('id')}")

    time.sleep(1)

    # 4. Doctor Logs In
    doc_token = login("doctor@ehrnexus.com", DEMO_PASSWORD)
    if not doc_token: return

    # 5. Doctor creates a consultation
    print("\n[*] Doctor conducting the consultation and writing SOAP notes...")
    consult_data = {
        "patientId": test_patient.get("id"),
        "soap": {
            "subjective": "Patient complains of automated simulation symptoms.",
            "objective": "Vitals are virtual and simulated.",
            "assessment": "Healthy test data.",
            "plan": "Schedule a follow-up."
        }
    }
    cons_res = api_request("POST", "/consultations/", doc_token, consult_data)
    if not cons_res: return
    print("    Success! Clinical Notes Saved.")

    # 6. Doctor Schedules Follow-up
    print("\n[*] Doctor scheduling a follow-up appointment...")
    followup_data = {
        "patientId": test_patient.get("id"),
        "patientName": test_patient.get("name"),
        "doctorId": test_doctor.get("id"),
        "doctorName": test_doctor.get("name"),
        "date": "2026-07-09", # 2 weeks later
        "time": "09:00 AM",
        "type": "Follow-up",
        "status": "confirmed"
    }
    follow_res = api_request("POST", "/appointments/", doc_token, followup_data)
    if not follow_res: return
    print(f"    Success! Follow-up Appointment Created: ID {follow_res.get('appointment', {}).get('id')}")

    print("\n" + "="*50)
    print("SIMULATION COMPLETED SUCCESSFULLY!")
    print("="*50)

if __name__ == "__main__":
    run_simulation()

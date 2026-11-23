import os
import requests
import json
import time

# Firebase web API key comes from the environment; never hardcode it.
API_KEY = os.environ['FIREBASE_WEB_API_KEY']
# Demo account password comes from the environment; never hardcode it.
DEMO_PASSWORD = os.environ['DEMO_ACCOUNT_PASSWORD']
BASE_URL = "http://localhost:5000/api"

class LifecycleSimulator:
    def __init__(self):
        self.tokens = {}
        self.users = {}
        self.patient = None
        self.appointment = None
        self.order = None

    def login(self, role, email, password):
        print(f"[*] Authenticating {role} ({email})...")
        auth_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}"
        res = requests.post(auth_url, json={"email": email, "password": password, "returnSecureToken": True})
        if res.status_code != 200:
            print(f"[!] Login failed: {res.text}")
            return False
        self.tokens[role] = res.json().get("idToken")
        print(f"    [+] Login Success")
        return True

    def req(self, role, method, endpoint, data=None):
        headers = {"Authorization": f"Bearer {self.tokens.get(role)}", "Content-Type": "application/json"}
        res = requests.request(method, f"{BASE_URL}{endpoint}", headers=headers, json=data)
        if res.status_code not in [200, 201]:
            print(f"[!] {method} {endpoint} FAILED ({res.status_code}): {res.text}")
            return None
        return res.json()

    def run(self):
        print("\n" + "="*60)
        print(" EHR NEXUS - FULL SYSTEM LIFECYCLE SIMULATION ")
        print("="*60)

        # 1. ADMIN - Create New Workforce
        print("\n=== PHASE 1: ADMIN CREATING WORKFORCE ===")
        if not self.login("Admin", "admin@ehrnexus.com", DEMO_PASSWORD): return
        
        staff = [
            {"email": "dr.house@ehrnexus.com", "password": DEMO_PASSWORD, "role": "Doctor", "name": "Dr. Gregory House"},
            {"email": "sec.pam@ehrnexus.com", "password": DEMO_PASSWORD, "role": "Secretary", "name": "Pam Beesly"},
            {"email": "lab.dexter@ehrnexus.com", "password": DEMO_PASSWORD, "role": "Laboratory", "name": "Dexter Morgan"}
        ]
        
        for p in staff:
            res = self.req("Admin", "POST", "/admin/users", p)
            if res: 
                print(f"    [+] Created User: {p['name']} ({p['role']})")
                self.users[p['role']] = res.get('data', {}).get('uid')

        # Allow time for Firebase Auth to propagate
        time.sleep(2)

        # 2. SECRETARY - Register Patient & Book
        print("\n=== PHASE 2: SECRETARY WORKFLOW ===")
        if not self.login("Secretary", "sec.pam@ehrnexus.com", DEMO_PASSWORD): return
        
        patient_data = {
            "name": "John Doe Test",
            "age": 45,
            "gender": "Male",
            "contactNumber": "555-0199",
            "allergies": ["Penicillin"],
            "status": "Active"
        }
        pat_res = self.req("Secretary", "POST", "/patients/", patient_data)
        if not pat_res: return
        self.patient = pat_res.get('patient')
        print(f"    [+] Registered New Patient: {self.patient.get('name')} (ID: {self.patient.get('id')})")

        # Get the new doctor's ID dynamically from the DB
        docs_res = self.req("Secretary", "GET", "/doctors/")
        docs = docs_res.get('data', [])
        doctor = next((d for d in docs if d.get('email') == "dr.house@ehrnexus.com"), docs[0])

        app_data = {
            "patientId": self.patient.get("id"),
            "patientName": self.patient.get("name"),
            "doctorId": doctor.get("id"),
            "doctorName": doctor.get("name"),
            "date": "2026-06-30",
            "time": "10:00 AM",
            "type": "New Patient",
            "status": "confirmed"
        }
        app_res = self.req("Secretary", "POST", "/appointments/", app_data)
        if app_res:
            self.appointment = app_res.get('appointment')
            print(f"    [+] Booked Appointment with {doctor.get('name')}")

        # 3. DOCTOR - Consultation & Orders
        print("\n=== PHASE 3: DOCTOR WORKFLOW ===")
        if not self.login("Doctor", "dr.house@ehrnexus.com", DEMO_PASSWORD): return
        
        consult_data = {
            "patientId": self.patient.get("id"),
            "soap": {
                "subjective": "Patient complains of leg pain.",
                "objective": "Visible swelling on right leg.",
                "assessment": "Possible deep vein thrombosis or sprain.",
                "plan": "Order ultrasound and blood tests."
            }
        }
        cons_res = self.req("Doctor", "POST", "/consultations/", consult_data)
        if cons_res: print("    [+] Saved Clinical SOAP Notes")

        order_data = {
            "patientId": self.patient.get("id"),
            "patientName": self.patient.get("name"),
            "doctorId": doctor.get("id"),
            "type": "Laboratory",
            "testName": "D-Dimer Blood Test",
            "priority": "Urgent",
            "status": "pending",
            "notes": "Check for blood clots."
        }
        order_res = self.req("Doctor", "POST", "/orders/", order_data)
        if order_res:
            self.order = order_res
            print(f"    [+] Placed Urgent Lab Order: {order_data['testName']}")

        print("\n" + "="*60)
        print(" LIFECYCLE SIMULATION COMPLETE! ")
        print("="*60)

if __name__ == "__main__":
    LifecycleSimulator().run()

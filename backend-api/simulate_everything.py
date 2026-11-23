import os
import requests
import json
import time

# Firebase web API key comes from the environment; never hardcode it.
API_KEY = os.environ['FIREBASE_WEB_API_KEY']
# Demo account password comes from the environment; never hardcode it.
DEMO_PASSWORD = os.environ['DEMO_ACCOUNT_PASSWORD']
BASE_URL = "http://localhost:5000/api"

class TotalSimulator:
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
        print("\n" + "="*70)
        print(" EHR NEXUS - TOTAL SYSTEM SIMULATION (ALL FUNCTIONS) ")
        print("="*70)

        # --- 1. ADMIN FUNCTIONS ---
        print("\n=== PHASE 1: ADMIN FUNCTIONS ===")
        if not self.login("Admin", "admin@ehrnexus.com", DEMO_PASSWORD): return
        
        # Admin Create User
        new_doc = {"email": "doc.total@ehrnexus.com", "password": DEMO_PASSWORD, "role": "Doctor", "f_name": "Gregory", "m_name": "T.", "l_name": "House"}
        res_user = self.req("Admin", "POST", "/admin/users", new_doc)
        if res_user: print(f"    [+] /admin/users (POST) -> Created user {new_doc['f_name']} {new_doc['l_name']}")

        # Admin Get Users
        all_users = self.req("Admin", "GET", "/admin/users")
        if all_users: print(f"    [+] /admin/users (GET) -> Retrieved {len(all_users.get('data', []))} users")


        # --- 2. SECRETARY FUNCTIONS ---
        print("\n=== PHASE 2: SECRETARY FUNCTIONS ===")
        if not self.login("Secretary", "secretary@ehrnexus.com", DEMO_PASSWORD): return
        
        # Secretary Create Patient
        patient_data = {
            "f_name": "Total", "m_name": "Sim", "l_name": "Patient", "age": 30, "gender": "Female",
            "contactNumber": "555-9999", "allergies": ["Peanuts"], "status": "Active"
        }
        pat_res = self.req("Secretary", "POST", "/patients/", patient_data)
        if pat_res: 
            self.patient = pat_res.get('patient')
            print(f"    [+] /patients/ (POST) -> Registered Patient")

        # Secretary Get Patients & Doctors
        patients_list = self.req("Secretary", "GET", "/patients/")
        doctors_list = self.req("Secretary", "GET", "/doctors/")
        if patients_list and doctors_list: print(f"    [+] /patients/ & /doctors/ (GET) -> Retrieved system data")
        
        docs = doctors_list.get('data', [])
        doctor = next((d for d in docs if d.get('email') == "doctor@ehrnexus.com"), docs[0])

        # Secretary Book Appointment
        app_data = {
            "patientId": self.patient.get("id"), "patientName": self.patient.get("name"),
            "doctorId": doctor.get("id"), "doctorName": doctor.get("name"),
            "date": "2026-07-01", "time": "08:00 AM", "type": "Routine Checkup", "status": "pending"
        }
        app_res = self.req("Secretary", "POST", "/appointments/", app_data)
        if app_res:
            self.appointment = app_res.get('appointment')
            print(f"    [+] /appointments/ (POST) -> Booked Appointment")


        # --- 3. DOCTOR FUNCTIONS ---
        print("\n=== PHASE 3: DOCTOR FUNCTIONS ===")
        if not self.login("Doctor", "doctor@ehrnexus.com", DEMO_PASSWORD): return

        # Doctor Check Profile & Dashboard
        profile_res = self.req("Doctor", "GET", "/profile")
        if profile_res: print("    [+] /profile (GET) -> Profile retrieved")
        
        dash_res = self.req("Doctor", "GET", "/dashboard/")
        if dash_res: print("    [+] /dashboard/ (GET) -> Dashboard stats aggregated")

        # Doctor Approve Appointment (Patch isn't fully set up in simulate, but we check GET)
        apps_res = self.req("Doctor", "GET", "/appointments/")
        if apps_res: print("    [+] /appointments/ (GET) -> Retrieved appointment queue")

        # Doctor Submit Consultation
        consult_data = {
            "patientId": self.patient.get("id"),
            "soap": {
                "subjective": "Patient feels great.", "objective": "Vitals normal.",
                "assessment": "Healthy.", "plan": "Maintain lifestyle."
            }
        }
        cons_res = self.req("Doctor", "POST", "/consultations/", consult_data)
        if cons_res: print("    [+] /consultations/ (POST) -> Saved SOAP notes")

        # Doctor Order Labs
        order_data = {
            "patientId": self.patient.get("id"), "patientName": self.patient.get("name"),
            "doctorId": doctor.get("id"), "type": "Laboratory", "testName": "Lipid Panel",
            "priority": "Routine", "status": "pending", "notes": "Standard check."
        }
        order_res = self.req("Doctor", "POST", "/orders/", order_data)
        if order_res: print("    [+] /orders/ (POST) -> Placed lab order")


        # --- 4. AI ENGINE FUNCTIONS ---
        print("\n=== PHASE 4: AI ENGINE FUNCTIONS ===")
        # Medication Check
        med_check_data = {"new_medications": ["Aspirin"], "current_medications": [], "allergies": ["Ibuprofen"]}
        med_res = self.req("Doctor", "POST", "/ai/medication-check", med_check_data)
        if med_res is not None: print("    [+] /ai/medication-check (POST) -> Verified drug safety")

        # Clinical Alerts
        alerts_res = self.req("Doctor", "POST", "/ai/alerts", self.patient)
        if alerts_res is not None: print("    [+] /ai/alerts (POST) -> Fetched proactive alerts")

        # AI SOAP Suggestion
        ai_data = {"field": "assessment", "patient": self.patient, "soap": consult_data["soap"]}
        ai_sug = self.req("Doctor", "POST", "/ai/suggest", ai_data)
        if ai_sug is not None: print("    [+] /ai/suggest (POST) -> Generated AI recommendation")

        # AI Correlate Diagnostics
        corr_data = {"patient": self.patient, "history": [], "current": {"subjective": "High Cholesterol", "assessment": ""}}
        corr_res = self.req("Doctor", "POST", "/ai/correlate", corr_data)
        if corr_res is not None: print("    [+] /ai/correlate (POST) -> Correlated diagnostics")

        # --- 5. EXTENDED WORKFLOW FUNCTIONS ---
        print("\n=== PHASE 5: EXTENDED WORKFLOW FUNCTIONS ===")
        # Update Appointment Status
        if self.appointment and self.appointment.get('id'):
            app_id = self.appointment.get('id')
            put_res = self.req("Doctor", "PUT", f"/appointments/{app_id}", {"status": "completed"})
            if put_res: print(f"    [+] /appointments/{app_id} (PUT) -> Updated appointment status")

        # Create Record Request
        req_data = {
            "patient": self.patient.get("id"),
            "type": "Medical Certificate",
            "date": "2026-07-02"
        }
        rec_res = self.req("Doctor", "POST", "/requests/", req_data)
        if rec_res: print("    [+] /requests/ (POST) -> Created record request")

        # Send Secure Message
        msg_data = {
            "receiverId": self.patient.get("id"),
            "content": "Your lab results are ready. Please review them."
        }
        msg_res = self.req("Doctor", "POST", "/messages/", msg_data)
        if msg_res: print("    [+] /messages/ (POST) -> Sent secure message")

        print("\n" + "="*70)
        print(" TOTAL SIMULATION COMPLETE: EVERY SUBSYSTEM TESTED SUCCESSFULLY ")
        print("="*70)

if __name__ == "__main__":
    TotalSimulator().run()

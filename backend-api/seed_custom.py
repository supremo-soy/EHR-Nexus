import os
from firebase_admin import auth, firestore, credentials
import firebase_admin
import datetime
import getpass

# Initialize Firebase
cred_path = os.getenv('FIREBASE_SERVICE_ACCOUNT_KEY_PATH', 'firebase-adminsdk.json')
if os.path.exists(cred_path):
    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)
else:
    print("No creds")
    exit(1)

db = firestore.client()

email = "dr.house@ehrnexus.com"
# Never hardcode a password; type it when the script runs.
password = getpass.getpass(f"Password for {email}: ")

try:
    user = auth.get_user_by_email(email)
    auth.delete_user(user.uid)
except Exception:
    pass

user = auth.create_user(
    email=email,
    password=password,
    display_name="Dr. House"
)

# Set custom claims (role)
auth.set_custom_user_claims(user.uid, {'role': 'Doctor'})

# Add to users collection
db.collection('users').document(user.uid).set({
    'email': email,
    'role': 'Doctor',
    'name': 'Dr. House',
    'created_at': firestore.SERVER_TIMESTAMP
})

# Add Patient 1: History of something
p1 = db.collection('patients').add({
    'name': 'Eleanor Vance',
    'age': 54,
    'gender': 'Female',
    'contactNumber': '555-0192',
    'status': 'Active',
    'vitals': {'bp': '135/85', 'hr': '78', 'temp': '98.6', 'weight': '180'},
    'activeProblems': ['Type 2 Diabetes', 'Hypertension'],
    'allergies': ['Penicillin'],
    'lastVisit': '2026-05-10',
    'created_at': firestore.SERVER_TIMESTAMP,
    'updated_at': firestore.SERVER_TIMESTAMP
})[1]

# Add consultation history for P1
db.collection('consultations').add({
    'patientId': p1.id,
    'soap': {
        'subjective': 'Patient reports occasional tingling in toes.',
        'objective': 'A1c is 7.4%. BP elevated.',
        'assessment': 'Type 2 Diabetes, poorly controlled.',
        'plan': 'Increase Metformin dose. Continue lisinopril.'
    },
    'created_at': firestore.SERVER_TIMESTAMP
})

# Add Patient 2: Slight Sickness
p2 = db.collection('patients').add({
    'name': 'Marcus Wright',
    'age': 28,
    'gender': 'Male',
    'contactNumber': '555-0834',
    'status': 'Active',
    'vitals': {'bp': '118/75', 'hr': '85', 'temp': '100.2', 'weight': '165'},
    'activeProblems': ['Rhinorrhea'],
    'allergies': [],
    'lastVisit': 'Never',
    'created_at': firestore.SERVER_TIMESTAMP,
    'updated_at': firestore.SERVER_TIMESTAMP
})[1]

db.collection('consultations').add({
    'patientId': p2.id,
    'soap': {
        'subjective': 'Complains of sore throat and mild fever for 2 days.',
        'objective': 'Erythematous pharynx. No exudate. Temp 100.2F.',
        'assessment': 'Viral Pharyngitis.',
        'plan': 'Supportive care. Rest and fluids.'
    },
    'created_at': firestore.SERVER_TIMESTAMP
})

# Add Patient 3: Critical Disease
p3 = db.collection('patients').add({
    'name': 'Sarah Connor',
    'age': 61,
    'gender': 'Female',
    'contactNumber': '555-0991',
    'status': 'Critical',
    'vitals': {'bp': '90/60', 'hr': '110', 'temp': '99.1', 'weight': '110'},
    'activeProblems': ['Stage IV Non-Small Cell Lung Cancer', 'Pleural Effusion'],
    'allergies': ['Morphine (Hives)'],
    'lastVisit': '2026-06-12',
    'created_at': firestore.SERVER_TIMESTAMP,
    'updated_at': firestore.SERVER_TIMESTAMP
})[1]

db.collection('consultations').add({
    'patientId': p3.id,
    'soap': {
        'subjective': 'Severe shortness of breath at rest. Increasing fatigue.',
        'objective': 'Decreased breath sounds on the right base. Tachycardic.',
        'assessment': 'Malignant pleural effusion secondary to Stage IV NSCLC.',
        'plan': 'Admit to oncology. Schedule thoracentesis immediately.'
    },
    'created_at': firestore.SERVER_TIMESTAMP
})

print("Seed complete.")

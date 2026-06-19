import os
import firebase_admin
from firebase_admin import auth, firestore, credentials
from dotenv import load_dotenv

load_dotenv()

# Initialize Firebase
cred_path = os.getenv('FIREBASE_SERVICE_ACCOUNT_KEY_PATH', 'ehr-nexus-firebase-adminsdk-fbsvc-3e14345175.json')
if os.path.exists(cred_path):
    if not firebase_admin._apps:
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
else:
    print("No creds found.")
    exit(1)

db = firestore.client()

def delete_collection(coll_ref, batch_size):
    docs = coll_ref.limit(batch_size).stream()
    deleted = 0
    for doc in docs:
        doc.reference.delete()
        deleted += 1
    if deleted >= batch_size:
        return delete_collection(coll_ref, batch_size)

print("Wiping existing patient records...")
delete_collection(db.collection('patients'), 50)
delete_collection(db.collection('consultations'), 50)
delete_collection(db.collection('orders'), 50)
delete_collection(db.collection('appointments'), 50)
print("Database wiped.")

print("Seeding realistic clinical cases...")

# Patient 1: Asthma Exacerbation
p1_ref = db.collection('patients').document()
p1_ref.set({
    'name': 'James Miller',
    'age': 34,
    'gender': 'Male',
    'contactNumber': '555-0192',
    'status': 'Active',
    'vitals': {'bp': '125/82', 'hr': '95', 'temp': '98.6', 'weight': '175'},
    'activeProblems': ['Asthma'],
    'allergies': ['Dust mites'],
    'lastVisit': '2025-11-20',
    'created_at': firestore.SERVER_TIMESTAMP,
    'updated_at': firestore.SERVER_TIMESTAMP
})

db.collection('consultations').add({
    'patientId': p1_ref.id,
    'soap': {
        'subjective': 'Patient reports worsening cough and persistent difficulty breathing over the last 3 days. Wakes up wheezing at night.',
        'objective': 'Vitals stable but tachycardic (HR 95). End-expiratory wheezing heard bilaterally on auscultation.',
        'assessment': 'Acute asthma exacerbation.',
        'plan': 'Prescribe short course of oral corticosteroids and increase albuterol inhaler usage to q4h PRN.'
    },
    'created_at': firestore.SERVER_TIMESTAMP
})

db.collection('appointments').add({
    'patientId': p1_ref.id,
    'patientName': 'James Miller',
    'date': '2026-06-15',
    'time': '09:00',
    'type': 'Consultation',
    'status': 'pending',
    'created_at': firestore.SERVER_TIMESTAMP
})

# Patient 2: Influenza
p2_ref = db.collection('patients').document()
p2_ref.set({
    'name': 'Emily Davis',
    'age': 28,
    'gender': 'Female',
    'contactNumber': '555-0834',
    'status': 'Active',
    'vitals': {'bp': '110/70', 'hr': '105', 'temp': '102.5', 'weight': '135'},
    'activeProblems': [],
    'allergies': ['Penicillin'],
    'lastVisit': 'Never',
    'created_at': firestore.SERVER_TIMESTAMP,
    'updated_at': firestore.SERVER_TIMESTAMP
})

db.collection('consultations').add({
    'patientId': p2_ref.id,
    'soap': {
        'subjective': 'Complains of sudden onset high fever, severe fatigue, body aches, and a dry cough starting yesterday.',
        'objective': 'Patient appears lethargic. Temp 102.5F. Pharynx slightly erythematous. Chest is clear.',
        'assessment': 'Suspected Influenza A/B.',
        'plan': 'Start Oseltamivir (Tamiflu) 75mg BID for 5 days. Encourage rest and aggressive oral hydration.'
    },
    'created_at': firestore.SERVER_TIMESTAMP
})

db.collection('appointments').add({
    'patientId': p2_ref.id,
    'patientName': 'Emily Davis',
    'date': '2026-06-15',
    'time': '09:30',
    'type': 'Follow-up',
    'status': 'pending',
    'created_at': firestore.SERVER_TIMESTAMP
})

# Patient 3: Uncontrolled Type 2 Diabetes
p3_ref = db.collection('patients').document()
p3_ref.set({
    'name': 'Robert Taylor',
    'age': 58,
    'gender': 'Male',
    'contactNumber': '555-0991',
    'status': 'Active',
    'vitals': {'bp': '145/92', 'hr': '78', 'temp': '98.4', 'weight': '220'},
    'activeProblems': ['Hypertension', 'Hyperlipidemia'],
    'allergies': [],
    'lastVisit': '2026-01-15',
    'created_at': firestore.SERVER_TIMESTAMP,
    'updated_at': firestore.SERVER_TIMESTAMP
})

db.collection('consultations').add({
    'patientId': p3_ref.id,
    'soap': {
        'subjective': 'Patient reports extreme chronic fatigue, increased thirst (polydipsia), and frequent urination.',
        'objective': 'Obese male. BP 145/92. Random capillary blood glucose in clinic is 245 mg/dL.',
        'assessment': 'Newly diagnosed Type 2 Diabetes Mellitus with concurrent hypertension.',
        'plan': 'Order comprehensive metabolic panel and HbA1c. Start Metformin 500mg daily.'
    },
    'created_at': firestore.SERVER_TIMESTAMP
})

db.collection('appointments').add({
    'patientId': p3_ref.id,
    'patientName': 'Robert Taylor',
    'date': '2026-06-15',
    'time': '10:00',
    'type': 'Consultation',
    'status': 'pending',
    'created_at': firestore.SERVER_TIMESTAMP
})

# Patient 4: Common Cold
p4_ref = db.collection('patients').document()
p4_ref.set({
    'name': 'Michael Chen',
    'age': 22,
    'gender': 'Male',
    'contactNumber': '555-0442',
    'status': 'Active',
    'vitals': {'bp': '118/78', 'hr': '82', 'temp': '99.5', 'weight': '160'},
    'activeProblems': [],
    'allergies': ['Ibuprofen'],
    'lastVisit': 'Never',
    'created_at': firestore.SERVER_TIMESTAMP,
    'updated_at': firestore.SERVER_TIMESTAMP
})

db.collection('consultations').add({
    'patientId': p4_ref.id,
    'soap': {
        'subjective': 'Patient presents with a runny nose, mild sore throat, and a persistent dry cough for the past 4 days. No high fever, but reports feeling slightly fatigued.',
        'objective': 'Vitals are stable. Temp 99.5F. Nasal mucosa is swollen and erythematous. Lungs are clear to auscultation bilaterally.',
        'assessment': 'Upper respiratory infection (Common Cold).',
        'plan': 'Advised rest and hydration. Recommended over-the-counter decongestants and saline nasal spray. Return if symptoms worsen or fever develops.'
    },
    'created_at': firestore.SERVER_TIMESTAMP
})

db.collection('appointments').add({
    'patientId': p4_ref.id,
    'patientName': 'Michael Chen',
    'date': '2026-06-15',
    'time': '10:30',
    'type': 'Follow-up',
    'status': 'pending',
    'created_at': firestore.SERVER_TIMESTAMP
})

# Patient 5: Viral Pharyngitis
p5_ref = db.collection('patients').document()
p5_ref.set({
    'name': 'Sophia Martinez',
    'age': 41,
    'gender': 'Female',
    'contactNumber': '555-0719',
    'status': 'Active',
    'vitals': {'bp': '122/80', 'hr': '88', 'temp': '100.8', 'weight': '145'},
    'activeProblems': ['Migraines'],
    'allergies': [],
    'lastVisit': '2025-08-14',
    'created_at': firestore.SERVER_TIMESTAMP,
    'updated_at': firestore.SERVER_TIMESTAMP
})

db.collection('consultations').add({
    'patientId': p5_ref.id,
    'soap': {
        'subjective': 'Complains of a severe sore throat and pain when swallowing (odynophagia) starting 2 days ago. Also notes a low-grade fever and mild fatigue.',
        'objective': 'Temp 100.8F. Oropharynx is markedly erythematous without tonsillar exudates. Tender anterior cervical lymphadenopathy present.',
        'assessment': 'Acute Viral Pharyngitis. Rapid strep test is negative.',
        'plan': 'Supportive care including throat lozenges, warm salt water gargles, and acetaminophen for pain and fever. Reassure that symptoms should self-resolve in 5-7 days.'
    },
    'created_at': firestore.SERVER_TIMESTAMP
})

db.collection('appointments').add({
    'patientId': p5_ref.id,
    'patientName': 'Sophia Martinez',
    'date': '2026-06-15',
    'time': '11:00',
    'type': 'Consultation',
    'status': 'pending',
    'created_at': firestore.SERVER_TIMESTAMP
})

print("Realistic database seed complete!")

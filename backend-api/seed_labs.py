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

print("Wiping existing laboratories...")
delete_collection(db.collection('laboratory'), 50)
delete_collection(db.collection('laboratories'), 50) # cleanup mistake

print("Seeding realistic clinical laboratories...")

patients = list(db.collection('patients').stream())
patient_map = {}
for p in patients:
    data = p.to_dict()
    patient_map[data.get('name')] = p.id

labs_to_add = []

if 'James Miller' in patient_map:
    labs_to_add.append({
        'patientId': patient_map['James Miller'],
        'patient': 'James Miller',
        'test': 'Complete Blood Count',
        'type': 'pdf',
        'status': 'ready',
        'date': '2026-06-15',
        'biomarkers': [
            {'name': 'White Blood Cells', 'ref': '4.5 - 11.0 10^9/L', 'value': '12.5', 'status': 'High'},
            {'name': 'Eosinophils', 'ref': '0 - 0.4 10^9/L', 'value': '0.8', 'status': 'High'}
        ],
        'impression': 'Elevated WBC and Eosinophils, consistent with an acute allergic or asthmatic exacerbation.',
        'created_at': firestore.SERVER_TIMESTAMP
    })

if 'Emily Davis' in patient_map:
    labs_to_add.append({
        'patientId': patient_map['Emily Davis'],
        'patient': 'Emily Davis',
        'test': 'Rapid Influenza Diagnostic Test',
        'type': 'image',
        'status': 'ready',
        'date': '2026-06-15',
        'biomarkers': [
            {'name': 'Influenza A Antigen', 'ref': 'Negative', 'value': 'Positive', 'status': 'High'},
            {'name': 'Influenza B Antigen', 'ref': 'Negative', 'value': 'Negative', 'status': 'Normal'}
        ],
        'impression': 'Positive for Influenza A. Recommend immediate antiviral therapy.',
        'created_at': firestore.SERVER_TIMESTAMP
    })

if 'Robert Taylor' in patient_map:
    labs_to_add.append({
        'patientId': patient_map['Robert Taylor'],
        'patient': 'Robert Taylor',
        'test': 'Blood Chemistry (HbA1c)',
        'type': 'pdf',
        'status': 'ready',
        'date': '2026-06-15',
        'biomarkers': [
            {'name': 'HbA1c', 'ref': '< 5.7 %', 'value': '8.2', 'status': 'High'},
            {'name': 'Fasting Glucose', 'ref': '70 - 99 mg/dL', 'value': '145', 'status': 'High'}
        ],
        'impression': 'Poor glycemic control. Consider adjusting anti-diabetic medication regimen.',
        'created_at': firestore.SERVER_TIMESTAMP
    })

if 'Sophia Martinez' in patient_map:
    labs_to_add.append({
        'patientId': patient_map['Sophia Martinez'],
        'patient': 'Sophia Martinez',
        'test': 'Throat Culture',
        'type': 'pdf',
        'status': 'processing',
        'date': '2026-06-15',
        'biomarkers': [],
        'impression': '',
        'created_at': firestore.SERVER_TIMESTAMP
    })

for lab in labs_to_add:
    db.collection('laboratory').add(lab)

print(f"Successfully seeded {len(labs_to_add)} laboratory results!")

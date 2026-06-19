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

print("Wiping existing orders...")
delete_collection(db.collection('orders'), 50)

print("Seeding realistic clinical orders...")

# Fetch patients to map IDs
patients = list(db.collection('patients').stream())

patient_map = {}
for p in patients:
    data = p.to_dict()
    patient_map[data.get('name')] = p.id

orders_to_add = []

if 'James Miller' in patient_map:
    orders_to_add.append({
        'patientId': patient_map['James Miller'],
        'patient': 'James Miller',
        'type': 'Medication',
        'details': 'Albuterol Sulfate HFA 90mcg Inhaler, 2 puffs q4h PRN',
        'date': '2026-06-15',
        'priority': 'Urgent',
        'status': 'pending',
        'created_at': firestore.SERVER_TIMESTAMP
    })

if 'Emily Davis' in patient_map:
    orders_to_add.append({
        'patientId': patient_map['Emily Davis'],
        'patient': 'Emily Davis',
        'type': 'Medication',
        'details': 'Oseltamivir (Tamiflu) 75mg PO BID x 5 days',
        'date': '2026-06-15',
        'priority': 'Urgent',
        'status': 'pending',
        'created_at': firestore.SERVER_TIMESTAMP
    })

if 'Robert Taylor' in patient_map:
    orders_to_add.append({
        'patientId': patient_map['Robert Taylor'],
        'patient': 'Robert Taylor',
        'type': 'Laboratory',
        'details': 'Comprehensive Metabolic Panel (CMP) and HbA1c',
        'date': '2026-06-15',
        'priority': 'Routine',
        'status': 'pending',
        'created_at': firestore.SERVER_TIMESTAMP
    })
    
    orders_to_add.append({
        'patientId': patient_map['Robert Taylor'],
        'patient': 'Robert Taylor',
        'type': 'Medication',
        'details': 'Metformin 500mg PO Daily',
        'date': '2026-06-15',
        'priority': 'Routine',
        'status': 'pending',
        'created_at': firestore.SERVER_TIMESTAMP
    })

if 'Michael Chen' in patient_map:
    orders_to_add.append({
        'patientId': patient_map['Michael Chen'],
        'patient': 'Michael Chen',
        'type': 'Medication',
        'details': 'Saline Nasal Spray, 2 sprays per nostril QID',
        'date': '2026-06-14',
        'priority': 'Routine',
        'status': 'completed',
        'created_at': firestore.SERVER_TIMESTAMP
    })

if 'Sophia Martinez' in patient_map:
    orders_to_add.append({
        'patientId': patient_map['Sophia Martinez'],
        'patient': 'Sophia Martinez',
        'type': 'Laboratory',
        'details': 'Throat Culture (Rapid strep was negative)',
        'date': '2026-06-15',
        'priority': 'Routine',
        'status': 'pending',
        'created_at': firestore.SERVER_TIMESTAMP
    })

for order in orders_to_add:
    db.collection('orders').add(order)

print(f"Successfully seeded {len(orders_to_add)} orders!")

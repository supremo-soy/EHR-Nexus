import sys
import firebase_admin
from firebase_admin import credentials, firestore

try:
    cred = credentials.Certificate('ehr-nexus-firebase-adminsdk-fbsvc-3e14345175.json')
    firebase_admin.initialize_app(cred)
except ValueError:
    pass

db = firestore.client()

print("Scanning for simulation data...")
total_deleted = 0

def delete_by_name(collection_name, name_field):
    global total_deleted
    docs = db.collection(collection_name).stream()
    for doc in docs:
        data = doc.to_dict()
        name_val = data.get(name_field, "")
        f_name_val = data.get('f_name', "")
        m_name_val = data.get('m_name', "")
        l_name_val = data.get('l_name', "")
        full_string = str(name_val) + " " + str(f_name_val) + " " + str(m_name_val) + " " + str(l_name_val)
        
        print(f"DEBUG: Found {collection_name} {doc.id} -> '{full_string}'")
        
        if "Sim Patient" in full_string or "Simulation" in full_string:
            doc.reference.delete()
            print(f"Deleted {collection_name} -> {doc.id}")
            total_deleted += 1

# Delete from patients/users
delete_by_name('patients', 'name')
delete_by_name('users', 'name')

# Delete references in other collections
for col in ['appointments', 'consultations', 'laboratory', 'orders', 'messages', 'requests']:
    delete_by_name(col, 'patientName')
    delete_by_name(col, 'patient')

print(f"Cleanup complete. Deleted {total_deleted} simulation documents.")

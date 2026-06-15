import firebase_admin
from firebase_admin import credentials, firestore

cred = credentials.Certificate('backend-api/ehr-nexus-firebase-adminsdk-fbsvc-3e14345175.json')
firebase_admin.initialize_app(cred)
db = firestore.client()

def delete_collection(coll_ref, batch_size):
    docs = coll_ref.limit(batch_size).stream()
    deleted = 0
    for doc in docs:
        doc.reference.delete()
        deleted += 1
    if deleted >= batch_size:
        return delete_collection(coll_ref, batch_size)

delete_collection(db.collection('patients'), 100)
delete_collection(db.collection('appointments'), 100)
delete_collection(db.collection('consultations'), 100)

print("All wiped.")

import firebase_admin
from firebase_admin import credentials, firestore

cred = credentials.Certificate('serviceAccountKey.json')
firebase_admin.initialize_app(cred)
db = firestore.client()

patients_count = len(list(db.collection('patients').stream()))
print(f'Patients: {patients_count}')

orders_ref = db.collection('orders')
pending_orders = list(orders_ref.where('status', '==', 'pending').limit(5).stream())
for o in pending_orders:
    print(o.to_dict())

app_ref = db.collection('appointments')
print(len(list(app_ref.stream())))

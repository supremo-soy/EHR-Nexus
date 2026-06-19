import sys
try:
    import firebase_admin
    from firebase_admin import credentials, firestore

    cred = credentials.Certificate('serviceAccountKey.json')
    firebase_admin.initialize_app(cred)
    db = firestore.client()

    # Find Michael Johnson appointments that are stuck
    apps = db.collection('appointments').where('patientName', '==', 'Michael Johnson').stream()
    
    count = 0
    for doc in apps:
        data = doc.to_dict()
        if data.get('status') in ['pending', 'confirmed']:
            doc.reference.delete()
            print(f"Deleted stuck appointment: {doc.id}")
            count += 1
            
    print(f"Total deleted: {count}")
except Exception as e:
    print('Error:', e)

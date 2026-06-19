import os
import sys

# Find python from PATH or default python
import subprocess

with open('test_dash.py', 'w') as f:
    f.write('''
import sys
try:
    import firebase_admin
    from firebase_admin import credentials, firestore

    cred = credentials.Certificate('serviceAccountKey.json')
    firebase_admin.initialize_app(cred)
    db = firestore.client()

    patients_count = len(list(db.collection('patients').stream()))
    print('Patients:', patients_count)
except Exception as e:
    print('Error:', e)
''')


from firebase_admin import firestore
from flask import Flask, jsonify

app = Flask(__name__)
new_consultation = {'date': firestore.SERVER_TIMESTAMP, 'created_at': firestore.SERVER_TIMESTAMP}
resp = new_consultation.copy()
resp.pop('created_at', None)
if 'date' in resp and resp['date'] == firestore.SERVER_TIMESTAMP:
    resp.pop('date', None)

print('Popped date?', 'date' not in resp)
with app.app_context(): 
    print(jsonify(resp).data)

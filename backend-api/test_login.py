import os
import requests
# Firebase web API key comes from the environment; never hardcode it.
API_KEY = os.environ['FIREBASE_WEB_API_KEY']
res = requests.post(
    f'https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}',
    json={'email': 'doctor@ehrnexus.com', 'password': os.environ['DEMO_ACCOUNT_PASSWORD'], 'returnSecureToken': True}
)
print('Doctor login:', res.json())

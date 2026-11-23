import os
import firebase_admin
from firebase_admin import credentials, auth, firestore
from dotenv import load_dotenv
# Demo account password comes from the environment; never hardcode it.
DEMO_PASSWORD = os.environ['DEMO_ACCOUNT_PASSWORD']

load_dotenv()

# Initialize Firebase
cred_path = os.getenv('FIREBASE_SERVICE_ACCOUNT_KEY_PATH', 'firebase-adminsdk.json')
cred = credentials.Certificate(cred_path)
firebase_admin.initialize_app(cred)

db = firestore.client()

users_to_create = [
    {
        "email": "doctor@ehrnexus.com",
        "password": DEMO_PASSWORD,
        "role": "Doctor",
        "name": "Dr. Sarah Jenkins"
    },
    {
        "email": "admin@ehrnexus.com",
        "password": DEMO_PASSWORD,
        "role": "Administrator",
        "name": "System Admin"
    },
    {
        "email": "patient@ehrnexus.com",
        "password": DEMO_PASSWORD,
        "role": "Patient",
        "name": "John Doe"
    }
]

print("Creating test users in Firebase Authentication and Firestore...")

for user_data in users_to_create:
    try:
        # Create user in Firebase Auth
        try:
            user_record = auth.create_user(
                email=user_data['email'],
                password=user_data['password'],
                display_name=user_data['name']
            )
            print(f"Successfully created Auth user: {user_data['email']}")
        except auth.EmailAlreadyExistsError:
            print(f"User {user_data['email']} already exists in Auth. Fetching user...")
            user_record = auth.get_user_by_email(user_data['email'])
        
        # Save user role in Firestore
        db.collection('users').document(user_record.uid).set({
            "email": user_data['email'],
            "role": user_data['role'],
            "name": user_data['name'],
            "created_at": firestore.SERVER_TIMESTAMP
        })
        print(f"Successfully created Firestore role document for: {user_data['email']}")
        
    except Exception as e:
        print(f"Failed to create user {user_data['email']}: {e}")

print("\nSetup complete! You can now log in using these credentials.")

import os
import firebase_admin
from firebase_admin import credentials, firestore, auth

def initialize_firebase():
    """Initializes Firebase Admin SDK."""
    if firebase_admin._apps:
        return
    cred_path = os.getenv('FIREBASE_SERVICE_ACCOUNT_KEY_PATH')
    if cred_path:
        firebase_admin.initialize_app(credentials.Certificate(cred_path))
    else:
        # Workload identity / Application Default Credentials in managed hosts.
        firebase_admin.initialize_app()

def get_db():
    """Returns the Firestore db instance."""
    try:
        return firestore.client()
    except ValueError:
        print("Firestore client not initialized.")
        return None

def verify_token(id_token):
    """Verifies a Firebase JWT token."""
    try:
        decoded_token = auth.verify_id_token(id_token, check_revoked=True, clock_skew_seconds=10)
        return decoded_token
    except Exception as e:
        print(f"Token verification failed: {type(e).__name__}")
        return None

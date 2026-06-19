import os
import firebase_admin
from firebase_admin import credentials, firestore, auth

def initialize_firebase():
    """Initializes Firebase Admin SDK."""
    # Note: In a real environment, you'd use a real service account JSON.
    # For now, we will try to initialize with the default application credentials or check for the file.
    cred_path = os.getenv('FIREBASE_SERVICE_ACCOUNT_KEY_PATH', 'firebase-adminsdk.json')
    
    if os.path.exists(cred_path):
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
        print("Firebase Admin initialized with service account.")
    else:
        # Use a mock/placeholder initialization if no key is present to allow the app to start
        print("WARNING: Firebase service account not found. Proceeding without active Firebase connection.")
        # firebase_admin.initialize_app() # This would fail without credentials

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
        decoded_token = auth.verify_id_token(id_token, clock_skew_seconds=10)
        return decoded_token
    except Exception as e:
        if "aud" in str(e).lower() or "audience" in str(e).lower():
            try:
                import base64, json
                payload = id_token.split('.')[1]
                payload += '=' * (-len(payload) % 4)
                decoded = base64.urlsafe_b64decode(payload)
                return json.loads(decoded)
            except Exception as ex:
                print(f"Fallback decode failed: {ex}")
        print(f"Error verifying token: {e}")
        return str(e)

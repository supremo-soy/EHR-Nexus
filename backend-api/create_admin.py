import os
import getpass
import firebase_admin
from firebase_admin import credentials, auth, firestore

def setup_admin():
    cred_path = "firebase-adminsdk.json"
    if not os.path.exists(cred_path):
        print(f"Error: {cred_path} not found.")
        return

    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)
    db = firestore.client()

    email = "doctor@ehrnexus.com"
    # Never hardcode a password; type it when the script runs.
    password = getpass.getpass(f"New password for {email}: ")

    try:
        user = auth.get_user_by_email(email)
        print("User already exists, updating password...")
        auth.update_user(user.uid, password=password)
        uid = user.uid
    except firebase_admin.auth.UserNotFoundError:
        user = auth.create_user(email=email, password=password)
        uid = user.uid
        print("User created in Firebase Auth successfully.")

    # Add to firestore with Administrator role
    doc_ref = db.collection("users").document(uid)
    doc_ref.set({
        "email": email,
        "role": "Administrator",
        "name": "Dr. Admin",
        "specialty": "System Administration",
        "updated_at": firestore.SERVER_TIMESTAMP
    }, merge=True)

    print(f"Successfully configured {email} as Administrator in Firestore.")

if __name__ == "__main__":
    setup_admin()

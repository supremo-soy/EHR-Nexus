"""Refresh the dashboard read model independently of AI calculations."""
import os
import logging
import time
from pathlib import Path
from dotenv import load_dotenv

def main():
    load_dotenv(Path(__file__).parent / '.env')
    load_dotenv(Path(__file__).parent.parent / '.env')
    from firebase_config import initialize_firebase
    initialize_firebase()
    from firebase_admin import firestore
    from services.dashboard_reports import refresh_reports
    logging.basicConfig(level=logging.INFO)
    db = firestore.client()
    while True:
        try:
            if os.getenv('MAINTENANCE_MODE') != 'true' and os.getenv('DASHBOARD_MATERIALIZED', 'false').lower() == 'true':
                published = refresh_reports(db)
                logging.info('dashboard_projection_published=%s', published)
        except Exception:
            logging.error('dashboard_projection_failed')
        time.sleep(30)

if __name__ == '__main__': main()

"""Refresh the dashboard read model independently of AI calculations."""
import os
import logging
import time
from pathlib import Path

def main():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from clinical_core.runtime_secrets import load_local_environment
    load_local_environment(Path(__file__).parent)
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

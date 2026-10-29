"""One-time legacy assignment normalization. Dry run unless --apply is supplied."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT / 'backend-api'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    try:
        from clinical_core.runtime_secrets import load_local_environment
        load_local_environment(ROOT / 'backend-api')
        import firebase_config
        from services.order_assignments import normalize_missing_assignments
        firebase_config.initialize_firebase()
        db=firebase_config.get_db()
        print(json.dumps({'project':db.project,'applied':args.apply,**normalize_missing_assignments(db,args.apply)}))
    except Exception as error:
        print(json.dumps({'status':'failed','errorType':type(error).__name__}))
        return 1
    return 0

if __name__=='__main__':raise SystemExit(main())

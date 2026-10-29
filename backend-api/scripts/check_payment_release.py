"""Offline evidence preflight. Does not load .env, initialize Firebase or contact PayMongo."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend-api'))
from services.payment_release import assessment

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=ROOT / 'backend-api/config/payments.release.json')
    args = parser.parse_args()
    try: result = assessment(json.loads(args.manifest.read_text(encoding='utf-8')), args.manifest.parent)
    except (OSError, ValueError, TypeError, AttributeError):
        raise SystemExit('Payment release evidence is unreadable or malformed; collection remains blocked.') from None
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['evidenceComplete'] else 1)

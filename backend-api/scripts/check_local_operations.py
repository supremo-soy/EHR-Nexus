"""Local preflight: no Firebase initialization, network requests or configuration writes."""
import argparse,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'backend-api'))
from services.local_preflight import inspect_configuration
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--env-file',type=Path);args=parser.parse_args()
    env=dict(os.environ)
    if args.env_file:
        from clinical_core.runtime_secrets import environment_file_values
        env={**environment_file_values(args.env_file),**env}
    result=inspect_configuration(env,ROOT);print(json.dumps(result,indent=2));raise SystemExit(0 if result['passed'] else 1)

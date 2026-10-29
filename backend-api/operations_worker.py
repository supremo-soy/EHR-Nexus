"""Explicit local monitor process. It never starts/stops services or sends external messages."""
import argparse,json,logging,os,time,sys
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from services.operational_monitoring import collect,publish,policy

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def probe_ai():
    from urllib.parse import urlsplit
    value=os.getenv('AI_SERVICE_URL','http://127.0.0.1:5001').rstrip('/')
    url=urlsplit(value)
    if url.scheme not in ('http','https') or not url.hostname or url.username or url.password or url.path or url.query or url.fragment:return False
    with build_opener(NoRedirect()).open(Request(value+'/health'),timeout=3) as response:
        try:resource=json.loads(response.read(65536))
        except (ValueError,UnicodeError):return False
        from clinical_core import ENGINE_VERSION,CONTRACT_VERSION
        return (response.status==200 and isinstance(resource,dict) and resource.get('status')=='healthy'
                and resource.get('engineVersion')==ENGINE_VERSION and resource.get('contractVersion')==CONTRACT_VERSION)

def write_local_state(folder,value):
    folder=Path(folder)
    if folder.is_symlink():raise ValueError('State directory cannot be a symlink')
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/'monitor.json';temporary=folder/'monitor.tmp'
    if target.is_symlink() or temporary.is_symlink():raise ValueError('Unsafe monitor state path')
    with temporary.open('w',encoding='utf-8') as stream:json.dump(value,stream)
    os.chmod(temporary,0o600);os.replace(temporary,target)

def cycle(db,uploads,state_dir,receipt_path=None):
    try:
        receipt=None
        if receipt_path:
            path=Path(receipt_path)
            if path.is_file() and path.stat().st_size<16384:receipt=json.loads(path.read_text(encoding='utf-8'))
        sample=collect(db,uploads,probe_ai,receipt);publish(db,sample)
        state={'collectorAvailable':True,'checkedAt':sample['checkedAt'],'delivery':'local_admin_inbox','externalMessagesSent':False}
    except Exception as error:
        # Never print exception strings, paths, URLs, credentials or source rows.
        logging.error('local_monitor_failed exception_type=%s',type(error).__name__)
        from datetime import datetime,timezone
        state={'collectorAvailable':False,'checkedAt':datetime.now(timezone.utc).isoformat(),'delivery':'local_state_file','externalMessagesSent':False}
    write_local_state(state_dir,state)
    return state

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--project',required=True);parser.add_argument('--state-dir',type=Path,required=True)
    parser.add_argument('--backup-receipt',type=Path);parser.add_argument('--env-file',type=Path);parser.add_argument('--once',action='store_true');args=parser.parse_args()
    if args.env_file:
        from clinical_core.runtime_secrets import load_environment_file
        load_environment_file(args.env_file)
    from firebase_config import initialize_firebase
    initialize_firebase()
    from firebase_admin import firestore
    db=firestore.client()
    if db.project!=args.project:parser.error('Configured project does not match the explicit monitor target')
    uploads=os.getenv('UPLOAD_FOLDER',str(Path(__file__).parent/'uploads'))
    logging.basicConfig(level=logging.INFO)
    while True:
        result=cycle(db,uploads,args.state_dir,args.backup_receipt)
        if args.once:return 0 if result['collectorAvailable'] else 1
        time.sleep(policy()['checkIntervalSeconds'])
if __name__=='__main__':raise SystemExit(main())

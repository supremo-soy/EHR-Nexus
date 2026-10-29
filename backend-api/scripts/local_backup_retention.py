"""Preview owned verified-backup retention; apply only the exact reviewed saved plan."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'backend-api'))
from services.local_backups import retention_preview,apply_retention,atomic_file
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--destination',type=Path,required=True)
    parser.add_argument('--plan',type=Path,required=True);parser.add_argument('--days',type=int,default=30);parser.add_argument('--keep',type=int,default=2)
    parser.add_argument('--apply-reviewed',action='store_true');args=parser.parse_args()
    try:
        if args.apply_reviewed:
            plan=json.loads(args.plan.read_text());count=apply_retention(args.destination,plan,args.days,args.keep)
            print(json.dumps({'removed':count,'minimumKept':args.keep}))
        else:
            plan=retention_preview(args.destination,args.days,args.keep);atomic_file(args.plan,json.dumps(plan).encode())
            print(json.dumps({'candidates':len(plan),'retentionApplied':False,'minimumKept':args.keep}))
    except Exception as error:print(json.dumps({'retentionApplied':False,'errorType':type(error).__name__}));raise SystemExit(1)

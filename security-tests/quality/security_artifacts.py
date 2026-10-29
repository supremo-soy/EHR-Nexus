"""Scan public build artifacts without ever printing matching secret values."""
import argparse
import json
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parents[2]
PATTERNS={
 'private-key':rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
 'payment-secret':rb'sk_(?:test|live)_[A-Za-z0-9]{12,}',
 'webhook-secret':rb'whsk_[A-Za-z0-9]{12,}',
 'test-server':rb'__quality/',
 'fixture-account':rb'@quality\.example\.test',
 'clinical-test-marker':rb'phase5-private-clinical-marker',
}
def scan(folder):
 findings=[]
 for path in folder.rglob('*'):
  if path.is_file():
   data=path.read_bytes()
   for name,pattern in PATTERNS.items():
    if re.search(pattern,data):findings.append({'file':path.relative_to(folder).as_posix(),'rule':name})
 return findings
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--path',type=Path,default=ROOT/'frontend-web/dist');args=parser.parse_args()
 if not args.path.is_dir():raise SystemExit('Build the frontend before scanning public artifacts')
 result={'scope':'Known secret signatures and synthetic payloads only; not a comprehensive secret/PHI or container-image scan','findings':scan(args.path)}
 output=ROOT/'.cache/quality/phase5-public-artifacts.json';output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'findings':len(result['findings']),'report':output.relative_to(ROOT).as_posix()}));raise SystemExit(bool(result['findings']))

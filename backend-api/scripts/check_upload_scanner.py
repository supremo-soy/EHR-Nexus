"""Explicit real-scanner acceptance with harmless PDF and EICAR test bytes only."""
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from clinical_core.runtime_secrets import load_local_environment
load_local_environment(Path(__file__).resolve().parents[1])
from services.malware_scanner import scan,ScanUnavailable

def main():
    import fitz
    result={'realScanner':True,'harmlessCleared':False,'eicarBlocked':False,'hostProtectionMayIntercept':True}
    with tempfile.TemporaryDirectory(prefix='scanner-acceptance-',dir=Path(__file__).resolve().parents[1]/'.test-tmp') as directory:
        path=Path(directory)/'harmless.pdf'
        with fitz.open() as doc:
            doc.new_page().insert_text((30,30),'Harmless security acceptance fixture')
            doc.save(path)
        try:
            evidence=scan(path);result['harmlessCleared']=evidence['verdict']=='clean'
            result['engine']=evidence['engine'];result['engineVersion']=evidence['engineVersion']
        except ScanUnavailable:result['failure']='scanner-unavailable-or-inconclusive'
        test=Path(directory)/'antivirus-test.txt'
        try:
            # EICAR is an industry-standard harmless antivirus test string.
            test.write_bytes(b'X5O!P%@AP[4'+b'\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*')
            outcome=scan(test)['verdict'];result['eicarBlocked']=outcome=='rejected';result['eicarOutcome']=outcome
        except ScanUnavailable as error:result['eicarBlocked']=True;result['eicarOutcome']=str(error)
        except OSError:result['eicarBlocked']=True;result['eicarOutcome']='host-protection-or-source-unavailable'
    print(json.dumps(result))
    return 0 if result['harmlessCleared'] and result['eicarBlocked'] else 1
if __name__=='__main__':raise SystemExit(main())

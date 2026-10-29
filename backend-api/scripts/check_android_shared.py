"""Current-source shared regressions for Android completion. Never runs Android/JVM/emulators."""
import argparse
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
from android_release_acceptance import ROOT,fingerprints,source_digest
from check_reliability_rollout import synthetic_environment


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--node',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve();node=args.node.resolve()
    if not output.is_relative_to((ROOT/'.cache').resolve()):parser.error('Evidence must stay under workspace .cache')
    if not node.is_file():parser.error('Explicit local Node runtime unavailable')
    output.mkdir(parents=True,exist_ok=False);before=fingerprints();env=synthetic_environment()
    result={'passed':False,'sourceDigest':source_digest(before),'sourceSha256':before,'stages':{},'nativeBuildDeferred':True,'emulatorDeferred':True}
    def save():
        result['sourceUnchangedDuringChecks']=before==fingerprints()
        (output/'report.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    def run(name,command,cwd):
        print(name+': running',flush=True);code=None
        try:
            with (output/(name+'.log')).open('w',encoding='utf-8') as log:code=subprocess.run(command,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1200,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).returncode
        except (OSError,subprocess.TimeoutExpired):pass
        stage={'passed':False,'exitCode':code};result['stages'][name]=stage
        if code==0:
            if name=='backend':
                record=json.loads((output/'backend-results.json').read_text(encoding='utf-8'));stage.update({k:record[k] for k in ('tests','failed','errors','skipped','passed')})
            elif name=='web':
                record=json.loads((output/'web-results.json').read_text(encoding='utf-8'));stage.update(passed=record['success'] and record['numTotalTests']>0,tests=record['numTotalTests'],failed=record['numFailedTests'])
            else:stage['passed']=True
        save();print(name+': '+('passed' if stage['passed'] else 'failed'),flush=True)
    save()
    run('backend',[sys.executable,str(ROOT/'backend-api/scripts/check_reliability_rollout.py'),'--worker','backend','--output',str(output)],ROOT)
    run('web',[str(node),'node_modules/vitest/vitest.mjs','run','--pool=threads','--maxWorkers=1','--reporter=json','--outputFile='+str(output/'web-results.json')],ROOT/'security-tests')
    run('webBuild',[str(node),'node_modules/vite/bin/vite.js','build'],ROOT/'frontend-web')
    for path in (ROOT/'backend-api/scripts').glob('*android*.py'):ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
    run('staticContracts',[sys.executable,str(ROOT/'security-tests/quality/mobile_contract.py')],ROOT)
    result['passed']=all(result['stages'].get(name,{}).get('passed') is True for name in ('backend','web','webBuild','staticContracts')) and before==fingerprints()
    save();print(json.dumps({k:v for k,v in result.items() if k!='sourceSha256'}));return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())

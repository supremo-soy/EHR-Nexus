"""Run repeatable local checks, saving versioned metadata and logs without env values.

Example: backend-api/venv/Scripts/python.exe security-tests/quality/baseline.py --suite backend
Hosted CI, deployment, device, provider, and clinical acceptance are separate.
"""
import argparse,json,os,platform,subprocess,sys,time
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'.cache/quality/baseline'
def execute(name,command,cwd,env,timeout=600):
    started=time.monotonic()
    try:
        result=subprocess.run(command,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
        output=result.stdout;code=result.returncode
    except subprocess.TimeoutExpired as exc:output=(exc.stdout or b'')+b'\nCHECK TIMED OUT\n';code=124
    (OUT/f'{name}.log').write_bytes(output)
    return {'suite':name,'exitCode':code,'seconds':round(time.monotonic()-started,2),'log':str((OUT/f'{name}.log').relative_to(ROOT)).replace('\\','/')}
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--suite',choices=['all','backend','ai','web','privacy','regressions'],default='all');args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'PAYMENTS_SANDBOX_ENABLED':'false','PYTHONPATH':str(ROOT/'backend-api')+os.pathsep+str(ROOT),'TEMP':str(OUT),'TMP':str(OUT),'RAYON_NUM_THREADS':'2'}
    node=os.environ.get('EHR_TEST_NODE','node');python=sys.executable
    suites={'backend':[(python,'-m','unittest','discover','-s','tests')],
            'ai':[(python,str(ROOT/'security-tests/quality/ai_auth_runner.py'),'--output',str(OUT/'security-phase9-ai-auth-baseline.json'))],
            'privacy':[(node,'--test','draftPrivacy.test.mjs')],
            'regressions':[(python,'Ai-System/evaluate_regressions.py','--output',str(OUT/'synthetic-regressions.json'))],
            'web':[(node,'--max-old-space-size=768','node_modules/eslint/bin/eslint.js','.'),
                   (node,'--max-old-space-size=768','node_modules/vitest/vitest.mjs','run','--config','vitest.config.mjs','--maxWorkers=1'),
                   (node,'--max-old-space-size=768','node_modules/vite/bin/vite.js','build')]}
    cwd={'backend':ROOT/'backend-api','ai':ROOT/'Ai-System','privacy':ROOT/'security-tests','regressions':ROOT,'web':ROOT/'frontend-web'}
    selected=list(suites) if args.suite=='all' else [args.suite];checks=[]
    for suite in selected:
        for index,cmd in enumerate(suites[suite]):
            directory=ROOT/'security-tests' if suite=='web' and index==1 else cwd[suite]
            result=execute(f'{suite}-{index+1}',cmd,directory,env);checks.append(result);print(json.dumps(result),flush=True)
    def git(*args):return subprocess.run(['git',*args],cwd=ROOT,capture_output=True,text=True).stdout.strip()
    report={'schemaVersion':1,'checkedAt':datetime.now(timezone.utc).isoformat(),'platform':platform.platform(),'python':platform.python_version(),'node':subprocess.run([node,'--version'],capture_output=True,text=True).stdout.strip(),'revision':git('rev-parse','HEAD'),'workingTreeDirty':bool(git('status','--porcelain')),'scope':'Local source/synthetic checks only; not clean-checkout CI, deployed, provider, clinical, or device acceptance','checks':checks}
    (OUT/f'{args.suite}-report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return int(any(row['exitCode'] for row in checks))
if __name__=='__main__':raise SystemExit(main())

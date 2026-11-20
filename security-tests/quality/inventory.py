"""Reproducible source inventory; does not import the app, read .env, or contact Firebase."""
import argparse
import ast
import hashlib
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
ROLES={'CLINICAL_ROLES':['Doctor','Administrator'],'STAFF_ROLES':['Doctor','Administrator','Secretary']}
def source(path):return path.read_text(encoding='utf-8-sig')
def literal(node,default=None):
    try:return ast.literal_eval(node)
    except (ValueError,TypeError):return default
def value(node):return ROLES.get(node.id,{'expression':ast.unparse(node)}) if isinstance(node,ast.Name) else literal(node,{'expression':ast.unparse(node)})
def inventory():
    app=source(ROOT/'backend-api/app.py');prefixes={}
    for node in ast.walk(ast.parse(app)):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr=='register_blueprint' and node.args:
            prefixes[ast.unparse(node.args[0])]=next((literal(k.value) for k in node.keywords if k.arg=='url_prefix'),'')
    endpoints=[]
    for path in [ROOT/'backend-api/app.py',*sorted((ROOT/'backend-api/routes').glob('*.py'))]:
        for node in ast.walk(ast.parse(source(path))):
            if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
            decorators=node.decorator_list
            auth=any(ast.unparse(d).split('(')[0]=='requires_auth' for d in decorators)
            role=next((value(d.args[0]) for d in decorators if isinstance(d,ast.Call) and ast.unparse(d.func)=='requires_role' and d.args),None)
            for d in decorators:
                if not(isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr in ('route','get','post','put','patch','delete') and d.args):continue
                route=literal(d.args[0]);owner=ast.unparse(d.func.value)
                if not isinstance(route,str):continue
                methods=next((literal(k.value) for k in d.keywords if k.arg=='methods'),[d.func.attr.upper() if d.func.attr!='route' else 'GET'])
                endpoints.append({'path':prefixes.get(owner,'')+route,'methods':methods,'handler':node.name,'source':str(path.relative_to(ROOT)).replace('\\','/'),'line':node.lineno,'authentication':'token' if auth else 'route-specific/public','roles':role or 'resource/handler checks; review contract matrix','decorators':[ast.unparse(d) for d in decorators]})
    web=source(ROOT/'frontend-web/src/App.jsx')
    routes=[{'path':m.group(1),'line':web[:m.start()].count('\n')+1} for m in re.finditer(r'<Route\s+path="([^"]+)"',web)]
    api_paths=sorted((ROOT/'frontend-web/src/services/domains').glob('*.js'))
    api='\n'.join(source(p) for p in api_paths) if api_paths else source(ROOT/'frontend-web/src/services/api.js')
    methods=re.findall(r'^  (\w+):\s*(?:async\s*)?\(?',api,re.M)
    collections=set();flags=set()
    for folder in ('backend-api/routes','backend-api/services','backend-api/utils','clinical_core'):
        for path in sorted((ROOT/folder).glob('*.py')):
            text=source(path);collections.update(re.findall(r'\.collection\([\'\"]([^\'\"]+)[\'\"]',text));flags.update(re.findall(r'os\.(?:getenv|environ\.get)\([\'\"]([A-Z_]+)[\'\"]',text))
    android=ROOT/'android-app/app/src/main/java/com/example/ehrnexus/data/api/EhrApiService.kt'
    mobile=re.findall(r'@(GET|POST|PUT|PATCH|DELETE|Multipart)\s*(?:\("([^"]*)"\))?',source(android))
    jobs={str(p.relative_to(ROOT)).replace('\\','/'):re.findall(r'^def (\w+)\(',source(p),re.M) for p in (ROOT/'backend-api/worker.py',ROOT/'backend-api/report_worker.py',ROOT/'backend-api/operations_worker.py')}
    controls=[];navigation=[]
    for p in sorted((ROOT/'frontend-web/src').rglob('*.jsx'),key=lambda p:p.relative_to(ROOT).as_posix()):
        text=source(p);filename=str(p.relative_to(ROOT)).replace('\\','/')
        for m in re.finditer(r'<(button|input|select|textarea|form|Link|NavLink|a)\b',text):
            fragment=text[m.start():m.start()+350]
            name=re.search(r'(?:aria-label|id)="([^"]+)"',fragment.split('>')[0])
            controls.append({'source':filename,'line':text[:m.start()].count('\n')+1,'tag':m.group(1),'staticName':name.group(1) if name else None})
        for m in re.finditer(r'(?:to|href)="(/[^\"]*)"',text):
            navigation.append({'source':filename,'line':text[:m.start()].count('\n')+1,'path':m.group(1)})
    indexes=json.loads(source(ROOT/'firestore.indexes.json'))
    paths=[ROOT/'frontend-web/src/App.jsx',ROOT/'frontend-web/src/services/api.js',ROOT/'backend-api/app.py',ROOT/'firestore.rules',ROOT/'firestore.indexes.json',android,*sorted((ROOT/'backend-api/routes').glob('*.py'))]
    for folder in ('frontend-web/src','frontend-web/build','backend-api/services','backend-api/utils','backend-api/tests','backend-api/integration-tests','backend-api/scripts','clinical_core','Ai-System/services','Ai-System/tests','security-tests/quality'):
        paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ('.py','.js','.jsx','.mjs','.css','.cjs','.ps1'))
    paths.extend(p for p in (ROOT/'.githooks').glob('*') if p.is_file())
    paths.extend((ROOT/'security-tests').glob('*.mjs'))
    for folder in ('android-app/app/src','android-app/gradle'):
        paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ('.kt','.xml','.toml','.properties'))
    paths.extend([ROOT/'android-app/app/build.gradle.kts',ROOT/'android-app/build.gradle.kts',ROOT/'android-app/settings.gradle.kts'])
    paths.extend([ROOT/'frontend-web/package.json', ROOT/'security-tests/package.json'])
    paths.extend([ROOT/'frontend-web/package-lock.json',ROOT/'security-tests/package-lock.json',ROOT/'backend-api/requirements.lock.txt',ROOT/'Ai-System/requirements.lock.txt',ROOT/'compose.production.yml',ROOT/'.dockerignore',ROOT/'backend-api/Dockerfile',ROOT/'Ai-System/Dockerfile',ROOT/'frontend-web/Dockerfile',ROOT/'frontend-web/nginx.conf'])
    paths.extend([ROOT/'.github/workflows/ci.yml',ROOT/'Ai-System/main.py',ROOT/'Ai-System/models/MODEL_CARD.json',ROOT/'frontend-web/eslint.config.js',ROOT/'frontend-web/vite.config.js',ROOT/'firebase.quality-tests.json'])
    paths.extend([ROOT/'backend-api/worker.py',ROOT/'backend-api/report_worker.py',ROOT/'backend-api/operations_worker.py',ROOT/'compose.payments-sandbox.yml',ROOT/'.gitignore'])
    paths.extend(sorted((ROOT/'backend-api/config').glob('*.json')))
    paths.extend([ROOT/'Ai-System/safe_errors.py',ROOT/'Ai-System/evaluate_pipeline.py',ROOT/'Ai-System/evaluate_regressions.py',ROOT/'Ai-System/check_release_evidence.py',
                  ROOT/'Ai-System/prepare_clinical_review.py',ROOT/'Ai-System/schemas.py',ROOT/'clinical_core/ranking_policy.json',
                  ROOT/'Ai-System/evaluation/synthetic_regressions.json'])
    paths=sorted(set(paths),key=lambda p:p.relative_to(ROOT).as_posix())
    return {'schemaVersion':1,'scope':'Source inventory; control candidates include conditional/repeated controls and are not proof of rendered visibility or deployed acceptance','roles':['Doctor','Secretary','Patient','Administrator'],'webRoutes':routes,'staticNavigation':navigation,'uiControlCandidates':controls,'apiMethods':methods,'endpoints':endpoints,'collections':sorted(collections),'configurationVariableNames':sorted(flags),'jobs':jobs,'androidEndpoints':[{'method':m,'path':p} for m,p in mobile],'indexes':indexes,'sourceHashEncoding':'UTF-8 text with BOM removed and line endings normalized to LF','sourceHashes':{str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(source(p).encode('utf-8')).hexdigest() for p in paths}}
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    result=inventory();path=ROOT/'_unused/MD FILES/QUALITY_FEATURE_INVENTORY.json'
    rendered=json.dumps(result,indent=2)+'\n'
    if args.check:
        if not path.exists() or path.read_text(encoding='utf-8')!=rendered:
            raise SystemExit('Feature inventory is stale. Regenerate and review its contract/acceptance impact.')
    else:path.write_text(rendered,encoding='utf-8')
    print(json.dumps({'endpoints':len(result['endpoints']),'webRoutes':len(result['webRoutes']),'apiMethods':len(result['apiMethods']),'collections':len(result['collections']),'artifact':str(path.relative_to(ROOT))}))

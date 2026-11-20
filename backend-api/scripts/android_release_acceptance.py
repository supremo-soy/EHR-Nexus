"""Source-bound Android release checklist. No build, emulator, mail or publish side effects."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[2]
POLICY=ROOT/'android-app/acceptance/feature-matrix.json'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fingerprints(root=ROOT):
    paths=[]
    for directory,extensions in [('android-app/app/src',{'.kt','.xml','.json'}),('android-app/gradle',{'.toml','.properties','.jar'}),
        ('android-app/acceptance',{'.json'}),('backend-api/routes',{'.py'}),('backend-api/services',{'.py'}),
        ('backend-api/scripts',{'.py'}),('backend-api/tests',{'.py'}),('backend-api/utils',{'.py'}),('clinical_core',{'.py','.json'}),
        ('Ai-System',{'.py','.json','.txt'}),('frontend-web/src',{'.js','.jsx','.css'})]:
        if directory=='Ai-System':
            paths.extend(p for p in (root/directory).glob('*') if p.is_file() and p.suffix in extensions)
            paths.extend((root/directory/'tests').glob('*.py'))
            paths.extend((root/directory/'models').glob('*.json'))
            continue
        paths.extend(p for p in (root/directory).rglob('*') if p.is_file() and p.suffix in extensions)
    paths.extend((root/'security-tests').glob('*.mjs'));paths.extend((root/'security-tests/fixtures').glob('android-*-contract.json'))
    paths.extend(root/p for p in ['android-app/app/build.gradle.kts','android-app/build.gradle.kts','android-app/settings.gradle.kts',
        'android-app/gradle.properties','android-app/app/google-services.json','android-app/app/proguard-rules.pro','frontend-web/package-lock.json','security-tests/package-lock.json',
        'frontend-web/package.json','frontend-web/vite.config.js','frontend-web/eslint.config.js','security-tests/package.json',
        'backend-api/requirements.lock.txt','firestore.rules','firestore.indexes.json'])
    return {p.relative_to(root).as_posix():sha(p) for p in sorted(set(paths)) if p.is_file()}


def source_digest(values):return hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()


def https_origin(value,api=False):
    if not isinstance(value,str):return False
    try:
        parsed=urlsplit(value);port=parsed.port
        return parsed.scheme=='https' and bool(parsed.hostname) and parsed.username is None and parsed.password is None and not parsed.query and not parsed.fragment and '\\' not in value and not re.search(r'\s',value) and (parsed.path=='/api/v1/' if api else parsed.path in ('','/')) and (port is None or 1<=port<=65535)
    except ValueError:return False


def validate_policy(policy,root=ROOT):
    required=set(re.findall(r'^\| ([CDP]\d{2}|A\d{2})\b',(root/'_unused/MD FILES/ANDROID_WEB_PARITY_AUDIT_2026_10_28.md').read_text(encoding='utf-8'),re.M))
    rows=policy.get('features',[]);ids=[row.get('id') for row in rows]
    errors=[]
    if set(ids)!=required or len(ids)!=len(set(ids)):errors.append('Feature inventory is missing, duplicated or outside the audited scope')
    for row in rows:
        if row.get('status') not in ('source_implemented_unaccepted','blocking_release_acceptance'):errors.append('Unverified feature status: '+str(row.get('id')))
        if row.get('roles') not in (['Doctor'],['Patient'],['Doctor','Patient']):errors.append('Unsupported native role in '+str(row.get('id')))
        if not row.get('sources') or any(not safe_workspace_path(root,p).is_file() for p in row['sources']):errors.append('Source evidence missing for '+str(row.get('id')))
    return errors


def safe_workspace_path(root,value):
    if not isinstance(value,str):raise ValueError('Expected an evidence path')
    path=(root/value).resolve()
    if not path.is_relative_to(root.resolve()):raise ValueError('Evidence must stay inside the workspace')
    return path


def release_config_errors(config):
    if not isinstance(config,dict):return ['Release configuration must be an object']
    errors=[]
    if not https_origin(config.get('apiOrigin'),True) or not https_origin(config.get('webOrigin')):errors.append('Reviewed HTTPS API/web origins are required')
    if type(config.get('versionCode')) is not int or not 1<=config['versionCode']<=2100000000:errors.append('Explicit version code required')
    if not isinstance(config.get('versionName'),str) or not re.fullmatch(r'\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?',config['versionName']):errors.append('Explicit release version name required')
    if not isinstance(config.get('firebaseProjectId'),str) or not config['firebaseProjectId'].strip():errors.append('Reviewed Firebase project required')
    if not isinstance(config.get('certificateSha256'),str) or not re.fullmatch('[a-fA-F0-9]{64}',config['certificateSha256']):errors.append('Expected signing certificate fingerprint required')
    devices=config.get('deviceMatrix')
    if not isinstance(devices,list) or not devices or any(not isinstance(x,str) or not x.strip() for x in devices) or len(set(devices))!=len(devices):errors.append('Clinic-agreed device matrix required')
    return errors


def verify_apk(apk,apksigner,aapt,config,digest,root=ROOT):
    """Read-only installed SDK tools. Never sign, install, launch or publish an artifact."""
    errors=release_config_errors(config)
    if errors:return {'passed':False,'errors':errors}
    try:
        with zipfile.ZipFile(apk) as package:
            receipt=package.getinfo('assets/ehr-release-inputs.json')
            if receipt.file_size>8192:raise ValueError()
            inputs=json.loads(package.read(receipt))
        expected={key:config[key] for key in ('apiOrigin','webOrigin','versionCode','versionName','firebaseProjectId')}
        expected.update(sourceDigest=digest,firebaseConfigSha256=sha(root/'android-app/app/google-services.json'))
        if inputs!=expected:raise ValueError()
    except (ValueError,KeyError,OSError,zipfile.BadZipFile):return {'passed':False,'errors':['APK release-input receipt is missing, changed or bound to another candidate']}
    options={'capture_output':True,'text':True,'timeout':60,'creationflags':getattr(subprocess,'CREATE_NO_WINDOW',0)}
    signature=subprocess.run([str(apksigner),'verify','--verbose','--print-certs',str(apk)],**options)
    if signature.returncode or re.search(r'CN\s*=\s*Android Debug',signature.stdout,re.I):return {'passed':False,'errors':['Signature is invalid or uses a debug certificate']}
    certs=re.findall(r'Signer #\d+ certificate SHA-256 digest:\s*([a-fA-F0-9]{64})',signature.stdout)
    if len(certs)!=1 or certs[0].lower()!=config['certificateSha256'].lower():return {'passed':False,'errors':['Unexpected release signing certificate']}
    manifest=subprocess.run([str(aapt),'dump','badging',str(apk)],**options)
    package=re.search(r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",manifest.stdout)
    good=manifest.returncode==0 and package and package.group(1)=='com.example.ehrnexus' and package.group(2)==str(config['versionCode']) and package.group(3)==config['versionName'] and 'application-debuggable' not in manifest.stdout
    return {'passed':bool(good),'apkSha256':sha(apk),'certificateSha256':certs[0].lower(),'versionCode':config['versionCode'],'versionName':config['versionName'],
            'errors':[] if good else ['APK package/version/debug policy does not match reviewed release inputs']}


def validate_attestations(data,policy,digest,apk_hash,root=ROOT):
    """Validate linkage/completeness, not a person's identity or clinical judgement."""
    errors=[];rows=data.get('checks',[])
    expected=set(policy['humanChecks'])|{row['id'] for row in policy['features']}
    ids=[row.get('id') for row in rows]
    if len(ids)!=len(set(ids)) or set(ids)!=expected:errors.append('Every feature and human acceptance check needs one outcome')
    for row in rows:
        if row.get('status')!='passed' or not isinstance(row.get('reviewer'),str) or not row['reviewer'].strip():errors.append('Unaccepted or unnamed check: '+str(row.get('id')))
        if row.get('sourceDigest')!=digest or not apk_hash or row.get('apkSha256')!=apk_hash:errors.append('Stale or unbound acceptance: '+str(row.get('id')))
        try:
            stamp=datetime.fromisoformat(row.get('reviewedAt','').replace('Z','+00:00'))
            if stamp.tzinfo is None or stamp>datetime.now(timezone.utc):raise ValueError()
            evidence=safe_workspace_path(root,row.get('evidence'))
            if not evidence.is_file() or sha(evidence)!=row.get('evidenceSha256'):raise ValueError()
        except (ValueError,TypeError,OSError):errors.append('Missing dated/hash-bound evidence: '+str(row.get('id')))
    return errors


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--shared-report',type=Path)
    parser.add_argument('--native-report',type=Path)
    parser.add_argument('--release-config',type=Path)
    parser.add_argument('--attestations',type=Path)
    parser.add_argument('--apk',type=Path);parser.add_argument('--apksigner',type=Path);parser.add_argument('--aapt',type=Path)
    args=parser.parse_args();output=args.output.resolve()
    if not output.is_relative_to((ROOT/'.cache').resolve()):parser.error('Output must remain under workspace .cache')
    output.mkdir(parents=True,exist_ok=False)
    policy=json.loads(POLICY.read_text(encoding='utf-8'));before=fingerprints();digest=source_digest(before)
    static_errors=validate_policy(policy)
    checks={'sourceInventory':{'passed':not static_errors,'errors':static_errors}}
    if args.shared_report:
        shared=json.loads(args.shared_report.read_text(encoding='utf-8'))
        checks['sharedRegressions']={'passed':shared.get('sourceDigest')==digest and shared.get('sourceUnchangedDuringChecks') is True and all(shared.get('stages',{}).get(name,{}).get('passed') is True for name in ('backend','web','webBuild','staticContracts'))}
    if args.native_report:
        native=json.loads(args.native_report.read_text(encoding='utf-8'))
        bound=native.get('releaseSourceDigest')==digest and native.get('sourceUnchangedDuringChecks') is True
        authored={folder:sum(len(re.findall(r'@Test\b',p.read_text(encoding='utf-8'))) for p in (ROOT/'android-app/app/src'/folder).rglob('*.kt')) for folder in ('test','androidTest')}
        jvm=native.get('stages',{}).get('buildJvm',{});device=native.get('stages',{}).get('instrumentation',{})
        checks['nativeBuildJvm']={'passed':bound and jvm.get('passed') is True and jvm.get('tests',0)>=authored['test'] and jvm.get('failed')==0 and jvm.get('skipped')==0}
        checks['nativeInstrumentation']={'passed':bound and device.get('passed') is True and device.get('tests',0)>=authored['androidTest']}
    config=json.loads(args.release_config.read_text(encoding='utf-8')) if args.release_config else {}
    artifact={'passed':False,'status':'not_run'}
    if args.apk and args.apksigner and args.aapt:artifact=verify_apk(args.apk,args.apksigner,args.aapt,config,digest)
    checks['signedArtifact']=artifact
    if args.attestations:
        errors=validate_attestations(json.loads(args.attestations.read_text(encoding='utf-8')),policy,digest,artifact.get('apkSha256'))
        checks['humanAcceptance']={'passed':not errors,'errors':errors,'identityVerification':'Human evidence must be independently reviewed; schema checks do not authenticate reviewers'}
    required=['sourceInventory','sharedRegressions','nativeBuildJvm','nativeInstrumentation','signedArtifact','humanAcceptance']
    pending=[name for name in required if checks.get(name,{}).get('passed') is not True]
    result={'releaseReady':not pending and before==fingerprints(),'sourceDigest':digest,'sourceSha256':before,'checks':checks,'pending':pending,
            'features':policy['features'],'sourceUnchangedDuringChecks':before==fingerprints(),
            'scope':'Evidence inspection only. No build, emulator, real provider action, installation or publication performed.'}
    (output/'report.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    template={'checks':[{'id':key,'status':'not_run','reviewer':'','reviewedAt':'','sourceDigest':digest,'apkSha256':'','evidence':'','evidenceSha256':''} for key in policy['humanChecks']+[row['id'] for row in policy['features']]]}
    (output/'acceptance-template.json').write_text(json.dumps(template,indent=2)+'\n',encoding='utf-8')
    (output/'release-config-template.json').write_text(json.dumps({'apiOrigin':None,'webOrigin':None,'versionCode':None,'versionName':None,'firebaseProjectId':None,'certificateSha256':None,'deviceMatrix':[]},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'releaseReady':result['releaseReady'],'sourceInventoryPassed':not static_errors,'featureRows':len(policy['features']),'pending':pending}))
    return 0 if result['releaseReady'] else 2


if __name__=='__main__':raise SystemExit(main())

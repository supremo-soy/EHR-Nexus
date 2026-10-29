"""Explicit opt-in signed APK build. Never install, launch, charge, email or publish."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from android_release_acceptance import ROOT,fingerprints,source_digest,sha,release_config_errors,verify_apk


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--java-home',type=Path,required=True)
    parser.add_argument('--sdk',type=Path,required=True)
    parser.add_argument('--build-tools',required=True)
    args=parser.parse_args();output=args.output.resolve()
    if not output.is_relative_to((ROOT/'.cache').resolve()):parser.error('Evidence must stay under workspace .cache')
    config=json.loads(args.config.read_text(encoding='utf-8'));errors=release_config_errors(config)
    key=os.environ.get('EHR_ANDROID_KEYSTORE','');path=Path(key).resolve()
    if not key or not path.is_file() or path.is_relative_to(ROOT):errors.append('External operator-owned keystore required')
    if any(not os.environ.get(name) for name in ('EHR_ANDROID_STORE_PASSWORD','EHR_ANDROID_KEY_ALIAS','EHR_ANDROID_KEY_PASSWORD')):errors.append('Signing environment incomplete')
    if errors:print(json.dumps({'passed':False,'errors':errors}));return 2
    output.mkdir(parents=True,exist_ok=False);before=fingerprints();digest=source_digest(before)
    env=dict(os.environ);env.update(JAVA_HOME=str(args.java_home.resolve()),ANDROID_HOME=str(args.sdk.resolve()),GRADLE_USER_HOME=str(ROOT/'.cache/gradle'))
    command=[str(args.java_home/'bin/java.exe'),'-classpath',str(ROOT/'android-app/gradle/wrapper/gradle-wrapper.jar'),'org.gradle.wrapper.GradleWrapperMain',':app:assembleRelease',
        '--offline','--console=plain','--no-daemon','--max-workers=1','-Pkotlin.incremental=false','-Pkotlin.compiler.execution.strategy=in-process',
        '-PEHR_VERSION_CODE='+str(config['versionCode']),'-PEHR_VERSION_NAME='+config['versionName'],'-PEHR_API_BASE_URL='+config['apiOrigin'],
        '-PEHR_WEB_BASE_URL='+config['webOrigin'],'-PEHR_FIREBASE_PROJECT_ID='+config['firebaseProjectId'],'-PEHR_SOURCE_DIGEST='+digest,
        '-PEHR_FIREBASE_CONFIG_SHA256='+sha(ROOT/'android-app/app/google-services.json')]
    result={'passed':False,'sourceDigest':digest,'sourceSha256':before,'scope':'Signed APK build/verification only; no installation, runtime, clinician or distribution acceptance'}
    try:
        with (output/'build.log').open('w',encoding='utf-8') as log:
            code=subprocess.run(command,cwd=ROOT/'android-app',env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1800,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).returncode
        result['buildExitCode']=code
        if code==0:
            tools=args.sdk/'build-tools'/args.build_tools
            apk=ROOT/'android-app/app/build/outputs/apk/release/app-release.apk'
            result['artifact']=verify_apk(apk,tools/'apksigner.bat',tools/'aapt.exe',config,digest)
            result['passed']=result['artifact']['passed'] and before==fingerprints()
    except (OSError,ValueError,subprocess.TimeoutExpired):result['error']='Release build or artifact verification unavailable; inspect the private local log'
    result['sourceUnchangedDuringChecks']=before==fingerprints()
    (output/'report.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({key:value for key,value in result.items() if key!='sourceSha256'}));return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())

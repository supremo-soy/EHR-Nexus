"""Local Android build/JVM/isolated-emulator acceptance, never a user's device."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]


def fingerprints():
    paths = list((ROOT/'android-app/app/src').rglob('*.kt')) + list((ROOT/'android-app/app/src').rglob('*.xml')) + [ROOT/'android-app/app/build.gradle.kts'] + list((ROOT/'security-tests/fixtures').glob('android-*-contract.json'))
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def run(command, log, env, cwd=ROOT, timeout=1200):
    with log.open('w', encoding='utf-8') as stream:
        result = subprocess.run(command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--build-only', action='store_true', help='Verify artifacts/JVM/contracts only; runtime acceptance stays explicitly pending.')
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to((ROOT/'.cache').resolve()):
        parser.error('Evidence must remain under workspace .cache')
    output.mkdir(parents=True, exist_ok=False)
    before = fingerprints()
    from android_release_acceptance import fingerprints as release_fingerprints,source_digest
    release_before=release_fingerprints()
    record = {'passed': False, 'scope': 'local synthetic native completion; not physical-device or full Doctor/Patient feature acceptance',
              'stages': {}, 'sourceSha256': before, 'releaseSourceDigest':source_digest(release_before), 'ownedEmulatorStopped': False}
    child = None
    adb = ROOT/'.cache/android-sdk/platform-tools/adb.exe'
    serial = None
    def save():
        record['sourceUnchangedDuringChecks'] = before == fingerprints() and release_before == release_fingerprints()
        (output/'report.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8')
    save()
    try:
        from check_reliability_rollout import synthetic_environment
        env = synthetic_environment()
        java_home = ROOT/'.cache/jdk17/jdk17.0.20_12'
        env.update(JAVA_HOME=str(java_home), ANDROID_HOME=str(ROOT/'.cache/android-sdk'),
                   GRADLE_USER_HOME=str(ROOT/'.cache/gradle'), ANDROID_USER_HOME=str(output/'android-home'))
        command = [str(java_home/'bin/java.exe'), '-classpath', str(ROOT/'android-app/gradle/wrapper/gradle-wrapper.jar'),
                   'org.gradle.wrapper.GradleWrapperMain', ':app:assembleDebug', ':app:assembleDebugAndroidTest', ':app:testDebugUnitTest',
                   '--offline', '--console=plain', '--no-daemon', '--max-workers=1', '-Pkotlin.incremental=false', '-Pkotlin.compiler.execution.strategy=in-process']
        print('Android build/JVM: running', flush=True)
        build_started=time.time()
        code = run(command, output/'build.log', env, ROOT/'android-app', timeout=1800)
        suites = [ET.parse(p).getroot() for p in (ROOT/'android-app/app/build/test-results/testDebugUnitTest').glob('TEST-*.xml') if code==0 or p.stat().st_mtime>=build_started]
        jvm = {'tests': sum(int(s.get('tests','0')) for s in suites), 'failed': sum(int(s.get('failures','0'))+int(s.get('errors','0')) for s in suites), 'skipped': sum(int(s.get('skipped','0')) for s in suites), 'exitCode': code}
        jvm['passed'] = code == 0 and jvm['tests'] >= 142 and jvm['failed'] == 0 and jvm['skipped'] == 0
        record['stages']['buildJvm'] = jvm;save()
        if not jvm['passed']:
            raise RuntimeError('Native build/JVM acceptance failed')
        print('Android build/JVM: passed', flush=True)
        code = run([sys.executable, str(ROOT/'security-tests/quality/mobile_contract.py')], output/'contracts.log', env)
        record['stages']['staticContracts'] = {'passed': code == 0};save()
        if code:
            raise RuntimeError('Native static API contract acceptance failed')
        if args.build_only:
            record['runtimeDeferred'] = True
            artifacts = [ROOT/'android-app/app/build/outputs/apk/debug/app-debug.apk', ROOT/'android-app/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk']
            record['artifactSha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in artifacts}
            record['buildOnlyPassed'] = before == fingerprints() and release_before == release_fingerprints()
            save()
            print('Runtime instrumentation: explicitly deferred', flush=True)
            return 0 if record['buildOnlyPassed'] else 1
        emulator = Path(os.environ.get('LOCALAPPDATA',''))/'Android/Sdk/emulator/emulator.exe'
        if not emulator.is_file():
            raise RuntimeError('Cached emulator runtime unavailable')
        port = None
        for candidate in (5582, 5584, 5586):
            sockets = []
            try:
                for value in (candidate, candidate+1):
                    probe = socket.socket();sockets.append(probe);probe.bind(('127.0.0.1', value))
                port = candidate
                break
            except OSError:
                pass
            finally:
                for probe in sockets: probe.close()
        if port is None:
            raise RuntimeError('No dedicated emulator port available')
        serial = 'emulator-'+str(port)
        avd_root = output/'avd';avd = avd_root/'AndroidCompletion.avd';avd.mkdir(parents=True)
        config = (ROOT/'.cache/phase9/android-avd/Phase9.avd/config.ini').read_text(encoding='utf-8')
        config = re.sub(r'(?m)^AvdId\s*=.*$', 'AvdId=AndroidCompletion', config)
        config = re.sub(r'(?m)^avd.ini.displayname\s*=.*$', 'avd.ini.displayname=Android Completion Synthetic', config)
        (avd/'config.ini').write_text(config, encoding='utf-8')
        (avd_root/'AndroidCompletion.ini').write_text('avd.ini.encoding=UTF-8\npath='+str(avd)+'\ntarget=android-36\n', encoding='utf-8')
        (output/'emulator-home').mkdir(exist_ok=True)
        (output/'android-home').mkdir(exist_ok=True)
        env.update(ANDROID_AVD_HOME=str(avd_root), ANDROID_EMULATOR_HOME=str(output/'emulator-home'),
                   USERPROFILE=str(output/'android-home'), HOME=str(output/'android-home'))
        print('Owned synthetic emulator: booting with 1024 MB guest RAM', flush=True)
        time.sleep(3)
        with (output/'emulator.log').open('w', encoding='utf-8') as log:
            child = subprocess.Popen([str(emulator), '-avd', 'AndroidCompletion', '-port', str(port), '-no-window', '-no-audio',
                                      '-no-snapshot', '-no-boot-anim', '-gpu', 'swiftshader_indirect', '-cores', '2', '-memory', '1024'],
                                     env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW',0))
            ready = False
            deadline = time.monotonic()+420
            while time.monotonic()<deadline and child.poll() is None:
                try:
                    probe = subprocess.run([str(adb), '-s', serial, 'shell', 'getprop', 'sys.boot_completed'], env=env,
                                           capture_output=True, text=True, timeout=8, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    if probe.returncode == 0 and probe.stdout.strip() == '1':
                        ready = True;break
                except subprocess.TimeoutExpired:
                    pass
                time.sleep(2)
            if not ready:
                raise RuntimeError('Owned emulator boot unavailable')
            print('Owned synthetic emulator: testing', flush=True)
            apk = ROOT/'android-app/app/build/outputs/apk/debug/app-debug.apk'
            tests = ROOT/'android-app/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'
            for name, command in [('install-app', [str(adb), '-s', serial, 'install', '-r', str(apk)]),
                                  ('install-tests', [str(adb), '-s', serial, 'install', '-r', str(tests)]),
                                  ('precompile', [str(adb), '-s', serial, 'shell', 'cmd', 'package', 'compile', '-m', 'speed', '-f', 'com.example.ehrnexus'])]:
                if run(command, output/(name+'.log'), env, timeout=120):
                    raise RuntimeError('Owned emulator setup failed')
            command = [str(adb), '-s', serial, 'shell', 'am', 'instrument', '-w', '-r',
                       'com.example.ehrnexus.test/androidx.test.runner.AndroidJUnitRunner']
            code = run(command, output/'instrumentation.log', env, timeout=300)
            text = (output/'instrumentation.log').read_text(encoding='utf-8', errors='replace')
            count = re.search(r'OK \((\d+) tests?\)', text)
            record['stages']['instrumentation'] = {'tests': int(count.group(1)) if count else 0,
                'passed': code == 0 and count is not None and int(count.group(1)) >= 40,
                'device': 'owned-headless-API36-demo-emulator', 'physicalDevice': False}
            record['artifactSha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (apk, tests)}
    except Exception as error:
        record['failureType'] = type(error).__name__
    finally:
        if child is not None:
            if child.poll() is None and serial is not None:
                try: subprocess.run([str(adb), '-s', serial, 'emu', 'kill'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                except Exception: pass
            try: child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.terminate()
                try: child.wait(timeout=5)
                except subprocess.TimeoutExpired: child.kill();child.wait(timeout=5)
            record['ownedEmulatorStopped'] = child.poll() is not None
        record['passed'] = all(record['stages'].get(name, {}).get('passed') is True for name in ('buildJvm','staticContracts','instrumentation')) and record['ownedEmulatorStopped'] and before == fingerprints() and release_before == release_fingerprints()
        save()
    print(json.dumps({k:record.get(k) for k in ('passed','sourceUnchangedDuringChecks','ownedEmulatorStopped','failureType','stages')}), flush=True)
    return 0 if record['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

"""Offline Android route/security configuration audit; not device acceptance."""
import json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent))
from inventory import inventory

def normalized(path):
    return re.sub(r'<[^>]+>|\{[^}]+\}','{}',path.split('?')[0].strip('/'))

def audit():
    source=inventory();endpoints=source['endpoints'];checks=[]
    for row in source['androidEndpoints']:
        if row['method']=='Multipart':continue
        if row=={'method':'POST','path':'v1/accounts:signInWithPassword'}:
            client=(ROOT/'android-app/app/src/main/java/com/example/ehrnexus/data/api/RetrofitClient.kt').read_text()
            checks.append({**row,'matched':'https://identitytoolkit.googleapis.com/' in client,'externalProvider':'Firebase Identity Toolkit (fixed origin)'})
            continue
        if row=={'method':'POST','path':'v1/token'}:
            client=(ROOT/'android-app/app/src/main/java/com/example/ehrnexus/data/api/RetrofitClient.kt').read_text()
            checks.append({**row,'matched':'https://securetoken.googleapis.com/' in client,'externalProvider':'Firebase Secure Token (fixed origin)'})
            continue
        target=normalized('api/v1/'+row['path'])
        matches=[r for r in endpoints if normalized(r['path'])==target and row['method'] in r['methods']]
        checks.append({**row,'matched':bool(matches)})
    manifest=(ROOT/'android-app/app/src/main/AndroidManifest.xml').read_text()
    client=(ROOT/'android-app/app/src/main/java/com/example/ehrnexus/data/api/RetrofitClient.kt').read_text()
    config=(ROOT/'android-app/app/build.gradle.kts').read_text()
    failures=[]
    if any(not r['matched'] for r in checks):failures.append('Android route or HTTP method lacks a backend contract')
    for required in ('android:allowBackup="false"','android:usesCleartextTraffic="false"'):
        if required not in manifest:failures.append('Release manifest missing '+required)
    if '.retryOnConnectionFailure(false)' not in client or '.followRedirects(false)' not in client:failures.append('Implicit network retry or redirect is enabled')
    if 'EHR_WEB_BASE_URL' not in config:failures.append('Explicit web origin configuration is absent')
    return {'scope':'Static route/method and release policy check only; payloads and actual device flows require tests','endpoints':checks,'failures':failures}

if __name__=='__main__':
    result=audit();print(json.dumps(result,indent=2));sys.exit(bool(result['failures']))

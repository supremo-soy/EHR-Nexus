import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const python=process.env.EHR_TEST_PYTHON||(process.platform==='win32'?path.join(root,'backend-api/venv/Scripts/python.exe'):'python');
for(const [name,settings] of [
  ['missing emulator configuration',{}],
  ['a non-demo project',{FIRESTORE_EMULATOR_HOST:'127.0.0.1:48089',FIREBASE_AUTH_EMULATOR_HOST:'127.0.0.1:19098',GCLOUD_PROJECT:'production-project',EHR_QUALITY_FIXTURE:'synthetic-only'}],
  ['a remote Firestore destination',{FIRESTORE_EMULATOR_HOST:'firestore.googleapis.com:443',FIREBASE_AUTH_EMULATOR_HOST:'127.0.0.1:19098',GCLOUD_PROJECT:'demo-ehr-nexus',EHR_QUALITY_FIXTURE:'synthetic-only'}],
])test('quality server refuses '+name+' before initializing Firebase',()=>{
  const env={...process.env};for(const key of ['FIRESTORE_EMULATOR_HOST','FIREBASE_AUTH_EMULATOR_HOST','GCLOUD_PROJECT','EHR_QUALITY_FIXTURE'])delete env[key];
  const result=spawnSync(python,['security-tests/quality/server.py'],{cwd:root,env:{...env,...settings},encoding:'utf8',timeout:10000});
  assert.notEqual(result.status,0);assert.match(result.stderr,/Quality server requires the dedicated loopback emulators and demo project/);
  assert.doesNotMatch(result.stdout,/Serving Flask/);
});

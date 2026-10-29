// Invoked by firebase emulators:exec. Own processes only; no production services.
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import fs from 'node:fs';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
if(process.env.FIRESTORE_EMULATOR_HOST!=='127.0.0.1:48089'||process.env.FIREBASE_AUTH_EMULATOR_HOST!=='127.0.0.1:19098') throw new Error('Dedicated quality emulators required');
const output=path.join(root,'.cache/quality');fs.mkdirSync(output,{recursive:true});
const env={...process.env,GCLOUD_PROJECT:'demo-ehr-nexus',EHR_QUALITY_FIXTURE:'synthetic-only',NO_PROXY:'127.0.0.1,localhost'};
const children=[];
const processLog=path.join(output,'test-processes.jsonl');fs.writeFileSync(processLog,'');
function start(command,args,name,cwd=root){const fd=fs.openSync(path.join(output,name+'.log'),'w');const child=spawn(command,args,{cwd,env,stdio:['ignore',fd,fd],windowsHide:true});children.push(child);child.once('exit',(code,signal)=>{fs.appendFileSync(processLog,JSON.stringify({service:name,pid:child.pid,code,signal,at:new Date().toISOString()})+'\n');});return child;}
async function ready(url){const deadline=Date.now()+90000;while(Date.now()<deadline){try{const r=await fetch(url);if(r.ok)return;}catch{}await new Promise(r=>setTimeout(r,500));}throw new Error('Test service did not become ready: '+url);}
let code=1;
try{
  const python=process.env.EHR_TEST_PYTHON||(process.platform==='win32'?path.join(root,'backend-api/venv/Scripts/python.exe'):'python');
  start(python,['security-tests/quality/server.py'],'api');
  start(process.execPath,['--max-old-space-size=768',path.join(root,'frontend-web/node_modules/vite/bin/vite.js'),'--config',path.join(root,'security-tests/quality/vite.config.mjs'),'--configLoader','native'],'web',path.join(root,'frontend-web'));
  await ready('http://127.0.0.1:5509/api/v1/health');await ready('http://127.0.0.1:5189');
  const cypressEnv={...env};delete cypressEnv.ELECTRON_RUN_AS_NODE;delete cypressEnv.NODE_OPTIONS;
  if(process.platform==='win32'&&!cypressEnv.CYPRESS_CACHE_FOLDER&&fs.existsSync(path.join(root,'.cache/cypress')))cypressEnv.CYPRESS_CACHE_FOLDER=path.join(root,'.cache/cypress');
  const config=process.argv.includes('--phase8-ui')?'phase8-ui.config.mjs':process.argv.includes('--ui')?'ui.config.mjs':'cypress.config.mjs';
  const child=spawn(process.execPath,['frontend-web/node_modules/cypress/bin/cypress','run','--config-file','security-tests/quality/'+config,'--browser','electron'],{cwd:root,env:cypressEnv,stdio:'inherit',windowsHide:true});
  children.push(child);code=await new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',v=>resolve(v??1));});
}catch(error){console.error(error.message);}finally{for(const child of children){if(child.exitCode===null)child.kill();}}
process.exitCode=code;

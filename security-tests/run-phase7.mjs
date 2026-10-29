import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const cwd=fileURLToPath(new URL('.',import.meta.url));
for(const args of [['run-phase2.mjs'],['--test','firestore.test.mjs']]){
 const result=spawnSync(process.execPath,args,{cwd,stdio:'inherit',env:process.env,timeout:240000});
 if(result.error||result.status!==0){console.error('Phase 7 isolated verification failed', {stage:args.at(-1),status:result.status});process.exit(result.status||1);}
}

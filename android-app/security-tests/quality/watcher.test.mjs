// Firebase's reviewed watcher call sites use concrete rule files/directories.
// Chokidar 4 removes the vulnerable glob parser; keep those CLI contracts tested.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdirSync,mkdtempSync,writeFileSync,rmSync,realpathSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import chokidar from 'chokidar';

for(const mode of ['file','directory'])test('patched Firebase watcher observes a changed concrete '+mode,{timeout:15000},async()=>{
 const root=fileURLToPath(new URL('../../.cache/phase8-watchers/',import.meta.url));mkdirSync(root,{recursive:true});
 const folder=mkdtempSync(path.join(root,'synthetic-')),file=path.join(folder,'rules.txt');writeFileSync(file,'synthetic initial');
 const watcher=chokidar.watch(mode==='file'?file:folder,{ignoreInitial:true,persistent:true});
 let timer;
 try{
  await new Promise((resolve,reject)=>{timer=setTimeout(()=>reject(new Error('Watcher readiness timed out')),5000);watcher.once('ready',()=>{clearTimeout(timer);resolve();});watcher.once('error',reject);});
  const changed=new Promise((resolve,reject)=>{timer=setTimeout(()=>reject(new Error('Rule reload event timed out')),5000);watcher.once('change',value=>{clearTimeout(timer);resolve(value);});});
  writeFileSync(file,'synthetic changed');assert.equal(await changed,file);
 }finally{
  clearTimeout(timer);await watcher.close();
  const actual=realpathSync(folder),base=realpathSync(root)+path.sep;
  assert.ok(actual.startsWith(base)&&path.basename(actual).startsWith('synthetic-'));
  rmSync(actual,{recursive:true});
 }
});

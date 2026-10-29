import {mkdirSync,writeFileSync,readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {gzipSync} from 'node:zlib';
import {fileURLToPath} from 'node:url';

export function bundleReport({initialBudget=Infinity,chunkBudget=Infinity}={}){
 let report,reportPath;
 return {name:'ehr-bundle-budget',generateBundle(_,bundle){
  const chunks=Object.values(bundle).filter(item=>item.type==='chunk');
  const seen=new Set();
  function walk(name){if(seen.has(name)||bundle[name]?.type!=='chunk')return;seen.add(name);bundle[name].imports.forEach(walk);}
  chunks.filter(item=>item.isEntry).forEach(item=>walk(item.fileName));
  const rows=chunks.map(item=>({file:item.fileName,bytes:Buffer.byteLength(item.code),gzipBytes:gzipSync(item.code).length,
   initial:seen.has(item.fileName),modules:Object.keys(item.modules).map(name=>name.replaceAll('\\','/').replace(/^.*\/frontend-web\//,'')).sort()}));
  const initialBytes=rows.filter(row=>row.initial).reduce((sum,row)=>sum+row.bytes,0);
  const output=fileURLToPath(new URL('../../.cache/quality/phase4/',import.meta.url));mkdirSync(output,{recursive:true});
  report={schemaVersion:2,measurement:'Build graph plus final emitted files; Vite may rewrite preloads after generateBundle',initialBytes,initialGzipBytes:rows.filter(r=>r.initial).reduce((s,r)=>s+r.gzipBytes,0),chunks:rows};
  reportPath=output+'/bundle-'+(process.env.EHR_BUNDLE_BASELINE==='true'?'before':'after')+'.json';
 },writeBundle(options){
  for(const row of report.chunks){const bytes=readFileSync(resolve(options.dir,row.file));row.emittedBytes=bytes.length;row.emittedGzipBytes=gzipSync(bytes).length;}
  report.emittedInitialBytes=report.chunks.filter(row=>row.initial).reduce((sum,row)=>sum+row.emittedBytes,0);
  report.emittedInitialGzipBytes=report.chunks.filter(row=>row.initial).reduce((sum,row)=>sum+row.emittedGzipBytes,0);
  writeFileSync(reportPath,JSON.stringify(report,null,2)+'\n');
  if(report.emittedInitialBytes>initialBudget)this.error(`Initial JavaScript exceeds the ${initialBudget}-byte budget (${report.emittedInitialBytes}).`);
  for(const row of report.chunks)if(row.emittedBytes>chunkBudget)this.error(`Chunk ${row.file} exceeds the ${chunkBudget}-byte budget (${row.emittedBytes}).`);
 }};
}

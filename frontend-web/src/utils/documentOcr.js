/** Browser-local reading with table-aware PDFs and OCR for scanned pages. */
import {createWorker, PSM} from 'tesseract.js';
import workerUrl from 'tesseract.js/dist/worker.min.js?url';
import {documentType, hasUsableText, pdfTextRows, imageTextRows, ocrQuality} from './ocrTextLayout';

const MAX_BYTES = 15 * 1024 * 1024;
const MAX_PAGES = 20;
function checkAbort(signal) { if (signal?.aborted) throw new DOMException('Reading cancelled', 'AbortError'); }
function emit(progress, value, status) { progress?.({progress:Math.min(100,Math.max(0,Math.round(value))),status}); }

async function prepareImage(file, rotation = 0) {
  const bitmap = await createImageBitmap(file);
  try {
    const scale = Math.min(3000 / Math.max(bitmap.width,bitmap.height), Math.max(1,1600 / bitmap.width));
    const w=Math.max(1,Math.round(bitmap.width*scale)), h=Math.max(1,Math.round(bitmap.height*scale));
    const sideways = rotation % 180 !== 0;
    const canvas=document.createElement('canvas'); canvas.width=sideways?h:w;canvas.height=sideways?w:h;
    const ctx=canvas.getContext('2d');
    ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.translate(canvas.width/2,canvas.height/2);ctx.rotate(rotation*Math.PI/180);
    ctx.drawImage(bitmap,-w/2,-h/2,w,h);
    return canvas;
  } finally { bitmap.close(); }
}

async function recognize(image, onProgress, signal) {
  checkAbort(signal);
  const worker=await createWorker('eng', 1, {workerPath:workerUrl, logger:message=>{
    emit(onProgress,message.status==='recognizing text'?(message.progress||0)*100:5,
      message.status==='recognizing text'?'Reading text...':'Preparing OCR engine...');
  }});
  const abort=()=>{worker.terminate().catch(()=>{});};
  signal?.addEventListener('abort',abort,{once:true});
  try {
    checkAbort(signal);
    await worker.setParameters({tessedit_pageseg_mode:PSM.AUTO,preserve_interword_spaces:'1',user_defined_dpi:'300'});
    let best=(await worker.recognize(image,{}, {blocks:true})).data;
    checkAbort(signal);
    if (best.confidence < 65 || !hasUsableText(best.text || '')) {
      emit(onProgress,5,'Trying an alternate page layout...');
      await worker.setParameters({tessedit_pageseg_mode:PSM.SPARSE_TEXT});
      const alternative=(await worker.recognize(image,{}, {blocks:true})).data;
      if (hasUsableText(alternative.text || '') && (!hasUsableText(best.text || '') || alternative.confidence > best.confidence)) best=alternative;
    }
    checkAbort(signal);
    return {text:imageTextRows(best),...ocrQuality(best)};
  } finally { signal?.removeEventListener('abort',abort);await worker.terminate().catch(()=>{}); }
}

export async function extractTextFromImage(file,onProgress=null,options={}) {
  return (await readDocument(file,onProgress,options)).text;
}
export async function extractTextFromTextFile(file) { return file.text(); }
export async function extractTextFromPdf(file,onProgress=null,options={}) {
  return (await readDocument(file,onProgress,{...options,type:'pdf'})).text;
}
export async function parseDocumentFile(file,onProgress=null,options={}) {
  return (await readDocument(file,onProgress,options)).text;
}

export async function readDocument(file,onProgress=null,{signal,rotation=0,type}={}) {
  if (!file) throw new Error('No file provided.');
  if (file.size > MAX_BYTES) throw new Error('Document exceeds the 15 MB limit.');
  if (![0,90,180,270].includes(rotation)) throw new Error('Choose a 90-degree rotation.');
  checkAbort(signal);
  const kind=type || documentType(file),pages=[];
  emit(onProgress,0,'Opening document...');
  if (kind==='text') {
    const text=await file.text();checkAbort(signal);
    if (text.length>200000) throw new Error('Text exceeds 200,000 characters. Split the report into smaller documents.');
    pages.push({page:1,method:'text',confidence:null,text});
  } else if (kind==='image') {
    const canvas=await prepareImage(file,rotation);
    const result=await recognize(canvas,onProgress,signal);
    pages.push({page:1,method:'image-ocr',...result});
    canvas.width=canvas.height=1;
  } else {
    const pdfjs=await import('pdfjs-dist');
    const bundledWorker=await import('pdfjs-dist/build/pdf.worker.min.mjs?url');
    pdfjs.GlobalWorkerOptions.workerSrc=bundledWorker.default;
    const task=pdfjs.getDocument({data:await file.arrayBuffer(),isEvalSupported:false});
    const abort=()=>{task.destroy().catch(()=>{});};signal?.addEventListener('abort',abort,{once:true});
    try {
      checkAbort(signal);
      const pdf=await task.promise;
      if (pdf.numPages>MAX_PAGES) throw new Error('Choose a report with at most 20 pages. Split larger documents first.');
      for (let n=1;n<=pdf.numPages;n++) {
        checkAbort(signal);emit(onProgress,(n-1)/pdf.numPages*100,`Reading page ${n} of ${pdf.numPages}...`);
        const page=await pdf.getPage(n);
        try {
          const content=await page.getTextContent();
          const text=pdfTextRows(content.items);
          if (hasUsableText(text) && rotation===0) pages.push({page:n,method:'pdf-text',confidence:null,text});
          else {
            const base=page.getViewport({scale:1,rotation:(page.rotate+rotation)%360});
            const scale=Math.min(3,3000/Math.max(base.width,base.height));
            const viewport=page.getViewport({scale,rotation:(page.rotate+rotation)%360});
            const canvas=document.createElement('canvas');canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
            await page.render({canvasContext:canvas.getContext('2d'),viewport,background:'white'}).promise;
            const result=await recognize(canvas,p=>emit(onProgress,((n-1)+(p.progress/100))/pdf.numPages*100,`Page ${n}/${pdf.numPages}: ${p.status}`),signal);
            pages.push({page:n,method:'scanned-pdf-ocr',...result});canvas.width=canvas.height=1;
          }
        } finally { page.cleanup(); }
      }
    } catch(error) {
      checkAbort(signal);
      throw new Error(error.message || 'PDF could not be read. Try a clear image or paste its text.',{cause:error});
    } finally {signal?.removeEventListener('abort',abort);await task.destroy().catch(()=>{});}
  }
  checkAbort(signal);
  const text=pages.map(p=>`--- Page ${p.page} ---\n${p.text.trim()}`).join('\n\n');
  if(text.length>200000) throw new Error('Extracted text exceeds 200,000 characters. Split the document.');
  emit(onProgress,100,'Document reading complete');
  return {text,pages:pages.map(({text,...metadata})=>({...metadata,characters:text.length})),warnings:pages.filter(p=>!hasUsableText(p.text) || p.quality==='unclear' || p.lowConfidenceNumericTokens>0).map(p=>`Page ${p.page}: text or numbers may be unclear. Retake a closer, flat, well-lit photo or verify every field against the original.`)};
}

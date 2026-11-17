// Preserve PDF table rows instead of flattening an entire page into one sentence.
export function pdfTextRows(items) {
  const rows = [];
  for (const item of items) {
    if (!item.str?.trim() || !item.transform) continue;
    const y = item.transform[5];
    const tolerance = Math.max(2, Math.abs(item.height || item.transform[3] || 10) * .35);
    let row = rows.find(row => Math.abs(row.y - y) <= tolerance);
    if (!row) { row = {y, items:[]}; rows.push(row); }
    row.items.push(item);
  }
  return rows.sort((a,b) => b.y-a.y).map(row => row.items.sort((a,b) => a.transform[4]-b.transform[4]).map(item => item.str).join('\t')).join('\n');
}

export function hasUsableText(text) {
  return text.replace(/\s/g, '').length >= 30 && (text.match(/[A-Za-z]{2,}/g) || []).length >= 3;
}

// OCR can emit a separate block per column. Rejoin words by their page position,
// not by block order, so reference intervals remain beside their own results.
export function imageTextRows(data) {
  const lines=(data.blocks||[]).flatMap(block=>(block.paragraphs||[]).flatMap(paragraph=>paragraph.lines||[]));
  const words=lines.flatMap(line=>line.words||[])
    .filter(word=>word.text?.trim() && word.bbox && ['x0','y0','x1','y1'].every(key=>Number.isFinite(word.bbox[key])));
  if (!words.length) return data.text || '';
  const heights=words.map(word=>word.bbox.y1-word.bbox.y0).filter(h=>h>0).sort((a,b)=>a-b);
  const height=heights[Math.floor(heights.length/2)]||10;
  const baselines=lines.filter(line=>line.baseline && line.bbox && line.baseline.x1-line.baseline.x0>height*15)
    .map(line=>({y:(line.bbox.y0+line.bbox.y1)/2,slope:(line.baseline.y1-line.baseline.y0)/(line.baseline.x1-line.baseline.x0)}))
    .filter(line=>Number.isFinite(line.slope)&&Math.abs(line.slope)<.15);
  const centers=new Map(words.map(word=>{
    const y=(word.bbox.y0+word.bbox.y1)/2;
    // Local baselines account for a tilted or folded sheet. A single global
    // horizontal line can otherwise attach a result to the test below it.
    const nearby=[...baselines].sort((a,b)=>Math.abs(a.y-y)-Math.abs(b.y-y)).slice(0,5).map(line=>line.slope).sort((a,b)=>a-b);
    return [word,y-(nearby[Math.floor(nearby.length/2)]||0)*(word.bbox.x0+word.bbox.x1)/2];
  }));
  const rowCenter=word=>centers.get(word);
  const rows=[];
  for (const word of words.sort((a,b)=>rowCenter(a)-rowCenter(b))) {
    const center=rowCenter(word);
    let row=rows.find(row=>Math.abs(row.center-center)<=height*.6);
    if (!row) {row={center,words:[]};rows.push(row);}
    row.words.push(word);
    row.center=row.words.reduce((sum,w)=>sum+rowCenter(w),0)/row.words.length;
  }
  return rows.sort((a,b)=>a.center-b.center).map(row=>row.words.sort((a,b)=>a.bbox.x0-b.bbox.x0)
    .map((word,index,sorted)=>(index?(word.bbox.x0-sorted[index-1].bbox.x1>height*1.5?'\t':' '):'')+word.text.trim()).join('')).join('\n');
}

export function documentType(file) {
  const name = (file.name || '').toLowerCase();
  if (file.type === 'application/pdf' || name.endsWith('.pdf')) return 'pdf';
  if (['image/png','image/jpeg','image/webp','image/bmp'].includes(file.type) || /\.(png|jpe?g|jfif|webp|bmp)$/.test(name)) return 'image';
  if (['text/plain','text/csv'].includes(file.type) || /\.(txt|csv)$/.test(name)) return 'text';
  throw new Error('Choose a PDF, PNG, JPG/JFIF, WebP, BMP, TXT or CSV file.');
}

export function ocrQuality(data) {
  const words=(data.blocks||[]).flatMap(block=>(block.paragraphs||[]).flatMap(paragraph=>(paragraph.lines||[]).flatMap(line=>line.words||[])));
  const numeric=words.filter(word=>/\d/.test(word.text||'')&&Number.isFinite(word.confidence));
  const lowConfidenceNumericTokens=numeric.filter(word=>word.confidence<70).length;
  const confidence=Number.isFinite(data.confidence)?Math.round(data.confidence):null;
  return {confidence,lowConfidenceNumericTokens,numericTokens:numeric.length,
    quality:!hasUsableText(data.text||'')||confidence===null||confidence<65?'unclear':lowConfidenceNumericTokens?'needs-review':'review-required'};
}

export function labReadingQuality(reading,result) {
  if(!result)return null;
  const rows=result.biomarkers||[];
  const unresolved=result.unresolvedLines?.length||0;
  const unclearFields=rows.filter(row=>(row.reviewIssues||[]).some(issue=>/unclear|ambiguous|comma-formatted/i.test(issue))).length;
  if(!rows.length)return {status:'unclear',message:'Lab data could not be read clearly. Upload a clearer photo or PDF, or transcribe from the original.'};
  if(reading?.pages?.some(page=>page.quality==='unclear')||unresolved||unclearFields||reading?.pages?.some(page=>page.lowConfidenceNumericTokens>0))
    return {status:'partial',message:'Partially readable document. Some text or numeric fields are unclear. Compare every result with the source; upload a clearer copy or transcribe unclear rows.'};
  return {status:'review-required',message:'Observations found. Review each result, unit and reference interval against the original before saving.'};
}

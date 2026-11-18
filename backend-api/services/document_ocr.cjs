// Local development fallback. Only the English language model is downloaded;
// the document stays on this machine. Production supplies native Tesseract.
const path = require('node:path');
const os = require('node:os');
const fs = require('node:fs');
const {createWorker, PSM} = require(path.resolve(__dirname, '../..', 'frontend-web/node_modules/tesseract.js'));
const cachePath = process.env.OCR_LANGUAGE_CACHE || path.join(os.tmpdir(), 'ehr-nexus-ocr-language');
fs.mkdirSync(cachePath, {recursive:true});
(async()=>{
  const worker = await createWorker('eng', 1, {cachePath});
  try {
    await worker.setParameters({tessedit_pageseg_mode:(/^(4|6|11)$/.test(process.env.OCR_PSM||'')?process.env.OCR_PSM:PSM.AUTO), preserve_interword_spaces:'1', user_defined_dpi:'300'});
    const {data} = await worker.recognize(process.argv[2], {}, {blocks:true});
    const lines=(data.blocks||[]).flatMap(block=>(block.paragraphs||[]).flatMap(paragraph=>paragraph.lines||[]));
    const words=lines.flatMap(line=>(line.words||[]).map(word=>({text:word.text,confidence:word.confidence,
      x:word.bbox.x0,y:word.bbox.y0,w:word.bbox.x1-word.bbox.x0,h:word.bbox.y1-word.bbox.y0})));
    const {pathToFileURL}=require('node:url');
    const {imageTextRows}=await import(pathToFileURL(path.resolve(__dirname,'../..','frontend-web/src/utils/ocrTextLayout.js')).href);
    const crypto=require('node:crypto');
    const language=['eng.traineddata','eng.traineddata.gz'].map(name=>path.join(cachePath,name)).find(file=>fs.existsSync(file));
    const engineIdentity={implementation:'tesseract.js',version:require(path.resolve(__dirname,'../..','frontend-web/node_modules/tesseract.js/package.json')).version,
      languageSha256:language?crypto.createHash('sha256').update(fs.readFileSync(language)).digest('hex'):null};
    process.stdout.write(JSON.stringify({words,text:imageTextRows(data),engineIdentity}));
  } finally {await worker.terminate();}
})().catch(()=>{process.stderr.write('Local OCR could not complete.');process.exitCode=1;});

import {afterEach,beforeEach,expect,test,vi} from 'vitest';
const mocks=vi.hoisted(()=>({worker:vi.fn(),getDocument:vi.fn()}));
vi.mock('../frontend-web/node_modules/tesseract.js/src/index.js',()=>({createWorker:mocks.worker,PSM:{AUTO:'3',SPARSE_TEXT:'11'}}));
vi.mock('../frontend-web/node_modules/tesseract.js/dist/worker.min.js?url',()=>({default:'/synthetic-ocr-worker.js'}));
vi.mock('../frontend-web/node_modules/pdfjs-dist/build/pdf.mjs',()=>({getDocument:mocks.getDocument,GlobalWorkerOptions:{workerSrc:''}}));
vi.mock('../frontend-web/node_modules/pdfjs-dist/build/pdf.worker.min.mjs?url',()=>({default:'/synthetic-pdf-worker.js'}));
import {readDocument} from '../frontend-web/src/utils/documentOcr.js';
import {imageTextRows} from '../frontend-web/src/utils/ocrTextLayout.js';
let worker;
beforeEach(()=>{
 vi.clearAllMocks();
 worker={setParameters:vi.fn(),recognize:vi.fn().mockResolvedValue({data:{text:'WBC 8.2 K/uL reference 4 to 11. Synthetic laboratory test.',confidence:90}}),terminate:vi.fn().mockResolvedValue()};mocks.worker.mockResolvedValue(worker);
 vi.stubGlobal('createImageBitmap',vi.fn().mockResolvedValue({width:1000,height:1000,close:vi.fn()}));
 vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockImplementation(()=>({fillRect:vi.fn(),translate:vi.fn(),rotate:vi.fn(),drawImage:vi.fn()}));
});
afterEach(()=>{vi.restoreAllMocks();vi.unstubAllGlobals();});
const file={name:'synthetic.pdf',type:'application/pdf',size:100,arrayBuffer:async()=>new ArrayBuffer(0)};
function pdfPage(items=[]){return {rotate:0,getTextContent:vi.fn().mockResolvedValue({items}),getViewport:vi.fn().mockReturnValue({width:600,height:800}),render:vi.fn().mockReturnValue({promise:Promise.resolve()}),cleanup:vi.fn()};}
function mockPdf(pages){const pdf={numPages:pages.length,getPage:vi.fn(n=>Promise.resolve(pages[n-1]))};const task={promise:Promise.resolve(pdf),destroy:vi.fn().mockResolvedValue()};mocks.getDocument.mockReturnValue(task);return task;}
test('scanned PDF pages are rendered for OCR rather than read as binary text',async()=>{
 const page=pdfPage();const task=mockPdf([page]);const result=await readDocument(file);
 expect(page.render).toHaveBeenCalled();expect(worker.recognize).toHaveBeenCalled();expect(result.pages[0].method).toBe('scanned-pdf-ocr');expect(result.text).toContain('WBC 8.2');expect(task.destroy).toHaveBeenCalled();expect(worker.terminate).toHaveBeenCalled();
});
test('readable PDF text preserves rows without OCR',async()=>{
 const item=(str,x,y)=>({str,transform:[1,0,0,10,x,y],height:10});
 const page=pdfPage([item('Synthetic laboratory report',0,100),item('White blood cell WBC',0,80),item('8.2 K/uL',200,80)]);mockPdf([page]);
 const result=await readDocument(file);expect(result.pages[0].method).toBe('pdf-text');expect(result.text).toContain('WBC\t8.2');expect(mocks.worker).not.toHaveBeenCalled();
});
test('broken PDF gives an error and never falls back to its binary stream',async()=>{
 mocks.getDocument.mockReturnValue({promise:Promise.reject(new Error('Unreadable synthetic PDF')),destroy:vi.fn().mockResolvedValue()});
 const text=vi.fn();await expect(readDocument({...file,text})).rejects.toThrow('Unreadable synthetic PDF');expect(text).not.toHaveBeenCalled();
});
test('page and size limits stop excessive work',async()=>{
 await expect(readDocument({...file,size:16*1024*1024})).rejects.toThrow('15 MB');expect(mocks.getDocument).not.toHaveBeenCalled();
 mockPdf(Array.from({length:21},()=>pdfPage()));await expect(readDocument(file)).rejects.toThrow('20 pages');expect(mocks.worker).not.toHaveBeenCalled();
});
test('low confidence tries alternate layout and reports poor reading',async()=>{
 worker.recognize.mockResolvedValue({data:{text:'Unreadable',confidence:20}});
 const result=await readDocument({name:'synthetic.png',type:'image/png',size:100});expect(worker.recognize).toHaveBeenCalledTimes(2);expect(result.warnings).toHaveLength(1);expect(worker.terminate).toHaveBeenCalled();
});
test('pre-cancelled extraction does no OCR work',async()=>{
 const controller=new AbortController();controller.abort();await expect(readDocument(file,null,{signal:controller.signal})).rejects.toMatchObject({name:'AbortError'});expect(mocks.getDocument).not.toHaveBeenCalled();
});

test('column-first OCR is reconstructed into aligned table rows before parsing',async()=>{
 const word=(text,x,y)=>({text,confidence:95,bbox:{x0:x,y0:y,x1:x+text.length*5,y1:y+10}});
 const block=words=>({paragraphs:[{lines:words.map(word=>({words:[word]}))}]});
 const data={text:'Hemoglobin MCV g/L fL 140-165 80-96 150 88',confidence:95,blocks:[
  block([word('Hemoglobin',0,30),word('MCV',0,50)]),
  block([word('g/L',140,31),word('fL',140,51)]),
  block([word('140-165',240,30),word('80-96',240,50)]),
  block([word('150',360,32),word('88',360,52)])]};
 expect(imageTextRows(data)).toBe('Hemoglobin\tg/L\t140-165\t150\nMCV\tfL\t80-96\t88');
 worker.recognize.mockResolvedValue({data});
 const result=await readDocument({name:'synthetic.png',type:'image/png',size:100});
 expect(result.text).toContain('Hemoglobin\tg/L\t140-165\t150');
});

test('sloping table baselines keep values attached to the correct label',()=>{
 const word=(text,x,y)=>({text,bbox:{x0:x,y0:y,x1:x+20,y1:y+10}});
 const lines=[{bbox:{x0:0,y0:20,x1:400,y1:42},baseline:{x0:0,y0:40,x1:400,y1:28},words:[word('eGFR',0,30),word('85',380,18)]},
 {bbox:{x0:0,y0:40,x1:400,y1:62},baseline:{x0:0,y0:60,x1:400,y1:48},words:[word('Potassium',0,50),word('4.0',380,38)]}];
 expect(imageTextRows({blocks:[{paragraphs:[{lines}]}]})).toBe('eGFR\t85\nPotassium\t4.0');
});

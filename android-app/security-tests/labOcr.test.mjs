import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act,useState} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import SmartLabParserModal from '../frontend-web/src/components/labs/SmartLabParserModal.jsx';
import {pdfTextRows,documentType,hasUsableText,ocrQuality,labReadingQuality} from '../frontend-web/src/utils/ocrTextLayout.js';
const mocks=vi.hoisted(()=>({extract:vi.fn(),save:vi.fn(),upload:vi.fn(),read:vi.fn(),saved:vi.fn(),close:vi.fn()}));
vi.mock('../frontend-web/src/services/api.js',()=>({FrontendAPI:{extractLabDocument:mocks.extract,uploadLabResult:mocks.save,uploadFile:mocks.upload}}));
vi.mock('../frontend-web/src/utils/documentOcr.js',()=>({readDocument:mocks.read}));
let host,root;
const observation={name:'Synthetic WBC',value:8.2,unit:'K/uL',referenceRange:'4-11',status:'uninterpreted',sourceText:'WBC 8.2 K/uL 4-11',sourceLine:1,sourcePage:1};
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();
  URL.createObjectURL=vi.fn(()=> 'blob:synthetic');URL.revokeObjectURL=vi.fn();
  mocks.extract.mockResolvedValue({status:'success',extracted:{parserVersion:'2.1.0',biomarkers:[observation],warnings:[]}});
  mocks.save.mockResolvedValue({lab:{id:'synthetic-lab',state:'extracted'}});
  mocks.upload.mockResolvedValue({url:'/api/v1/upload/synthetic.png',filename:'synthetic.png'});
  host=document.createElement('div');document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
function Session(){const [patientId,setPatientId]=useState('hidden-firebase-id');return React.createElement(SmartLabParserModal,{isOpen:true,patients:[{id:'hidden-firebase-id',name:'Synthetic Patient'}],patientId,onPatientChange:setPatientId,onSaved:mocks.saved,onClose:mocks.close});}
const render=()=>act(async()=>root.render(React.createElement(Session)));
const findButton=label=>[...document.querySelectorAll('button')].find(button=>button.textContent.trim()===label);
const click=element=>act(async()=>element.click());
const fill=async(label,value)=>act(async()=>{const element=document.querySelector(`[aria-label="${label}"]`);const prototype=element.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(prototype,'value').set.call(element,value);element.dispatchEvent(new Event('input',{bubbles:true}));});
const extract=async()=>{await fill('Recognized lab text','WBC 8.2 K/uL 4-11');await click(findButton('Extract observations'));};
const review=async()=>{await click(document.querySelector('[aria-label="Reviewed observation 1"]'));await click(document.querySelector('[aria-label="Confirm patient and source review"]'));};

test('PDF rows preserve columns and reject unsupported documents',()=>{
 const item=(str,x,y)=>({str,transform:[1,0,0,10,x,y],height:10});
 expect(pdfTextRows([item('8.2',100,100),item('Hgb',0,80),item('WBC',0,100),item('13.5',100,80)])).toBe('WBC\t8.2\nHgb\t13.5');
 expect(hasUsableText('Le Fs [=] & 3')).toBe(false);
 expect(()=>documentType({name:'report.docx',type:''})).toThrow('Choose a PDF');
});
test('JFIF and high-average-confidence numeric errors are handled conservatively',()=>{
 expect(documentType({name:'sample.jfif',type:''})).toBe('image');
 const quality=ocrQuality({text:'Synthetic laboratory report WBC 8.2 ref 4-11',confidence:90,blocks:[{paragraphs:[{lines:[{words:[{text:'8.2',confidence:45},{text:'4-11',confidence:95}]}]}]}]});
 expect(quality.quality).toBe('needs-review');expect(quality.lowConfidenceNumericTokens).toBe(1);
 expect(labReadingQuality({pages:[quality]},{biomarkers:[observation]}).status).toBe('partial');
 expect(labReadingQuality(null,{biomarkers:[]}).status).toBe('unclear');
});
test('partial extraction clearly flags unreadable fields even with high OCR confidence',async()=>{
 mocks.extract.mockResolvedValue({status:'success',extracted:{biomarkers:[{...observation,unit:null,reviewIssues:['Unit text is unclear; verify original.']}],unresolvedLines:[{page:1,line:2,sourceText:'Unclear synthetic row'}]}});
 await render();await extract();expect(document.body.textContent).toContain('Document partially readable');expect(findButton('Save for clinical verification').disabled).toBe(true);
});
test('review gates saving, no Firebase IDs shown, source and units persist',async()=>{
 await render();await extract();expect(document.body.textContent).not.toContain('hidden-firebase-id');
 const save=findButton('Save for clinical verification');expect(save.disabled).toBe(true);
 await review();expect(save.disabled).toBe(false);await click(save);
 expect(mocks.save).toHaveBeenCalledTimes(1);
 const body=mocks.save.mock.calls[0][0];expect(body.biomarkers[0]).toMatchObject({value:'8.2',unit:'K/uL',sourceText:observation.sourceText,status:'uninterpreted'});
 expect(body.ocrProvenance.verification).toBe('pending-clinical-verification');expect(mocks.saved).toHaveBeenCalled();
});

test('compact results allow a single explicit comparison action and edits invalidate it',async()=>{
 mocks.extract.mockResolvedValue({status:'success',extracted:{biomarkers:[observation,{...observation,name:'Synthetic hemoglobin',value:150}]}});
 await render();await extract();
 expect([...document.querySelectorAll('summary')].some(element=>element.textContent.includes('Synthetic hemoglobin'))).toBe(true);
 await click(findButton('Mark all compared'));
 expect(document.querySelector('[aria-label="Reviewed observation 2"]').checked).toBe(true);
 await click(document.querySelector('[aria-label="Confirm patient and source review"]'));
 expect(findButton('Save for clinical verification').disabled).toBe(false);
 await fill('Result 2','151');
 expect(document.querySelector('[aria-label="Reviewed observation 2"]').checked).toBe(false);
 expect(findButton('Save for clinical verification').disabled).toBe(true);
});

test('attention and search filters preserve the original observation when edited',async()=>{
 mocks.extract.mockResolvedValue({status:'success',extracted:{biomarkers:[observation,{...observation,name:'Synthetic hemoglobin',unit:null,reviewIssues:['Unit unclear.']}]}});
 await render();await extract();await click(findButton('Needs attention'));
 expect(document.querySelector('[aria-label="Result 1"]')).toBeNull();
 expect(document.querySelector('[aria-label="Result 2"]').value).toBe('8.2');
 await fill('Result 2','151');await click(findButton('All'));
 expect(document.querySelector('[aria-label="Result 1"]').value).toBe('8.2');
 expect(document.querySelector('[aria-label="Result 2"]').value).toBe('151');
 await fill('Search extracted results','unmatched');expect(document.body.textContent).toContain('No results match this view.');
 await click(findButton('Show all'));expect(document.querySelector('[aria-label="Result 2"]').value).toBe('151');
});

test('keyboard focus skips inputs in collapsed results and includes the disclosure',async()=>{
 await render();await extract();
 const dialog=document.querySelector('[role="dialog"]');
 const disclosure=[...document.querySelectorAll('summary')].find(node=>node.textContent.includes('Synthetic WBC'));
 disclosure.focus();expect(document.activeElement).toBe(disclosure);
 dialog.dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',bubbles:true,cancelable:true}));
 expect(document.activeElement).not.toBe(document.querySelector('[aria-label="Result 1"]'));
});
test('editing source invalidates reviewed results and adding a row cannot bypass it',async()=>{
 await render();await extract();await review();await fill('Recognized lab text','WBC 9 K/uL 4-11');
 expect(findButton('Save for clinical verification').disabled).toBe(true);
 await click(findButton('Add row'));expect(document.querySelector('[role="alert"]').textContent).toContain('Source text changed');
 expect(findButton('Save for clinical verification').disabled).toBe(true);expect(mocks.save).not.toHaveBeenCalled();
});
test('zero extraction has an actionable empty state and cannot save',async()=>{
 mocks.extract.mockResolvedValue({status:'success',extracted:{biomarkers:[],warnings:['Check image orientation.']}});
 await render();await extract();expect(document.body.textContent).toContain('No readable observations found');expect(document.body.textContent).toContain('Check image orientation');
 expect(findButton('Save for clinical verification').disabled).toBe(true);expect(document.body.textContent).not.toContain('Parsed via NLP');
});
test('failed save retains edited rows and review state for retry',async()=>{
 mocks.save.mockRejectedValueOnce(new Error('Synthetic save failure'));await render();await extract();await fill('Result 1','8.5');await review();await click(findButton('Save for clinical verification'));
 expect(document.querySelector('[role="alert"]').textContent).toContain('Synthetic save failure');expect(document.querySelector('[aria-label="Result 1"]').value).toBe('8.5');
 expect(mocks.close).not.toHaveBeenCalled();await click(findButton('Save for clinical verification'));expect(mocks.save).toHaveBeenCalledTimes(2);
});
test('cancelled file reading cannot insert a late result',async()=>{
 let resolve; mocks.read.mockImplementation(()=>new Promise(r=>{resolve=r;}));await render();
 const input=document.querySelector('[aria-label="Choose lab document"]');Object.defineProperty(input,'files',{configurable:true,value:[new File(['synthetic'],'lab.png',{type:'image/png'})]});
 await act(async()=>input.dispatchEvent(new Event('change',{bubbles:true})));await click(findButton('Cancel reading'));
 await act(async()=>resolve({text:'WBC 8.2',pages:[],warnings:[]}));expect(mocks.extract).not.toHaveBeenCalled();expect(document.body.textContent).toContain('Reading cancelled');
});
test('original image is attached and a save retry reuses its upload',async()=>{
 mocks.read.mockResolvedValue({text:'WBC 8.2 K/uL 4-11',pages:[{page:1,method:'image-ocr',confidence:90}],warnings:[]});
 mocks.save.mockRejectedValueOnce(new Error('Synthetic save failure'));await render();
 const input=document.querySelector('[aria-label="Choose lab document"]');Object.defineProperty(input,'files',{configurable:true,value:[new File(['synthetic'],'lab.png',{type:'image/png'})]});
 await act(async()=>input.dispatchEvent(new Event('change',{bubbles:true})));await review();await click(findButton('Save for clinical verification'));await click(findButton('Save for clinical verification'));
 expect(mocks.upload).toHaveBeenCalledTimes(1);expect(mocks.save.mock.calls[1][0]).toMatchObject({fileUrl:'/api/v1/upload/synthetic.png',filename:'synthetic.png'});
});

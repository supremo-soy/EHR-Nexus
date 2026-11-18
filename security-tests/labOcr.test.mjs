import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act,useState} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import SmartLabParserModal from '../frontend-web/src/components/labs/SmartLabParserModal.jsx';
import {pdfTextRows,documentType,hasUsableText,ocrQuality,labReadingQuality} from '../frontend-web/src/utils/ocrTextLayout.js';
const mocks=vi.hoisted(()=>({extract:vi.fn(),save:vi.fn(),upload:vi.fn(),read:vi.fn(),saved:vi.fn(),close:vi.fn(),get:vi.fn(),review:vi.fn(),correct:vi.fn(),share:vi.fn()}));
vi.mock('../frontend-web/src/services/api.js',()=>({FrontendAPI:{extractLabDocument:mocks.extract,uploadLabResult:mocks.save,uploadFile:mocks.upload,getLabResult:mocks.get,reviewLabResult:mocks.review,correctLabResult:mocks.correct,shareLabWithPatient:mocks.share}}));
vi.mock('../frontend-web/src/utils/documentOcr.js',()=>({readDocument:mocks.read}));
let host,root;
const observation={name:'Synthetic WBC',value:8.2,unit:'K/uL',referenceRange:'4-11',status:'uninterpreted',sourceText:'WBC 8.2 K/uL 4-11',sourceLine:1,sourcePage:1};
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();
  URL.createObjectURL=vi.fn(()=> 'blob:synthetic');URL.revokeObjectURL=vi.fn();
  mocks.extract.mockResolvedValue({status:'success',extracted:{parserVersion:'2.1.0',biomarkers:[observation],warnings:[]}});
  mocks.save.mockResolvedValue({lab:{id:'synthetic-lab',state:'submitted',processingState:'queued',revision:1}});
  mocks.upload.mockResolvedValue({url:'/api/v1/upload/synthetic.png',filename:'synthetic.png'});
  host=document.createElement('div');document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.useRealTimers();});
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
const held={name:'Hemoglobin (Hgb)',reason:'The readings disagree on the value.',sourceText:'Hemoglobin L 9.8 g/dL 14.0 - 17.0',
  readings:[{value:9.8,unit:'g/dL',referenceRange:'14.0 - 17.0'},{value:98,unit:'g/dL',referenceRange:'14.0 - 17.0'}]};
const agreed={...observation,method:'two-reading-agreement'};
const extractedLab={id:'synthetic-lab',state:'extracted',processingState:'extracted',revision:2,biomarkers:[agreed],
  automaticVerification:{status:'not-applied',reason:'No patient name was found on the report.',heldBack:[held]}};
const automaticLab={id:'synthetic-lab',state:'verified',verificationMethod:'automatic',processingState:'extracted',revision:3,biomarkers:[agreed],
  automaticVerification:{status:'verified',heldBack:[held]}};
const choose=async(name='report.png',type='image/png')=>{
  await act(async()=>{const picker=document.querySelector('[aria-label="Choose lab document"]');
    Object.defineProperty(picker,'files',{value:[new File(['synthetic'],name,{type})],configurable:true});picker.dispatchEvent(new Event('change',{bubbles:true}));});
  await act(async()=>{await vi.advanceTimersByTimeAsync(3000);});
};
const startsWith=prefix=>[...document.querySelectorAll('button')].find(button=>button.textContent.trim().startsWith(prefix));

test('agreed rows arrive confirmed, held rows offer what each reader saw, and the doctor verifies once',async()=>{
 vi.useFakeTimers({shouldAdvanceTime:true});mocks.get.mockResolvedValue({lab:extractedLab});mocks.review.mockResolvedValue({lab:{...extractedLab,state:'verified'}});
 await render();await choose();
 expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({patientId:'hidden-firebase-id',documentCategory:'laboratory',fileUrl:'/api/v1/upload/synthetic.png',filename:'synthetic.png'}));
 expect(document.body.textContent).toContain('1 confirmed by both readers');expect(document.body.textContent).toContain('1 to check');
 expect(document.body.textContent).toContain('No patient name was found');expect(document.body.textContent).not.toContain('hidden-firebase-id');
 await click(findButton('9.8'));
 const verify=startsWith('Verify');expect(verify.textContent).toContain('Verify 2 results');expect(verify.disabled).toBe(true);
 await click(document.querySelector('input[type="checkbox"][class="mt-0.5"]'));expect(verify.disabled).toBe(false);await click(verify);
 const [id,body]=mocks.review.mock.calls[0];expect(id).toBe('synthetic-lab');
 expect(body).toMatchObject({expectedRevision:2,state:'verified',sourceCompared:true});
 expect(body.biomarkers[1]).toMatchObject({name:'Hemoglobin (Hgb)',value:9.8,unit:'g/dL',referenceRange:'14.0 - 17.0'});
 expect(mocks.saved).toHaveBeenCalled();expect(mocks.close).toHaveBeenCalled();
});
test('automatically verified reports take held rows as recorded corrections and can be shared',async()=>{
 vi.useFakeTimers({shouldAdvanceTime:true});mocks.get.mockResolvedValue({lab:automaticLab});
 mocks.correct.mockResolvedValue({lab:{...automaticLab,revision:4}});mocks.share.mockResolvedValue({lab:{...automaticLab,revision:5,doctorSeenAt:'now'}});
 await render();await choose();
 expect(document.body.textContent).toContain('Verified automatically');
 const save=findButton('Save changes');expect(save.disabled).toBe(true);
 await click(findButton('9.8'));await click([...document.querySelectorAll('label')].find(label=>label.textContent.includes('Also share'))?.querySelector('input'));
 await click(save);
 expect(mocks.correct).toHaveBeenCalledWith('synthetic-lab',expect.objectContaining({expectedRevision:3,name:'Hemoglobin (Hgb)',value:9.8,reason:expect.stringContaining('held back')}));
 expect(mocks.share).toHaveBeenCalledWith('synthetic-lab',{expectedRevision:4});expect(mocks.review).not.toHaveBeenCalled();
});
test('a held row needs a result before saving',async()=>{
 vi.useFakeTimers({shouldAdvanceTime:true});mocks.get.mockResolvedValue({lab:extractedLab});
 await render();await choose();
 await click([...document.querySelectorAll('label')].find(label=>label.textContent.trim()==='Add result').querySelector('input'));
 await click(document.querySelector('input[type="checkbox"][class="mt-0.5"]'));
 expect(document.body.textContent).toContain('Enter a result for each held row');expect(startsWith('Verify').disabled).toBe(true);
});
test('reading failures and unsupported files show a clear message',async()=>{
 vi.useFakeTimers({shouldAdvanceTime:true});
 await render();await choose('notes.docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document');
 expect(document.body.textContent).toContain('Choose a PDF');expect(mocks.upload).not.toHaveBeenCalled();
 mocks.get.mockResolvedValue({lab:{id:'synthetic-lab',processingState:'failed',processingMessage:'Synthetic reading failure.'}});
 await choose();expect(document.body.textContent).toContain('Synthetic reading failure.');expect(mocks.review).not.toHaveBeenCalled();
});

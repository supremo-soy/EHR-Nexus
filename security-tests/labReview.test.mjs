import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import LabReportReview from '../frontend-web/src/components/labs/LabReportReview.jsx';
const mocks=vi.hoisted(()=>({save:vi.fn(),document:vi.fn(),load:vi.fn(),updated:vi.fn(),toast:vi.fn(),import:vi.fn()}));
vi.mock('../frontend-web/src/services/api.js',()=>({FrontendAPI:{reviewLabResult:mocks.save,reviewLabDocument:mocks.document,getLabResult:mocks.load,viewDocument:vi.fn()}}));
let host,root;
const row={name:'Synthetic observation',value:8,unit:'mg/L',referenceRange:{low:1,high:10},sourceText:'Synthetic source observation 8 mg/L'};
const old={id:'internal-record-id',test:'Synthetic test',patientId:'synthetic-patient',patient:'Synthetic Patient',biomarkers:[row],state:'unreviewed-legacy',sourceCollection:'laboratory'};
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.save.mockResolvedValue({status:'success',revision:1,lab:{...old,state:'verified',revision:1}});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const render=async(lab=old,role='Doctor',extra={})=>act(async()=>root.render(React.createElement(LabReportReview,{key:lab.id,lab,userRole:role,addToast:mocks.toast,onReviewed:mocks.updated,onImport:mocks.import,patients:[{id:'synthetic-patient',name:'Synthetic Patient'}],onClose:vi.fn(),...extra})));
const button=text=>[...document.querySelectorAll('button')].find(b=>b.textContent.trim()===text);
const click=element=>act(async()=>element.click());
const fill=async(label,value)=>act(async()=>{const element=document.querySelector(`[aria-label="${label}"]`);const prototype=element.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(prototype,'value').set.call(element,value);element.dispatchEvent(new Event('input',{bubbles:true}));});
const confirm=()=>click(document.querySelector('[aria-label="Confirm lab source and patient review"]'));

test('revisionless report sends version zero with structured observations, never raw JSON',async()=>{
 await render();expect(document.querySelector('#review-observations')).toBeNull();expect(document.body.textContent).not.toContain('internal-record-id');
 expect(button('Verify report').disabled).toBe(true);await confirm();await click(button('Verify report'));
 expect(mocks.save.mock.calls[0][1]).toMatchObject({expectedRevision:0,state:'verified',sourceCompared:true,biomarkers:[{referenceRange:{low:1,high:10},unit:'mg/L',sourceText:row.sourceText}]});
 expect(mocks.updated).toHaveBeenCalledWith(expect.objectContaining({state:'verified'}));expect(button('Verify report')).toBeUndefined();
});
test('unassigned empty report has useful empty state and cannot verify',async()=>{
 await render({...old,patientId:null,patient:'Pending Assignment',biomarkers:[]});
 expect(document.body.textContent).toContain('No structured observations yet');expect(document.querySelector('[aria-label="Assign report to patient"]')).not.toBeNull();expect(button('Verify report').disabled).toBe(true);
 expect(document.querySelector('[aria-label="Confirm lab source and patient review"]').disabled).toBe(true);expect(mocks.save).not.toHaveBeenCalled();
});
test('reviewer explicitly assigns an original document report before verification',async()=>{
 await render({...old,patientId:null,biomarkers:[],fileUrl:'/api/v1/upload/synthetic.pdf'});
 await act(async()=>{const select=document.querySelector('[aria-label="Assign report to patient"]');select.value='synthetic-patient';select.dispatchEvent(new Event('change',{bubbles:true}));});
 await confirm();await click(button('Verify report'));
 expect(mocks.save.mock.calls[0][1]).toMatchObject({patientId:'synthetic-patient',expectedRevision:0,biomarkers:[]});
});
test('real conflict preserves edits, explicit reload updates version and requires reconfirmation',async()=>{
 const conflict=Object.assign(new Error('Result changed'),{status:409});mocks.save.mockRejectedValueOnce(conflict);mocks.load.mockResolvedValue({lab:{...old,revision:2,biomarkers:[{...row,value:9}]}});
 await render();await fill('Observation result 1','8.5');await confirm();await click(button('Verify report'));
 expect(document.querySelector('[role="alert"]').textContent).toContain('Your edits are retained');expect(button('Verify report').disabled).toBe(true);
 await click(button('Reload latest report'));expect(document.querySelector('[aria-label="Observation result 1"]').value).toBe('8.5');expect(button('Verify report').disabled).toBe(true);expect(document.body.textContent).toContain('9 mg/L');
 await confirm();await click(button('Verify report'));expect(mocks.save.mock.calls[1][1]).toMatchObject({expectedRevision:2,biomarkers:[{value:'8.5'}]});
});
test('latest verified report is read-only and the unsaved draft remains available',async()=>{
 mocks.save.mockRejectedValueOnce(Object.assign(new Error('Immutable'),{status:409}));mocks.load.mockResolvedValue({lab:{...old,state:'verified',revision:2,biomarkers:[{...row,value:9}]}});
 await render();await fill('Observation result 1','8.5');await confirm();await click(button('Verify report'));await click(button('Reload latest report'));
 expect(button('Verify report')).toBeUndefined();expect(document.body.textContent).toContain('Your unsaved draft');expect(document.body.textContent).toContain('8.5 mg/L');expect(mocks.save).toHaveBeenCalledTimes(1);
});
test('older collection reports offer import guidance and patients cannot verify',async()=>{
 await render({...old,id:'legacy:old',sourceCollection:'laboratories'});expect(button('Verify report')).toBeUndefined();expect(document.body.textContent).toContain('older format');await click(button('Open Smart OCR'));expect(mocks.import).toHaveBeenCalled();
 await render(old,'Patient');expect(button('Verify report')).toBeUndefined();expect(button('Add observation')).toBeUndefined();
});
test('failed reload retains the draft and does not clear the conflict block',async()=>{
 mocks.save.mockRejectedValueOnce(Object.assign(new Error('Changed'),{status:409}));mocks.load.mockRejectedValueOnce(new Error('Synthetic reload failure'));
 await render();await fill('Observation result 1','8.5');await confirm();await click(button('Verify report'));await click(button('Reload latest report'));
 expect(document.querySelector('[role="alert"]').textContent).toContain('Synthetic reload failure');expect(document.querySelector('[aria-label="Observation result 1"]').value).toBe('8.5');expect(button('Verify report').disabled).toBe(true);
});
test('source flag capitalization and unfamiliar legacy labels are preserved visibly',async()=>{
 await render({...old,biomarkers:[{...row,status:'High'},{...row,status:'Baseline'}]});
 expect(document.querySelector('[aria-label="Observation flag 1"]').value).toBe('high');
 expect(document.querySelector('[aria-label="Observation flag 2"]').value).toBe('Baseline');
 await confirm();await click(button('Verify report'));
 expect(mocks.save.mock.calls[0][1].biomarkers.map(bm=>bm.status)).toEqual(['high','Baseline']);
});

test('original document review does not verify extracted values',async()=>{
 const lab={...old,state:'submitted',revision:1,fileUrl:'/api/v1/upload/original.pdf',biomarkers:[]};
 mocks.document.mockResolvedValue({lab:{...lab,revision:2,documentReviewState:'reviewed',observationVerificationState:'unverified'}});
 await render(lab);expect(button('Mark document reviewed').disabled).toBe(true);
 await click(document.querySelector('[aria-label="Confirm original document review"]'));await click(button('Mark document reviewed'));
 expect(mocks.document).toHaveBeenCalledWith(lab.id,expect.objectContaining({action:'reviewed',expectedRevision:1}));expect(mocks.save).not.toHaveBeenCalled();
 expect(button('Mark document reviewed').disabled).toBe(true);
});

test('requesting replacement blocks clinical verification of the original',async()=>{
 const lab={...old,state:'submitted',revision:1,fileUrl:'/api/v1/upload/original.pdf'};
 mocks.document.mockResolvedValue({lab:{...lab,revision:2,documentReviewState:'replacement-requested',replacementReason:'Unreadable photo'}});
 await render(lab);await fill('Replacement request reason','Unreadable photo');await click(button('Request replacement'));
 expect(mocks.document.mock.calls[0][1]).toMatchObject({action:'replacement-requested',reason:'Unreadable photo'});expect(button('Verify report')).toBeUndefined();
});


test('doctor original-first review hides the clinical editor until deliberately opened',async()=>{
 const lab={...old,state:'extracted',revision:1,fileUrl:'/synthetic.pdf',filename:'report.pdf',documentCategory:'laboratory',processingState:'extracted',intakeState:'pending',uploaderRole:'Patient'};
 mocks.document.mockResolvedValue({lab:{...lab,revision:2,documentReviewState:'reviewed'}});
 await render(lab,'Doctor',{documentFirst:true});
 expect(document.querySelector('[aria-label="Observation result 1"]')).toBeNull();expect(button('Verify report')).toBeUndefined();
 expect(document.body.textContent).toContain('Intake not yet checked');expect(button('Open original report')).toBeDefined();
 await click(document.querySelector('[aria-label="Confirm original document review"]'));await click(button('Mark document reviewed'));
 expect(mocks.document).toHaveBeenCalledOnce();expect(mocks.save).not.toHaveBeenCalled();expect(button('Verify report')).toBeUndefined();
 await click(button('Review structured results'));expect(document.querySelector('[aria-label="Observation result 1"]').value).toBe('8');expect(button('Verify report').disabled).toBe(true);
 await confirm();await click(button('Verify report'));expect(mocks.save).toHaveBeenCalledWith(lab.id,expect.objectContaining({expectedRevision:2,state:'verified'}));
});

test('imaging originals can be reviewed without a clinical observation editor',async()=>{
 await render({...old,fileUrl:'/synthetic.png',documentCategory:'imaging',state:'submitted'},'Doctor',{documentFirst:true});
 expect(button('Mark document reviewed')).toBeDefined();expect(button('Review structured results')).toBeUndefined();expect(button('Verify report')).toBeUndefined();expect(button('Add observation')).toBeUndefined();
});

test('automatic reading leaves original review available but blocks stale verification',async()=>{
 await render({...old,fileUrl:'/synthetic.pdf',documentCategory:'laboratory',processingState:'reading'},'Doctor',{documentFirst:true,initialIntent:'verification'});
 expect(button('Open original report')).toBeDefined();expect(button('Mark document reviewed')).toBeDefined();expect(button('Verify report').disabled).toBe(true);
 expect(document.querySelector('[aria-label="Confirm lab source and patient review"]').disabled).toBe(true);expect(mocks.save).not.toHaveBeenCalled();
});

test('reloading completed automatic extraction loads the new results when the reviewer has no edits',async()=>{
 const lab={...old,biomarkers:[],fileUrl:'/synthetic.pdf',documentCategory:'laboratory',processingState:'reading',revision:1};
 mocks.load.mockResolvedValue({lab:{...lab,processingState:'extracted',state:'extracted',revision:2,biomarkers:[row]}});
 await render(lab,'Doctor',{documentFirst:true});await click(button('Reload latest report'));await click(button('Review structured results'));
 expect(document.querySelector('[aria-label="Observation result 1"]').value).toBe('8');
 await confirm();await click(button('Verify report'));expect(mocks.save).toHaveBeenCalledWith(lab.id,expect.objectContaining({expectedRevision:2,biomarkers:[expect.objectContaining({value:'8'})]}));
});


test('multi-patient source blocks verification even after comparison confirmation',async()=>{
 await render({...old,sourceIdentityReview:{multiplePatients:true,requiresSourceComparison:true}});
 expect(document.querySelector('[role="alert"]').textContent).toContain('Multiple patient');
 await confirm();expect(button('Verify report').disabled).toBe(true);expect(mocks.save).not.toHaveBeenCalled();
});
test('administrators cannot clinically verify extracted observations',async()=>{
 await render(old,'Administrator');expect(button('Verify report')).toBeUndefined();expect(button('Add observation')).toBeUndefined();
});

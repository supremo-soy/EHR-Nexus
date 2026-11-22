import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import LabReportReview from '../frontend-web/src/components/labs/LabReportReview.jsx';
const mocks=vi.hoisted(()=>({save:vi.fn(),document:vi.fn(),load:vi.fn(),updated:vi.fn(),toast:vi.fn(),import:vi.fn(),share:vi.fn(),correct:vi.fn()}));
vi.mock('../frontend-web/src/services/api.js',()=>({FrontendAPI:{shareLabWithPatient:mocks.share,correctLabResult:mocks.correct,reviewLabResult:mocks.save,reviewLabDocument:mocks.document,getLabResult:mocks.load,viewDocument:vi.fn()}}));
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
test('automatically verified report shows its basis and the rows held back, with no verify action',async()=>{
 const held={name:'Platelets (PLT)',page:1,reason:'The two readings disagree on the value.',sourceText:'Platelet Count 2?0'};
 await render({...old,state:'verified',verificationMethod:'automatic',fileUrl:'/api/v1/upload/synthetic.pdf',processingState:'partially-extracted',
   automaticVerification:{status:'verified',acceptedCount:1,heldBack:[held]}});
 const panel=document.querySelector('[aria-label="Automatic verification"]');
 expect(panel.textContent).toContain('Verified automatically: 1 result entered without manual approval.');
 expect(panel.textContent).toContain('1 row was not confirmed by both readings');
 expect(panel.textContent).toContain('The two readings disagree on the value.');
 expect(document.body.textContent).toContain('Verified automatically');
 expect(button('Verify report')).toBeUndefined();
});
test('report not verified automatically explains why and keeps doctor verification available',async()=>{
 await render({...old,state:'extracted',fileUrl:'/api/v1/upload/synthetic.pdf',processingState:'extracted',
   automaticVerification:{status:'not-applied',reason:'The patient name on the report does not match the assigned patient.',heldBack:[]}});
 const panel=document.querySelector('[aria-label="Automatic verification"]');
 expect(panel.textContent).toContain('Needs a closer look. The patient name on the report does not match the assigned patient.');
 expect(button('Verify report')).toBeDefined();
});
test('matching readings are only marked ready: the doctor still verifies before they enter the chart',async()=>{
 await render({...old,state:'extracted',fileUrl:'/api/v1/upload/synthetic.pdf',processingState:'extracted',
   automaticVerification:{status:'ready',acceptedCount:2,heldBack:[]}});
 const panel=document.querySelector('[aria-label="Automatic verification"]');
 expect(panel.textContent).toContain('Ready to verify: 2 results where both readings agreed and the patient name matched.');
 expect(panel.textContent).toContain('A doctor checks and verifies them before they enter the chart.');
 expect(panel.textContent).not.toContain('Verified automatically');
 expect(button('Verify report')).toBeDefined();
});

const automaticLab={...old,state:'verified',verificationMethod:'automatic',revision:4,fileUrl:'/api/v1/upload/synthetic.pdf',
 biomarkers:[{name:'White Blood Cell (WBC)',value:8.2,unit:'K/uL',referenceRange:'4.5-11.0'}],automaticVerification:{status:'verified',acceptedCount:1,heldBack:[]}};
test('doctor shares an automatically verified report with the patient',async()=>{
 mocks.share.mockResolvedValue({lab:{...automaticLab,revision:5,doctorSeenAt:'2026-11-17T08:00:00Z'}});
 await render(automaticLab);
 expect(document.body.textContent).toContain('The patient cannot see these results until you share them.');
 await click(button('Mark seen and share with patient'));
 expect(mocks.share).toHaveBeenCalledWith(automaticLab.id,{expectedRevision:4});
 expect(document.body.textContent).toContain('These results are visible to the patient.');
 expect(button('Mark seen and share with patient')).toBeUndefined();
});
test('doctor corrects a value with a required reason and sees the history',async()=>{
 mocks.correct.mockResolvedValue({lab:{...automaticLab,revision:5,biomarkers:[{...automaticLab.biomarkers[0],value:8.7}],
  corrections:[{index:0,action:'correct',previous:{name:'White Blood Cell (WBC)',value:8.2,unit:'K/uL'},corrected:{name:'White Blood Cell (WBC)',value:8.7,unit:'K/uL'},reason:'Original shows 8.7'}]}});
 await render(automaticLab);
 await act(async()=>{const select=document.querySelector('[aria-label="Result to correct"]');select.value='0';select.dispatchEvent(new Event('change',{bubbles:true}));});
 expect(document.querySelector('[aria-label="Correction value"]').value).toBe('8.2');
 await fill('Correction value','8.7');
 expect(button('Save correction').disabled).toBe(true);
 await fill('Correction reason','Original shows 8.7');
 await click(button('Save correction'));
 expect(mocks.correct).toHaveBeenCalledWith(automaticLab.id,{expectedRevision:4,index:0,value:8.7,unit:'K/uL',referenceRange:'4.5-11.0',reason:'Original shows 8.7'});
 expect(document.body.textContent).toContain('Correction history (1)');
 expect(document.body.textContent).toContain('8.2 K/uL changed to 8.7 K/uL. Reason: Original shows 8.7');
});
test('patients and doctor-reviewed reports do not get automatic result actions',async()=>{
 await render(automaticLab,'Patient');expect(document.querySelector('[aria-label="Automatic result actions"]')).toBeNull();
 await render({...automaticLab,id:'manual',verificationMethod:undefined});expect(document.querySelector('[aria-label="Automatic result actions"]')).toBeNull();
});

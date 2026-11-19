import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import DoctorLabReview from '../frontend-web/src/components/labs/DoctorLabReview.jsx';
const mocks=vi.hoisted(()=>({preview:vi.fn(),get:vi.fn(),review:vi.fn(),share:vi.fn(),correct:vi.fn(),reread:vi.fn(),document:vi.fn(),view:vi.fn(),reviewed:vi.fn(),close:vi.fn(),toast:vi.fn()}));
vi.mock('../frontend-web/src/services/api.js',()=>({FrontendAPI:{getUploadPreview:mocks.preview,getLabResult:mocks.get,reviewLabResult:mocks.review,shareLabWithPatient:mocks.share,
  correctLabResult:mocks.correct,retryDocumentReading:mocks.reread,reviewLabDocument:mocks.document,viewDocument:mocks.view}}));
let host,root;
const agreed={name:'White Blood Cell (WBC)',value:6.78,unit:'x10^9/L',referenceRange:'4.5 - 11.0',status:'uninterpreted',method:'two-reading-agreement'};
const held={name:'Hemoglobin (Hgb)',reason:'The readings disagree on the value.',sourceText:'Hemoglobin L 9.8 g/dL 14.0 - 17.0',
  readings:[{value:9.8,unit:'g/dL',referenceRange:'14.0 - 17.0'},{value:98,unit:'g/dL',referenceRange:'14.0 - 17.0'}]};
const base={id:'synthetic-lab',patientId:'p1',patient:'Synthetic Patient',test:'Laboratory report',fileUrl:'/api/v1/upload/synthetic.jpg',filename:'synthetic.jpg',
  uploaderRole:'Patient',state:'extracted',processingState:'extracted',revision:4,documentReviewState:'awaiting-review',biomarkers:[agreed],
  automaticVerification:{status:'not-applied',reason:'No patient name was found on the report.',heldBack:[held]}};
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();URL.createObjectURL=vi.fn(()=>'blob:synthetic');URL.revokeObjectURL=vi.fn();
  mocks.preview.mockResolvedValue(new Blob(['x'],{type:'image/jpeg'}));host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const render=lab=>act(async()=>root.render(React.createElement(DoctorLabReview,{lab,onClose:mocks.close,onReviewed:mocks.reviewed,addToast:mocks.toast})));
const buttons=()=>[...document.querySelectorAll('button')];
const byText=text=>buttons().find(b=>b.textContent.trim()===text);
const startsWith=text=>buttons().find(b=>b.textContent.trim().startsWith(text));
const click=el=>act(async()=>el.click());

test('the original and results appear together with plain status and no file hash title',async()=>{
 await render(base);
 expect(document.querySelector('img[alt="Original lab report"]')).not.toBeNull();
 expect(document.body.textContent).toContain('Needs your check');expect(document.body.textContent).toContain('1 confirmed');expect(document.body.textContent).toContain('1 to check');
 expect(document.body.textContent).not.toContain('Unresolved source labels');expect(document.body.textContent).not.toContain('Intake not yet checked');
});
test('one confirmation verifies and shares, including a held row chosen from what the readers saw',async()=>{
 mocks.review.mockResolvedValue({lab:{...base,state:'verified',biomarkers:[agreed]}});
 await render(base);await click(byText('9.8'));
 const verify=startsWith('Verify & share');expect(verify.textContent).toContain('2 results');expect(verify.disabled).toBe(true);
 await click(document.querySelector('[aria-label="Confirm comparison with the original"]'));expect(verify.disabled).toBe(false);await click(verify);
 const [id,body]=mocks.review.mock.calls[0];expect(id).toBe('synthetic-lab');
 expect(body).toMatchObject({expectedRevision:4,state:'verified',sourceCompared:true});expect(body.biomarkers[1]).toMatchObject({name:'Hemoglobin (Hgb)',value:9.8,unit:'g/dL'});
 expect(document.body.textContent).toContain('Verified');
});
test('automatically verified reports offer sharing and record added rows as corrections',async()=>{
 const automatic={...base,state:'verified',verificationMethod:'automatic',automaticVerification:{status:'verified',heldBack:[held]}};
 mocks.share.mockResolvedValue({lab:{...automatic,doctorSeenAt:'now',revision:5}});
 await render(automatic);expect(document.body.textContent).toContain('Verified automatically · not shared yet');
 await click(byText('Share with patient'));expect(mocks.share).toHaveBeenCalledWith('synthetic-lab',{expectedRevision:4});
 expect(document.body.textContent).toContain('Verified automatically · shared');
 mocks.correct.mockResolvedValue({lab:{...automatic,doctorSeenAt:'now',revision:6}});
 await click(byText('9.8'));await click(byText('Save changes'));
 expect(mocks.correct).toHaveBeenCalledWith('synthetic-lab',expect.objectContaining({expectedRevision:5,name:'Hemoglobin (Hgb)',value:9.8}));
});
test('older reports can be read again with both engines',async()=>{
 mocks.reread.mockResolvedValue({lab:{...base,processingState:'queued',revision:5}});
 await render(base);await click(startsWith('Read again'));
 expect(mocks.reread).toHaveBeenCalledWith('synthetic-lab',{expectedRevision:4});expect(document.body.textContent).toContain('Reading with two OCR engines');
});

import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import WorkspacePatientHeader from '../frontend-web/src/components/workspace/WorkspacePatientHeader.jsx';
import {analyzeDiagnostics,hasDiagnosticFindings} from '../frontend-web/src/utils/diagnosticAnalysis.js';
import {formatClinicalAge} from '../frontend-web/src/utils/clinicalFormatters.js';
const mocks=vi.hoisted(()=>({context:null,addToast:vi.fn(),navigate:vi.fn(),getCDSHookCards:vi.fn(),correlateDiagnostics:vi.fn(),getTaskStatus:vi.fn(),submitAIFeedback:vi.fn()}));
vi.mock('react-router-dom',()=>({useOutletContext:()=>mocks.context,useParams:()=>({patientId:'synthetic-record'}),useNavigate:()=>mocks.navigate}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:mocks.addToast})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:mocks}));
import DiagnosticEngine from '../frontend-web/src/pages/workspace/DiagnosticEngine.jsx';
let host,root;
beforeEach(()=>{
 globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();
 mocks.getCDSHookCards.mockResolvedValue({cards:[]});
 host=document.createElement('div');document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.useRealTimers();});
const patient={id:'firebase-internal-synthetic',name:'Synthetic patient',age:0,ageProvenance:'legacy-unverified',allergies:['Synthetic allergy']};
function Fixture({notes={}}){const [data,setData]=useState(notes);mocks.context={patient,formData:data,setFormData:setData,setAiData:vi.fn()};return React.createElement(DiagnosticEngine);}
async function renderAnalysis(notes){vi.useFakeTimers();await act(async()=>root.render(React.createElement(Fixture,{notes})));await act(async()=>vi.advanceTimersByTimeAsync(351));}

test('workspace header omits database IDs and does not label unverified zero age as infant',async()=>{
 await act(async()=>root.render(React.createElement(WorkspacePatientHeader,{patient,formData:{appointmentId:'firebase-appointment-synthetic'},onReturn:vi.fn()})));
 expect(host.textContent).toContain('Synthetic patient');expect(host.textContent).toContain('Scheduled encounter');expect(host.textContent).toContain('Age unverified');
 expect(host.textContent).not.toContain('firebase-internal');expect(host.textContent).not.toContain('firebase-appointment');expect(host.textContent).not.toContain('< 1 year');
 expect(formatClinicalAge(patient)).toBe('Age unverified');
});
test('assessment-only encounter explains input requirements without echoing it into AI evidence',async()=>{
 await renderAnalysis({assessment:'<p>Clinician assessment preserved</p>'});
 expect(host.textContent).toContain('Add findings to use diagnostic support');expect(host.textContent).toContain('An Assessment alone does not generate a ranking');
 expect(mocks.correlateDiagnostics).not.toHaveBeenCalled();
 expect(hasDiagnosticFindings({objective:'<p>&nbsp;</p>'})).toBe(false);expect(hasDiagnosticFindings({subjective:'Documented finding'})).toBe(true);
});
test('coding search appends one selected diagnosis while preserving the assessment',async()=>{
 await renderAnalysis({assessment:'<p>Original clinician assessment</p>'});
 const search=host.querySelector('[aria-label="Search ICD-10 codes"]');
 await act(async()=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(search,'I10');search.dispatchEvent(new Event('input',{bubbles:true}));});
 const button=host.querySelector('[aria-label="Add I10 to diagnosis"]');
 await act(async()=>button.click());expect(mocks.context.formData.assessment).toContain('Original clinician assessment');expect(mocks.context.formData.finalDiagnosis).toContain('[ICD-10: I10]');expect(button.disabled).toBe(true);
 expect(host.textContent).not.toContain('Suggested Rx:');
});
test('backend rejection appears as analysis error, never as no-match result',async()=>{
 mocks.correlateDiagnostics.mockRejectedValue(new Error('Synthetic service failure'));
 await renderAnalysis({subjective:'cough'});
 expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic service failure');expect(host.textContent).not.toContain('Analysis complete: no supported finding matches');
});
test('successful finding rank is displayed and S/O inputs reach the analysis API',async()=>{
 mocks.correlateDiagnostics.mockResolvedValue({correlations:[{condition:'Consider: Synthetic condition',rankingScore:1,summary:'Matched cough',matches:['cough']}]});
 await renderAnalysis({subjective:'cough',assessment:'Existing assessment'});
 expect(mocks.correlateDiagnostics).toHaveBeenCalledWith({id:'synthetic-record'},[],{subjective:'cough'});
 expect(host.textContent).toContain('Consider: Synthetic condition');expect(host.textContent).toContain('Ranking score 1; not a probability');
});
test('failed durable job is an error and provider payload is not exposed',async()=>{
 const api={getTaskStatus:vi.fn().mockResolvedValue({status:'FAILED',error:'private-provider-data'})};
 await expect(analyzeDiagnostics(api,{taskId:'synthetic-task'})).rejects.toThrow('diagnostic calculation failed');
});
test('pending job stays pending after deadline and can resume without duplicate submission',async()=>{
 const api={correlateDiagnostics:vi.fn(),getTaskStatus:vi.fn().mockResolvedValueOnce({status:'RUNNING'}).mockResolvedValueOnce({status:'SUCCESS',result:[{condition:'Synthetic',rankingScore:1}]})};
 const pending=await analyzeDiagnostics(api,{taskId:'synthetic-task',timeoutMs:0});expect(pending.status).toBe('pending');
 const result=await analyzeDiagnostics(api,{taskId:pending.taskId});expect(result.correlations[0].taskId).toBe('synthetic-task');expect(api.correlateDiagnostics).not.toHaveBeenCalled();
});
test('successful empty response is distinct from malformed response or cancelled poll',async()=>{
 expect((await analyzeDiagnostics({correlateDiagnostics:async()=>({correlations:[]})},{patientId:'p',current:{}})).status).toBe('success');
 await expect(analyzeDiagnostics({correlateDiagnostics:async()=>({status:'success'})},{patientId:'p',current:{}})).rejects.toThrow('unreadable');
 expect((await analyzeDiagnostics({getTaskStatus:vi.fn()},{taskId:'t',isCurrent:()=>false})).status).toBe('cancelled');
});

test('available calculator alert stays visible even with no diagnostic finding matches',async()=>{
 mocks.correlateDiagnostics.mockResolvedValue({correlations:[{condition:'Insufficient evidence',rankingScore:null,news2Risk:{score:7,category:'Synthetic trigger',color:'red',protocol:'Synthetic protocol text'}}]});
 await renderAnalysis({rr:'20'});
 expect(host.textContent).toContain('Available calculator results');expect(host.querySelector('[role="alert"]').textContent).toContain('NEWS2: 7');
 expect(host.textContent).toContain('no supported finding matches');
});

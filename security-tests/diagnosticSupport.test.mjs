import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import WorkspacePatientHeader from '../frontend-web/src/components/workspace/WorkspacePatientHeader.jsx';
import {analyzeDiagnostics,hasDiagnosticFindings} from '../frontend-web/src/utils/diagnosticAnalysis.js';
import {formatClinicalAge} from '../frontend-web/src/utils/clinicalFormatters.js';
import {diagnosticInputIssues} from '../frontend-web/src/utils/diagnosticInputs.js';
import {isExtraSuggestion,NOT_LISTED_REMINDER,suggestionNote} from '../frontend-web/src/utils/diagnosticSuggestions.js';
const mocks=vi.hoisted(()=>({context:null,addToast:vi.fn(),navigate:vi.fn(),getCDSHookCards:vi.fn(),correlateDiagnostics:vi.fn(),getTaskStatus:vi.fn(),submitAIFeedback:vi.fn(),correctDiagnosticFinding:vi.fn(),setAiData:vi.fn()}));
vi.mock('react-router-dom',()=>({useOutletContext:()=>mocks.context,useParams:()=>({patientId:'synthetic-record'}),useNavigate:()=>mocks.navigate,useLocation:()=>({search:'?appointmentId=synthetic-booking'})}));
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
function Fixture({notes={}}){const [data,setData]=useState(notes);mocks.context={patient,formData:data,setFormData:setData,setAiData:mocks.setAiData};return React.createElement(DiagnosticEngine);}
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
 expect(mocks.correlateDiagnostics).toHaveBeenCalledWith({id:'synthetic-record'},[],{subjective:'cough'},expect.any(String));
 expect(host.textContent).toContain('Consider: Synthetic condition');
 // Suggestions are ordered for review and shown without scores or percentages.
 expect(host.textContent).not.toContain('Ranking score');expect(host.textContent).not.toMatch(/d+(.d+)?%/);
});
test('every list of suggestions carries the reminder that an unlisted disease is not ruled out',async()=>{
 mocks.correlateDiagnostics.mockResolvedValue({correlations:[{condition:'Consider: Synthetic',predictionId:'prediction',rankingScore:2,summary:'Synthetic summary',evidence:null}]});
 await renderAnalysis({subjective:'Synthetic finding'});
 const note=[...host.querySelectorAll('[role="note"]')].find(element=>element.textContent.includes(NOT_LISTED_REMINDER));
 expect(note).toBeTruthy();
 expect(host.textContent).toContain('verified results that match a condition count in its ranking');expect(host.textContent).not.toContain('not scored');
 expect(note.compareDocumentPosition(host.querySelector('article')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});
test('only the best three are numbered; dangerous and result-established conditions follow as Also review',async()=>{
 const row=(condition,extra={})=>({condition:`Consider: ${condition}`,rankingScore:2,summary:`Matched ${condition}`,matches:['cough'],beyondTop:false,cantMiss:false,resultEstablished:false,...extra});
 mocks.correlateDiagnostics.mockResolvedValue({correlations:[row('First'),row('Second',{resultEstablished:true}),row('Third'),row('Danger',{beyondTop:true,cantMiss:true}),row('Lab result',{beyondTop:true,resultEstablished:true})]});
 await renderAnalysis({subjective:'cough'});
 const text=host.textContent;
 expect(text).toContain('1. Consider: First');expect(text).toContain('2. Consider: Second');expect(text).toContain('3. Consider: Third');
 expect(text).not.toContain('4. ');expect(text).toContain('Also review');
 expect(text.indexOf('Also review')).toBeGreaterThan(text.indexOf('3. Consider: Third'));
 expect(text).toContain('Dangerous condition: rule out');expect(text).toContain('A recorded result meets a diagnostic criterion');
 expect(isExtraSuggestion({cantMiss:true})).toBe(true);expect(isExtraSuggestion({beyondTop:false,cantMiss:true})).toBe(false);expect(isExtraSuggestion(null)).toBe(false);
 expect(suggestionNote({})).toBe('');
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

test('invalid measurement is actionable and blocks job creation without changing notes',async()=>{
 await renderAnalysis({subjective:'cough',temp:'98.6',temperatureUnit:'C'});
 expect(host.querySelector('[role="alert"]').textContent).toContain('Temperature');
 expect(host.textContent).toContain('77–113');
 expect(mocks.correlateDiagnostics).not.toHaveBeenCalled();
 expect(mocks.context.formData.subjective).toBe('cough');
});

test('measurement validation accepts missing values and equivalent units',()=>{
 for(const data of [{},{temp:'',hr:null},{temp:37},{temp:98.6,temperatureUnit:'F'},{temp:{value:98.6,unit:'F'}},{bp:'120/80',rr:'16 breaths/min',spo2:'98%'}]) expect(diagnosticInputIssues(data)).toEqual([]);
 for(const data of [{hr:NaN},{hr:true},{temp:'37 bananas'},{spo2Scale:true},{isPregnant:'false'},{vitals:[]}]) expect(diagnosticInputIssues(data).length).toBeGreaterThan(0);
});

test('cancelled input never starts a job and stale result is discarded',async()=>{
 const api={correlateDiagnostics:vi.fn().mockResolvedValue({correlations:[]})};
 expect((await analyzeDiagnostics(api,{current:{subjective:'cough'},isCurrent:()=>false})).status).toBe('cancelled');
 expect(api.correlateDiagnostics).not.toHaveBeenCalled();
 let active=true, resolve;
 api.correlateDiagnostics.mockReturnValue(new Promise(done=>{resolve=done;}));
 const work=analyzeDiagnostics(api,{current:{subjective:'cough'},isCurrent:()=>active});
 active=false;resolve({correlations:[{condition:'Old finding',rankingScore:1}]});
 expect((await work).status).toBe('cancelled');
});

test('source mentions stay visible even when all are excluded from matching',async()=>{
 mocks.correlateDiagnostics.mockResolvedValue({correlations:[{rankingScore:null,findingEvidence:[{concept:'fever',assertion:'negated',temporality:'current',experiencer:'patient',source:'subjective',sourceText:'No fever',conflicting:true}]}]});
 await renderAnalysis({subjective:'No fever.'});
 expect(host.textContent).toContain('Extracted findings and source notes');
 expect(host.textContent).toContain('conflicting statements; excluded');
 expect(host.textContent).toContain('No fever');
});

test('lost submission response retry retains the same request key',async()=>{
 mocks.correlateDiagnostics.mockRejectedValueOnce(new Error('Connection lost')).mockResolvedValueOnce({correlations:[]});
 await renderAnalysis({subjective:'cough'});
 const key=mocks.correlateDiagnostics.mock.calls[0][3];
 const retry=[...host.querySelectorAll('button')].find(button=>button.textContent.includes('Run again'));
 await act(async()=>retry.click());
 await act(async()=>vi.advanceTimersByTimeAsync(351));
 expect(mocks.correlateDiagnostics.mock.calls[1][3]).toBe(key);
 expect(key).toBeTruthy();
});

const reviewable = {taskId:'source-task',contextHash:'source-hash',rankingScore:null,findingEvidence:[
 {findingId:'finding-1',concept:'fever',assertion:'negated',temporality:'current',experiencer:'patient',source:'subjective',sourceText:'No fever',conflicting:false},
]};
const changeValue = async (element,value) => act(async()=>{
 Object.getOwnPropertyDescriptor(element.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLTextAreaElement.prototype,'value').set.call(element,value);
 element.dispatchEvent(new Event(element.tagName === 'SELECT' ? 'change' : 'input',{bubbles:true}));
});
test('correction requires rationale, is saved first, and rerun uses trusted review IDs',async()=>{
 mocks.correlateDiagnostics.mockResolvedValue({correlations:[reviewable]});
 let finish;
 mocks.correctDiagnosticFinding.mockReturnValue(new Promise(resolve=>{finish=resolve;}));
 await renderAnalysis({subjective:'No fever. Cough today.',assessment:'Preserved assessment'});
 await act(async()=>host.querySelector('[aria-label="Correct fever mention 1"]').click());
 const save=()=>[...host.querySelectorAll('button')].find(button=>button.textContent.includes('Save correction & rerun'));
 expect(save().disabled).toBe(true);
 await changeValue(host.querySelector('[aria-label="Finding status"]'),'affirmed');
 await changeValue(host.querySelector('[aria-label="Reason for correction"]'),'Synthetic correction based on reviewed source');
 await act(async()=>save().click());
 expect(mocks.correlateDiagnostics).toHaveBeenCalledTimes(1);
 expect(mocks.correctDiagnosticFinding).toHaveBeenCalledWith('source-task',expect.objectContaining({findingId:'finding-1',contextHash:'source-hash',corrected:{assertion:'affirmed',temporality:'current',experiencer:'patient'}}));
 await act(async()=>finish({reviewIds:['trusted-review']}));
 await act(async()=>vi.advanceTimersByTimeAsync(351));
 expect(mocks.correlateDiagnostics.mock.lastCall[2].findingReviewIds).toEqual(['trusted-review']);
 expect(mocks.context.formData.assessment).toBe('Preserved assessment');
 expect(mocks.context.formData.subjective).toBe('No fever. Cough today.');
});

test('failed correction preserves source and does not rerun; retry is idempotent',async()=>{
 mocks.correlateDiagnostics.mockResolvedValue({correlations:[reviewable]});
 mocks.correctDiagnosticFinding.mockRejectedValue(new Error('Review service unavailable'));
 await renderAnalysis({subjective:'No fever.'});
 await act(async()=>host.querySelector('[aria-label="Correct fever mention 1"]').click());
 await changeValue(host.querySelector('[aria-label="Finding status"]'),'uncertain');
 await changeValue(host.querySelector('[aria-label="Reason for correction"]'),'Synthetic reviewed uncertain statement');
 const save=()=>[...host.querySelectorAll('button')].find(button=>button.textContent.includes('Save correction & rerun'));
 await act(async()=>save().click());
 expect(host.querySelector('[role="alert"]').textContent).toContain('Review service unavailable');
 const key=mocks.correctDiagnosticFinding.mock.calls[0][1].requestId;
 await act(async()=>save().click());
 expect(mocks.correctDiagnosticFinding.mock.calls[1][1].requestId).toBe(key);
 expect(mocks.correlateDiagnostics).toHaveBeenCalledTimes(1);
});

test('evidence categories and explicit copying keep coding and assessment separate',async()=>{
 mocks.correlateDiagnostics.mockResolvedValue({correlations:[{condition:'Consider: Synthetic',predictionId:'prediction',rankingScore:2,summary:'Synthetic summary',
 evidence:{supporting:[{concept:'cough'}],conflicting:[{concept:'fever',conflicting:false}],missingFindings:['nausea'],independentGroups:['cough'],ruleGroupCount:3,scoreBreakdown:{support:3,absencePenalty:1,historyBonus:0},limitation:'Synthetic limitation'}}]});
 mocks.submitAIFeedback.mockResolvedValue({status:'success'});
 await renderAnalysis({subjective:'Synthetic finding',assessment:'Existing clinician assessment'});
 expect(host.textContent).not.toContain('evidence match');expect(host.textContent).not.toMatch(/d+(.d+)?%/);
 expect(host.textContent).toContain('Supporting findings');expect(host.textContent).toContain('fever (documented absent)');expect(host.textContent).toContain('Not documented or unresolved');
 await act(async()=>[...host.querySelectorAll('button')].find(button=>button.textContent==='Accept').click());
 expect(mocks.context.formData.assessment).toBe('Existing clinician assessment');
 await act(async()=>[...host.querySelectorAll('button')].find(button=>button.textContent.includes('Copy accepted differentials')).click());
 expect(mocks.context.formData.assessment).toContain('Existing clinician assessment');expect(mocks.context.formData.assessment).toContain('Reviewed differential');
 expect(mocks.context.formData.finalDiagnosis).toBeUndefined();
});

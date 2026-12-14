import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ api: {}, user: { uid: 'synthetic-doctor' }, toast: vi.fn(), visits: [], savedDraft: null, revision: 0, patient: null }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userRole: 'Doctor' }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: mocks.api }));
vi.mock('../frontend-web/src/components/ui/RichTextEditor', () => ({ default: ({ content, onChange, label, placeholder }) => React.createElement('textarea', { 'aria-label': label || placeholder, value: content || '', onChange: event => onChange(event.target.value) }) }));
vi.mock('../frontend-web/src/components/dashboard/VitalsChart', () => ({ default: ({ vitalsHistory }) => React.createElement('div', { 'data-testid': 'signed-vitals' }, JSON.stringify(vitalsHistory)) }));
import WorkspaceLayout from '../frontend-web/src/layouts/WorkspaceLayout';
import WorkspaceIndexRedirect from '../frontend-web/src/components/workspace/WorkspaceIndexRedirect';
import WorkspaceOverview from '../frontend-web/src/pages/workspace/WorkspaceOverview';
import WorkspaceConsultation from '../frontend-web/src/pages/workspace/WorkspaceConsultation';
import DiagnosticEngine from '../frontend-web/src/pages/workspace/DiagnosticEngine';
import WorkspaceAssessment from '../frontend-web/src/pages/workspace/WorkspaceAssessment';
import WorkspaceOrders from '../frontend-web/src/pages/workspace/WorkspaceOrders';
import WorkspaceSummary from '../frontend-web/src/pages/workspace/WorkspaceSummary';
import WorkspaceFollowUp from '../frontend-web/src/pages/workspace/WorkspaceFollowUp';
import { updateWorkspaceDraft, workspacePatientContext, workspaceStepStates } from '../frontend-web/src/utils/workspaceFlow';

let root, host, router;
const clone = value => JSON.parse(JSON.stringify(value));
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks();
  mocks.user = { uid: 'synthetic-doctor' }; mocks.visits = []; mocks.savedDraft = null; mocks.revision = 0;
  mocks.patient = { id: 'synthetic-patient', name: 'Alex Rivera', ageProvenance: 'legacy-unverified', gender: 'other', allergies: ['Synthetic allergy'], allergyStatus: 'known', vitals: { bp: '120/80', weight: '150 lbs' } };
  Object.assign(mocks.api, {
    getPatient: vi.fn(async () => clone(mocks.patient)),
    getClinicalDraft: vi.fn(async () => ({ revision: mocks.revision, draft: mocks.savedDraft ? { formData: clone(mocks.savedDraft), revision: mocks.revision, savedAt: '2026-10-16T08:00:00+08:00' } : null })),
    saveClinicalDraft: vi.fn(async (id, content) => { mocks.savedDraft = clone(content); return { revision: ++mocks.revision, savedAt: '2026-10-16T08:00:00+08:00' }; }),
    deleteClinicalDraft: vi.fn(async () => { mocks.savedDraft = null; return { revision: ++mocks.revision }; }),
    getConsultations: vi.fn(async () => clone(mocks.visits)),
    getLaboratoryResults: vi.fn(async () => [{ id: 'lab-source', state: 'verified', test: 'Synthetic source panel', biomarkers: [{ name: 'Sample marker', value: 8.2, unit: 'K/uL', status: 'Normal' }] }]),
    getCDSHookCards: vi.fn(async () => ({ cards: [] })),
    correlateDiagnostics: vi.fn(async () => ({ status: 'accepted', taskId: 'synthetic-ai-task' })),
    getTaskStatus: vi.fn(async () => ({ status: 'SUCCESS', result: [{ condition: 'Consider: Synthetic condition', rankingScore: 1, summary: 'Synthetic matched finding', predictionId: 'synthetic-prediction' }] })),
    submitAIFeedback: vi.fn(async () => ({ status: 'success' })),
    correctDiagnosticFinding: vi.fn(async () => ({ reviewIds: ['synthetic-correction'] })),
    reviewPrescribing: vi.fn(async () => ({ fingerprint: 'synthetic-regimen', coverage: 'Synthetic limited screening', activeMedications: [], unsupportedIngredients: [], conflicts: [], allergyStatus: 'known' })),
    getDoctorAvailability: vi.fn(async () => ['09:00', '10:00']),
    completeEncounter: vi.fn(async command => {
      mocks.visits.push({ id: 'signed-synthetic', status: 'Finalized', doctorName: 'Jamie Clinician', encounterDate: '2026-10-16', finalDiagnosis: command.finalDiagnosis, soap: command.soap, clinicalSnapshot: { vitals: command.patientUpdate.vitals || {} } });
      return { completion: { status: 'Finalized', consultationId: 'signed-synthetic', documentStatus: 'pending' } };
    }),
  });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root?.unmount()); router?.dispose(); host.remove(); });
const button = label => [...document.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === label || node.textContent.trim() === label);
const click = label => act(async () => { const node = button(label); if (!node) throw new Error('Missing button: ' + label); node.click(); });
const change = (node, value) => act(async () => { if (!node) throw new Error('Input missing'); const prototype = node.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(prototype, 'value').set.call(node, value); node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); });
const nav = label => act(async () => document.querySelector(`nav[aria-label="Consultation steps"] a[aria-label="${label}"]`).click());
async function waitFor(check) { for (let i = 0; i < 80; i++) { if (check()) return; await act(async () => new Promise(resolve => setTimeout(resolve, 20))); } throw new Error('Expected workflow state did not appear'); }
async function render(path = '/workspace/synthetic-patient?appointmentId=synthetic-booking') {
  const pages = { overview: WorkspaceOverview, consultation: WorkspaceConsultation, 'diagnostic-engine': DiagnosticEngine, assessment: WorkspaceAssessment, orders: WorkspaceOrders, summary: WorkspaceSummary, 'follow-up': WorkspaceFollowUp };
  router = createMemoryRouter([{ path: '/workspace/:patientId', element: React.createElement(WorkspaceLayout), children: [{ index: true, element: React.createElement(WorkspaceIndexRedirect) }, ...Object.entries(pages).map(([path, Page]) => ({ path, element: React.createElement(Page) }))] }, { path: '/dashboard', element: React.createElement('h1', null, 'Dashboard destination') }], { initialEntries: [path] });
  await act(async () => root.render(React.createElement(RouterProvider, { router })));
}
async function enterNotes() {
  await click('Begin consultation');
  await change(document.querySelector('[aria-label="Enter patient symptoms..."]'), 'Synthetic symptoms documented');
  await change(document.querySelector('[aria-label="Enter objective findings..."]'), 'Synthetic examination documented');
  await change(document.querySelector('#clinical-bp'), '118/76');
}

test('all seven steps share one draft, preserve the appointment, and publish the doctor inputs through final signing', async () => {
  await render(); expect(router.state.location.pathname).toBe('/workspace/synthetic-patient/overview'); expect(router.state.location.search).toBe('?appointmentId=synthetic-booking');
  expect(document.querySelectorAll('nav[aria-label="Consultation steps"] a')).toHaveLength(7);
  expect(document.querySelector('[aria-label="Patient context"]').textContent).toContain('150 lbs');
  expect(document.querySelector('[aria-label="Patient context"]').textContent).not.toContain('Weight (kg)');
  await enterNotes();
  await click('Insert All to Objective');
  expect(document.querySelector('[aria-label="Enter objective findings..."]').value).toContain('Source status: Verified');
  await click('Continue to AI Support');
  await waitFor(() => Boolean(button('Accept')));
  expect(mocks.api.correlateDiagnostics.mock.calls[0][2]).toMatchObject({ subjective: 'Synthetic symptoms documented', bp: '118/76' });
  expect(mocks.api.correlateDiagnostics.mock.calls[0][2].objective).toContain('Synthetic source panel');
  await click('Accept'); await click('Copy accepted differentials to Assessment');
  expect(router.state.location.pathname).toMatch(/\/assessment$/);
  expect(document.querySelector('[aria-label="Enter assessment..."]').value).toContain('Reviewed differential');
  await change(document.querySelector('[aria-label="Enter management plan..."]'), 'Synthetic care plan recorded');
  await change(document.querySelector('[aria-label="Final diagnosis"]'), 'Synthetic final diagnosis');
  await click('Proceed to Orders & Labs');
  const addButtons = [...document.querySelectorAll('button')].filter(node => node.textContent.trim() === 'Add New');
  await act(async () => addButtons[0].click());
  await change(document.querySelector('#WorkspaceOrders-medName'), 'Synthetic medicine');
  await change(document.querySelector('#WorkspaceOrders-medDosage'), '5 mg');
  await act(async () => document.querySelector('[role="dialog"] form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })));
  await act(async () => [...document.querySelectorAll('button')].filter(node => node.textContent.trim() === 'Add New')[1].click());
  await change(document.querySelector('#WorkspaceOrders-labName'), 'Synthetic requested panel');
  await act(async () => document.querySelector('[role="dialog"] form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })));
  expect(document.querySelector('[aria-label="Print clinical impression"]').checked).toBe(true);
  expect(document.querySelector('[aria-label="Print recent results"]').checked).toBe(false);
  await act(async () => document.querySelector('[aria-label="Print recent results"]').click());
  await click('Review Summary');
  expect(host.textContent).toContain('Synthetic final diagnosis'); expect(host.textContent).toContain('Synthetic requested panel'); expect(host.textContent).toContain('118/76');
  await click('Edit Clinical notes'); await change(document.querySelector('[aria-label="Subjective / symptoms"]'), 'Corrected synthetic symptoms'); await click('Done editing Clinical notes');
  await nav('Clinical Notes (S&O)'); expect(document.querySelector('[aria-label="Enter patient symptoms..."]').value).toBe('Corrected synthetic symptoms');
  await nav('Summary'); await click('Continue to follow-up');
  await change(document.querySelector('[aria-label="Return interval"]'), '1w');
  await waitFor(() => Boolean(document.querySelector('input[aria-label="9:00 AM"]')));
  await act(async () => document.querySelector('input[aria-label="9:00 AM"]').click());
  await act(async () => document.querySelector('input[type="checkbox"]').click());
  await change(document.querySelector('textarea'), 'Synthetic prescribing rationale documented');
  await click('Complete Session & Finalize');
  if (router.state.location.pathname !== '/dashboard') throw new Error(JSON.stringify({alerts:[...host.querySelectorAll('[role=alert]')].map(node=>node.textContent),toasts:mocks.toast.mock.calls,signCalls:mocks.api.completeEncounter.mock.calls.length,blockers:[...router.state.blockers.values()].map(item=>item.state),hasLeavePrompt:document.body.textContent.includes('Unsaved encounter changes')}));
  expect(router.state.location.pathname).toBe('/dashboard');
  const command = mocks.api.completeEncounter.mock.calls[0][0];
  expect(command).toMatchObject({ patientId: 'synthetic-patient', appointmentId: 'synthetic-booking', finalDiagnosis: 'Synthetic final diagnosis', soap: { subjective: 'Corrected synthetic symptoms', plan: 'Synthetic care plan recorded' }, patientUpdate: { vitals: { bp: '118/76' } }, medications: [{ name: 'Synthetic medicine', dosage: '5 mg' }], labs: [{ name: 'Synthetic requested panel', priority: 'Routine', printImpression: true, printRecentResults: true }], followUp: { time: '09:00', durationMinutes: 30 } });
  expect(command.soap.objective).toContain('Source status: Verified'); expect(command.soap.assessment).toContain('Reviewed differential');
  expect(mocks.api.deleteClinicalDraft).toHaveBeenCalledOnce();
  await act(async () => router.navigate('/workspace/synthetic-patient/overview'));
  expect(host.textContent).toContain('Synthetic final diagnosis'); expect(host.textContent).toContain('Dr. Jamie Clinician'); expect(host.textContent).not.toContain('Dr. Connor');
});

test('AI can be skipped and leaving a completed AI job resumes it without creating a second job', async () => {
  await render(); await enterNotes(); await click('Continue to AI Support');
  expect(router.state.location.pathname).toMatch(/\/diagnostic-engine$/);
  await click('Assessment and Plan');
  expect(router.state.location.pathname).toMatch(/\/assessment$/);
  await nav('AI support'); await waitFor(() => Boolean(button('Accept')));
  expect(mocks.api.correlateDiagnostics).toHaveBeenCalledOnce();
  await nav('Assessment & Plan'); await nav('AI support'); await waitFor(() => Boolean(button('Accept')));
  expect(mocks.api.correlateDiagnostics).toHaveBeenCalledOnce(); expect(mocks.api.getTaskStatus.mock.calls.length).toBeGreaterThan(1);
  await nav('Clinical Notes (S&O)'); await change(document.querySelector('[aria-label="Enter patient symptoms..."]'), 'Changed current finding');
  await nav('AI support'); await waitFor(() => mocks.api.correlateDiagnostics.mock.calls.length === 2);
  expect(mocks.api.correlateDiagnostics.mock.calls[1][2].subjective).toBe('Changed current finding');
});

test('draft allergy clearing is consistent in the header, patient card and overview', async () => {
  await render('/workspace/synthetic-patient/summary?appointmentId=synthetic-booking'); await click('Edit Additional clinical information');
  const label = [...document.querySelectorAll('label')].find(node => node.textContent === 'Allergies (comma-separated)');
  await change(label.querySelector('input'), '');
  expect(document.querySelector('[aria-label="Patient context"]').textContent).not.toContain('Synthetic allergy');
  expect(host.textContent).toContain('History not reviewed');
  await nav('Overview');
  expect(document.querySelector('[aria-label="Current patient context"]').textContent).not.toContain('Synthetic allergy');
});

test('patient switches cannot retain the old consultation inputs or order arrays', async () => {
  await render(); await enterNotes(); await click('Save Draft');
  mocks.savedDraft = null; mocks.patient = { ...mocks.patient, id: 'other-patient', name: 'Jamie Cruz' };
  await act(async () => router.navigate('/workspace/other-patient/consultation?appointmentId=other-booking'));
  expect(host.textContent).toContain('Jamie Cruz'); expect(document.querySelector('[aria-label="Enter patient symptoms..."]').value).toBe('');
});

test('patient context preserves source units, explicit negatives and corrected allergy lists', () => {
  const original = { allergies: ['Penicillin'], vitals: { weight: '150 lbs', height: { value: 170, unit: 'cm' } } };
  expect(workspacePatientContext(original).measurements[1]).toMatchObject({ text: '150 lbs', source: 'Previous record' });
  expect(workspacePatientContext(original, { weight: '68' }).measurements[1]).toMatchObject({ text: '68 kg', source: 'This visit' });
  expect(workspacePatientContext(original, { allergies: '', allergyDetails: [], allergyStatus: 'unknown' }).allergyText).toBe('History not reviewed');
});

test('editing clinical findings invalidates prior AI review metadata without changing doctor assessment or orders', () => {
  const previous = { diagnosticInputVersion: 'version-1', subjective: 'Old finding', assessment: 'Doctor assessment', ordersMeds: [{ name: 'Recorded medicine' }], diagnosticSupport: { taskId: 'old-task' } };
  const next = updateWorkspaceDraft(previous, { ...previous, subjective: 'New finding' });
  expect(next.diagnosticSupport).toBeUndefined(); expect(next.diagnosticInputVersion).not.toBe('version-1'); expect(next.assessment).toBe(previous.assessment); expect(next.ordersMeds).toEqual(previous.ordersMeds);
  const command = { idempotencyKey: 'pending' };
  expect(updateWorkspaceDraft({ ...previous, completionCommand: command }, { ...previous, completionCommand: command, subjective: 'Wrong change' }).subjective).toBe('Old finding');
  expect(workspaceStepStates({ subjective: 'S' }).consultation.text).toBe('1 of 2 notes entered');
});

test('a saved draft for another appointment cannot be restored into the current booking', async () => {
  mocks.savedDraft = { appointmentId: 'old-booking', subjective: 'Saved old encounter symptoms', objective: '', assessment: '', plan: '' };
  await render('/workspace/synthetic-patient?appointmentId=new-booking');
  expect(button('Restore')).toBeUndefined(); expect(host.textContent).toContain('belongs to another encounter');
  await click('Open saved encounter'); expect(router.state.location.search).toBe('?appointmentId=old-booking');
  await click('Restore'); await nav('Clinical Notes (S&O)');
  expect(document.querySelector('[aria-label="Enter patient symptoms..."]').value).toBe('Saved old encounter symptoms');
  expect(host.textContent).toContain('Scheduled encounter');
});

test('optional clinical sections can be opened while a saved draft awaits restoration', async () => {
  mocks.savedDraft = { appointmentId: 'synthetic-booking', rr: '18' };
  await render('/workspace/synthetic-patient/consultation?appointmentId=synthetic-booking');
  const summary = [...host.querySelectorAll('summary')].find(node => node.textContent.includes('Additional assessment'));
  expect(summary.closest('[inert]')).toBeNull();
  expect(host.textContent).toContain('Restore or discard the saved draft above before editing.');
  await act(async () => summary.click());
  expect(summary.parentElement.open).toBe(true);
  const input = summary.parentElement.querySelector('input');
  expect(input.closest('fieldset').disabled).toBe(true);
  await click('Restore');
  expect(input.closest('fieldset').disabled).toBe(false);
  expect(input.value).toBe('18');
});

test('saved finding corrections stay connected when navigating away from AI support and returning', async () => {
  mocks.api.getTaskStatus.mockResolvedValue({ status: 'SUCCESS', result: [{ condition: 'Synthetic finding match', rankingScore: 1, contextHash: 'synthetic-context', findingEvidence: [{ findingId: 'finding-1', concept: 'fever', source: 'subjective', sourceText: 'Synthetic source mention', assertion: 'affirmed', temporality: 'current', experiencer: 'patient' }] }] });
  await render(); await enterNotes(); await click('Continue to AI Support');
  await waitFor(() => Boolean(button('Correct fever mention 1')));
  await click('Correct fever mention 1'); await change(document.querySelector('[aria-label="Finding status"]'), 'negated');
  await change(document.querySelector('[aria-label="Reason for correction"]'), 'Synthetic documented correction for testing');
  await click('Save correction & rerun');
  await waitFor(() => mocks.api.correlateDiagnostics.mock.calls.length === 2);
  expect(mocks.api.correlateDiagnostics.mock.calls[1][2].findingReviewIds).toEqual(['synthetic-correction']);
  await nav('Assessment & Plan'); await nav('AI support');
  await waitFor(() => mocks.api.getTaskStatus.mock.calls.length >= 3);
  expect(mocks.api.correlateDiagnostics).toHaveBeenCalledTimes(2);
});

test('vitals from the front-desk intake show who recorded them and when; a doctor re-measure shows as updated', async () => {
  mocks.api.visitIntake = vi.fn(async () => ({ appointmentId: 'synthetic-booking', patientId: 'synthetic-patient', revision: 1, recorder: 'Front Desk',
    values: { bp: '120/80', measuredBy: 'Front Desk', measuredAt: '2026-12-14T13:07' } }));
  await render('/workspace/synthetic-patient/consultation?appointmentId=synthetic-booking');
  await waitFor(() => document.body.textContent.includes('Vitals (from front-desk intake)'));
  expect(document.body.textContent).toContain('Recorded by Front Desk, Dec 14, 2026, 1:07 PM');
  const bp = document.getElementById('clinical-bp');
  await act(async () => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(bp, '140/90'); bp.dispatchEvent(new Event('input', { bubbles: true })); });
  expect(document.body.textContent).toContain('Updated by you');
});

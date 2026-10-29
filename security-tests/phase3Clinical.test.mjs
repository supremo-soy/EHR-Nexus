import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import PrescribingReview from '../frontend-web/src/components/consultations/PrescribingReview.jsx';
import { completionPatientUpdate, diagnosticScoreLabel, proposedMedications } from '../frontend-web/src/utils/clinicalCommands.js';

const mocks = vi.hoisted(() => ({ review: vi.fn(), changed: vi.fn() }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { reviewPrescribing: mocks.review } }));
let host, root;
const medications = [{ name: 'Synthetic', dosage: '1 mg', frequency: 'daily', duration: '1 day' }];
const patientUpdate = {};
const report = { fingerprint: 'current-context', coverage: 'Limited screening', activeMedications: [], unsupportedIngredients: ['synthetic'], allergyStatus: 'unknown',
  conflicts: [{ id: 'conflict', title: 'Synthetic conflict', severity: 'MODERATE', description: 'Synthetic recorded finding' }] };
beforeEach(async () => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.resetAllMocks(); mocks.review.mockResolvedValue(report);
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = async () => act(async () => root.render(React.createElement(PrescribingReview, { patientId: 'p', medications, patientUpdate, onChange: mocks.changed })));

test('scores never turn legacy or manual percentages into probabilities', () => {
  expect(diagnosticScoreLabel({ source: 'clinician-selection', probability: 100 })).toContain('no AI probability');
  expect(diagnosticScoreLabel({ rankingScore: 2, probability: 90 })).toBe('Ranking score 2; not a probability');
  expect(diagnosticScoreLabel({ probability: 90 })).toBe('Ranking unavailable');
});
test('command uses current observations and explicit allergy clearing', () => {
  const changes = completionPatientUpdate({ vitals: { hr: 90, temp: 37 } }, { rr: '16', supplementalOxygen: false, allergies: '', allergyDetails: [], allergyStatus: 'none-known' });
  expect(changes.vitals).toEqual({ rr: '16', supplementalOxygen: false });
  expect(changes.allergies).toEqual([]);
  expect(proposedMedications([{ ...medications[0], ingredients: ['synthetic'], id: 'ui-only' }])[0]).toEqual({ ...medications[0], ingredients: ['synthetic'] });
});
test('review displays limited coverage and requires explicit conflict acknowledgment', async () => {
  await render();
  expect(host.textContent).toContain('Unsupported ingredients: synthetic');
  expect(mocks.changed).toHaveBeenCalledWith(undefined);
  const boxes = [...host.querySelectorAll('input[type=checkbox]')];
  expect(boxes.every(b => !b.checked)).toBe(true);
  await act(async () => boxes[2].click());
  expect(mocks.changed).toHaveBeenLastCalledWith(expect.objectContaining({ fingerprint: 'current-context', overrideConflictIds: ['conflict'], coverageAcknowledged: false }));
});
test('refresh invalidates a cached approval before retrieving a fresh record', async () => {
  await render();
  await act(async () => host.querySelector('input').click());
  mocks.review.mockResolvedValue({ ...report, fingerprint: 'new-context' });
  await act(async () => host.querySelector('button').click());
  expect(mocks.changed).toHaveBeenLastCalledWith(undefined);
  expect(host.querySelector('input').checked).toBe(false);
  await act(async () => host.querySelector('input').click());
  expect(mocks.changed).toHaveBeenLastCalledWith(expect.objectContaining({ fingerprint: 'new-context' }));
});
test('review failure offers recovery and never emits approval', async () => {
  mocks.review.mockRejectedValue(new Error('Synthetic unavailable record'));
  await render();
  expect(host.querySelector('[role=alert]').textContent).toContain('unavailable record');
  expect(host.querySelector('input')).toBeNull();
  expect(mocks.changed.mock.calls.every(([value]) => value === undefined)).toBe(true);
});

test('signing preserves explicitly displayed measurement units and height', () => {
  expect(completionPatientUpdate({}, { temp: '98.6', temperatureUnit: 'F', height: '175', weight: '70' }).vitals)
    .toEqual({ temp: '98.6', temperatureUnit: 'F', height: '175', weight: '70' });
  expect(completionPatientUpdate({}, { temp: '37' }).vitals.temperatureUnit).toBe('C');
  expect(completionPatientUpdate({}, { temperatureUnit: 'F', temp: '' })).toEqual({});
});

test('explicitly clearing active problems is sent without changing unspecified history', () => {
  expect(completionPatientUpdate({}, { problems: '' })).toEqual({ activeProblems: [] });
  expect(completionPatientUpdate({}, {})).toEqual({});
});

test('malformed prescribing responses show a recoverable error instead of silently approving missing checks', async () => {
  mocks.review.mockResolvedValue({ fingerprint: 'partial', conflicts: [] });
  await render();
  expect(host.querySelector('[role=alert]').textContent).toContain('could not be read');
  expect(host.querySelector('input')).toBeNull();
  expect(mocks.changed.mock.calls.every(([value]) => value === undefined)).toBe(true);
});


test('prescribing review and signing keep optional instructions and numeric quantity', () => {
  const result = proposedMedications([{id:'ui-only', name:'Synthetic', dosage:'1 mg', frequency:'daily', duration:'1 day', sig:'Recorded instruction', quantity:0.5}])[0];
  expect(result.sig).toBe('Recorded instruction');
  expect(result.quantity).toBe(0.5);
  expect(result).not.toHaveProperty('id');
});

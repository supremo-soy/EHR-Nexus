import { consultationVitalHistory } from '../frontend-web/src/utils/clinicalHistory.js';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act, useEffect, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import ClinicalInputs from '../frontend-web/src/components/consultations/ClinicalInputs.jsx';
import Modal from '../frontend-web/src/components/ui/Modal.jsx';
import ResourceBoundary from '../frontend-web/src/components/ui/ResourceBoundary.jsx';
import useDraftNavigation from '../frontend-web/src/hooks/useDraftNavigation.js';
import { clinicDateKey } from '../frontend-web/src/utils/clinicalFormatters.js';
let host, root;
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = async element => act(async () => root.render(element));
test('dialog focuses input, traps keyboard focus, closes on Escape and restores trigger', async () => {
  const trigger = document.createElement('button'); document.body.append(trigger); trigger.focus();
  const close = vi.fn();
  const dialog = open => React.createElement(Modal, { isOpen: open, onClose: close, title: 'Clinical review' },
    React.createElement('input', { 'aria-label': 'Outcome' }), React.createElement('button', null, 'Submit'));
  await render(dialog(true));
  const panel = document.querySelector('[role="dialog"]');
  expect(panel.getAttribute('aria-modal')).toBe('true');
  expect(document.getElementById(panel.getAttribute('aria-labelledby')).textContent).toBe('Clinical review');
  expect(document.activeElement.getAttribute('aria-label')).toBe('Outcome');
  expect(host.getAttribute('aria-hidden')).toBe('true');
  panel.querySelectorAll('button')[1].focus();
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true }));
  expect(document.activeElement.getAttribute('aria-label')).toBe('Close dialog');
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); expect(close).toHaveBeenCalledOnce();
  await render(dialog(false)); expect(document.activeElement).toBe(trigger); expect(host.getAttribute('aria-hidden')).toBeNull(); trigger.remove();
});
test('failed read replaces empty content and Retry remounts the dataset', async () => {
  let mounts = 0;
  function Page() { useEffect(() => { mounts++; }, []); return React.createElement('p', null, 'No results'); }
  await render(React.createElement(ResourceBoundary, { operations: ['getPatients'] }, React.createElement(Page)));
  await act(async () => window.dispatchEvent(new CustomEvent('api-failed', { detail: { operation: 'getPatients', error: { status: 403, message: 'Denied' } } })));
  expect(host.textContent).toContain('Access denied'); expect(host.textContent).not.toContain('No results');
  await act(async () => host.querySelector('button').click()); expect(mounts).toBe(2); expect(host.textContent).toContain('No results');
});
test('dirty notes allow workflow steps but block other patients and browser history', async () => {
  let blocker;
  function Workspace() { blocker = useDraftNavigation('p', true, false); return React.createElement('p', null, 'Workspace'); }
  const router = createMemoryRouter([{ path: '/workspace/:id/:step', element: React.createElement(Workspace) }, { path: '/dashboard', element: React.createElement('p', null, 'Dashboard') }], { initialEntries: ['/dashboard', '/workspace/p/overview'], initialIndex: 1 });
  await render(React.createElement(RouterProvider, { router }));
  await act(async () => router.navigate('/workspace/p/consultation')); expect(blocker.state).toBe('unblocked');
  await act(async () => router.navigate('/workspace/q/overview')); expect(blocker.state).toBe('blocked');
  await act(async () => blocker.reset());
  await act(async () => router.navigate(-2)); expect(blocker.state).toBe('blocked');
  await act(async () => blocker.proceed()); expect(router.state.location.pathname).toBe('/dashboard');
  router.dispose();
});
test('clinic date uses Manila at UTC day boundary', () => {
  expect(clinicDateKey('2026-10-07T16:01:00Z')).toBe('2026-10-08');
});

test('vital charts use signed measurements and known temperature units, never SOAP guesses', () => {
  const rows = [
    { id: 'legacy', status: 'Finalized', date: '2026-10-08', soap: { objective: 'Temp 98.6 F' } },
    { id: 'draft', status: 'Draft', date: '2026-10-08', clinicalSnapshot: { vitals: { temp: 37, temperatureUnit: 'C' } } },
    { id: 'unknown', status: 'Finalized', date: '2026-10-08', clinicalSnapshot: { vitals: { temp: 37 } } },
    { id: 'signed', status: 'Finalized', finalizedAt: '2026-10-07T16:01:00Z', clinicalSnapshot: { vitals: { temp: 98.6, temperatureUnit: 'F', bp: '120/80', hr: 70 } } },
  ];
  const points = consultationVitalHistory(rows); expect(points).toHaveLength(1);
  expect(points[0]).toMatchObject({ consultationId: 'signed', date: '2026-10-08', systolic: 120, diastolic: 80 });
  expect(points[0].temp).toBeCloseTo(37);
});

test('nested dialog Escape affects only the top dialog and cleanup restores background', async () => {
  const outerClose = vi.fn(), innerClose = vi.fn();
  await render(React.createElement(React.Fragment, null,
    React.createElement(Modal, { isOpen: true, onClose: outerClose, title: 'Outer' }, 'Outer content'),
    React.createElement(Modal, { isOpen: true, onClose: innerClose, title: 'Inner' }, React.createElement('button', null, 'Review'))));
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  expect(innerClose).toHaveBeenCalledOnce(); expect(outerClose).not.toHaveBeenCalled();
  await render(null); expect(host.getAttribute('aria-hidden')).toBeNull(); expect(document.body.style.overflow).not.toBe('hidden');
});


test('additional clinical sections are collapsed, optional and do not write defaults', async () => {
  const update = vi.fn();
  await render(React.createElement(ClinicalInputs, { patient: {}, formData: {}, setFormData: update }));
  const sections = [...host.querySelectorAll('details')];
  expect(sections).toHaveLength(3); expect(sections.every(section => !section.open)).toBe(true);
  expect(host.textContent).toContain('Calculator inputs are optional');
  expect(host.querySelector('[required]')).toBeNull(); expect(update).not.toHaveBeenCalled();
  const summary = sections[0].querySelector('summary');
  await act(async () => summary.click()); expect(sections[0].open).toBe(true);
  await act(async () => summary.click()); expect(sections[0].open).toBe(false);
  expect(update).not.toHaveBeenCalled();
});

test('optional input values and explicit No survive collapsing sections', async () => {
  let recorded;
  function Fixture() {
    const [values, setValues] = useState({ rr: '18', supplementalOxygen: false, cardiovascularInputs: { isSmoker: false } });
    recorded = values;
    return React.createElement(ClinicalInputs, {patient:{}, formData:values, setFormData:setValues});
  }
  await render(React.createElement(Fixture));
  const sections = host.querySelectorAll('details');
  await act(async () => sections[0].querySelector('summary').click());
  const oxygen = [...sections[0].querySelectorAll('label')].find(label=>label.textContent.includes('Receiving supplemental oxygen')).querySelector('select');
  expect(oxygen.value).toBe('no');
  const rr = sections[0].querySelector('input');
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(rr, '20');
    rr.dispatchEvent(new Event('input', {bubbles:true}));
  });
  await act(async () => sections[0].querySelector('summary').click());
  await act(async () => sections[0].querySelector('summary').click());
  expect(rr.value).toBe('20'); expect(recorded.rr).toBe('20');
  expect(recorded.supplementalOxygen).toBe(false); expect(recorded.cardiovascularInputs.isSmoker).toBe(false);
});

test('allergy summary stays visible and clearing history sets unknown without changing vitals', async () => {
  let recorded;
  function Fixture() {
    const [values, setValues] = useState({rr:'18', allergyStatus:'known', allergyDetails:[{substance:'Synthetic substance',reaction:'Synthetic reaction',severity:'mild'}]});
    recorded=values;
    return React.createElement(ClinicalInputs,{patient:{},formData:values,setFormData:setValues});
  }
  await render(React.createElement(Fixture));
  const section=host.querySelectorAll('details')[2];
  expect(section.querySelector('summary').textContent).toContain('Allergies recorded / 1 recorded reaction');
  await act(async()=>section.querySelector('summary').click());
  await act(async()=>[...section.querySelectorAll('button')].find(button=>button.textContent.includes('Clear recorded allergy list')).click());
  expect(recorded).toMatchObject({rr:'18',allergyStatus:'unknown',allergyDetails:[],allergies:''});
  expect(section.querySelector('summary').textContent).toContain('Allergy history not reviewed');
});

test('removing a reaction also reconciles the legacy allergy and leaves other allergies intact', async () => {
  let recorded;
  function Fixture() {
    const [values,setValues] = useState({allergyStatus:'known',allergyDetails:[{substance:'Penicillin',severity:'mild'},{substance:'Latex',severity:'mild'}]});
    recorded=values;
    return React.createElement(ClinicalInputs,{patient:{allergies:['penicillin','Latex']},formData:values,setFormData:setValues});
  }
  await render(React.createElement(Fixture));
  await act(async()=>host.querySelector('[aria-label="Remove allergy to Penicillin"]').click());
  expect(recorded.allergies).toBe('Latex');expect(recorded.allergyDetails).toHaveLength(1);expect(recorded.allergyStatus).toBe('known');
  await act(async()=>host.querySelector('[aria-label="Remove allergy to Latex"]').click());
  expect(recorded.allergies).toBe('');expect(recorded.allergyDetails).toEqual([]);expect(recorded.allergyStatus).toBe('unknown');
});

test('clinical body measurements reject negatives and Fahrenheit controls match workflow validation', async () => {
  const {diagnosticInputIssues,measurementConstraints}=await import('../frontend-web/src/utils/diagnosticInputs.js');
  expect(diagnosticInputIssues({weight:'-2',height:'-1'}).map(row=>row.field)).toEqual(['weight','height']);
  const input=document.createElement('input');input.type='number';
  Object.assign(input,measurementConstraints('temp','F'));input.value='98.6';
  expect(input.checkValidity()).toBe(true);expect(diagnosticInputIssues({temp:'98.6',temperatureUnit:'F'})).toEqual([]);
  Object.assign(input,measurementConstraints('temp','C'));input.value='46';expect(input.checkValidity()).toBe(false);
});

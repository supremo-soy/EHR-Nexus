import { beforeEach, afterEach, test, expect, vi } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import useClinicalDraft from '../frontend-web/src/hooks/useClinicalDraft.js';

const api = vi.hoisted(() => ({ getClinicalDraft: vi.fn(), saveClinicalDraft: vi.fn(), deleteClinicalDraft: vi.fn() }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: api }));
let root, host, draft, setForm, form;
function Harness({ owner = 'doctor-a', patient = 'patient-a' }) {
  const [data, update] = useState({ subjective: '', objective: '', assessment: '', plan: '' });
  draft = useClinicalDraft(patient, owner, data, update);
  setForm = update;
  form = data;
  return React.createElement('span', null, draft.status);
}
async function mount(props = {}) {
  await act(async () => root.render(React.createElement(Harness, { ...props, key: `${props.owner || 'doctor-a'}:${props.patient || 'patient-a'}` })));
}
beforeEach(() => {
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.useFakeTimers();
  api.getClinicalDraft.mockReset().mockResolvedValue(null);
  api.saveClinicalDraft.mockReset().mockResolvedValue({ savedAt: '2026-10-08T00:00:00Z' });
  api.deleteClinicalDraft.mockReset().mockResolvedValue({ status: 'success' });
  host = document.createElement('div');
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => root.unmount());
  host.remove();
  vi.useRealTimers();
});

test('autosave sends note to server without browser storage', async () => {
  const storageWrite = vi.spyOn(Storage.prototype, 'setItem');
  await mount();
  await act(async () => setForm(previous => ({ ...previous, subjective: 'synthetic note' })));
  await act(async () => vi.advanceTimersByTimeAsync(2100));
  expect(api.saveClinicalDraft).toHaveBeenCalledWith('patient-a', expect.objectContaining({ subjective: 'synthetic note' }), 'doctor-a', 0);
  expect(draft.status).toBe('Saved to server');
  expect(storageWrite).not.toHaveBeenCalled();
  storageWrite.mockRestore();
});
test('recovery must be restored or discarded before any save', async () => {
  api.getClinicalDraft.mockResolvedValue({ formData: { subjective: 'synthetic recovered note' }, savedAt: 'synthetic date' });
  await mount();
  await act(async () => vi.advanceTimersByTimeAsync(3000));
  expect(api.saveClinicalDraft).not.toHaveBeenCalled();
  await expect(draft.saveDraft()).rejects.toThrow('Restore or discard');
  await act(async () => draft.restoreDraft());
  expect(form.subjective).toBe('synthetic recovered note');
  expect(draft.recoverableDraft).toBeNull();
});

test('reconnecting a preserved workspace does not offer its already-restored draft again', async () => {
  api.getClinicalDraft.mockResolvedValue({ revision: 4, draft: { formData: { subjective: 'Restored encounter' }, savedAt: '2026-10-16' } });
  const show = mode => act(async () => root.render(React.createElement(React.Activity, { mode }, React.createElement(Harness))));
  await show('visible');
  await act(async () => draft.restoreDraft());
  await act(async () => setForm(previous => ({ ...previous, objective: 'New current edit' })));
  await show('hidden');
  await show('visible');
  expect(api.getClinicalDraft).toHaveBeenCalledTimes(1);
  expect(draft.recoverableDraft).toBeNull();
  expect(form.objective).toBe('New current edit');
  await act(async () => draft.saveDraft());
  expect(api.saveClinicalDraft).toHaveBeenCalledWith('patient-a', expect.objectContaining({ objective: 'New current edit' }), 'doctor-a', 4);
});

test('a slower previous reload cannot replace the latest restored draft', async () => {
  await mount();
  let finishOld;
  api.getClinicalDraft.mockImplementationOnce(() => new Promise(resolve => { finishOld = resolve; }))
    .mockResolvedValueOnce({revision:7,draft:{formData:{subjective:'Current recovery'}}});
  let oldRead;
  await act(async () => {oldRead=draft.reloadDraft();});
  await act(async () => draft.reloadDraft());
  await act(async () => draft.restoreDraft());
  await act(async () => {finishOld({revision:2,draft:{formData:{subjective:'Stale recovery'}}});await oldRead;});
  expect(form.subjective).toBe('Current recovery');
  expect(draft.recoverableDraft).toBeNull();
});
test('failed saves stay visibly failed and manual retry succeeds', async () => {
  api.saveClinicalDraft.mockRejectedValueOnce(new Error('synthetic network failure'));
  await mount();
  await act(async () => setForm(previous => ({ ...previous, subjective: 'synthetic note' })));
  await act(async () => vi.advanceTimersByTimeAsync(2100));
  expect(draft.status).toContain('Save failed');
  await act(async () => draft.saveDraft());
  expect(draft.status).toBe('Saved to server');
});
test('account or patient switch does not reuse previous form or pending recovery', async () => {
  let finishPreviousRead;
  api.getClinicalDraft.mockImplementationOnce(() => new Promise(resolve => { finishPreviousRead = resolve; }));
  await mount();
  await act(async () => setForm(previous => ({ ...previous, subjective: 'synthetic previous user text' })));
  await mount({ owner: 'doctor-b', patient: 'patient-b' });
  await act(async () => finishPreviousRead({ formData: { subjective: 'previous recovery' } }));
  expect(form.subjective).toBe('');
  expect(draft.recoverableDraft).toBeNull();
  await act(async () => vi.advanceTimersByTimeAsync(2100));
  expect(api.saveClinicalDraft).not.toHaveBeenCalled();
});
test('clearing waits for active save then deletes and stops autosave', async () => {
  let completeSave;
  api.saveClinicalDraft.mockImplementationOnce(() => new Promise(resolve => { completeSave = resolve; }));
  await mount();
  let write;
  await act(async () => { write = draft.saveDraft(); await Promise.resolve(); });
  let clear;
  await act(async () => { clear = draft.clearDraft(); });
  expect(api.deleteClinicalDraft).not.toHaveBeenCalled();
  await act(async () => { completeSave({ savedAt: 'synthetic timestamp' }); await write; await clear; });
  expect(api.deleteClinicalDraft).toHaveBeenCalledWith('patient-a', 'doctor-a', 1);
  expect(draft.status).toBe('Draft cleared');
  await act(async () => setForm(previous => ({ ...previous, subjective: 'synthetic finalized content' })));
  await act(async () => vi.advanceTimersByTimeAsync(3000));
  expect(api.saveClinicalDraft).toHaveBeenCalledTimes(1);
});


test('a save acknowledgement never labels newer edits as saved', async () => {
  let acknowledge;
  api.saveClinicalDraft.mockImplementationOnce(() => new Promise(resolve => { acknowledge = resolve; }));
  await mount();
  await act(async () => setForm(previous => ({ ...previous, subjective: 'First text' })));
  let pending;
  await act(async () => { pending = draft.saveDraft(); await Promise.resolve(); });
  await act(async () => setForm(previous => ({ ...previous, subjective: 'Newer text' })));
  await act(async () => { acknowledge({ revision: 1, savedAt: '2026-10-08T00:00:00Z' }); await pending; });
  expect(draft.status).toBe('Unsaved changes');
  expect(draft.dirty).toBe(true);
});

test('conflicts pause autosave and reload preserves local edits until recovery is chosen', async () => {
  api.getClinicalDraft.mockResolvedValueOnce({ draft: null, revision: 4 });
  api.saveClinicalDraft.mockRejectedValueOnce(Object.assign(new Error('Changed in another tab'), { status: 409 }));
  await mount();
  await act(async () => setForm(previous => ({ ...previous, subjective: 'My text' })));
  await act(async () => vi.advanceTimersByTimeAsync(2100));
  expect(draft.conflict).toBe(true);
  expect(api.saveClinicalDraft).toHaveBeenLastCalledWith('patient-a', expect.any(Object), 'doctor-a', 4);
  await act(async () => vi.advanceTimersByTimeAsync(6000));
  expect(api.saveClinicalDraft).toHaveBeenCalledTimes(1);
  api.getClinicalDraft.mockResolvedValue({ draft: { formData: { subjective: 'Other text' }, revision: 5 }, revision: 5 });
  await act(async () => draft.reloadDraft());
  expect(form.subjective).toBe('My text');
  expect(draft.recoverableDraft.formData.subjective).toBe('Other text');
  await act(async () => draft.restoreDraft());
  expect(form.subjective).toBe('Other text');
});

test('browser close is guarded only while edits are unsaved', async () => {
  await mount();
  let event = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(event); expect(event.defaultPrevented).toBe(false);
  await act(async () => setForm(previous => ({ ...previous, subjective: 'Unsaved' })));
  event = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(event); expect(event.defaultPrevented).toBe(true);
  await act(async () => draft.saveDraft());
  event = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(event); expect(event.defaultPrevented).toBe(false);
});

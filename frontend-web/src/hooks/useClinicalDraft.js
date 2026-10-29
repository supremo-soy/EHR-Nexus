import { useCallback, useEffect, useRef, useState } from 'react';
import { FrontendAPI } from '../services/api';

export default function useClinicalDraft(patientId, ownerId, formData, setFormData, normalizeRestored = value => value) {
  const scope = `${ownerId || ''}:${patientId || ''}`;
  const [state, setState] = useState({ scope: null });
  const lastSnapshot = useRef(JSON.stringify(formData));
  const latestContent = useRef(formData);
  latestContent.current = formData;
  const revision = useRef(0);
  const writeQueue = useRef(Promise.resolve());
  const currentScope = useRef(null);
  const readGeneration = useRef(0);
  const loadedScope = useRef(null);
  const paused = useRef(false);
  const pendingWrites = useRef(0);
  const active = state.scope === scope ? state : {};
  const dirty = JSON.stringify(formData) !== lastSnapshot.current;
  const hasUnsavedChanges = useCallback(() => JSON.stringify(latestContent.current) !== lastSnapshot.current, []);
  const hasPendingWrites = useCallback(() => pendingWrites.current > 0, []);

  const reloadDraft = useCallback(async () => {
    const generation = ++readGeneration.current;
    let result;
    try { result = await FrontendAPI.getClinicalDraft(patientId, ownerId); }
    catch (error) {
      if (currentScope.current !== scope || generation !== readGeneration.current) return;
      throw error;
    }
    if (currentScope.current !== scope || generation !== readGeneration.current) return;
    const envelope = result && Object.hasOwn(result, 'draft');
    const draft = envelope ? result.draft : result;
    revision.current = result?.revision ?? draft?.revision ?? 0;
    loadedScope.current = scope;
    paused.current = false;
    setState({ scope, ready: true, recoverableDraft: draft, status: draft ? 'Recovery available' : 'Not saved' });
  }, [scope, patientId, ownerId]);

  useEffect(() => {
    currentScope.current = scope;
    // Suspense/Activity can reconnect effects without replacing this workspace.
    // Preserve the restored draft and revision for the already-loaded identity.
    if (loadedScope.current !== scope) {
      paused.current = false;
      revision.current = 0;
      lastSnapshot.current = JSON.stringify(latestContent.current);
      if (patientId && ownerId) reloadDraft().catch(error => {
        if (currentScope.current === scope) setState({ scope, ready: false, error, status: 'Draft unavailable. Retry loading your draft.' });
      });
    }
    const reads = readGeneration;
    return () => { currentScope.current = null; reads.current++; };
  }, [scope, patientId, ownerId, reloadDraft]);

  const saveDraft = useCallback((content = latestContent.current) => {
    if (!patientId || !ownerId || !active.ready || active.recoverableDraft || paused.current) {
      return Promise.reject(new Error('Restore or discard the previous draft before saving'));
    }
    const snapshot = JSON.stringify(content);
    pendingWrites.current += 1;
    setState(prev => ({ ...prev, saving: true, error: null, status: 'Saving...' }));
    const write = writeQueue.current.catch(() => {}).then(() => {
      if (currentScope.current !== scope || paused.current) throw new Error('Draft save cancelled');
      return FrontendAPI.saveClinicalDraft(patientId, JSON.parse(snapshot), ownerId, revision.current);
    }).then(result => {
      if (currentScope.current === scope) {
        revision.current = result.revision ?? revision.current + 1;
        lastSnapshot.current = snapshot;
        setState(prev => ({ ...prev, saving: false, lastSaved: result.savedAt,
          status: JSON.stringify(latestContent.current) === snapshot ? 'Saved to server' : 'Unsaved changes' }));
      }
      return { ...result, isCurrent: JSON.stringify(latestContent.current) === snapshot };
    }).catch(error => {
      if (currentScope.current === scope) {
        if (error.status === 409) paused.current = true;
        setState(prev => ({ ...prev, saving: false, error, conflict: error.status === 409,
          status: error.status === 409 ? 'Draft conflict. Reload the server draft to review changes.' :
            navigator.onLine === false ? 'Offline. Changes are unsaved.' : 'Save failed. Use Save Draft to retry.' }));
      }
      throw error;
    }).finally(() => { pendingWrites.current -= 1; });
    writeQueue.current = write;
    return write;
  }, [patientId, ownerId, active.ready, active.recoverableDraft, scope]);

  useEffect(() => {
    if (!active.ready || active.recoverableDraft || paused.current || !dirty) return;
    const timer = setTimeout(() => { saveDraft().catch(() => {}); }, 2000);
    return () => clearTimeout(timer);
  }, [formData, active.ready, active.recoverableDraft, dirty, saveDraft]);

  useEffect(() => {
    const guard = event => { if (hasUnsavedChanges() || hasPendingWrites()) { event.preventDefault(); event.returnValue = ''; } };
    window.addEventListener('beforeunload', guard);
    return () => window.removeEventListener('beforeunload', guard);
  }, [hasUnsavedChanges, hasPendingWrites]);

  const restoreDraft = () => {
    if (active.recoverableDraft) {
      readGeneration.current++;
      const restored = normalizeRestored(active.recoverableDraft.formData);
      lastSnapshot.current = JSON.stringify(restored);
      setFormData(restored);
      setState(prev => ({ ...prev, recoverableDraft: null, error: null, conflict: false,
        status: 'Saved to server', lastSaved: active.recoverableDraft.savedAt }));
    }
  };
  const clearDraft = async () => {
    readGeneration.current++;
    paused.current = true;
    pendingWrites.current += 1;
    try {
      await writeQueue.current.catch(() => {});
      const result = await FrontendAPI.deleteClinicalDraft(patientId, ownerId, revision.current);
      revision.current = result?.revision ?? revision.current + 1;
      lastSnapshot.current = JSON.stringify(latestContent.current);
      setState(prev => ({ ...prev, recoverableDraft: null, error: null, conflict: false, lastSaved: null, status: 'Draft cleared' }));
    } catch (error) {
      paused.current = error.status === 409;
      setState(prev => ({ ...prev, error, conflict: error.status === 409, status: 'Draft could not be cleared. Reload to review the server version.' }));
      throw error;
    } finally { pendingWrites.current -= 1; }
  };
  const discardDraft = async () => { await clearDraft(); paused.current = false; };
  return { ...active, dirty, status: dirty && active.status === 'Saved to server' ? 'Unsaved changes' : active.status,
    saveDraft, restoreDraft, discardDraft, clearDraft, reloadDraft, hasUnsavedChanges, hasPendingWrites };
}

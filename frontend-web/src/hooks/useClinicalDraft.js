import { useCallback, useEffect, useRef, useState } from 'react';
import { FrontendAPI } from '../services/api';

export default function useClinicalDraft(patientId, ownerId, formData, setFormData) {
  const scope = `${ownerId || ''}:${patientId || ''}`;
  const [state, setState] = useState({ scope: null });
  const lastSnapshot = useRef(JSON.stringify(formData));
  const latestContent = useRef(formData);
  latestContent.current = formData;
  const revision = useRef(0);
  const writeQueue = useRef(Promise.resolve());
  const currentScope = useRef(null);
  const paused = useRef(false);
  const active = state.scope === scope ? state : {};
  const dirty = JSON.stringify(formData) !== lastSnapshot.current;

  const reloadDraft = useCallback(async () => {
    const result = await FrontendAPI.getClinicalDraft(patientId, ownerId);
    if (currentScope.current !== scope) return;
    const envelope = result && Object.hasOwn(result, 'draft');
    const draft = envelope ? result.draft : result;
    revision.current = result?.revision ?? draft?.revision ?? 0;
    paused.current = false;
    setState({ scope, ready: true, recoverableDraft: draft, status: draft ? 'Recovery available' : 'Not saved' });
  }, [scope, patientId, ownerId]);

  useEffect(() => {
    currentScope.current = scope;
    paused.current = false;
    revision.current = 0;
    lastSnapshot.current = JSON.stringify(latestContent.current);
    if (patientId && ownerId) reloadDraft().catch(error => {
      if (currentScope.current === scope) setState({ scope, ready: false, error, status: 'Draft unavailable. Retry loading your draft.' });
    });
    return () => { currentScope.current = null; };
  }, [scope, patientId, ownerId, reloadDraft]);

  const saveDraft = useCallback((content = latestContent.current) => {
    if (!patientId || !ownerId || !active.ready || active.recoverableDraft || paused.current) {
      return Promise.reject(new Error('Restore or discard the previous draft before saving'));
    }
    const snapshot = JSON.stringify(content);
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
    });
    writeQueue.current = write;
    return write;
  }, [patientId, ownerId, active.ready, active.recoverableDraft, scope]);

  useEffect(() => {
    if (!active.ready || active.recoverableDraft || paused.current || !dirty) return;
    const timer = setTimeout(() => { saveDraft().catch(() => {}); }, 2000);
    return () => clearTimeout(timer);
  }, [formData, active.ready, active.recoverableDraft, dirty, saveDraft]);

  useEffect(() => {
    const guard = event => { if (dirty || active.saving) { event.preventDefault(); event.returnValue = ''; } };
    window.addEventListener('beforeunload', guard);
    return () => window.removeEventListener('beforeunload', guard);
  }, [dirty, active.saving]);

  const restoreDraft = () => {
    if (active.recoverableDraft) {
      const restored = active.recoverableDraft.formData;
      lastSnapshot.current = JSON.stringify(restored);
      setFormData(restored);
      setState(prev => ({ ...prev, recoverableDraft: null, error: null, conflict: false,
        status: 'Saved to server', lastSaved: active.recoverableDraft.savedAt }));
    }
  };
  const clearDraft = async () => {
    paused.current = true;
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
    }
  };
  const discardDraft = async () => { await clearDraft(); paused.current = false; };
  return { ...active, dirty, status: dirty && active.status === 'Saved to server' ? 'Unsaved changes' : active.status,
    saveDraft, restoreDraft, discardDraft, clearDraft, reloadDraft };
}

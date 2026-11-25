import { useCallback, useEffect, useRef, useState } from 'react';

/** Load several reads together, run one action at a time, and never show a result to the next signed-in account. */
export default function useClinicLoad(reads) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const live = useRef(false), lock = useRef(false), run = useRef(0), source = useRef(reads);
  const load = useCallback(async () => {
    const current = ++run.current;
    setLoading(true);
    try {
      const result = await source.current();
      if (live.current && current === run.current) { setData(result); setError(''); }
    } catch (cause) {
      if (live.current && current === run.current) setError(cause.message || 'This page could not be loaded. Refresh to try again.');
    } finally { if (live.current && current === run.current) setLoading(false); }
  }, []);
  useEffect(() => {
    const runs = run;
    live.current = true;
    queueMicrotask(() => { if (live.current) load(); });
    return () => { live.current = false; runs.current++; };
  }, [load]);
  /** Returns true when the action was confirmed. The list is reloaded either way. */
  const perform = async (action, done) => {
    if (lock.current) return false;
    lock.current = true; setBusy(true); setNotice('');
    let problem = '', message = '';
    try { const result = await action(); message = typeof done === 'function' ? done(result) : done; }
    catch (cause) { problem = cause.message || 'The change was not confirmed. Refresh before trying again.'; }
    if (live.current) await load();
    lock.current = false;
    if (!live.current) return false;
    setBusy(false);
    if (problem) setError(problem); else setNotice(message);
    return !problem;
  };
  return { data, loading, busy, error, notice, load, perform };
}

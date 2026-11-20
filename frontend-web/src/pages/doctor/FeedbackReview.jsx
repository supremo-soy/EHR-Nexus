import { useEffect, useRef, useState } from 'react';
import { BrainCircuit, CheckCircle2, ChevronLeft, ChevronRight, ClipboardCheck, Clock3, FileText, Loader2, RefreshCw, Search, ShieldCheck, SlidersHorizontal, X } from 'lucide-react';
import {useAuth} from '../../context/AuthContext';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import RequestState from '../../components/ui/RequestState';
import FeedbackCard, { FeedbackBadge } from '../../components/feedback/FeedbackCard';
import { feedbackDate, feedbackStatus, patientLabel } from '../../utils/feedbackPresentation';

const PAGE_SIZE = 6;
const tabs = [{ key: 'all', label: 'All feedback' }, { key: 'pending', label: 'Awaiting review' }, { key: 'reviewed', label: 'Reviewed' }, { key: 'legacy', label: 'Legacy records' }];
const fieldStyle = 'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-3 text-sm text-slate-800 placeholder:text-slate-400 focus:border-blue-500 focus:outline-hidden focus:ring-4 focus:ring-blue-500/10 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';

export default function FeedbackReview() {
  const {userRole}=useAuth();
  const canReview=userRole==='Doctor';
  const [rows, setRows] = useState(null);
  const [selected, setSelected] = useState(null);
  const [outcome, setOutcome] = useState('');
  const [reason, setReason] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [tab, setTab] = useState('all');
  const [search, setSearch] = useState('');
  const [action, setAction] = useState('all');
  const [page, setPage] = useState(1);
  const { addToast } = useToast();
  const reviewLock = useRef(false), active = useRef(true);
  useEffect(() => { const owner = active; owner.current = true; return () => { owner.current = false; }; }, []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true); setLoadError(null);
    FrontendAPI.getAIFeedback(100).then(result => {
      if (!Array.isArray(result?.feedback) || result.feedback.some(row => !row || typeof row !== 'object' || typeof row.id !== 'string')) throw new Error('Feedback could not be read. Please retry.');
      if (!cancelled) setRows(result.feedback);
    })
      .catch(cause => { if (!cancelled) setLoadError(cause); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [attempt]);

  const review = async event => {
    event.preventDefault();
    if (reviewLock.current||!canReview) return;
    if (!outcome.trim() || reason.trim().length < 10) { setError('Add an outcome and a review rationale of at least 10 characters.'); return; }
    reviewLock.current = true; setBusy(true); setError(null);
    try {
      await FrontendAPI.reviewAIFeedback(selected.id, { outcome, reason, expectedReviewStatus: selected.reviewStatus });
      if (!active.current) return;
      addToast('Reviewed outcome recorded for offline evaluation. No model was changed.', 'success');
      setSelected(null); setAttempt(value => value + 1);
    } catch (cause) { if (active.current) setError(cause.message); }
    finally { reviewLock.current = false; if (active.current) setBusy(false); }
  };
  const openReview = row => { setOutcome(''); setReason(''); setError(null); setSelected(row); };
  const clearFilters = () => { setTab('all'); setSearch(''); setAction('all'); setPage(1); };
  const data = rows || [];
  const counts = { all: data.length, pending: 0, reviewed: 0, legacy: 0 };
  for (const row of data) { const status = feedbackStatus(row); if (status in counts) counts[status] += 1; }
  const query = search.trim().toLowerCase();
  const filtered = data.filter(row => (tab === 'all' || feedbackStatus(row) === tab) && (action === 'all' || row.action === action)
    && (!query || [row.condition, row.patientName, row.notes, row.outcome].some(value => String(value || '').toLowerCase().includes(query))));
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, pages);
  const visible = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);
  const unavailable = loading || Boolean(loadError);

  return <section className="max-w-6xl mx-auto space-y-6 animate-in fade-in duration-300">
    <header className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-4">
        <div className="rounded-2xl bg-blue-100/70 p-3.5 text-primary dark:bg-blue-950/50"><BrainCircuit size={28} aria-hidden="true" /></div>
        <div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><BrainCircuit size={16} aria-hidden="true" />Clinical quality</p><h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100">AI feedback review</h1><p className="mt-1.5 text-sm text-slate-500 dark:text-slate-400">Review finding suggestions and document clinical outcomes.</p></div>
      </div>
      <button type="button" disabled={loading || busy} onClick={() => setAttempt(value => value + 1)} className="inline-flex items-center justify-center gap-2 self-start sm:self-auto rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-xs hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"><RefreshCw size={16} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button>
    </header>

    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      {[{ key: 'all', label: 'Feedback records', Icon: ClipboardCheck, color: 'text-blue-600 bg-blue-50 dark:bg-blue-900/30 dark:text-blue-300' },
        { key: 'pending', label: 'Awaiting review', Icon: Clock3, color: 'text-blue-600 bg-blue-50 dark:bg-blue-900/30 dark:text-blue-300' },
        { key: 'reviewed', label: 'Reviewed outcomes', Icon: CheckCircle2, color: 'text-blue-600 bg-blue-50 dark:bg-blue-900/30 dark:text-blue-300' },
        { key: 'legacy', label: 'Legacy records', Icon: FileText, color: 'text-blue-600 bg-blue-50 dark:bg-blue-900/30 dark:text-blue-300' }].map(({ key, label, Icon, color }) => <div key={key} className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-3 sm:p-5 dark:border-slate-700 dark:bg-slate-800"><span className={`rounded-xl p-2.5 hidden sm:block ${color}`}><Icon size={20} aria-hidden="true" /></span><div><p className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</p><p className="mt-1 text-xl font-bold tracking-tight text-slate-900 sm:text-2xl dark:text-slate-100">{unavailable ? <span aria-label="Count unavailable">&mdash;</span> : counts[key]}</p></div></div>)}
    </div>

    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-700 dark:bg-slate-800">
      <div className="flex flex-wrap gap-1 border-b border-slate-100 px-3 py-3 sm:px-5 dark:border-slate-700" aria-label="Feedback review status">
        {tabs.map(item => <button key={item.key} type="button" aria-pressed={tab === item.key} disabled={unavailable} onClick={() => { setTab(item.key); setPage(1); }} className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-xs sm:text-sm font-semibold transition-colors disabled:opacity-50 ${tab === item.key ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300' : 'text-slate-500 hover:bg-slate-50 dark:text-slate-400 dark:hover:bg-slate-700'}`}>{item.label}<span className={`rounded-md px-1.5 py-0.5 text-[11px] ${tab === item.key ? 'bg-blue-100 dark:bg-blue-900' : 'bg-slate-100 dark:bg-slate-700'}`}>{unavailable ? '-' : counts[item.key]}</span></button>)}
      </div>
      <div className="flex flex-col gap-3 p-4 sm:flex-row sm:p-5">
        <div className="relative flex-1"><Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" /><input aria-label="Search feedback" placeholder="Search patient or finding..." value={search} disabled={unavailable} onChange={event => { setSearch(event.target.value); setPage(1); }} className={`${fieldStyle} pl-11 pr-10 bg-slate-50/60 dark:bg-slate-900/50`} />{search && <button type="button" aria-label="Clear search" onClick={() => { setSearch(''); setPage(1); }} className="absolute right-3 top-1/2 -translate-y-1/2 p-1 text-slate-400 hover:text-slate-700"><X size={16} /></button>}</div>
        <div className="relative sm:w-56"><SlidersHorizontal size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" /><select aria-label="Feedback action" value={action} disabled={unavailable} onChange={event => { setAction(event.target.value); setPage(1); }} className={`${fieldStyle} pl-10`}><option value="all">All actions</option><option value="accepted">Accepted suggestions</option><option value="modified">Modified suggestions</option><option value="rejected">Rejected suggestions</option></select></div>
      </div>
    </div>

    {loading ? <div role="status" className="flex items-center justify-center gap-3 rounded-2xl border border-slate-200 bg-white p-12 text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-800"><Loader2 size={20} className="animate-spin text-primary" />Loading feedback...</div>
      : loadError ? <RequestState error={loadError} onRetry={() => setAttempt(value => value + 1)} />
        : !data.length ? <div className="rounded-2xl border border-slate-200 bg-white px-6 py-14 text-center dark:border-slate-700 dark:bg-slate-800"><div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-primary dark:bg-blue-950/50"><ClipboardCheck size={26} /></div><h2 className="font-semibold text-slate-800 dark:text-slate-100">No feedback yet</h2><p className="mt-2 text-sm text-slate-500">No feedback has been recorded in this scope.</p><p className="mt-1 text-sm text-slate-500">Feedback from consultations will appear here.</p></div>
          : <>
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400"><p>{filtered.length ? `Showing ${(currentPage - 1) * PAGE_SIZE + 1}-${Math.min(currentPage * PAGE_SIZE, filtered.length)} of ${filtered.length} results` : '0 matching results'}</p><p>Latest {data.length} records &middot; Times in Asia/Manila</p></div>
            {!visible.length ? <div className="rounded-2xl border border-dashed border-slate-300 p-12 text-center dark:border-slate-600"><Search className="mx-auto mb-3 text-slate-400" size={26} /><h2 className="font-semibold text-slate-800 dark:text-slate-100">No matches found</h2><p className="mt-1 text-sm text-slate-500">Try another patient, finding, or filter.</p><button type="button" onClick={clearFilters} className="mt-4 text-sm font-semibold text-primary">Clear filters</button></div>
              : <div className="space-y-4">{visible.map(row => <FeedbackCard key={row.id} row={row} onReview={openReview} canReview={canReview} />)}</div>}
            {pages > 1 && <nav aria-label="Feedback pages" className="flex items-center justify-between gap-3"><p className="text-xs text-slate-500">Page {currentPage} of {pages}</p><div className="flex gap-2"><button type="button" disabled={currentPage <= 1} onClick={() => setPage(currentPage - 1)} className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"><ChevronLeft size={16} />Previous</button><button type="button" disabled={currentPage >= pages} onClick={() => setPage(currentPage + 1)} className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">Next<ChevronRight size={16} /></button></div></nav>}
          </>}

    <p className="flex items-start gap-2 px-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400"><ShieldCheck size={16} className="shrink-0 text-slate-400" />Reviewed outcomes are retained for evaluation. Recording a review does not change the AI model or approve a clinical release.</p>

    <Modal isOpen={!!selected} onClose={() => { if (!reviewLock.current) setSelected(null); }} title="Review clinical outcome" width="max-w-xl">
      <form onSubmit={review} className="p-5 sm:p-6 space-y-5">
        {selected && <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-4 dark:border-blue-900 dark:bg-blue-950/30"><div className="mb-3"><FeedbackBadge row={selected} /></div><h3 className="font-semibold text-slate-800 dark:text-slate-100 break-words">{selected.condition}</h3><p className="mt-2 text-sm text-slate-500 dark:text-slate-400">{patientLabel(selected)} &middot; {feedbackDate(selected.timestamp).date}</p>{selected.notes && <p className="mt-3 border-t border-blue-100 pt-3 text-sm text-slate-600 dark:border-blue-900 dark:text-slate-300 whitespace-pre-wrap break-words">{selected.notes}</p>}</div>}
        <p className="text-sm leading-relaxed text-slate-500 dark:text-slate-400">Check the patient chart, then record the outcome and evidence supporting your review.</p>
        <div><label htmlFor="feedback-outcome" className="mb-2 block text-sm font-semibold text-slate-700 dark:text-slate-200">Reviewed clinical outcome</label><input id="feedback-outcome" required disabled={busy} value={outcome} onChange={event => setOutcome(event.target.value)} placeholder="Describe the documented outcome" className={fieldStyle} /></div>
        <div><label htmlFor="feedback-reason" className="mb-2 block text-sm font-semibold text-slate-700 dark:text-slate-200">Evidence and review rationale</label><textarea id="feedback-reason" required minLength={10} rows={5} disabled={busy} value={reason} onChange={event => setReason(event.target.value)} placeholder="Include the findings or follow-up evidence you reviewed..." aria-describedby="feedback-reason-help" className={`${fieldStyle} resize-y`} /><p id="feedback-reason-help" className="mt-1.5 text-xs text-slate-400">At least 10 characters. Include enough detail for another clinician to understand the review.</p></div>
        {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">{error}</p>}
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3 border-t border-slate-100 pt-5 dark:border-slate-700"><button type="button" disabled={busy} onClick={() => setSelected(null)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-slate-700">Cancel</button><button type="submit" disabled={busy || !outcome.trim() || reason.trim().length < 10} className="inline-flex items-center justify-center gap-2 rounded-xl bg-primary px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-700 disabled:opacity-50">{busy ? <Loader2 className="animate-spin" size={17} /> : <CheckCircle2 size={17} />}{busy ? 'Saving outcome...' : 'Save reviewed outcome'}</button></div>
      </form>
    </Modal>
  </section>;
}

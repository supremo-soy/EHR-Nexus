import useSteadyHeight from '../../hooks/useSteadyHeight';
import LoadingRows from '../ui/LoadingRows';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, CalendarClock, CheckCircle2, CircleX, Clock3, Download, FileCheck2, FilePlus2, FileText, Inbox, Info, LoaderCircle, PenLine, Plus, RefreshCw, Search, Send, ShieldCheck, Undo2, Upload, X } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../ui/ToastProvider';
import RecordRequestModal from './RecordRequestModal';
import RequestActionModal from './RequestActionModal';
import RequestRowActions from './RequestRowActions';
import { statusLabel } from '../../utils/recordRequests';
import { filterRequests, requestDate, requestTrackingCsv } from '../../utils/recordRequests';
import StatusPill from '../ui/StatusPill';
const button = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 transition-shadow hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 disabled:opacity-50';
const statusStyles = {
  'Pending Review': { icon: Clock3, tone: 'waiting' },
  Pending: { icon: Clock3, tone: 'waiting' },
  Processing: { icon: LoaderCircle, tone: 'review' },
  'Awaiting Doctor Approval': { icon: PenLine, tone: 'waiting' },
  Approved: { icon: FileCheck2, tone: 'review' },
  Released: { icon: CheckCircle2, tone: 'done' },
  Declined: { icon: CircleX, tone: 'problem' },
};
function actionsFor(row, doctor) {
    const clinical = row.type !== 'Medical Records';
    const modal = (label, action, icon, danger = false) => ({ label, icon, danger, action, mode: 'modal' });
    let primary = null;
    const secondary = [];
    let hint = '';
    if (doctor && row.status === 'Awaiting Doctor Approval') {
      primary = row.draftSource ? modal('Sign generated draft', 'finalize', PenLine) : modal('Review & sign', 'approve', PenLine);
      if (row.draftSource) secondary.push(modal('Review & sign', 'approve', Upload));
      secondary.push(modal('Return for changes', 'return', Undo2), modal('Decline', 'decline', CircleX, true));
      hint = 'Review the draft before signing';
    } else if (!doctor) {
      if (['Pending Review', 'Pending'].includes(row.status) || (row.status === 'Approved' && ((clinical && !row.approval) || (!clinical && !row.finalFileUrl)))) {
        primary = { label: row.status === 'Approved' ? clinical ? 'Re-open for doctor review' : 'Re-open for preparation' : 'Start processing', icon: ArrowRight, action: 'start', mode: 'direct' };
        hint = row.status === 'Approved' ? 'Preparation needs to be completed' : 'Review and begin this request';
      }
      if (!['Released', 'Declined'].includes(row.status)) secondary.push(modal('Set target date', 'due', CalendarClock));
      if (row.status === 'Processing') {
        primary = modal('Generate from records', 'generate', FilePlus2);
        secondary.push(modal(clinical ? 'Send for doctor review' : 'Prepare document', 'prepare', Upload));
        hint = clinical ? 'Create a draft for doctor review' : 'Create a copy from an existing record';
      }
      if (row.status === 'Approved' && row.finalFileUrl && (!clinical || row.approval)) {
        primary = { label: 'Release to Patient', icon: Send, action: 'release', mode: 'direct' };
        hint = 'Document is ready to share';
      }
      if (row.status === 'Awaiting Doctor Approval') {
        hint = 'Waiting for the assigned doctor';
        secondary.push(modal('Reviewer unavailable', 'reopen', Undo2));
      }
      if (['Awaiting Doctor Approval', 'Approved'].includes(row.status)) secondary.push(modal('Recover unavailable document', 'recover', Undo2));
      if (!['Released', 'Declined', 'Approved'].includes(row.status)) secondary.push(modal('Decline', 'decline', CircleX, true));
    }
    if (row.status === 'Released' && row.fileUrl) primary = { label: 'Download', icon: Download, action: 'download', mode: 'download' };
    return { primary, secondary, hint };
  }

export default function RecordRequestQueue({ doctor = false }) {
  const { addToast } = useToast();
  const [rows, setRows] = useState([]);
  const [nextCursor, setNextCursor] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [steadyRef, steady] = useSteadyHeight({ paused: loading, clear: Boolean(error) });
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('All');
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [creating, setCreating] = useState(false);
  const [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const generation = useRef(0);
  const load = useCallback(async (continuation = null) => {
    const cursor = typeof continuation === 'string' ? continuation : null;
    const run = ++generation.current; setLoading(true); setError('');
    try {
      const result = FrontendAPI.getRequestsPage ? await FrontendAPI.getRequestsPage({status: status === 'All' ? 'all' : status, cursor, pageSize: 50}) : {items: await FrontendAPI.getRequests(), hasMore: false};
      if (!Array.isArray(result.items)) throw new Error('Request queue returned an unreadable response.');
      if (run === generation.current) { setRows(previous => cursor ? [...new Map([...previous, ...result.items].map(row => [row.id, row])).values()] : result.items); setNextCursor(result.hasMore ? result.nextCursor : null); }
    }
    catch (cause) { if (run === generation.current) setError(cause.message || 'Request queue unavailable.'); }
    finally { if (run === generation.current) setLoading(false); }
  }, [status]);
  useEffect(() => { const ref = generation; load(); return () => { ref.current++; }; }, [load]);
  const direct = async (row, action) => {
    if (lock.current) return; lock.current = true; setBusy(true); setError('');
    try { const result = await FrontendAPI.requestAction(row.id, { action, expectedRevision: row.revision || 0 }); if (result?.request?.id !== row.id) throw new Error('The change could not be confirmed.'); setRows(previous => previous.map(item => item.id === row.id ? result.request : item)); addToast(action === 'release' ? 'Document released to patient.' : 'Processing started.', 'success'); }
    catch (cause) { setError(`${cause.message || 'Change unconfirmed.'} Refresh requests before trying again.`); }
    finally { lock.current = false; setBusy(false); }
  };
  const visible = filterRequests(rows, search, status).filter(row => !overdueOnly || row.tracking?.overdue).sort((a, b) => Number(Boolean(b.tracking?.overdue)) - Number(Boolean(a.tracking?.overdue)));
  const open = rows.filter(row => !['Released', 'Declined'].includes(row.status));
  const released = rows.filter(row => row.status === 'Released');
  const completedHours = released.map(row => row.tracking?.turnaroundHours).filter(Number.isFinite);
  const meanHours = completedHours.length ? completedHours.reduce((a, b) => a + b, 0) / completedHours.length : null;
  const average = meanHours === null ? '\u2014' : meanHours < 1 ? `${Math.round(meanHours * 60)} min` : `${meanHours.toFixed(1)} h`;
  const overdue = open.filter(row => row.tracking?.overdue).length;
  const exportTracking = () => {
    const url = URL.createObjectURL(new Blob([requestTrackingCsv(visible)], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a'); link.href = url; link.download = 'document-request-tracking.csv'; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const metrics = [
    { label: 'Open requests', value: open.length, note: 'Awaiting completion', icon: Inbox, tone: 'bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300' },
    { label: 'Overdue', value: overdue, note: overdue ? 'Needs attention' : 'No overdue requests', icon: CalendarClock, tone: overdue ? 'bg-slate-50 text-slate-600 dark:bg-slate-900/30 dark:text-slate-300' : 'bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300' },
    { label: 'Released', value: released.length, note: 'Available to patients', icon: CheckCircle2, tone: 'bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300' },
    { label: 'Average turnaround', value: average, note: meanHours === null ? 'No timed completions yet' : 'From submission to completion', icon: Clock3, tone: 'bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300' },
  ];
  const clearFilters = () => { setSearch(''); setStatus('All'); setOverdueOnly(false); };
  const filtered = Boolean(search || status !== 'All' || overdueOnly);
  return <div className="space-y-6">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div><div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><FileCheck2 size={16} aria-hidden="true" />{doctor ? 'Clinical review' : 'Document services'}</div><h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white">{doctor ? 'Document approvals' : 'Record Requests'}</h1><p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-500 dark:text-slate-400">{doctor ? 'Review assigned documents and sign the final version.' : 'Manage patient documents, from the initial request to release.'}</p></div>
      <div className="flex flex-wrap items-center gap-2">
        <button className="inline-flex min-h-10 items-center gap-2 rounded-lg px-3 text-xs font-semibold text-slate-500 hover:bg-slate-100 disabled:opacity-50 dark:text-slate-400 dark:hover:bg-slate-800" disabled={loading || busy || Boolean(error) || !visible.length} onClick={exportTracking}><Download size={15} aria-hidden="true" />Export tracking CSV</button>
        <button className={button} disabled={loading || busy} onClick={load}><RefreshCw size={15} className={loading ? 'motion-safe:animate-spin' : ''} aria-hidden="true" />Refresh</button>
        {!doctor && <button className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-xs transition hover:bg-blue-700" onClick={() => setCreating(true)}><Plus size={17} aria-hidden="true" />New request</button>}
      </div>
    </header>
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{metrics.map(metric => <div key={metric.label} className="rounded-2xl border border-slate-200 bg-white p-3 sm:p-4 dark:border-slate-700 dark:bg-slate-800"><div className="flex items-start justify-between gap-2"><p className="pt-1 text-xs font-medium text-slate-500 dark:text-slate-400">{metric.label}</p><span className={`hidden rounded-xl p-2 sm:inline-flex ${metric.tone}`}><metric.icon size={18} aria-hidden="true" /></span></div><p className="mt-1 text-xl font-bold tracking-tight text-slate-900 sm:text-2xl dark:text-white">{loading ? '\u2014' : metric.value}</p><p className="mt-1 hidden text-xs text-slate-500 sm:block dark:text-slate-400">{metric.note}</p></div>)}</div>
    <section ref={steadyRef} style={steady} aria-label="Record request queue" className="rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-700 dark:bg-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-700"><div className="flex items-center gap-2"><h2 className="text-base font-semibold">{doctor ? 'Assigned requests' : 'Request queue'}</h2><span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600 dark:bg-slate-700 dark:text-slate-300">{loading ? '\u2026' : visible.length}</span></div><span className="text-xs text-slate-500 dark:text-slate-400">{overdue ? 'Overdue requests appear first' : 'Choose a request to continue'}</span></div>
      <div className="flex flex-wrap gap-3 border-b border-slate-100 p-4 dark:border-slate-700">
        <div className="relative min-w-0 basis-full sm:basis-auto sm:flex-1"><Search size={17} className="pointer-events-none absolute left-3 top-3 text-slate-400" aria-hidden="true" /><input aria-label="Search record requests" value={search} onChange={event => setSearch(event.target.value)} placeholder="Search patient, document or reason" className="min-h-10 w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-10 pr-3 text-sm dark:border-slate-600 dark:bg-slate-900" /></div>
        <select aria-label="Filter request status" value={status} onChange={event => setStatus(event.target.value)} className="min-h-10 min-w-0 flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs sm:flex-none dark:border-slate-600 dark:bg-slate-800">{['All', 'Pending Review', 'Processing', 'Awaiting Doctor Approval', 'Approved', 'Released', 'Declined'].map(item => <option key={item} value={item}>{item === 'All' ? 'All statuses' : statusLabel(item)}</option>)}</select>
        <button type="button" aria-pressed={overdueOnly} onClick={() => setOverdueOnly(value => !value)} className={`inline-flex min-h-10 items-center gap-2 rounded-xl border px-3 py-2 text-xs font-semibold ${overdueOnly ? 'border-slate-300 bg-slate-50 text-slate-800 dark:border-slate-700 dark:bg-slate-900/30 dark:text-slate-200' : 'border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-slate-700'}`}><CalendarClock size={15} aria-hidden="true" />Overdue only</button>
        {filtered && <button onClick={clearFilters} className="inline-flex items-center gap-1 px-1 text-xs font-medium text-slate-500 hover:text-teal-700 dark:text-slate-400"><X size={14} aria-hidden="true" />Clear filters</button>}
      </div>
      {error && <div role="alert" className="m-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-900">{error}<button className="ml-3 font-semibold underline" onClick={load}>Retry</button></div>}
      <table className="block w-full text-left text-sm 2xl:table"><thead className="hidden border-b border-slate-100 bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500 2xl:table-header-group dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-400"><tr>{['Patient / document', 'Submitted', 'Target date', 'Status', ''].map(label => <th key={label} className="whitespace-nowrap px-5 py-2.5 font-semibold">{label || <span className="sr-only">Actions</span>}</th>)}</tr></thead><tbody className="block 2xl:table-row-group">
        {loading && !rows.length ? <tr className="block 2xl:table-row"><td colSpan={5} className="block p-12 text-center 2xl:table-cell"><LoaderCircle className="mx-auto mb-3 motion-safe:animate-spin text-slate-400" size={24} aria-hidden="true" /><><p role="status">Loading record requests&#8230;</p><LoadingRows /></></td></tr> : !visible.length ? <tr className="block 2xl:table-row"><td colSpan={5} className="block p-10 text-center 2xl:table-cell"><Inbox size={28} className="mx-auto mb-3 text-slate-300" aria-hidden="true" /><p className="font-semibold">{error ? 'Request queue unavailable' : nextCursor ? 'No matching requests on this page' : rows.length ? 'No matching requests' : doctor ? 'No assigned document requests' : 'No record requests yet'}</p>{!doctor && !error && !rows.length && !nextCursor && <p className="mt-2 text-sm text-slate-500">Patient submissions appear here. Use New request for a front-desk submission.</p>}{filtered && <button className="mt-3 text-sm font-semibold text-blue-600 dark:text-blue-300" onClick={clearFilters}>Clear filters</button>}</td></tr> : visible.map(row => {
          const state = statusStyles[row.status] || { icon: Info, tone: 'neutral' };
          const actions = actionsFor(row, doctor);
          return <tr key={row.id} className={`grid grid-cols-2 gap-x-3 gap-y-3 border-t border-slate-100 p-4 first:border-t-0 sm:grid-cols-4 2xl:table-row 2xl:p-0 dark:border-slate-700 ${row.tracking?.overdue ? 'bg-slate-50/40 dark:bg-slate-900/10' : 'transition-colors hover:bg-slate-50 dark:hover:bg-slate-700/30'}`}>
            <td className="col-span-2 min-w-0 sm:col-span-2 2xl:px-5 2xl:py-5 2xl:align-top"><p className="font-semibold text-slate-900 dark:text-white">{row.patient}</p><p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400"><FileText size={14} className="shrink-0" aria-hidden="true" />{row.type}</p>{row.assignedDoctorName && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Reviewer: {row.assignedDoctorName}</p>}</td>
            <td className="2xl:px-5 2xl:py-5 2xl:align-top"><span className="mb-1 block text-xs text-slate-400 2xl:hidden">Submitted</span><span className="whitespace-nowrap text-xs">{requestDate(row.date)}</span></td>
            <td className="2xl:px-5 2xl:py-5 2xl:align-top"><span className="mb-1 block text-xs text-slate-400 2xl:hidden">Target date</span><p className={`whitespace-nowrap text-xs ${row.tracking?.overdue ? 'font-semibold text-slate-800 dark:text-slate-200' : !row.dueDate ? 'text-slate-400' : ''}`}>{row.dueDate ? requestDate(row.dueDate) : 'Not set'}</p>{row.tracking?.overdue && <span className="mt-1.5 inline-flex items-center gap-1 text-xs font-semibold text-slate-700 dark:text-slate-300"><CalendarClock size={12} aria-hidden="true" />Overdue</span>}{row.tracking?.lateCompletion && <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">Completed after target</p>}</td>
            <td className="col-span-2 sm:col-span-1 2xl:px-5 2xl:py-5 2xl:align-top"><StatusPill tone={state.tone} className="whitespace-nowrap">{statusLabel(row.status)}</StatusPill></td>
            <td className="col-span-2 sm:col-span-3 2xl:px-5 2xl:py-4 2xl:align-top 2xl:[&>div]:justify-end 2xl:[&>p]:text-right"><RequestRowActions primary={actions.primary} secondary={actions.secondary} onAction={action => { if (action.mode === 'direct') direct(row, action.action); else if (action.mode === 'download') FrontendAPI.viewDocument(row.fileUrl); else setSelected({ row, action: action.action }); }} disabled={busy || Boolean(error) || loading} onDetails={() => setSelected({ row, action: 'history' })} />{actions.hint && <p className="mt-1.5 text-[11px] text-slate-400">{actions.hint}</p>}</td>
          </tr>;
        })}
      </tbody></table>
      <div className="flex items-center justify-between gap-3 px-5 py-3" aria-live="polite"><p className="text-[11px] text-slate-500 dark:text-slate-400">Counts, search, overdue filters and exports describe loaded requests.{nextCursor ? ' More records remain.' : ''}</p>{nextCursor && <button type="button" className={button} disabled={loading} aria-busy={loading} onClick={() => load(nextCursor)}>{loading ? 'Loading?' : 'Load more requests'}</button>}</div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-5 py-3 text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400"><span>{loading ? 'Loading\u2026' : `Showing ${visible.length} of ${rows.length} loaded requests`}</span><details className="max-w-lg"><summary className="cursor-pointer rounded-sm text-xs"><span className="inline-flex items-center gap-1"><ShieldCheck size={13} aria-hidden="true" />About tracking</span></summary><p className="mt-2 leading-relaxed">Only requests visible to your account are included. Average turnaround uses recorded submission and completion times; records without these times are excluded.</p></details></div>
    </section>
    {creating && <RecordRequestModal staff onClose={() => setCreating(false)} onCreated={() => { setCreating(false); load(); addToast('Document request submitted.', 'success'); }} />}
    {selected && <RequestActionModal key={`${selected.row.id}:${selected.action}:${selected.row.revision || 0}`} {...selected} onClose={() => setSelected(null)} onReload={() => { setSelected(null); load(); }} onSaved={row => { setRows(previous => previous.map(item => item.id === row.id ? row : item)); setSelected(null); addToast('Request updated.', 'success'); }} />}
  </div>;
}

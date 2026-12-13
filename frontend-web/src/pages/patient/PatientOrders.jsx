import LoadingRows from '../../components/ui/LoadingRows';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, CalendarDays, CheckCircle2, ChevronLeft, ChevronRight, ClipboardList, FileText, FlaskConical, LoaderCircle, Pill, RefreshCw, Search, UploadCloud, UserRound } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { FrontendAPI } from '../../services/api';
import StatusPill from '../../components/ui/StatusPill';
import UploadLabModal from '../../components/labs/UploadLabModal';
import { displayAppointmentDate } from '../../utils/appointmentPresentation';
import { groupSearchText, labPresentation, orderText, patientOrderGroups } from '../../utils/patientOrders';

const muted = 'text-slate-500 dark:text-slate-400';
const panel = 'overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
const button = 'inline-flex min-h-9 items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700';
const primary = 'inline-flex min-h-9 items-center justify-center gap-2 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const capitalize = value => value ? value.charAt(0).toUpperCase() + value.slice(1) : value;
const Badge = ({ children, tone = 'neutral' }) => <StatusPill tone={tone}>{children}</StatusPill>;

function OrderItem({ order, onOpen, onUpload, opening }) {
  const lab = order.kind === 'labs', prescription = order.kind === 'prescriptions';
  // Imaging orders get the same request PDF and result upload as lab orders.
  const imaging = ['imaging', 'radiology', 'imaging request'].includes(String(order.type || '').trim().toLowerCase());
  const request = lab || imaging;
  const state = request ? labPresentation(order) : null;
  const Icon = lab ? FlaskConical : prescription ? Pill : ClipboardList;
  const medicines = Array.isArray(order.medications) ? order.medications.filter(med => med && typeof med === 'object') : [];
  return <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 transition-shadow hover:shadow-sm dark:border-slate-600 dark:bg-slate-800">
    <div className="flex flex-wrap items-start justify-between gap-3"><div className="flex min-w-0 items-start gap-3"><span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><Icon size={18} /></span><div className="min-w-0"><h4 className="break-words text-sm font-semibold text-slate-900 dark:text-slate-100">{lab ? orderText(order.details || order.name) || 'Laboratory request' : prescription ? 'Prescription' : orderText(order.type) || 'Additional order'}</h4><p className={'mt-1 text-xs ' + muted}>{displayAppointmentDate(order.day)}</p></div></div>
      {request ? <Badge tone={state.tone}>{state.tone === 'green' && <CheckCircle2 size={12} aria-hidden="true" />}{state.label}</Badge> : <Badge tone={/complete|dispensed|filled/i.test(orderText(order.status) || '') ? 'done' : /cancel/i.test(orderText(order.status) || '') ? 'neutral' : 'waiting'}>{capitalize(orderText(order.status)) || 'Status not recorded'}</Badge>}
    </div>
    {prescription && medicines.length > 0 ? <ul className="mt-4 divide-y divide-slate-100 dark:divide-slate-700">{medicines.map((med, index) => <li key={index} className="py-3 first:pt-0 last:pb-0"><p className="break-words text-sm font-semibold text-slate-900 dark:text-slate-100">{orderText(med.name || med.genericName) || 'Medicine name not recorded'}</p><dl className="mt-2 flex flex-wrap gap-2">{[['Dosage', med.dosage], ['How often', med.frequency], ['Duration', med.duration]].map(([label, value]) => <div key={label} className="rounded-lg border border-slate-200 px-2.5 py-1 dark:border-slate-600"><dt className={'text-[10px] font-semibold uppercase tracking-wider ' + muted}>{label}</dt><dd className="break-words text-xs font-semibold text-slate-800 dark:text-slate-100">{orderText(value) || 'Not recorded'}</dd></div>)}</dl>{orderText(med.sig) && <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-relaxed"><span className="font-medium">Instructions: </span>{orderText(med.sig)}</p>}</li>)}</ul>
      : !lab && orderText(order.details) && <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-relaxed">{orderText(order.details)}</p>}
    {request && orderText(order.resultNotes) && <p className={'mt-3 whitespace-pre-wrap break-words text-xs leading-relaxed ' + muted}><span className="font-semibold">Submitted note: </span>{orderText(order.resultNotes)}</p>}
    {request && state.label === 'Submitted for review' && <p className={'mt-3 text-xs ' + muted}>Your file has been submitted. The clinic still needs to review it.</p>}
    {(order.pdfUrl || (request && order.id && !['cancelled', 'canceled'].includes(String(order.status || '').toLowerCase())) || (request && (state.canUpload || order.resultUrl))) && <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-3 dark:border-slate-700">
      {request && order.id && !['cancelled', 'canceled'].includes(String(order.status || '').toLowerCase()) && <button type="button" className={button} disabled={opening} onClick={() => onOpen(`/orders/${encodeURIComponent(order.id)}/lab-request.pdf`)}><FileText size={14} aria-hidden="true" />{imaging ? 'Open imaging request' : 'Open lab request'}</button>}
      {order.pdfUrl && <button type="button" className={button} disabled={opening} onClick={() => onOpen(order.pdfUrl)}><FileText size={14} aria-hidden="true" />Open {prescription ? 'prescription PDF' : 'order document'}</button>}
      {request && order.resultUrl && <button type="button" className={button} disabled={opening} onClick={() => onOpen(order.resultUrl)}><FileText size={14} aria-hidden="true" />View submitted result</button>}
      {request && state.canUpload && <button type="button" className={primary} onClick={() => onUpload(order)}><UploadCloud size={14} aria-hidden="true" />{imaging ? 'Upload imaging result' : 'Upload lab result'}</button>}
    </div>}
  </div>;
}

function LabSummary({ items, onOpen, onUpload, opening }) {
  const [showAll, setShowAll] = useState(false);
  const rows = items.map(order => ({ order, state: labPresentation(order) }));
  const count = label => rows.filter(row => row.state.label === label).length;
  const parts = [['Awaiting upload', 'awaiting upload'], ['Submitted for review', 'submitted'], ['Reviewed by clinic', 'reviewed']].map(([label, text]) => count(label) && count(label) + ' ' + text).filter(Boolean);
  const printable = rows.find(row => row.order.id && row.state.label !== 'Cancelled');
  const shown = showAll ? rows : rows.slice(0, 3);
  return <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-600 dark:bg-slate-800">
    <div className="flex items-start gap-3"><span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><FlaskConical size={18} /></span><div className="min-w-0"><h4 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{rows.length} laboratory tests</h4><p className={'mt-1 text-xs ' + muted}>{parts.join(' · ') || displayAppointmentDate(items[0].day)}</p></div></div>
    <ul className="mt-3 divide-y divide-slate-100 rounded-lg border border-slate-100 dark:divide-slate-700 dark:border-slate-700">{shown.map(({ order, state }, index) => <li key={order.id || index} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5"><span className="min-w-0 flex-1 break-words text-sm font-medium text-slate-800 dark:text-slate-100">{orderText(order.details || order.name) || 'Laboratory test'}</span><span className="flex flex-wrap items-center gap-2"><Badge tone={state.tone}>{state.label}</Badge>{order.resultUrl && <button type="button" className={button} disabled={opening} onClick={() => onOpen(order.resultUrl)}><FileText size={13} aria-hidden="true" />Result</button>}{state.canUpload && <button type="button" className={primary} onClick={() => onUpload(order)} aria-label={'Upload result for ' + (orderText(order.details) || 'test')}><UploadCloud size={13} aria-hidden="true" />Upload</button>}</span></li>)}</ul>
    <div className="mt-3 flex flex-wrap gap-2">{printable && <button type="button" className={button} disabled={opening} onClick={() => onOpen(`/orders/${encodeURIComponent(printable.order.id)}/lab-request.pdf`)}><FileText size={14} aria-hidden="true" />Open lab request</button>}{rows.length > 3 && <button type="button" className={button} aria-expanded={showAll} onClick={() => setShowAll(value => !value)}>{showAll ? 'Show fewer' : 'View all ' + rows.length + ' tests'}</button>}</div>
  </div>;
}
function VisitTile({ day }) {
  const date = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(String(day || '')) ? new Date(day + 'T00:00:00Z') : null;
  const part = options => date.toLocaleDateString('en-US', { ...options, timeZone: 'UTC' });
  return <span aria-hidden="true" className="flex h-14 w-14 shrink-0 flex-col items-center justify-center rounded-2xl bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-200">{date ? <><span className="text-[10px] font-semibold uppercase tracking-wider">{part({ month: 'short' })}</span><span className="text-lg font-bold leading-none tabular-nums">{part({ day: 'numeric' })}</span></> : <CalendarDays size={18} />}</span>;
}
function VisitGroup({ group, expanded, onOpen, onUpload, opening, onVisit }) {
  return <details data-order-group open={expanded} className="group">
    <summary className="flex cursor-pointer list-none items-center gap-4 p-4 transition-colors hover:bg-slate-50/60 sm:p-5 [&::-webkit-details-marker]:hidden dark:hover:bg-slate-700/20"><VisitTile day={group.day} /><span className="min-w-0 flex-1"><span className="flex flex-wrap items-center gap-x-3 gap-y-1"><span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{displayAppointmentDate(group.day)}</span><span className={'inline-flex items-center gap-1.5 text-xs ' + muted}><UserRound size={13} aria-hidden="true" />{group.doctor}</span></span><span className={'mt-1 block text-xs ' + muted}>{group.linked ? 'Orders from this visit' : 'Individual order'}{group.orders.length > 0 && ' · ' + group.orders.length + (group.orders.length === 1 ? ' order' : ' orders')}</span></span><ChevronRight size={18} aria-hidden="true" className="shrink-0 text-slate-400 transition-transform group-open:rotate-90" /></summary>
    <div className="space-y-4 px-4 pb-5 sm:px-5 lg:pl-[5.75rem]">
      {group.visitId && <div className="flex flex-wrap items-center justify-between gap-2"><p className={'text-xs ' + muted}>Assessment, care plan, and measurements are in Visit History.</p><button type="button" className="inline-flex min-h-9 items-center gap-1.5 text-xs font-semibold text-blue-600 hover:underline dark:text-blue-300" onClick={() => onVisit(group.visitId)}>View visit details<ArrowRight size={14} aria-hidden="true" /></button></div>}
      <div className="grid gap-4 lg:grid-cols-2">{['prescriptions', 'labs', 'other'].map(kind => { const items = group.orders.filter(order => order.kind === kind); return items.length > 0 && <section key={kind} aria-label={kind === 'prescriptions' ? 'Prescriptions' : kind === 'labs' ? 'Laboratory requests' : 'Other orders'} className={kind === 'other' ? 'lg:col-span-2' : ''}><h3 className={'mb-2 text-[11px] font-semibold uppercase tracking-wider ' + muted}>{kind === 'prescriptions' ? 'Prescriptions' : kind === 'labs' ? 'Laboratory requests' : 'Other orders'} <span className="ml-1">({items.length})</span></h3><div className="grid gap-3">{kind === 'labs' && items.length > 1 ? <LabSummary items={items} onOpen={onOpen} opening={opening} onUpload={onUpload} /> : items.map((order, i) => <OrderItem key={order.id || i} order={order} onOpen={onOpen} opening={opening} onUpload={onUpload} />)}</div></section>; })}</div>
    </div>
  </details>;
}

function Orders() {
  const { currentUser } = useAuth();
  const uid = currentUser?.uid, navigate = useNavigate();
  const [sources, setSources] = useState({ orders: [], visits: [] });
  const [loaded, setLoaded] = useState({ orders: false, visits: false });
  const [errors, setErrors] = useState([]), [busy, setBusy] = useState(true);
  const [actionError, setActionError] = useState(''), [opening, setOpening] = useState(false);
  const [selectedLab, setSelectedLab] = useState(null);
  const [search, setSearch] = useState(''), [filter, setFilter] = useState('all'), [page, setPage] = useState(0);
  const active = useRef(false), pending = useRef(false), lastRead = useRef(0), generation = useRef(0), uploadOpen = useRef(false), documentOpen = useRef(false);
  const load = useCallback(async () => {
    if (!uid || pending.current || uploadOpen.current) return;
    pending.current = true; setBusy(true);
    const version = generation.current;
    try {
      const results = await Promise.allSettled([FrontendAPI.getOrders(), FrontendAPI.getConsultations(uid)]);
      if (!active.current || version !== generation.current) return;
      const failures = [];
      results.forEach((result, index) => {
        const key = index === 0 ? 'orders' : 'visits';
        if (result.status === 'fulfilled' && Array.isArray(result.value)) {
          setSources(previous => ({ ...previous, [key]: result.value }));
          setLoaded(previous => ({ ...previous, [key]: true }));
        } else failures.push(index === 0 ? 'Orders could not be refreshed.' : 'Visit details could not be refreshed.');
      });
      setErrors(failures); lastRead.current = Date.now();
    } finally { pending.current = false; if (active.current) setBusy(false); }
  }, [uid]);
  useEffect(() => {
    active.current = true; load();
    const refresh = () => { if (!document.hidden && Date.now() - lastRead.current >= 60000) load(); };
    window.addEventListener('focus', refresh); document.addEventListener('visibilitychange', refresh);
    return () => { active.current = false; window.removeEventListener('focus', refresh); document.removeEventListener('visibilitychange', refresh); };
  }, [load]);
  const openDocument = async url => {
    if (documentOpen.current) return;
    documentOpen.current = true; setOpening(true); setActionError('');
    try { await FrontendAPI.viewDocument(url); }
    catch { if (active.current) setActionError('This document could not be opened. Please try again.'); }
    finally { documentOpen.current = false; if (active.current) setOpening(false); }
  };
  const uploadSuccess = updated => {
    generation.current += 1;
    if (!active.current) return;
    setSources(previous => ({ ...previous, orders: previous.orders.map(row => row.id === updated.id ? { ...row, ...updated } : row) }));
  };
  const showUpload = order => { uploadOpen.current = true; setSelectedLab({ ...order, date: displayAppointmentDate(order.day), priority: orderText(order.priority) || 'Not recorded', details: orderText(order.details || order.name), doctorName: groups.find(group => group.orders.some(row => row.id === order.id))?.doctor }); };
  const closeUpload = () => { uploadOpen.current = false; setSelectedLab(null); };
  const groups = patientOrderGroups(sources.orders, sources.visits);
  const allOrders = groups.flatMap(group => group.orders);
  const counts = { prescriptions: allOrders.filter(order => order.kind === 'prescriptions').length, labs: allOrders.filter(order => order.kind === 'labs').length,
    awaiting: allOrders.filter(order => order.kind === 'labs' && labPresentation(order).canUpload).length };
  const needle = search.trim().toLowerCase();
  const matches = groups.filter(group => (!needle || groupSearchText(group).includes(needle)) && (filter === 'all' || group.orders.some(order => filter === 'awaiting' ? order.kind === 'labs' && labPresentation(order).canUpload : order.kind === filter)));
  const currentPage = Math.min(page, Math.max(0, Math.ceil(matches.length / 5) - 1));
  const shown = matches.slice(currentPage * 5, currentPage * 5 + 5), anyLoaded = loaded.orders || loaded.visits;
  return <div className="space-y-6 pb-6 text-slate-900 dark:text-slate-100">
    <header className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end"><div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><ClipboardList size={16} aria-hidden="true" />Your prescriptions &amp; tests</p><h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Doctor&apos;s orders</h1><p className={'mt-2 max-w-xl text-sm leading-relaxed ' + muted}>Find prescribed medicines, test requests, and their attached documents.</p></div><div className="flex flex-wrap gap-2"><button type="button" className={button} onClick={() => navigate('/patient/medications')}><Pill size={15} aria-hidden="true" />My medications</button><button type="button" className={button} disabled={busy || Boolean(selectedLab)} onClick={load}><RefreshCw size={15} aria-hidden="true" className={busy ? 'motion-safe:animate-spin' : ''} />{busy && anyLoaded ? 'Refreshing...' : 'Refresh orders'}</button></div></header>
    {errors.length > 0 && <div role="alert" className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-800 dark:border-slate-800 dark:bg-slate-900/20 dark:text-slate-200"><p className="flex items-center gap-2"><AlertCircle size={17} aria-hidden="true" />{errors.join(' ')}</p><p className="mt-2 text-xs">Some records may be missing or out of date.</p><button type="button" className="mt-3 font-semibold underline" disabled={busy} onClick={load}>Retry loading orders</button></div>}
    {actionError && <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700 dark:border-rose-800 dark:bg-rose-900/20 dark:text-rose-200">{actionError}</p>}
    {busy && !anyLoaded ? <div className={panel}><div role="status" className={'flex items-center justify-center gap-2 p-6 pb-0 text-sm ' + muted}><LoaderCircle size={18} className="motion-safe:animate-spin" aria-hidden="true" />Loading your prescriptions and test requests...</div><LoadingRows /></div> : !anyLoaded ? null : <>
      <section aria-label="Order summary" className="grid grid-cols-2 gap-3 sm:grid-cols-3">{[['prescriptions', 'Prescriptions', Pill, 'Medicine orders from your care team'], ['labs', 'Lab requests', FlaskConical, 'Tests ordered by your doctor'], ['awaiting', 'Awaiting upload', UploadCloud, 'Lab requests without a submitted file']].map(([key, label, Icon, description]) => <button type="button" key={key} aria-pressed={filter === key} onClick={() => { setFilter(filter === key ? 'all' : key); setPage(0); }} className={panel + ' p-4 text-left transition-colors hover:border-blue-300 ' + (key === 'awaiting' ? 'col-span-2 sm:col-span-1 ' : '') + (filter === key ? 'ring-2 ring-blue-500' : '')}><div className="flex items-center justify-between gap-2"><span className={'text-xs font-medium ' + muted}>{label}</span><Icon size={18} className="text-blue-500 dark:text-blue-300" aria-hidden="true" /></div><p className="mt-2 text-2xl font-semibold">{loaded.orders ? counts[key] : '—'}</p><p className={'mt-1 text-xs ' + muted}>{loaded.orders ? description : 'Orders unavailable'}</p></button>)}</section>
      {groups.length === 0 && errors.length === 0 ? <section className={panel + ' p-6 sm:p-8'} aria-label="No orders"><FileText size={28} className="mb-4 text-blue-500" aria-hidden="true" /><h2 className="text-lg font-semibold">No doctor&apos;s orders yet</h2><p className={'mt-2 max-w-lg text-sm leading-relaxed ' + muted}>Your prescriptions and test requests will appear here when your care team issues an order. Clinical notes are available in Visit History.</p><button type="button" className={button + ' mt-5'} onClick={() => navigate('/patient/history')}>View visit history<ArrowRight size={14} aria-hidden="true" /></button></section> : groups.length > 0 && <section className={panel} aria-label="Order records">
        <div className="space-y-4 border-b border-slate-200 p-4 dark:border-slate-700 sm:p-5"><div className="flex items-center justify-between gap-2"><h2 className="text-sm font-semibold">Browse your records</h2><span className={'text-xs ' + muted}>Newest first</span></div><div className="flex flex-col gap-3 sm:flex-row"><label className="relative min-w-0 flex-1"><span className="sr-only">Search orders</span><Search size={16} aria-hidden="true" className="absolute left-3 top-3.5 text-slate-400" /><input type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(0); }} placeholder="Search doctor, medicine, test, or order instructions" className="min-h-11 w-full rounded-xl border border-slate-200 bg-white py-3 pl-10 pr-3 text-xs dark:border-slate-600 dark:bg-slate-900" /></label><label><span className="sr-only">Record type</span><select value={filter} onChange={event => { setFilter(event.target.value); setPage(0); }} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-xs dark:border-slate-600 dark:bg-slate-900 sm:w-48"><option value="all">All records</option><option value="prescriptions">With prescriptions</option><option value="labs">With lab requests</option><option value="awaiting">Awaiting lab upload</option><option value="other">With other orders</option></select></label></div><p className={'text-xs ' + muted}>Filters show matching visits with all their linked documents.</p></div>
        {shown.length === 0 ? <div className="p-8 text-center"><h3 className="text-sm font-semibold">No matching records</h3><p className={'mt-2 text-xs ' + muted}>Try another medicine, doctor, or test name.</p><button type="button" className={button + ' mt-4'} onClick={() => { setSearch(''); setFilter('all'); setPage(0); }}>Clear filters</button></div> : <div className="divide-y divide-slate-200 dark:divide-slate-700">{shown.map((group, index) => <VisitGroup key={group.key + '-' + currentPage + '-' + filter + '-' + needle} group={group} expanded={index === 0} onOpen={openDocument} onUpload={showUpload} opening={opening} onVisit={visitId => navigate('/patient/history', { state: { visitKey: visitId, visitOwner: uid } })} />)}</div>}
        <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-4 py-3 dark:border-slate-700"><p role="status" className={'text-xs ' + muted}>{matches.length ? 'Showing ' + (currentPage * 5 + 1) + '–' + Math.min(currentPage * 5 + 5, matches.length) + ' of ' + matches.length + ' records' : '0 matching records'}</p><div className="flex gap-2"><button type="button" aria-label="Previous order page" disabled={currentPage === 0} className={button} onClick={() => setPage(currentPage - 1)}><ChevronLeft size={15} aria-hidden="true" />Previous</button><button type="button" aria-label="Next order page" disabled={(currentPage + 1) * 5 >= matches.length} className={button} onClick={() => setPage(currentPage + 1)}>Next<ChevronRight size={15} aria-hidden="true" /></button></div></footer>
      </section>}
      <p className={'flex items-start gap-2 text-xs leading-relaxed ' + muted}><FileText size={16} className="shrink-0" aria-hidden="true" />Open each attached document from its order. Uploading a lab file submits it for clinic review.</p>
    </>}
    {selectedLab && <UploadLabModal key={selectedLab.id} isOpen onClose={closeUpload} order={selectedLab} onSuccess={uploadSuccess} />}
  </div>;
}
export default function PatientOrders() {
  const { currentUser } = useAuth();
  return <Orders key={currentUser?.uid} />;
}

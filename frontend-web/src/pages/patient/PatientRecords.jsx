import {reportClientFailure} from '../../services/clientDiagnostics';
import RequestHistory from '../../components/records/RequestHistory';
import { statusLabel } from '../../utils/recordRequests';
import RecordRequestModal from '../../components/records/RecordRequestModal';
import { requestDate } from '../../utils/recordRequests';
import { useState, useEffect, useCallback } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { FileText, FileBadge, Download, Eye, Plus, Send } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import PatientDocuments from '../../components/labs/PatientDocuments';
import StatusPill from '../../components/ui/StatusPill';
import LoadingRows from '../../components/ui/LoadingRows';
import useSteadyHeight from '../../hooks/useSteadyHeight';

const HISTORY_PAGE = 6;
const HISTORY_TABS = [['active', 'In progress'], ['released', 'Released'], ['closed', 'Closed']];
const HISTORY_EMPTY = { active: 'No requests in progress.', released: 'No released documents yet.', closed: 'No declined or cancelled requests.' };
/** In progress until the clinic releases or closes a request. */
const historyGroup = req => req.status === 'Released' ? 'released' : ['Declined', 'Cancelled', 'Rejected'].includes(req.status) ? 'closed' : 'active';

export default function PatientRecords() {
  const { addToast } = useToast();

  const { currentUser } = useAuth();
  const [tab, setTab] = useState(() => (typeof window !== 'undefined' && window.history.state?.usr?.uploadedDocument) ? 'uploads' : 'requests');
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [historyTab, setHistoryTab] = useState('active');
  const [typeFilter, setTypeFilter] = useState('all');
  const [historyPage, setHistoryPage] = useState(0);

  const fetchRequests = useCallback(async () => {
    setLoading(true); setLoadError('');
    try {
      const data = await FrontendAPI.getRequests();
      if (!Array.isArray(data)) throw new Error('Request history returned an unreadable response. Please retry.');
      const myRequests = data;
      setRequests(myRequests);
      // A type that is gone after a successful load goes back to all documents.
      setTypeFilter(type => type === 'all' || myRequests.some(req => req.type === type) ? type : 'all');
    } catch (err) {
      reportClientFailure('PatientRecords',err);
      setLoadError(err.message || 'Request history could not load. Please retry.');
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    if (currentUser) {
      fetchRequests();
    }
  }, [currentUser, fetchRequests]);


  // The list keeps the height of the fullest tab, so switching tabs never moves the page.
  const types = [...new Set(requests.map(req => req.type))];
  const activeType = types.includes(typeFilter) ? typeFilter : 'all';
  const ofType = requests.filter(req => activeType === 'all' || req.type === activeType);
  const counts = Object.fromEntries(HISTORY_TABS.map(([key]) => [key, ofType.filter(req => historyGroup(req) === key).length]));
  // The list reserves room for its fullest tab (one page at most), so switching tabs never moves the page.
  const [steadyRef, steady] = useSteadyHeight({ paused: loading, clear: Boolean(loadError) || !requests.length,
    rows: Math.min(HISTORY_PAGE, Math.max(0, ...Object.values(counts))), rowHeight: 88 });
  const shown = ofType.filter(req => historyGroup(req) === historyTab)
    .sort((a, b) => String(b.date || '').localeCompare(String(a.date || '')));
  // A page that no longer exists after a reload shows the last page instead of nothing.
  const page = Math.min(historyPage, Math.max(0, Math.ceil(shown.length / HISTORY_PAGE) - 1));
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [selectedType, setSelectedType] = useState('');


  // Details Modal State
  const [isDetailsModalOpen, setIsDetailsModalOpen] = useState(false);
  const [viewingRequest, setViewingRequest] = useState(null);

  const openRequestModal = (type) => {
    setSelectedType(type);
    setIsModalOpen(true);
  };

  const openDetailsModal = (req) => {
    setViewingRequest(req);
    setIsDetailsModalOpen(true);
  };

  const handleDownload = (req) => {
    if (req.fileUrl) {
      FrontendAPI.viewDocument(req.fileUrl);
    } else {
      addToast(`No document file was attached to this request.`, 'info');
    }
  };

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div>
        <p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><FileBadge size={16} aria-hidden="true" />Your documents</p>
        <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Records & Certificates</h1>
        <p className="text-slate-500 dark:text-slate-400 mt-1">Request official clinic documents, or share reports with your doctor.</p>
      </div>

      <div role="tablist" aria-label="Records sections" className="inline-flex gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
        {[['requests', 'Requests & certificates'], ['uploads', 'My uploads']].map(([key, label]) => <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)} className={'min-h-10 rounded-lg px-4 text-sm font-semibold transition-colors ' + (tab === key ? 'bg-white text-blue-700 shadow-xs dark:bg-slate-700 dark:text-blue-200' : 'text-slate-600 hover:text-slate-900 dark:text-slate-300')}>{label}</button>)}
      </div>

      <div role="tabpanel" aria-label="My uploads" hidden={tab !== 'uploads'}><PatientDocuments /></div>

      <div role="tabpanel" aria-label="Requests & certificates" hidden={tab !== 'requests'} className="space-y-6">
      <section aria-label="Request clinic documents">
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">Request a clinic document</h2>
        <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-3">
          {[['Medical Certificate', 'Medical Certificate', 'Formal medical excuse or fit-to-work certificate.', FileBadge], ['Lab Report', 'Laboratory Reports', 'A complete copy of your recent clinical panels.', FileText], ['Referral Letter', 'Referral Letters', 'A referral to an external specialist.', Send]].map(([type, title, text, Icon]) =>
            <div key={type} role="button" tabIndex={0} onClick={() => openRequestModal(type)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); openRequestModal(type); } }} className="group flex cursor-pointer items-center gap-4 rounded-2xl border border-slate-200 bg-white p-4 transition-colors hover:border-blue-300 hover:shadow-sm dark:border-slate-700 dark:bg-slate-800 dark:hover:border-blue-700">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><Icon size={20} aria-hidden="true" /></span>
              <span className="min-w-0 flex-1"><h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h3><span className="mt-0.5 block text-xs text-slate-500 dark:text-slate-400">{text}</span></span>
              <Plus size={18} aria-hidden="true" className="shrink-0 text-slate-400 transition-colors group-hover:text-blue-600" />
            </div>)}
        </div>
      </section>

      <section aria-label="Document request history" className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800">
        <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-5 py-4 dark:border-slate-700">
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Document Request History</h2>
          {!loading && !loadError && <label className="text-xs text-slate-500 dark:text-slate-400"><select aria-label="Document type" value={activeType} onChange={event => { setTypeFilter(event.target.value); setHistoryPage(0); }} className="min-h-9 rounded-lg border border-slate-200 bg-white px-2 text-xs text-slate-700 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-200"><option value="all">All documents</option>{types.map(type => <option key={type} value={type}>{type}</option>)}</select></label>}
        </div>
        {!loading && !loadError && requests.length > 0 && <div role="tablist" aria-label="Request status" className="flex gap-1 border-b border-slate-100 px-3 dark:border-slate-700">{HISTORY_TABS.map(([key, label]) => {
          const count = counts[key];
          return <button key={key} type="button" role="tab" aria-selected={historyTab === key} onClick={() => { setHistoryTab(key); setHistoryPage(0); }} className={'-mb-px inline-flex min-h-11 items-center gap-2 border-b-2 px-3 text-sm font-medium ' + (historyTab === key ? 'border-blue-600 text-blue-700 dark:text-blue-300' : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200')}>{label}<span className="rounded-full bg-slate-100 px-1.5 text-xs tabular-nums text-slate-600 dark:bg-slate-700 dark:text-slate-300">{count}</span></button>;
        })}</div>}
        <div ref={steadyRef} style={steady} className="divide-y divide-slate-100 dark:divide-slate-700">
          {loading && <><p className="p-8 pb-0 text-center text-sm text-slate-500">Loading document requests…</p><LoadingRows rows={3} /></>}
          {loadError && <div role="alert" className="p-6 text-sm text-slate-700 dark:text-slate-200"><p>{loadError}</p><button type="button" onClick={fetchRequests} className="mt-3 font-semibold underline">Retry request history</button></div>}
          {!loading && !loadError && requests.length === 0 && (
            <div className="p-8 text-center text-slate-500 dark:text-slate-400">No requests submitted.</div>
          )}
          {!loading && !loadError && requests.length > 0 && !shown.length && <div className="p-8 text-center text-sm text-slate-500 dark:text-slate-400">{HISTORY_EMPTY[historyTab]}</div>}
          {!loading && !loadError && shown.slice(page * HISTORY_PAGE, (page + 1) * HISTORY_PAGE).map((req) => {
            const tone = req.status === 'Released' ? 'done' : ['Declined', 'Rejected'].includes(req.status) ? 'problem' : req.status === 'Cancelled' ? 'neutral' : ['Processing', 'Approved'].includes(req.status) ? 'review' : 'waiting';
            return <div key={req.id} data-row className="flex flex-col justify-between gap-3 px-5 py-4 transition-colors hover:bg-slate-50/60 md:flex-row md:items-center dark:hover:bg-slate-700/20">
              <div className="flex min-w-0 flex-1 items-center gap-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><FileText size={18} aria-hidden="true" /></span>
                <div className="min-w-0 flex-1">
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{req.type}</h3>
                  <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">Submitted: {requestDate(req.date)}{req.dueDate && <> &middot; Target: {requestDate(req.dueDate)}{req.tracking?.overdue ? ' · Overdue' : ''}</>}</p>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2 self-start md:self-center">
                <StatusPill tone={tone}>{statusLabel(req.status)}</StatusPill>
                <button type="button" onClick={() => openDetailsModal(req)} title="View Request Details" className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-700"><Eye size={13} /> View Details</button>
                {req.status === 'Released' && req.fileUrl
                  ? <button type="button" onClick={() => handleDownload(req)} className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-blue-600 px-3 text-xs font-semibold text-white hover:bg-blue-700"><Download size={13} /> Download</button>
                  : <span aria-hidden="true" title="No document to download yet" className="inline-flex min-h-9 cursor-default select-none items-center gap-1.5 rounded-lg bg-slate-100 px-3 text-xs font-semibold text-slate-400 dark:bg-slate-700/50 dark:text-slate-500"><Download size={13} /> Download</span>}
              </div>
            </div>;
          })}
        </div>
        {!loading && !loadError && shown.length > HISTORY_PAGE && <div className="flex items-center justify-between gap-3 border-t border-slate-100 px-5 py-3 text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400">
          <span>{page * HISTORY_PAGE + 1}-{Math.min(shown.length, (page + 1) * HISTORY_PAGE)} of {shown.length}</span>
          <div className="flex gap-2"><button type="button" disabled={page === 0} onClick={() => setHistoryPage(page - 1)} className="min-h-9 rounded-lg border border-slate-200 px-3 font-semibold text-slate-700 disabled:opacity-40 dark:border-slate-600 dark:text-slate-200">Previous</button><button type="button" disabled={(page + 1) * HISTORY_PAGE >= shown.length} onClick={() => setHistoryPage(page + 1)} className="min-h-9 rounded-lg border border-slate-200 px-3 font-semibold text-slate-700 disabled:opacity-40 dark:border-slate-600 dark:text-slate-200">Next</button></div>
        </div>}
      </section>
      </div>

      {isModalOpen && <RecordRequestModal initialType={selectedType} onClose={() => setIsModalOpen(false)} onCreated={() => { setIsModalOpen(false); addToast('Document request submitted.', 'success'); fetchRequests(); }} />}

      {/* Request Details Modal */}
      <Modal isOpen={isDetailsModalOpen} onClose={() => setIsDetailsModalOpen(false)} title={`Request Details: ${viewingRequest?.type}`} width="max-w-md">
        {viewingRequest && (
          <div className="p-6 space-y-4">
            <div className="bg-slate-50 dark:bg-slate-900/50 p-4 rounded-xl border border-slate-100 dark:border-slate-800 space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-xs font-semibold text-slate-400 uppercase">Document</span>
                <span className="text-sm font-bold text-slate-800 dark:text-slate-100">{viewingRequest.type}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-xs font-semibold text-slate-400 uppercase">Submitted Date</span>
                <span className="text-sm text-slate-600 dark:text-slate-300">{requestDate(viewingRequest.date)}</span>
              </div>
              {viewingRequest.status === 'Released' && (
                <div className="flex justify-between items-center">
                  <span className="text-xs font-semibold text-slate-400 uppercase">Released Date</span>
                  <span className="text-sm font-medium text-teal-600 dark:text-teal-400">
                    {requestDate(viewingRequest.releasedAt)}
                  </span>
                </div>
              )}
              <div className="flex justify-between items-center">
                <span className="text-xs font-semibold text-slate-400 uppercase">Status</span>
                <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
                  viewingRequest.status === 'Released' || viewingRequest.status === 'Approved'
                    ? 'bg-green-100 text-green-700 dark:bg-green-950/40 dark:text-green-400'
                    : 'bg-slate-100 text-slate-700 dark:bg-slate-950/40 dark:text-slate-400'
                }`}>
                  {statusLabel(viewingRequest.status)}
                </span>
              </div>
            </div>

            {/* Patient Reason Section */}
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
                Your Reason for Request
              </label>
              <div className="p-3.5 bg-slate-50 dark:bg-slate-900/50 rounded-xl border border-slate-200/70 dark:border-slate-800 text-sm text-slate-700 dark:text-slate-200 italic">
                {viewingRequest.reason ? `"${viewingRequest.reason}"` : 'No specific reason provided.'}
              </div>
            </div>

            {/* Released Document Section */}
            {viewingRequest.status === 'Released' && (
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
                  Released Document
                </label>
                {viewingRequest.fileUrl ? (
                  <div className="p-3.5 bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800/60 rounded-xl flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <FileText size={18} className="text-blue-600 dark:text-blue-400 shrink-0" />
                      <span className="text-xs font-bold text-slate-800 dark:text-slate-100 truncate">
                        {viewingRequest.fileName || `${viewingRequest.type}.pdf`}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDownload(viewingRequest)}
                      className="flex items-center gap-1 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold transition-colors shrink-0"
                    >
                      <Download size={13} /> Download
                    </button>
                  </div>
                ) : (
                  <p className="text-xs text-slate-400 italic">No document file attached yet.</p>
                )}
              </div>
            )}

            <RequestHistory row={viewingRequest} />
            <div className="pt-3 flex justify-end">
              <button
                type="button"
                onClick={() => setIsDetailsModalOpen(false)}
                className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors text-sm"
              >
                Close
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

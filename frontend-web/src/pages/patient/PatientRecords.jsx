import {reportClientFailure} from '../../services/clientDiagnostics';
import RequestHistory from '../../components/records/RequestHistory';
import { statusLabel } from '../../utils/recordRequests';
import RecordRequestModal from '../../components/records/RecordRequestModal';
import { requestDate } from '../../utils/recordRequests';
import { useState, useEffect, useCallback } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { FileText, FileBadge, Download, Clock, Eye } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import PatientDocuments from '../../components/labs/PatientDocuments';

export default function PatientRecords() {
  const { addToast } = useToast();

  const { currentUser } = useAuth();
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const fetchRequests = useCallback(async () => {
    setLoading(true); setLoadError('');
    try {
      const data = await FrontendAPI.getRequests();
      if (!Array.isArray(data)) throw new Error('Request history returned an unreadable response. Please retry.');
      const myRequests = data;
      setRequests(myRequests);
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
        <p className="text-slate-500 dark:text-slate-400 mt-1">Share reports with your doctor, or request official clinic documents.</p>
      </div>

      <PatientDocuments />
      <div><h2 className="text-lg font-semibold">Request clinic documents</h2><p className="mt-1 text-sm text-slate-500">Request a copy or certificate issued by the clinic.</p></div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700/60 hover:border-blue-200 dark:hover:border-blue-800/80 transition-colors cursor-pointer" onClick={() => openRequestModal('Medical Certificate')}>
          <div className="w-12 h-12 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400 rounded-xl flex items-center justify-center mb-4">
            <FileBadge size={24} />
          </div>
          <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-1">Medical Certificate</h3>
          <p className="text-sm text-slate-500 dark:text-slate-400">Request formal medical excuses or fit-to-work certs.</p>
        </div>
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700/60 hover:border-blue-200 dark:hover:border-blue-800/80 transition-colors cursor-pointer" onClick={() => openRequestModal('Lab Report')}>
          <div className="w-12 h-12 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400 rounded-xl flex items-center justify-center mb-4">
            <FileText size={24} />
          </div>
          <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-1">Laboratory Reports</h3>
          <p className="text-sm text-slate-500 dark:text-slate-400">Request complete copies of recent clinical panels.</p>
        </div>
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700/60 hover:border-blue-200 dark:hover:border-blue-800/80 transition-colors cursor-pointer" onClick={() => openRequestModal('Referral Letter')}>
          <div className="w-12 h-12 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400 rounded-xl flex items-center justify-center mb-4">
            <FileText size={24} />
          </div>
          <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-1">Referral Letters</h3>
          <p className="text-sm text-slate-500 dark:text-slate-400">Request outbound referrals to external specialists.</p>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700/60 overflow-hidden">
        <div className="p-6 border-b border-slate-100 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/50">
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Document Request History</h2>
        </div>
        <div className="divide-y divide-slate-100 dark:divide-slate-700">
          {loading && <p className="p-8 text-center text-sm text-slate-500">Loading document requests…</p>}
          {loadError && <div role="alert" className="p-6 text-sm text-amber-800"><p>{loadError}</p><button type="button" onClick={fetchRequests} className="mt-3 font-semibold underline">Retry request history</button></div>}
          {!loading && !loadError && requests.length === 0 && (
            <div className="p-8 text-center text-slate-500 dark:text-slate-400">No requests submitted.</div>
          )}
          {!loading && !loadError && requests.map((req) => (
            <div key={req.id} className="p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex items-start gap-4 flex-1 min-w-0">
                <div className="w-12 h-12 rounded-xl bg-blue-50 dark:bg-blue-950/40 flex items-center justify-center text-blue-600 dark:text-blue-400 shrink-0 mt-0.5">
                  <FileText size={24} />
                </div>
                <div className="space-y-0.5 flex-1 min-w-0">
                  <h3 className="font-bold text-slate-800 dark:text-slate-100">{req.type}</h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Submitted: {requestDate(req.date)}</p>
                  {req.dueDate && <p className="text-xs text-slate-500">Target: {requestDate(req.dueDate)}{req.tracking?.overdue ? ' ? Overdue' : ''}</p>}
                </div>
              </div>

              <div className="flex items-center gap-3 self-start md:self-center shrink-0">
                <span className={`px-3 py-1 rounded-full text-xs font-bold flex items-center gap-1.5 ${
                  req.status === 'Released' || req.status === 'Approved'
                    ? 'bg-green-100 text-green-700 dark:bg-green-950/40 dark:text-green-400' 
                    : req.status === 'Processing'
                    ? 'bg-blue-100 text-blue-700 dark:bg-blue-950/40 dark:text-blue-400'
                    : 'bg-yellow-100 text-yellow-700 dark:bg-yellow-950/40 dark:text-yellow-400'
                }`}>
                  {req.status === 'Released' || req.status === 'Approved' ? <FileBadge size={14} /> : <Clock size={14} />}
                  {statusLabel(req.status)}
                </span>

                <button 
                  type="button"
                  onClick={() => openDetailsModal(req)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-blue-600 dark:text-blue-400 bg-blue-50 dark:bg-blue-950/50 hover:bg-blue-100 dark:hover:bg-blue-900/60 rounded-lg transition-colors border border-blue-200/80 dark:border-blue-800/80"
                  title="View Request Details"
                >
                  <Eye size={13} /> View Details
                </button>

                {req.status === 'Released' && req.fileUrl && (
                  <button 
                    onClick={() => handleDownload(req)} 
                    className="flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors shadow-xs"
                  >
                    <Download size={13} /> Download
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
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
                    : 'bg-yellow-100 text-yellow-700 dark:bg-yellow-950/40 dark:text-yellow-400'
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

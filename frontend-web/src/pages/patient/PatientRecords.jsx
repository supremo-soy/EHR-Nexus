import React, { useState, useEffect } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { FileText, FileBadge, Download, Clock } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';

export default function PatientRecords() {
  const { addToast } = useToast();

  const { currentUser } = useAuth();
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (currentUser) {
      fetchRequests();
    }
  }, [currentUser]);

  const fetchRequests = async () => {
    setLoading(true);
    try {
      const data = await FrontendAPI.getRequests();
      const myRequests = data.filter(req => req.patient === currentUser.email || req.patient === currentUser.displayName);
      setRequests(myRequests);
    } catch (err) {
      console.error(err);
      addToast('Failed to load requests', 'error');
    } finally {
      setLoading(false);
    }
  };

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [selectedType, setSelectedType] = useState('');
  const [reason, setReason] = useState('');

  const openRequestModal = (type) => {
    setSelectedType(type);
    setReason('');
    setIsModalOpen(true);
  };

  const handleRequestSubmit = async (e) => {
    e.preventDefault();
    
    const newRequest = {
      patient: currentUser.displayName || currentUser.email,
      type: selectedType,
      date: new Date().toLocaleDateString('en-US', { month: 'long', day: '2-digit', year: 'numeric' }),
      status: 'Pending Review'
    };

    try {
      await FrontendAPI.createRequest(newRequest);
      setIsModalOpen(false);
      addToast(`Successfully requested ${selectedType}`, 'success');
      fetchRequests();
    } catch (err) {
      addToast('Failed to request document.', 'error');
    }
  };

  const handleDownload = (type) => {
    addToast(`Downloading ${type}...`, 'info');
  };

  const handleDownloadPDF = async () => {
    try {
      const html2pdf = (await import('html2pdf.js')).default;
      const element = document.getElementById('pdf-content-records');
      html2pdf().set({
        margin: 1,
        filename: 'Records.pdf',
        html2canvas: { scale: 2 },
        jsPDF: { format: 'letter', orientation: 'portrait' }
      }).from(element).save();
    } catch (e) {
      console.error("PDF generation error:", e);
      alert("Failed to load PDF generator. Please check your internet connection and try again.");
    }
  };

  return (
    <div id="pdf-content-records" className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Records & Certificates</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Request official documents and track their status.</p>
        </div>
        <button onClick={handleDownloadPDF} className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium text-sm">
          <Download size={16} /> Download PDF
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 hover:border-blue-200 dark:hover:border-blue-800/80 transition-colors cursor-pointer" onClick={() => openRequestModal('Medical Certificate')}>
          <div className="w-12 h-12 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400 rounded-xl flex items-center justify-center mb-4">
            <FileBadge size={24} />
          </div>
          <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-1">Medical Certificate</h3>
          <p className="text-sm text-slate-500 dark:text-slate-400">Request formal medical excuses or fit-to-work certs.</p>
        </div>
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 hover:border-blue-200 dark:hover:border-blue-800/80 transition-colors cursor-pointer" onClick={() => openRequestModal('Lab Report')}>
          <div className="w-12 h-12 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400 rounded-xl flex items-center justify-center mb-4">
            <FileText size={24} />
          </div>
          <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-1">Laboratory Reports</h3>
          <p className="text-sm text-slate-500 dark:text-slate-400">Request complete copies of recent clinical panels.</p>
        </div>
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 hover:border-blue-200 dark:hover:border-blue-800/80 transition-colors cursor-pointer" onClick={() => openRequestModal('Referral Letter')}>
          <div className="w-12 h-12 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400 rounded-xl flex items-center justify-center mb-4">
            <FileText size={24} />
          </div>
          <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-1">Referral Letters</h3>
          <p className="text-sm text-slate-500 dark:text-slate-400">Request outbound referrals to external specialists.</p>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 overflow-hidden">
        <div className="p-6 border-b border-slate-100 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/50">
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Document Request History</h2>
        </div>
        <div className="divide-y divide-slate-100 dark:divide-slate-700">
          {requests.length === 0 && (
            <div className="p-8 text-center text-slate-500 dark:text-slate-400">No requests submitted.</div>
          )}
          {requests.map((req) => (
            <div key={req.id} className="p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="flex items-start gap-4">
                <div className="w-12 h-12 rounded-xl bg-blue-50 dark:bg-blue-950/40 flex items-center justify-center text-blue-600 dark:text-blue-400 flex-shrink-0">
                  <FileText size={24} />
                </div>
                <div>
                  <h3 className="font-bold text-slate-800 dark:text-slate-100">{req.type}</h3>
                  <p className="text-sm text-slate-500 dark:text-slate-400">Submitted: {req.date}</p>
                </div>
              </div>
              <div className="flex flex-col sm:items-end gap-3">
                <span className={`px-3 py-1 rounded-full text-xs font-bold flex items-center gap-1.5 ${
                  req.status === 'Approved' 
                    ? 'bg-green-100 text-green-700 dark:bg-green-950/40 dark:text-green-400' 
                    : 'bg-yellow-100 text-yellow-700 dark:bg-yellow-950/40 dark:text-yellow-400'
                }`}>
                  {req.status === 'Approved' ? <FileBadge size={14} /> : <Clock size={14} />}
                  {req.status}
                </span>
                {req.status === 'Approved' && (
                  <button onClick={() => handleDownload(req.type)} className="flex items-center gap-1 text-sm font-bold text-blue-600 hover:text-blue-700">
                    <Download size={14} /> Download Document
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title={`Request ${selectedType}`} width="max-w-md">
        <form onSubmit={handleRequestSubmit} className="p-6 space-y-4">
          <div>
            <label className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">Reason for Request</label>
            <textarea 
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              rows="4"
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all"
              placeholder="Please explain why you need this document (e.g. school excuse, employer request, personal records)..."
              required
            ></textarea>
          </div>
          <div className="pt-4 flex justify-end gap-3">
            <button type="button" onClick={() => setIsModalOpen(false)} className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 font-bold text-white bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors">
              Submit Request
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

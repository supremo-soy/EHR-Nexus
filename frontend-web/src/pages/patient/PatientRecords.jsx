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
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Records & Certificates</h1>
          <p className="text-slate-500 mt-1">Request official documents and track their status.</p>
        </div>
        <button onClick={handleDownloadPDF} className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium text-sm">
          <Download size={16} /> Download PDF
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100 hover:border-blue-200 transition-colors cursor-pointer" onClick={() => openRequestModal('Medical Certificate')}>
          <div className="w-12 h-12 bg-blue-50 text-blue-600 rounded-xl flex items-center justify-center mb-4">
            <FileBadge size={24} />
          </div>
          <h3 className="font-bold text-slate-800">Medical Certificate</h3>
          <p className="text-sm text-slate-500 mt-1">Request an official certificate for work or school.</p>
        </div>
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100 hover:border-blue-200 transition-colors cursor-pointer" onClick={() => openRequestModal('Medical Record Copy')}>
          <div className="w-12 h-12 bg-blue-50 text-blue-600 rounded-xl flex items-center justify-center mb-4">
            <FileText size={24} />
          </div>
          <h3 className="font-bold text-slate-800">Medical Record Copy</h3>
          <p className="text-sm text-slate-500 mt-1">Request a full copy of your medical history.</p>
        </div>
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100 hover:border-blue-200 transition-colors cursor-pointer" onClick={() => openRequestModal('Consultation Summary')}>
          <div className="w-12 h-12 bg-blue-50 text-blue-600 rounded-xl flex items-center justify-center mb-4">
            <FileText size={24} />
          </div>
          <h3 className="font-bold text-slate-800">Consultation Summary</h3>
          <p className="text-sm text-slate-500 mt-1">Get notes and summaries from specific visits.</p>
        </div>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
        <div className="p-6 border-b border-slate-100 bg-slate-50">
          <h2 className="text-lg font-bold text-slate-800">Recent Requests</h2>
        </div>
        <div className="divide-y divide-slate-100">
          {requests.length === 0 && (
            <div className="p-8 text-center text-slate-500">No recent requests found.</div>
          )}
          {requests.map((req) => (
            <div key={req.id} className="p-4 flex items-center justify-between hover:bg-slate-50 transition-colors">
              <div className="flex items-center gap-4">
                <div className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center text-slate-500">
                  <FileText size={18} />
                </div>
                <div>
                  <p className="font-bold text-slate-800 text-sm">{req.type}</p>
                  <p className="text-xs text-slate-500">Requested on {req.date} • {req.id}</p>
                </div>
              </div>
              <div className="flex items-center gap-4">
                <span className={`px-2.5 py-1 rounded-md text-xs font-bold flex items-center gap-1 ${
                  req.status === 'Released' ? 'bg-green-100 text-green-700' : 'bg-blue-100 text-blue-700'
                }`}>
                  {req.status === 'Released' ? <Download size={12} /> : <Clock size={12} />}
                  {req.status}
                </span>
                {req.status === 'Released' && (
                  <button onClick={() => handleDownload(req.type)} className="text-blue-600 hover:text-blue-800 text-sm font-medium">Download</button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title={`Request ${selectedType}`} width="max-w-md">
        <form onSubmit={handleRequestSubmit} className="p-6 space-y-4">
          <div className="p-4 bg-blue-50 text-blue-800 rounded-lg text-sm font-medium border border-blue-100">
            You are requesting a new {selectedType}. It usually takes 1-2 business days to process this request.
          </div>
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">Reason for Request</label>
            <textarea 
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              rows="3"
              className="w-full px-3 py-2 border border-slate-200 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
              placeholder="e.g. Work requirement, insurance claim..."
              required
            ></textarea>
          </div>
          <div className="pt-4 flex justify-end gap-3">
            <button 
              type="button" 
              onClick={() => setIsModalOpen(false)}
              className="px-4 py-2 font-medium text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
            >
              Cancel
            </button>
            <button 
              type="submit"
              className="px-4 py-2 font-bold text-white bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors"
            >
              Confirm Request
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

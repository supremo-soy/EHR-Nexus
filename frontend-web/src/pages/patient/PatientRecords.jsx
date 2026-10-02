import React, { useState, useEffect, useRef } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { FileText, FileBadge, Download, Clock, Eye, MessageSquare, Upload, X, Image as ImageIcon, Sparkles, AlertTriangle, CheckCircle2, Loader2 } from 'lucide-react';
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
      const myRequests = data.filter(req => 
        req.patient === currentUser.email || 
        req.patient === currentUser.displayName || 
        req.patientId === currentUser.uid ||
        !req.patientId // fallback for legacy requests
      );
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
  const [selectedFile, setSelectedFile] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef(null);

  // Details Modal State
  const [isDetailsModalOpen, setIsDetailsModalOpen] = useState(false);
  const [viewingRequest, setViewingRequest] = useState(null);

  const openRequestModal = (type) => {
    setSelectedType(type);
    setReason('');
    setSelectedFile(null);
    setIsModalOpen(true);
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      const validTypes = ['application/pdf', 'image/png', 'image/jpeg', 'image/jpg', 'image/webp'];
      if (!validTypes.includes(file.type) && !file.name.match(/\.(pdf|png|jpe?g|webp)$/i)) {
        addToast('Please upload a PDF or image file (.png, .jpg, .webp).', 'error');
        return;
      }
      if (file.size > 20 * 1024 * 1024) {
        addToast('File size must be under 20MB.', 'error');
        return;
      }
      setSelectedFile(file);
    }
  };

  const openDetailsModal = (req) => {
    setViewingRequest(req);
    setIsDetailsModalOpen(true);
  };

  const handleRequestSubmit = async (e) => {
    e.preventDefault();
    setIsUploading(true);

    try {
      let uploadedFileUrl = '';
      let uploadedFileName = '';
      let uploadedFileType = '';

      if (selectedFile) {
        addToast(`Uploading "${selectedFile.name}"...`, 'info');
        const uploadRes = await FrontendAPI.uploadFile(selectedFile);
        uploadedFileUrl = uploadRes.url;
        uploadedFileName = uploadRes.filename || selectedFile.name;
        uploadedFileType = selectedFile.type;
      }

      const newRequest = {
        patient: currentUser.displayName || currentUser.email,
        patientId: currentUser.uid,
        type: selectedType,
        reason: reason || (selectedType === 'Lab Report' ? 'Laboratory Report for Doctor Diagnostic Analysis' : ''),
        date: new Date().toLocaleDateString('en-US', { month: 'long', day: '2-digit', year: 'numeric' }),
        status: 'Pending Review',
        fileUrl: uploadedFileUrl,
        fileName: uploadedFileName,
        fileType: uploadedFileType
      };

      await FrontendAPI.createRequest(newRequest);
      setIsModalOpen(false);
      setSelectedFile(null);
      setReason('');
      
      if (selectedType === 'Lab Report' && uploadedFileUrl) {
        addToast('Lab report uploaded & forwarded to doctor for OCR analysis!', 'success');
      } else {
        addToast(`Successfully requested ${selectedType}`, 'success');
      }
      fetchRequests();
    } catch (err) {
      console.error(err);
      addToast(err.message || 'Failed to submit request.', 'error');
    } finally {
      setIsUploading(false);
    }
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
        <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Records & Certificates</h1>
        <p className="text-slate-500 dark:text-slate-400 mt-1">Request official documents and track their status.</p>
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
            <div key={req.id} className="p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex items-start gap-4 flex-1 min-w-0">
                <div className="w-12 h-12 rounded-xl bg-blue-50 dark:bg-blue-950/40 flex items-center justify-center text-blue-600 dark:text-blue-400 shrink-0 mt-0.5">
                  <FileText size={24} />
                </div>
                <div className="space-y-0.5 flex-1 min-w-0">
                  <h3 className="font-bold text-slate-800 dark:text-slate-100">{req.type}</h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Submitted: {req.date}</p>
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
                  {req.status}
                </span>

                <button 
                  type="button"
                  onClick={() => openDetailsModal(req)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-blue-600 dark:text-blue-400 bg-blue-50 dark:bg-blue-950/50 hover:bg-blue-100 dark:hover:bg-blue-900/60 rounded-lg transition-colors border border-blue-200/80 dark:border-blue-800/80"
                  title="View Request Details"
                >
                  <Eye size={13} /> View Details
                </button>

                {(req.status === 'Released' || req.status === 'Approved') && req.fileUrl && (
                  <button 
                    onClick={() => handleDownload(req)} 
                    className="flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors shadow-sm"
                  >
                    <Download size={13} /> Download
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title={`Request ${selectedType}`} width="max-w-md">
        <form onSubmit={handleRequestSubmit} className="p-6 space-y-4">
          {/* Single-file Lab Report Uploader */}
          {selectedType === 'Lab Report' && (
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1.5 flex items-center justify-between">
                <span>Upload Lab Document or Photo</span>
                <span className="text-[11px] font-normal text-slate-400">PDF, PNG, JPG (Single file)</span>
              </label>
              
              <input 
                type="file" 
                ref={fileInputRef} 
                onChange={handleFileChange} 
                accept=".pdf,image/png,image/jpeg,image/jpg,image/webp" 
                className="hidden" 
              />

              {!selectedFile ? (
                <div 
                  onClick={() => fileInputRef.current?.click()}
                  className="border-2 border-dashed border-slate-200 dark:border-slate-700 hover:border-blue-500 dark:hover:border-blue-500 rounded-xl p-4 text-center cursor-pointer transition-all bg-slate-50/50 dark:bg-slate-900/50 hover:bg-blue-50/30 group"
                >
                  <Upload className="mx-auto text-slate-400 group-hover:text-blue-500 mb-1.5 transition-colors" size={24} />
                  <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Click to attach your lab result document or photo
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">
                    Will be forwarded to doctor's diagnostic queue for smart OCR parsing
                  </p>
                </div>
              ) : (
                <div className="flex items-center justify-between p-3 bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800 rounded-xl">
                  <div className="flex items-center gap-2.5 min-w-0">
                    {selectedFile.type.startsWith('image/') ? (
                      <ImageIcon className="text-blue-600 dark:text-blue-400 shrink-0" size={20} />
                    ) : (
                      <FileText className="text-blue-600 dark:text-blue-400 shrink-0" size={20} />
                    )}
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-slate-800 dark:text-slate-100 truncate">
                        {selectedFile.name}
                      </p>
                      <p className="text-[10px] text-slate-400">
                        {(selectedFile.size / 1024).toFixed(1)} KB • Attached for Doctor
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedFile(null)}
                    className="p-1 hover:bg-blue-200/50 dark:hover:bg-blue-900/50 rounded-lg text-slate-500 dark:text-slate-400 hover:text-rose-500 transition-colors"
                    title="Remove attachment"
                  >
                    <X size={16} />
                  </button>
                </div>
              )}
            </div>
          )}

          <div>
            <label className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">Reason for Request</label>
            <textarea 
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              rows="3"
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all text-sm"
              placeholder="Please explain why you need this document (e.g. school excuse, employer request, personal records)..."
              required={selectedType !== 'Lab Report'}
            ></textarea>
          </div>

          <div className="pt-3 flex justify-end gap-3">
            <button type="button" onClick={() => setIsModalOpen(false)} className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors text-sm">
              Cancel
            </button>
            <button 
              type="submit" 
              disabled={isUploading}
              className="px-4 py-2 font-bold text-white bg-blue-600 hover:bg-blue-700 disabled:opacity-50 rounded-lg transition-colors text-sm flex items-center gap-2"
            >
              {isUploading && <Loader2 size={14} className="animate-spin" />}
              {isUploading ? 'Uploading & Submitting...' : 'Submit Request'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Request Details Modal */}
      <Modal isOpen={isDetailsModalOpen} onClose={() => setIsDetailsModalOpen(false)} title={`Request Details: ${viewingRequest?.type}`} width="max-w-lg">
        {viewingRequest && (
          <div className="p-6 space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="bg-slate-50 dark:bg-slate-900/50 p-4 rounded-xl border border-slate-100 dark:border-slate-800 space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-xs font-semibold text-slate-400 uppercase">Document</span>
                <span className="text-sm font-bold text-slate-800 dark:text-slate-100">{viewingRequest.type}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-xs font-semibold text-slate-400 uppercase">Submitted Date</span>
                <span className="text-sm text-slate-600 dark:text-slate-300">{viewingRequest.date}</span>
              </div>
              {(viewingRequest.status === 'Released' || viewingRequest.status === 'Approved') && (
                <div className="flex justify-between items-center">
                  <span className="text-xs font-semibold text-slate-400 uppercase">Released Date</span>
                  <span className="text-sm font-medium text-teal-600 dark:text-teal-400">
                    {viewingRequest.releasedAt || viewingRequest.date}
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
                  {viewingRequest.status}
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

            {/* Released or Uploaded Document Section */}
            {viewingRequest.fileUrl && (
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
                  Attached Document
                </label>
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
                    <Download size={13} /> View / Download
                  </button>
                </div>
              </div>
            )}

            {/* AI Extracted Biomarkers Section (When Approved) */}
            {viewingRequest.biomarkers && viewingRequest.biomarkers.length > 0 && (
              <div className="space-y-2">
                <div className="flex justify-between items-center">
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Clinical Biomarkers ({viewingRequest.biomarkers.length})
                  </label>
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-400 font-bold">
                    Doctor Approved
                  </span>
                </div>
                <div className="max-h-[160px] overflow-y-auto border border-slate-200 dark:border-slate-800 rounded-xl shadow-2xs">
                  <table className="w-full text-xs">
                    <thead className="bg-slate-100 dark:bg-slate-900 sticky top-0 border-b border-slate-200 dark:border-slate-800">
                      <tr>
                        <th className="p-2 text-left font-bold text-slate-600 dark:text-slate-300">Biomarker</th>
                        <th className="p-2 text-left font-bold text-slate-600 dark:text-slate-300">Result</th>
                        <th className="p-2 text-left font-bold text-slate-600 dark:text-slate-300">Reference</th>
                        <th className="p-2 text-right font-bold text-slate-600 dark:text-slate-300">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {viewingRequest.biomarkers.map((b, idx) => (
                        <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                          <td className="p-2 font-medium text-slate-800 dark:text-slate-200">{b.name}</td>
                          <td className="p-2 font-bold text-slate-900 dark:text-white">{b.value}</td>
                          <td className="p-2 text-slate-400 text-[11px]">{b.referenceRange || b.ref}</td>
                          <td className="p-2 text-right">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                              b.status === 'High' ? 'bg-rose-100 text-rose-700 dark:bg-rose-900/30 dark:text-rose-300' :
                              b.status === 'Low' ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300' :
                              'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300'
                            }`}>
                              {b.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* AI Clinical Engine Impression Section (When Approved) */}
            {viewingRequest.impression && (
              <div className="p-3.5 bg-primary/5 dark:bg-primary/10 border border-primary/20 rounded-xl space-y-1.5">
                <div className="flex items-center gap-1.5 text-xs font-bold text-primary">
                  <Sparkles size={14} /> AI Clinical Engine Impression
                </div>
                <p className="text-xs text-slate-700 dark:text-slate-200 leading-relaxed whitespace-pre-line max-h-[140px] overflow-y-auto pr-1">
                  {viewingRequest.impression}
                </p>
              </div>
            )}

            <div className="pt-2 flex justify-end">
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

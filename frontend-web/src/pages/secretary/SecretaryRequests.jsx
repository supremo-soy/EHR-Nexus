import { useState, useEffect, useRef, useCallback } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { Search, FileText, CheckCircle, Clock, UploadCloud, X, File, Loader2, Download, Eye } from 'lucide-react';
import { FrontendAPI } from '../../services/api';

export default function SecretaryRequests() {
  const { addToast } = useToast();

  const [requests, setRequests] = useState([]);
  const [, setLoading] = useState(true);

  const fetchRequests = useCallback(async () => {
    setLoading(true);
    try {
      const data = await FrontendAPI.getRequests();
      setRequests(data);
    } catch (err) {
      console.error(err);
      addToast('Failed to load requests', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);
  useEffect(() => {
    fetchRequests();
  }, [fetchRequests]);


  const [isModalOpen, setIsModalOpen] = useState(false);
  const [activeRequest, setActiveRequest] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef(null);

  // View Details Modal State
  const [isDetailsModalOpen, setIsDetailsModalOpen] = useState(false);
  const [viewingRequest, setViewingRequest] = useState(null);

  const openProcessModal = (req) => {
    setActiveRequest(req);
    setSelectedFile(null);
    setIsModalOpen(true);
  };

  const openDetailsModal = (req) => {
    setViewingRequest(req);
    setIsDetailsModalOpen(true);
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) {
      addToast('File exceeds 10MB limit. Please choose a smaller file.', 'error');
      return;
    }
    setSelectedFile(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) {
      addToast('File exceeds 10MB limit. Please choose a smaller file.', 'error');
      return;
    }
    setSelectedFile(file);
  };

  const handleProcessSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      addToast('Please attach the required document before releasing.', 'error');
      return;
    }

    setIsUploading(true);
    try {
      // 1. Upload the physical document file to the backend
      const uploadRes = await FrontendAPI.uploadFile(selectedFile);
      
      // 2. Update request status with the uploaded file URL and release date
      await FrontendAPI.updateRequest(activeRequest.id, { 
        status: 'Released',
        fileUrl: uploadRes.url,
        fileName: selectedFile.name,
        releasedAt: new Date().toLocaleDateString('en-US', { month: 'long', day: '2-digit', year: 'numeric' })
      });

      addToast(`Request ${activeRequest.id} marked as Released and document attached.`, 'success');
      setIsModalOpen(false);
      setSelectedFile(null);
      fetchRequests();
    } catch (err) {
      console.error('Process request error:', err);
      addToast(err.message || 'Failed to process and release document.', 'error');
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Record Requests</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Process patient requests for certificates and records.</p>
        </div>
        <div className="relative w-64">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
          <input type="text" placeholder="Search requests..." className="w-full pl-9 pr-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/10 text-sm" />
        </div>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 overflow-hidden">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-100 dark:border-slate-700/60 text-sm text-slate-500 dark:text-slate-400">
              <th className="p-4 font-medium">Request ID</th>
              <th className="p-4 font-medium">Patient</th>
              <th className="p-4 font-medium">Document Type</th>
              <th className="p-4 font-medium">Date Requested</th>
              <th className="p-4 font-medium">Status</th>
              <th className="p-4 font-medium text-center">Details</th>
              <th className="p-4 font-medium text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {requests.map((req) => (
              <tr key={req.id} className="hover:bg-slate-50/50 transition-colors">
                <td className="p-4 text-sm font-medium text-slate-800 dark:text-slate-100">{req.id}</td>
                <td className="p-4 text-sm text-slate-600 dark:text-slate-300 font-bold">{req.patient}</td>
                <td className="p-4">
                  <div className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
                    <FileText size={16} className="text-slate-400" />
                    {req.type}
                  </div>
                </td>
                <td className="p-4 text-sm text-slate-500 dark:text-slate-400">{req.date}</td>
                <td className="p-4">
                  <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-bold ${
                    req.status === 'Released' ? 'bg-green-100 text-green-700 dark:bg-green-950/40 dark:text-green-400' :
                    req.status === 'Processing' ? 'bg-blue-100 text-blue-700 dark:bg-blue-950/40 dark:text-blue-400' :
                    'bg-yellow-100 text-yellow-700 dark:bg-yellow-950/40 dark:text-yellow-400'
                  }`}>
                    {req.status === 'Released' ? <CheckCircle size={12} /> : <Clock size={12} />}
                    {req.status}
                  </span>
                </td>
                <td className="p-4 text-center">
                  <button
                    type="button"
                    onClick={() => openDetailsModal(req)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-teal-700 dark:text-teal-300 bg-teal-50 dark:bg-teal-950/50 hover:bg-teal-100 dark:hover:bg-teal-900/60 rounded-lg transition-colors border border-teal-200/80 dark:border-teal-800/80 shadow-2xs"
                    title="View Request Details"
                  >
                    <Eye size={13} /> View Details
                  </button>
                </td>
                <td className="p-4 text-right">
                  <div className="flex items-center justify-end gap-2">
                    {req.status !== 'Released' ? (
                      <button 
                        onClick={() => openProcessModal(req)}
                        className="px-3 py-1.5 bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold rounded-lg transition-colors shadow-sm"
                      >
                        Process & Release
                      </button>
                    ) : (
                      <>
                        {req.fileUrl ? (
                          <button
                            type="button"
                            onClick={() => FrontendAPI.viewDocument(req.fileUrl)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-teal-50 dark:bg-teal-950/40 hover:bg-teal-100 dark:hover:bg-teal-900/60 text-teal-700 dark:text-teal-300 text-xs font-bold rounded-lg transition-colors border border-teal-200 dark:border-teal-800"
                            title="Download Attached Document"
                          >
                            <Download size={13} /> Download
                          </button>
                        ) : (
                          <span className="px-2 py-1 text-slate-400 text-xs font-medium">Completed</span>
                        )}
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title={`Process Request: ${activeRequest?.id}`} width="max-w-md">
        {activeRequest && (
          <form onSubmit={handleProcessSubmit} className="p-6 space-y-4">
            <div className="bg-slate-50 dark:bg-slate-800/50 p-4 rounded-xl border border-slate-100 dark:border-slate-700/60 mb-4 space-y-2.5">
              <div className="grid grid-cols-2 gap-2 text-sm">
                <p className="text-slate-500 dark:text-slate-400">Patient: <span className="font-bold text-slate-800 dark:text-slate-100">{activeRequest.patient}</span></p>
                <p className="text-slate-500 dark:text-slate-400">Requested: <span className="font-bold text-slate-800 dark:text-slate-100">{activeRequest.type}</span></p>
              </div>
              {activeRequest.reason ? (
                <div className="pt-2 border-t border-slate-200/60 dark:border-slate-700/60">
                  <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wider">Reason for Request:</span>
                  <p className="text-xs text-slate-700 dark:text-slate-200 mt-1 italic bg-white dark:bg-slate-900/60 p-2.5 rounded-lg border border-slate-200/50 dark:border-slate-700/50">
                    "{activeRequest.reason}"
                  </p>
                </div>
              ) : (
                <div className="pt-1 border-t border-slate-200/60 dark:border-slate-700/60">
                  <p className="text-xs text-slate-400 italic">No specific reason provided by patient.</p>
                </div>
              )}
            </div>
            
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-2">Upload Document for Patient</label>
              
              <input 
                type="file" 
                ref={fileInputRef} 
                onChange={handleFileChange} 
                accept=".pdf,.png,.jpg,.jpeg,.doc,.docx" 
                className="hidden" 
              />

              {selectedFile ? (
                <div className="p-4 bg-teal-50/70 dark:bg-teal-950/30 border-2 border-teal-500/50 rounded-xl flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-10 h-10 rounded-lg bg-teal-100 dark:bg-teal-900/50 text-teal-700 dark:text-teal-300 flex items-center justify-center shrink-0">
                      <File size={20} />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-bold text-slate-800 dark:text-slate-100 truncate">{selectedFile.name}</p>
                      <p className="text-xs text-slate-500 dark:text-slate-400">
                        {(selectedFile.size / 1024 / 1024).toFixed(2)} MB • Ready to release
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFile(null);
                      if (fileInputRef.current) fileInputRef.current.value = '';
                    }}
                    className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/30 rounded-lg transition-colors shrink-0"
                    title="Remove file"
                  >
                    <X size={18} />
                  </button>
                </div>
              ) : (
                <div 
                  className="border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-xl p-8 text-center cursor-pointer transition-colors hover:border-teal-500 hover:bg-slate-50 dark:hover:bg-slate-800/50"
                  onClick={() => fileInputRef.current?.click()}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={handleDrop}
                >
                  <UploadCloud size={36} className="mx-auto mb-3 text-slate-400" />
                  <p className="text-sm font-bold text-slate-700 dark:text-slate-200">Click to attach document or drag and drop</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">PDF, JPG, PNG, DOCX up to 10MB</p>
                </div>
              )}
            </div>

            <div className="pt-4 flex justify-end gap-3">
              <button 
                type="button" 
                onClick={() => {
                  setIsModalOpen(false);
                  setSelectedFile(null);
                }}
                disabled={isUploading}
                className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors disabled:opacity-50"
              >
                Cancel
              </button>
              <button 
                type="submit"
                disabled={!selectedFile || isUploading}
                className="flex items-center gap-2 px-5 py-2 font-bold text-white bg-teal-600 hover:bg-teal-700 disabled:bg-slate-300 dark:disabled:bg-slate-700 disabled:cursor-not-allowed rounded-lg transition-colors shadow-sm"
              >
                {isUploading ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    Releasing & Uploading...
                  </>
                ) : (
                  'Release to Patient'
                )}
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Request Details Modal */}
      <Modal isOpen={isDetailsModalOpen} onClose={() => setIsDetailsModalOpen(false)} title={`Request Details: ${viewingRequest?.id}`} width="max-w-lg">
        {viewingRequest && (
          <div className="p-6 space-y-5">
            <div className="grid grid-cols-2 gap-4 bg-slate-50 dark:bg-slate-800/50 p-4 rounded-xl border border-slate-100 dark:border-slate-700/60">
              <div>
                <span className="text-xs text-slate-400 uppercase font-semibold">Patient</span>
                <p className="text-sm font-bold text-slate-800 dark:text-slate-100">{viewingRequest.patient}</p>
              </div>
              <div>
                <span className="text-xs text-slate-400 uppercase font-semibold">Document Type</span>
                <p className="text-sm font-bold text-slate-800 dark:text-slate-100">{viewingRequest.type}</p>
              </div>
              <div>
                <span className="text-xs text-slate-400 uppercase font-semibold">Date Requested</span>
                <p className="text-sm text-slate-600 dark:text-slate-300">{viewingRequest.date}</p>
              </div>
              <div>
                <span className="text-xs text-slate-400 uppercase font-semibold">Status</span>
                <div className="mt-0.5">
                  <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold ${
                    viewingRequest.status === 'Released' ? 'bg-green-100 text-green-700 dark:bg-green-950/40 dark:text-green-400' :
                    viewingRequest.status === 'Processing' ? 'bg-blue-100 text-blue-700 dark:bg-blue-950/40 dark:text-blue-400' :
                    'bg-yellow-100 text-yellow-700 dark:bg-yellow-950/40 dark:text-yellow-400'
                  }`}>
                    {viewingRequest.status}
                  </span>
                </div>
              </div>
              <div className="col-span-2 pt-2 border-t border-slate-200/60 dark:border-slate-700/60">
                <span className="text-xs text-slate-400 uppercase font-semibold">Reason for Request</span>
                {viewingRequest.reason ? (
                  <p className="text-xs text-slate-700 dark:text-slate-200 mt-1 italic bg-white dark:bg-slate-900/60 p-2.5 rounded-lg border border-slate-200/50 dark:border-slate-700/50">
                    "{viewingRequest.reason}"
                  </p>
                ) : (
                  <p className="text-xs text-slate-400 italic mt-0.5">No specific reason provided by patient.</p>
                )}
              </div>
            </div>

            {/* Attached Document Section */}
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">Attached Document</h4>
              {viewingRequest.fileUrl ? (
                <div className="p-4 bg-teal-50/60 dark:bg-teal-950/30 border border-teal-200 dark:border-teal-800/50 rounded-xl flex items-center justify-between gap-4">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-10 h-10 rounded-lg bg-teal-100 dark:bg-teal-900/50 text-teal-700 dark:text-teal-300 flex items-center justify-center shrink-0">
                      <FileText size={20} />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-bold text-slate-800 dark:text-slate-100 truncate">
                        {viewingRequest.fileName || 'Attached Document'}
                      </p>
                      <p className="text-xs text-teal-600 dark:text-teal-400">
                        Released on {viewingRequest.releasedAt || viewingRequest.date}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => FrontendAPI.viewDocument(viewingRequest.fileUrl)}
                    className="flex items-center gap-1.5 px-4 py-2 bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold rounded-lg transition-colors shadow-sm shrink-0"
                  >
                    <Download size={14} /> Download / View
                  </button>
                </div>
              ) : (
                <div className="p-6 text-center text-slate-400 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-dashed border-slate-200 dark:border-slate-700 text-sm">
                  No document file has been attached yet.
                </div>
              )}
            </div>

            <div className="pt-3 flex justify-end">
              <button
                type="button"
                onClick={() => setIsDetailsModalOpen(false)}
                className="px-5 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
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

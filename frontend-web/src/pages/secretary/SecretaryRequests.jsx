import React, { useState, useEffect } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { FileCheck, Search, FileText, CheckCircle, Clock, UploadCloud } from 'lucide-react';
import { FrontendAPI } from '../../services/api';

export default function SecretaryRequests() {
  const { addToast } = useToast();

  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchRequests();
  }, []);

  const fetchRequests = async () => {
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
  };

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [activeRequest, setActiveRequest] = useState(null);
  const [fileAttached, setFileAttached] = useState(false);

  const openProcessModal = (req) => {
    setActiveRequest(req);
    setFileAttached(false);
    setIsModalOpen(true);
  };

  const handleProcessSubmit = async (e) => {
    e.preventDefault();
    if (!fileAttached) {
      addToast('Please attach the required document before releasing.', 'error');
      return;
    }

    try {
      await FrontendAPI.updateRequest(activeRequest.id, { status: 'Released' });
      addToast(`Request ${activeRequest.id} marked as Released and sent to patient.`, 'success');
      setIsModalOpen(false);
      fetchRequests();
    } catch (err) {
      addToast('Failed to process request.', 'error');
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
                    req.status === 'Released' ? 'bg-green-100 text-green-700' :
                    req.status === 'Processing' ? 'bg-blue-100 text-blue-700' :
                    'bg-yellow-100 text-yellow-700'
                  }`}>
                    {req.status === 'Released' ? <CheckCircle size={12} /> : <Clock size={12} />}
                    {req.status}
                  </span>
                </td>
                <td className="p-4 text-right">
                  {req.status !== 'Released' ? (
                    <button 
                      onClick={() => openProcessModal(req)}
                      className="px-3 py-1.5 bg-teal-50 text-teal-700 text-xs font-bold rounded hover:bg-teal-100 transition-colors"
                    >
                      Process & Release
                    </button>
                  ) : (
                    <button className="px-3 py-1.5 text-slate-400 text-xs font-medium cursor-not-allowed">
                      Completed
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title={`Process Request: ${activeRequest?.id}`} width="max-w-md">
        {activeRequest && (
          <form onSubmit={handleProcessSubmit} className="p-6 space-y-4">
            <div className="bg-slate-50 dark:bg-slate-800/50 p-4 rounded-xl border border-slate-100 dark:border-slate-700/60 mb-4">
              <p className="text-sm text-slate-500 dark:text-slate-400">Patient: <span className="font-bold text-slate-800 dark:text-slate-100">{activeRequest.patient}</span></p>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">Requested: <span className="font-bold text-slate-800 dark:text-slate-100">{activeRequest.type}</span></p>
            </div>
            
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-2">Upload Document for Patient</label>
              <div 
                className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
                  fileAttached ? 'border-teal-500 bg-teal-50 text-teal-700' : 'border-slate-200 dark:border-slate-700 hover:border-teal-400 hover:bg-slate-50 dark:bg-slate-800/50'
                }`}
                onClick={() => setFileAttached(!fileAttached)}
              >
                <UploadCloud size={32} className={`mx-auto mb-3 ${fileAttached ? 'text-teal-600' : 'text-slate-400'}`} />
                {fileAttached ? (
                  <p className="text-sm font-bold">Document attached successfully. Click to remove.</p>
                ) : (
                  <div>
                    <p className="text-sm font-medium text-slate-700 dark:text-slate-200">Click to attach document</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">PDF, JPG, PNG up to 10MB</p>
                  </div>
                )}
              </div>
            </div>

            <div className="pt-4 flex justify-end gap-3">
              <button 
                type="button" 
                onClick={() => setIsModalOpen(false)}
                className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 rounded-lg transition-colors"
              >
                Cancel
              </button>
              <button 
                type="submit"
                className="px-4 py-2 font-bold text-white bg-teal-600 hover:bg-teal-700 rounded-lg transition-colors"
              >
                Release to Patient
              </button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

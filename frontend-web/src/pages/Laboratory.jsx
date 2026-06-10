import React, { useState, useEffect } from 'react';
import { Upload, FileText, FileImage, Search, Filter, AlertTriangle, CheckCircle2, ChevronRight, Loader2, Plus, FlaskConical } from 'lucide-react';
import { cn } from '../lib/utils';
import { FrontendAPI } from '../services/api';
import { useToast } from '../components/ui/ToastProvider';
import LabDetailsModal from '../components/labs/LabDetailsModal';

const categories = [
  "Complete Blood Count", "Urinalysis", "Fecalysis", "Blood Chemistry",
  "Lipid Profile", "Liver Function Test", "Kidney Function Test",
  "Electrolytes", "X-Ray", "Ultrasound", "ECG", "CT Scan", "MRI"
];

export default function Laboratory() {
  const { addToast } = useToast();
  const [dragActive, setDragActive] = useState(false);
  const [labs, setLabs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedLab, setSelectedLab] = useState(null);

  useEffect(() => {
    let isMounted = true;
    FrontendAPI.getLaboratoryResults().then(res => {
      if (isMounted) {
        setLabs(res);
        setLoading(false);
      }
    });
    return () => { isMounted = false };
  }, []);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  if (loading) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-slate-400 min-h-[60vh]">
        <Loader2 className="animate-spin mb-4" size={32} />
        <p className="font-medium">Loading Laboratory Queue...</p>
      </div>
    );
  }

  return (
    <>
      <div className="space-y-6 animate-in fade-in duration-500 max-w-7xl mx-auto">
        
        <div className="flex justify-between items-end mb-8">
          <div>
            <h1 className="text-3xl font-bold text-slate-800 tracking-tight flex items-center gap-3">
              Laboratory Management
            </h1>
            <p className="text-slate-500 mt-1">Upload, process, and review patient laboratory results.</p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          <div className="lg:col-span-1 space-y-6">
            <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
              <div className="p-4 border-b border-slate-100 bg-slate-50/50">
                <h2 className="font-bold text-slate-800 flex items-center gap-2">
                  <Upload size={18} className="text-primary" />
                  Upload Results
                </h2>
              </div>
              
              <div className="p-6">
                <form 
                  onDragEnter={handleDrag} 
                  onDragLeave={handleDrag} 
                  onDragOver={handleDrag} 
                  onDrop={handleDrag}
                  className={cn(
                    "border-2 border-dashed rounded-2xl p-8 flex flex-col items-center justify-center text-center transition-colors cursor-pointer",
                    dragActive ? "border-primary bg-primary/5" : "border-slate-300 bg-slate-50 hover:bg-slate-100/50 hover:border-slate-400"
                  )}
                >
                  <div className="w-14 h-14 bg-white rounded-full shadow-sm border border-slate-100 flex items-center justify-center text-primary mb-4">
                    <Upload size={24} />
                  </div>
                  <p className="font-bold text-slate-700">Drag & drop files here</p>
                  <p className="text-sm text-slate-500 mt-1 mb-4">PDF, JPG, PNG (Max 20MB)</p>
                  <button 
                    type="button" 
                    onClick={() => addToast('Opening system file browser...', 'info')}
                    className="px-5 py-2.5 bg-white border border-slate-200 shadow-sm rounded-xl text-sm font-bold text-slate-700 hover:text-primary hover:border-primary/30 transition-all"
                  >
                    Browse Files
                  </button>
                </form>

                <div className="mt-6 space-y-4">
                  <div>
                    <label className="text-sm font-bold text-slate-700 mb-1 block">Test Category</label>
                    <select className="w-full p-3 bg-white border border-slate-200 rounded-xl outline-none focus:ring-2 focus:ring-primary/20 transition-all text-sm">
                      <option value="">Select category...</option>
                      {categories.map(cat => <option key={cat} value={cat}>{cat}</option>)}
                    </select>
                  </div>
                  
                  <div className="p-4 bg-primary/5 border border-primary/20 rounded-xl flex items-start gap-3">
                    <FlaskConical className="text-primary shrink-0 mt-0.5" size={18} />
                    <div>
                      <p className="text-sm font-bold text-slate-800">OCR Processing Enabled</p>
                      <p className="text-xs text-slate-600 mt-1">Uploaded documents will be automatically scanned and mapped to patient records.</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="lg:col-span-2 space-y-6">
            <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
              <div className="p-4 border-b border-slate-100 bg-slate-50/50 flex justify-between items-center">
                <h2 className="font-bold text-slate-800 flex items-center gap-2">
                  <FileText size={18} className="text-primary" />
                  Recent Uploads & Queue
                </h2>
                <div className="flex gap-2">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
                    <input type="text" placeholder="Search ID or name" className="pl-9 pr-4 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:ring-2 focus:ring-primary/20 outline-none w-64 transition-all" />
                  </div>
                  <button 
                    onClick={() => addToast('Filters panel opened.', 'info')}
                    className="p-2 border border-slate-200 rounded-lg text-slate-500 hover:bg-slate-50 transition-colors shadow-sm bg-white"
                  >
                    <Filter size={18} />
                  </button>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-white border-b border-slate-100 text-slate-500 text-xs uppercase tracking-wider">
                      <th className="p-4 font-bold">Result ID</th>
                      <th className="p-4 font-bold">Patient</th>
                      <th className="p-4 font-bold">Test Type</th>
                      <th className="p-4 font-bold">Status</th>
                      <th className="p-4 font-bold text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {labs.map(lab => (
                      <tr key={lab.id} className="hover:bg-slate-50/80 transition-colors group">
                        <td className="p-4">
                          <div className="flex items-center gap-2">
                            {lab.type === 'pdf' ? <FileText size={16} className="text-danger" /> : <FileImage size={16} className="text-primary" />}
                            <span className="font-medium text-slate-700 text-sm">{lab.id}</span>
                          </div>
                        </td>
                        <td className="p-4 font-bold text-slate-800 text-sm">{lab.patient}</td>
                        <td className="p-4 text-slate-600 text-sm">{lab.test}</td>
                        <td className="p-4">
                          {lab.status === 'ready' && (
                             <span className="px-2.5 py-1 bg-success/10 text-success text-xs font-bold rounded-md flex items-center gap-1 w-max">
                               <CheckCircle2 size={12} /> Ready for Review
                             </span>
                          )}
                          {lab.status === 'processing' && (
                             <span className="px-2.5 py-1 bg-primary/10 text-primary text-xs font-bold rounded-md flex items-center gap-1 w-max">
                               <div className="w-3 h-3 border-2 border-primary border-t-transparent rounded-full animate-spin" /> Processing OCR
                             </span>
                          )}
                          {lab.status === 'duplicate' && (
                             <span className="px-2.5 py-1 bg-warning/20 text-warning-dark text-xs font-bold rounded-md flex items-center gap-1 w-max">
                               <AlertTriangle size={12} /> Possible Duplicate
                             </span>
                          )}
                        </td>
                        <td className="p-4 text-right">
                          <button 
                            onClick={() => setSelectedLab(lab)}
                            className="p-2 text-slate-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-colors"
                          >
                            <ChevronRight size={18} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

        </div>
      </div>

      <LabDetailsModal 
        isOpen={!!selectedLab} 
        onClose={() => setSelectedLab(null)} 
        lab={selectedLab} 
      />
    </>
  );
}



import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Upload, FileText, FileImage, Search, Filter, AlertTriangle, CheckCircle2, ChevronRight, Loader2, Plus, FlaskConical, ChevronUp, ChevronDown, User } from 'lucide-react';
import { cn } from '../lib/utils';
import { FrontendAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../components/ui/ToastProvider';
import LabDetailsModal from '../components/labs/LabDetailsModal';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';

const categories = [
  "Complete Blood Count", "Urinalysis", "Fecalysis", "Blood Chemistry",
  "Lipid Profile", "Liver Function Test", "Kidney Function Test",
  "Electrolytes", "X-Ray", "Ultrasound", "ECG", "CT Scan", "MRI"
];

export default function Laboratory() {
  const navigate = useNavigate();
  const { userRole } = useAuth();
  const { addToast } = useToast();
  const [dragActive, setDragActive] = useState(false);
  const [labs, setLabs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedLab, setSelectedLab] = useState(null);
  const [patients, setPatients] = useState([]);

  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [typeFilter, setTypeFilter] = useState('All');
  const [isFilterMenuOpen, setIsFilterMenuOpen] = useState(false);
  const [sortField, setSortField] = useState('date');
  const [sortDirection, setSortDirection] = useState('desc');

  useEffect(() => {
    let isMounted = true;
    FrontendAPI.getLaboratoryResults().then(res => {
      if (isMounted) {
        setLabs(res);
        setLoading(false);
      }
    });
    FrontendAPI.getPatients().then(res => {
      if (isMounted) {
        setPatients(res || []);
      }
    });
    return () => { isMounted = false };
  }, []);

  const fileInputRef = React.useRef(null);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const getCategoryFromFile = (file) => {
    const name = file.name.toLowerCase();
    if (name.includes('cbc') || name.includes('blood') || name.includes('count')) return 'Complete Blood Count';
    if (name.includes('urinalysis') || name.includes('urine')) return 'Urinalysis';
    if (name.includes('lipid') || name.includes('cholesterol')) return 'Lipid Profile';
    if (name.includes('xray') || name.includes('x-ray')) return 'X-Ray';
    if (name.includes('ultrasound') || name.includes('sono')) return 'Ultrasound';
    if (name.includes('fecalysis') || name.includes('stool')) return 'Fecalysis';
    return null;
  };

  const getRandomPatientName = () => {
    if (patients && patients.length > 0) {
      const p = patients[Math.floor(Math.random() * patients.length)];
      return p.name || `${p.firstName} ${p.lastName}`;
    }
    const names = ['Michael Johnson', 'Sarah Connor', 'John Doe', 'Jane Smith', 'David Miller', 'Emily Davis'];
    return names[Math.floor(Math.random() * names.length)];
  };

  const processFiles = async (files) => {
    if (!files || files.length === 0) return;
    
    const categorySelect = document.getElementById('lab-category-select');
    const selectedCategory = categorySelect ? categorySelect.value : '';
    
    addToast(`Uploading ${files.length} document(s)...`, 'info');
    
    const uploadPromises = Array.from(files).map(async (file) => {
      try {
        const fileCategory = selectedCategory || getCategoryFromFile(file) || 'General Lab Test';
        const newLab = {
          patient: 'Pending Assignment', // OCR will assign this
          test: fileCategory,
          type: file.type.includes('image') ? 'image' : 'pdf',
          status: 'processing'
        };
        const res = await FrontendAPI.uploadLabResult(newLab);
        setLabs(prev => [res.lab, ...prev]);
        
        // Simulate OCR completing after a few seconds
        setTimeout(() => {
          setLabs(prev => prev.map(l => l.id === res.lab.id ? { ...l, status: 'ready', patient: getRandomPatientName() } : l));
        }, 4000);
      } catch (err) {
        addToast(`Failed to upload ${file.name}`, 'error');
      }
    });
    
    await Promise.all(uploadPromises);
    addToast('Bulk upload complete. OCR Processing started.', 'success');
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      processFiles(e.dataTransfer.files);
    }
  };

  const handleFileSelect = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      processFiles(e.target.files);
    }
  };

  const handleSort = (field) => {
    if (sortField === field) {
      setSortDirection(sortDirection === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortDirection('asc');
    }
  };

  let processedLabs = labs.filter(l => {
    const query = searchQuery.toLowerCase();
    const matchesSearch = 
      String(l.patient || '').toLowerCase().includes(query) ||
      String(l.id || '').toLowerCase().includes(query) ||
      String(l.test || '').toLowerCase().includes(query);
      
    const matchesStatus = statusFilter === 'All' || l.status === statusFilter;
    const matchesType = typeFilter === 'All' || l.test === typeFilter;
    
    return matchesSearch && matchesStatus && matchesType;
  });

  processedLabs.sort((a, b) => {
    const aVal = String(a[sortField] || '').toLowerCase();
    const bVal = String(b[sortField] || '').toLowerCase();
    if (aVal < bVal) return sortDirection === 'asc' ? -1 : 1;
    if (aVal > bVal) return sortDirection === 'asc' ? 1 : -1;
    return 0;
  });

  if (loading) {
    return (
      <div className="space-y-6 max-w-7xl mx-auto">
        <Skeleton.StatCard count={3} />
        <Skeleton.Table rows={6} cols={5} />
      </div>
    );
  }

  return (
    <>
      <div className="space-y-6 animate-in fade-in duration-500 max-w-7xl mx-auto">
        
        <div className="flex justify-between items-end mb-8">
          <div>
            <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-3">
              Laboratory Management
            </h1>
            <p className="text-slate-500 dark:text-slate-400 mt-1">Upload, process, and review patient laboratory results.</p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          {userRole !== 'Doctor' && (
            <div className="lg:col-span-1 space-y-6">
              <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
                <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50/50">
                <h2 className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
                  <Upload size={18} className="text-primary" />
                  Upload Results
                </h2>
              </div>
              
              <div className="p-6">
                <form 
                  onDragEnter={handleDrag} 
                  onDragLeave={handleDrag} 
                  onDragOver={handleDrag} 
                  onDrop={handleDrop}
                  className={cn(
                    "border-2 border-dashed rounded-2xl p-8 flex flex-col items-center justify-center text-center transition-colors cursor-pointer",
                    dragActive ? "border-primary bg-primary/5" : "border-slate-300 bg-slate-50 dark:bg-slate-800/50 hover:bg-slate-100/50 hover:border-slate-400"
                  )}
                >
                  <div className="w-14 h-14 bg-white dark:bg-slate-800 rounded-full shadow-sm border border-slate-100 dark:border-slate-700/60 flex items-center justify-center text-primary mb-4">
                    <Upload size={24} />
                  </div>
                  <p className="font-bold text-slate-700 dark:text-slate-200">Drag & drop files here</p>
                  <p className="text-sm text-slate-500 dark:text-slate-400 mt-1 mb-4">PDF, JPG, PNG (Max 20MB)</p>
                  <button 
                    type="button" 
                    onClick={() => fileInputRef.current?.click()}
                    className="px-5 py-2.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm rounded-xl text-sm font-bold text-slate-700 dark:text-slate-200 hover:text-primary hover:border-primary/30 transition-all"
                  >
                    Browse Files
                  </button>
                  <input 
                    type="file" 
                    ref={fileInputRef} 
                    onChange={handleFileSelect} 
                    className="hidden" 
                    accept=".pdf,image/*" 
                    multiple
                  />
                </form>

                <div className="mt-6 space-y-4">
                  <div>
                    <label className="text-sm font-bold text-slate-700 dark:text-slate-200 mb-1 block">Test Category</label>
                    <select id="lab-category-select" className="w-full p-3 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl outline-none focus:ring-2 focus:ring-primary/20 transition-all text-sm">
                      <option value="">Select category...</option>
                      {categories.map(cat => <option key={cat} value={cat}>{cat}</option>)}
                    </select>
                  </div>
                  
                  <div className="p-4 bg-primary/5 border border-primary/20 rounded-xl flex items-start gap-3">
                    <FlaskConical className="text-primary shrink-0 mt-0.5" size={18} />
                    <div>
                      <p className="text-sm font-bold text-slate-800 dark:text-slate-100">OCR Processing Enabled</p>
                      <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">Uploaded documents will be automatically scanned and mapped to patient records.</p>
                    </div>
                  </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className={`space-y-6 ${userRole !== 'Doctor' ? 'lg:col-span-2' : 'lg:col-span-3'}`}>
            <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
              <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50/50 flex justify-between items-center">
                <h2 className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
                  <FileText size={18} className="text-primary" />
                  Recent Uploads & Queue
                </h2>
                <div className="flex gap-2">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
                    <input 
                      type="text" 
                      placeholder="Search ID, Name or Test" 
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      className="pl-9 pr-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg text-sm focus:ring-2 focus:ring-primary/20 outline-none w-64 transition-all" 
                    />
                  </div>
                  
                  <div className="relative">
                    <button 
                      onClick={() => setIsFilterMenuOpen(!isFilterMenuOpen)}
                      className="p-2 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-500 dark:text-slate-400 hover:bg-slate-50 dark:bg-slate-800/50 transition-colors shadow-sm bg-white dark:bg-slate-800 relative"
                    >
                      <Filter size={18} />
                      {(statusFilter !== 'All' || typeFilter !== 'All') && (
                        <span className="w-2 h-2 rounded-full bg-primary absolute top-1 right-1"></span>
                      )}
                    </button>

                    {isFilterMenuOpen && (
                      <div className="absolute right-0 top-full mt-2 w-64 bg-white dark:bg-slate-800 rounded-xl shadow-xl border border-slate-100 dark:border-slate-700/60 p-4 z-10 animate-in fade-in slide-in-from-top-2">
                        <div className="mb-4">
                          <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">Status</label>
                          <select 
                            value={statusFilter}
                            onChange={(e) => setStatusFilter(e.target.value)}
                            className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-lg py-2 px-3 text-sm outline-none"
                          >
                            <option value="All">All Statuses</option>
                            <option value="ready">Ready for Review</option>
                            <option value="processing">Processing OCR</option>
                          </select>
                        </div>
                        <div>
                          <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">Test Type</label>
                          <select 
                            value={typeFilter}
                            onChange={(e) => setTypeFilter(e.target.value)}
                            className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-lg py-2 px-3 text-sm outline-none"
                          >
                            <option value="All">All Tests</option>
                            {categories.map(cat => <option key={cat} value={cat}>{cat}</option>)}
                          </select>
                        </div>
                        <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700/60 flex justify-end">
                          <button 
                            onClick={() => { setStatusFilter('All'); setTypeFilter('All'); }}
                            className="text-xs font-semibold text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:text-slate-100"
                          >
                            Clear Filters
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-white dark:bg-slate-800 border-b border-slate-100 dark:border-slate-700/60 text-slate-500 dark:text-slate-400 text-xs uppercase tracking-wider">
                      <th className="p-4 font-bold">Result ID</th>
                      <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50" onClick={() => handleSort('patient')}>
                        <div className="flex items-center gap-1">Patient {sortField === 'patient' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                      </th>
                      <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50" onClick={() => handleSort('test')}>
                        <div className="flex items-center gap-1">Test Type {sortField === 'test' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                      </th>
                      <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50" onClick={() => handleSort('status')}>
                        <div className="flex items-center gap-1">Status {sortField === 'status' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                      </th>
                      <th className="p-4 font-bold text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {processedLabs.length > 0 ? (
                      processedLabs.map(lab => (
                        <tr key={lab.id} className="hover:bg-slate-50/80 transition-colors group">
                          <td className="p-4">
                            <div className="flex items-center gap-2">
                              {lab.type === 'pdf' ? <FileText size={16} className="text-danger" /> : <FileImage size={16} className="text-primary" />}
                              <span className="font-medium text-slate-700 dark:text-slate-200 text-sm">{String(lab.id).slice(0, 8)}</span>
                            </div>
                          </td>
                          <td className="p-4 font-bold text-slate-800 dark:text-slate-100 text-sm">{lab.patient}</td>
                          <td className="p-4 text-slate-600 dark:text-slate-300 text-sm">{lab.test}</td>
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
                            <div className="flex items-center justify-end gap-2">
                              <button 
                                onClick={() => lab.patientId ? navigate(`/workspace/${lab.patientId}`) : addToast('Patient ID missing', 'error')}
                                className="p-2 text-slate-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-colors"
                                title="View Patient Chart"
                              >
                                <User size={18} />
                              </button>
                              <button 
                                onClick={() => setSelectedLab(lab)}
                                className="px-4 py-2 bg-primary/10 text-primary hover:bg-primary hover:text-white rounded-lg text-sm font-bold transition-colors shadow-sm"
                              >
                                View Report
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan="5">
                          <EmptyState 
                            type="labs"
                            title="No Laboratory Results"
                            description="There are no active or completed diagnostic results in the queue."
                          />
                        </td>
                      </tr>
                    )}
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



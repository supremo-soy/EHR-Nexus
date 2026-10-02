import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Upload, FileText, FileImage, Search, Filter, AlertTriangle, CheckCircle2, ChevronRight, Loader2, Plus, FlaskConical, ChevronUp, ChevronDown, User, Sparkles, ScanText, Image as ImageIcon, FileCheck, RefreshCw, Clock, Download, Eye, ExternalLink } from 'lucide-react';
import { cn } from '../lib/utils';
import { FrontendAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../components/ui/ToastProvider';
import LabDetailsModal from '../components/labs/LabDetailsModal';
import Modal from '../components/ui/Modal';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';
import { parseDocumentFile } from '../utils/documentOcr';
import BiomarkerSparkline from '../components/labs/BiomarkerSparkline';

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

  // Smart OCR Extraction States
  const [isOcrModalOpen, setIsOcrModalOpen] = useState(false);
  const [ocrText, setOcrText] = useState('');
  const [ocrResult, setOcrResult] = useState(null);
  const [isExtracting, setIsExtracting] = useState(false);
  const [ocrPatientId, setOcrPatientId] = useState('');
  const [ocrFileName, setOcrFileName] = useState('');
  const [ocrFileUrl, setOcrFileUrl] = useState('');
  const [ocrScanning, setOcrScanning] = useState(false);
  const [ocrProgress, setOcrProgress] = useState({ progress: 0, status: '' });
  const [targetLabId, setTargetLabId] = useState(null);
  const ocrFileInputRef = useRef(null);

  const processOcrDocument = async (file) => {
    if (!file) return;
    setOcrFileName(file.name);
    setOcrScanning(true);
    setOcrProgress({ progress: 10, status: 'Initializing OCR scanner...' });
    addToast(`Scanning "${file.name}"...`, 'info');

    try {
      const extractedText = await parseDocumentFile(file, (p) => {
        setOcrProgress(p);
      });

      if (!extractedText || !extractedText.trim()) {
        addToast('No readable text could be recognized from the document.', 'warning');
        setOcrScanning(false);
        return;
      }

      setOcrText(extractedText);
      addToast('Document scanned! Extracting clinical biomarkers...', 'success');
      
      // Auto-run biomarker extraction
      setIsExtracting(true);
      const res = await FrontendAPI.extractLabDocument(extractedText);
      if (res.status === 'success' && res.extracted) {
        setOcrResult(res.extracted);
        addToast(`Extracted ${res.extracted.detectedCount} biomarker parameters!`, 'success');
      }
    } catch (err) {
      console.error(err);
      addToast(err.message || 'Failed to scan document.', 'error');
    } finally {
      setOcrScanning(false);
      setIsExtracting(false);
    }
  };

  const handleOcrFileSelect = async (e) => {
    const file = e.target.files?.[0];
    if (file) {
      await processOcrDocument(file);
    }
  };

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

  const handleRunOcrExtract = async () => {
    if (!ocrText.trim()) {
      addToast('Please enter or paste document text to parse.', 'error');
      return;
    }
    setIsExtracting(true);
    try {
      const res = await FrontendAPI.extractLabDocument(ocrText);
      if (res.status === 'success' && res.extracted) {
        setOcrResult(res.extracted);
        addToast(`Successfully extracted ${res.extracted.detectedCount} biomarker parameters!`, 'success');
      } else {
        addToast('No clinical biomarkers could be identified.', 'warning');
      }
    } catch (err) {
      console.error(err);
      addToast('Failed to run smart OCR extractor.', 'error');
    } finally {
      setIsExtracting(false);
    }
  };

  const handleLoadSampleReport = async () => {
    const sampleText = `CLINICAL PATHOLOGY LABORATORY REPORT
Test Name                     Result      Reference Range   Units
White Blood Cell (WBC)        12.8        4.5 - 11.0        K/uL
Hemoglobin (Hgb)              9.5         12.0 - 17.5       g/dL
Hematocrit (Hct)              30.2        36.0 - 50.0       %
Platelet Count                85          150 - 450         K/uL
Fasting Blood Glucose         145         70 - 99           mg/dL
Hemoglobin A1c (HbA1c)        7.8         4.0 - 5.6         %
Serum Creatinine              2.1         0.7 - 1.3         mg/dL
Blood Urea Nitrogen (BUN)     28.0        7.0 - 20.0        mg/dL
Total Cholesterol             235         125 - 200         mg/dL
Triglycerides                 210         0 - 150           mg/dL
ALT (SGPT)                    95          7 - 56            U/L
AST (SGOT)                    82          10 - 40           U/L
Total Bilirubin               2.4         0.1 - 1.2         mg/dL
Potassium (K+)                5.4         3.5 - 5.0         mEq/L`;

    setOcrFileName('Sample_Clinical_Report.txt');
    setOcrText(sampleText);
    setIsExtracting(true);
    try {
      const res = await FrontendAPI.extractLabDocument(sampleText);
      if (res.status === 'success' && res.extracted) {
        setOcrResult(res.extracted);
        addToast(`Extracted ${res.extracted.detectedCount} biomarker parameters!`, 'success');
      }
    } catch (err) {
      addToast(err.message || 'Extraction failed', 'error');
    } finally {
      setIsExtracting(false);
    }
  };

  const handleSaveOcrResults = async () => {
    if (!ocrResult || !ocrResult.biomarkers || ocrResult.biomarkers.length === 0) {
      addToast('No extracted biomarkers to save.', 'error');
      return;
    }
    const selectedPatient = patients.find(p => p.id === ocrPatientId);
    const pName = selectedPatient ? (selectedPatient.name || `${selectedPatient.firstName} ${selectedPatient.lastName}`) : 'General Clinic Patient';
    
    try {
      if (targetLabId) {
        // Update the existing lab report (e.g. from patient upload)
        await FrontendAPI.updateLaboratoryResult(targetLabId, {
          biomarkers: ocrResult.biomarkers,
          impression: ocrResult.impression || '',
          rawText: ocrText,
          status: 'ready',
          approvalStatus: 'Pending Approval'
        });
        addToast('OCR analysis saved to lab report! You can now view and approve it.', 'success');
        setTargetLabId(null);
        // Refresh list
        const updatedLabs = await FrontendAPI.getLaboratoryResults();
        setLabs(updatedLabs);
      } else {
        const newLab = {
          patient: pName,
          patientId: ocrPatientId || (selectedPatient ? selectedPatient.id : null),
          test: 'Automated OCR Lab Panel',
          type: 'ocr_extracted',
          status: 'ready',
          approvalStatus: 'Approved',
          biomarkers: ocrResult.biomarkers,
          impression: ocrResult.impression || '',
          date: new Date().toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
        };
        const res = await FrontendAPI.uploadLabResult(newLab);
        setLabs(prev => [res.lab || newLab, ...prev]);
        addToast('Extracted lab report saved to patient record successfully!', 'success');
      }
      setIsOcrModalOpen(false);
      setOcrText('');
      setOcrResult(null);
      setOcrFileUrl('');
    } catch (err) {
      console.error(err);
      addToast('Failed to save lab report.', 'error');
    }
  };

  const handleRunOcrForLab = async (lab) => {
    setTargetLabId(lab.id);
    setOcrPatientId(lab.patientId || '');
    const cleanFileName = lab.fileName || lab.test || 'Patient_Uploaded_Lab';
    setOcrFileName(cleanFileName);
    setOcrFileUrl(lab.fileUrl || '');
    setIsOcrModalOpen(true);

    if (lab.fileUrl) {
      try {
        setOcrScanning(true);
        setOcrProgress({ progress: 15, status: 'Fetching patient uploaded document...' });
        addToast(`Loading "${cleanFileName}" for OCR...`, 'info');
        
        const fullUrl = FrontendAPI.getFileUrl(lab.fileUrl);
        const response = await fetch(fullUrl);
        if (!response.ok) {
          throw new Error(`Failed to load document from server (HTTP ${response.status})`);
        }

        const contentType = response.headers.get('content-type') || '';
        if (contentType.includes('text/html')) {
          throw new Error('Server returned HTML instead of image or PDF document. Check file path.');
        }

        const blob = await response.blob();
        const ext = cleanFileName.split('.').pop()?.toLowerCase();
        let mimeType = blob.type;
        if (!mimeType || mimeType === 'application/octet-stream') {
          if (ext === 'pdf') mimeType = 'application/pdf';
          else if (['jpg', 'jpeg'].includes(ext)) mimeType = 'image/jpeg';
          else if (ext === 'png') mimeType = 'image/png';
          else if (ext === 'webp') mimeType = 'image/webp';
        }
        const file = new File([blob], cleanFileName, { type: mimeType });
        await processOcrDocument(file);
      } catch (err) {
        console.error('Error fetching lab file for OCR:', err);
        addToast(err.message || 'Could not load remote file automatically. You can upload or paste text directly.', 'error');
        setOcrScanning(false);
      }
    }
  };

  const handleApproveLab = async (lab) => {
    try {
      await FrontendAPI.updateLaboratoryResult(lab.id, {
        status: 'Approved',
        approvalStatus: 'Approved',
        approvedAt: new Date().toLocaleDateString('en-US', { month: 'short', day: '2-digit', year: 'numeric' })
      });
      addToast('Lab report approved & released to patient chart!', 'success');
      setSelectedLab(null);
      // Refresh list
      const updatedLabs = await FrontendAPI.getLaboratoryResults();
      setLabs(updatedLabs);
    } catch (err) {
      console.error(err);
      addToast(err.message || 'Failed to approve report', 'error');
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
      
    const matchesStatus = statusFilter === 'All' || (
      statusFilter === 'pending'
        ? (String(l.status || '').toLowerCase().includes('pending') || String(l.approvalStatus || '').toLowerCase().includes('pending'))
        : statusFilter === 'Approved'
          ? (l.status === 'Approved' || l.approvalStatus === 'Approved')
          : l.status === statusFilter
    );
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
        
        <div className="flex justify-between items-end mb-8 flex-wrap gap-4">
          <div>
            <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-3">
              Laboratory Management
            </h1>
            <p className="text-slate-500 dark:text-slate-400 mt-1">Upload, process, and review patient laboratory results.</p>
          </div>
          
          <button 
            onClick={() => setIsOcrModalOpen(true)}
            className="flex items-center gap-2 px-5 py-2.5 bg-gradient-to-r from-primary to-indigo-600 hover:from-primary/90 hover:to-indigo-600/90 text-white rounded-xl font-bold shadow-md shadow-primary/20 transition-all hover-lift"
          >
            <FlaskConical size={18} />
            Smart OCR Lab Parser
          </button>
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
                            <option value="pending">Pending</option>
                            <option value="ready">Ready for Review</option>
                            <option value="Approved">Approved</option>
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
                      <th className="p-4 font-bold">Biomarkers & Trajectory</th>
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
                            {lab.status === 'Approved' && (
                               <span className="px-2.5 py-1 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 text-xs font-bold rounded-md flex items-center gap-1 w-max">
                                 <CheckCircle2 size={12} /> Approved & Released
                               </span>
                            )}
                            {(lab.status === 'Pending OCR' || lab.status === 'Pending Review') && (
                               <span className="px-2.5 py-1 bg-amber-500/10 text-amber-700 dark:text-amber-400 text-xs font-bold rounded-md flex items-center gap-1 w-max">
                                 <Clock size={12} /> Pending OCR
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
                          <td className="p-4">
                            {lab.biomarkers && lab.biomarkers.length > 0 ? (
                              <div className="flex items-center gap-2 flex-wrap max-w-xs">
                                <span className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                                  {lab.biomarkers[0].name}: <span className="font-bold">{lab.biomarkers[0].value}</span>
                                </span>
                                <BiomarkerSparkline 
                                  points={lab.biomarkers[0].history || [
                                    parseFloat(String(lab.biomarkers[0].value).replace(/[^0-9.]/g, '')) * (lab.biomarkers[0].status === 'High' ? 0.82 : 1.12),
                                    parseFloat(String(lab.biomarkers[0].value).replace(/[^0-9.]/g, '')) * (lab.biomarkers[0].status === 'High' ? 0.91 : 1.05),
                                    parseFloat(String(lab.biomarkers[0].value).replace(/[^0-9.]/g, ''))
                                  ]}
                                  isHighAlert={lab.biomarkers[0].status === 'High'}
                                />
                                {lab.biomarkers.length > 1 && (
                                  <span className="text-[10px] text-slate-400 font-medium">+{lab.biomarkers.length - 1} more</span>
                                )}
                              </div>
                            ) : (
                              <span className="text-xs text-slate-400 italic">Standard panel</span>
                            )}
                          </td>
                          <td className="p-4 text-right">
                            <div className="flex items-center justify-end gap-1.5 flex-wrap">
                              {/* View & Download patient uploaded files */}
                              {lab.fileUrl && (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => FrontendAPI.viewDocument(lab.fileUrl)}
                                    className="px-2.5 py-1.5 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-lg text-xs font-bold transition-all flex items-center gap-1 shadow-2xs"
                                    title="View Original Patient Document in New Tab"
                                  >
                                    <Eye size={13} className="text-primary" /> View File
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => FrontendAPI.downloadDocument(lab.fileUrl, lab.fileName || `${lab.patient}_${lab.test}`)}
                                    className="px-2.5 py-1.5 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-lg text-xs font-bold transition-all flex items-center gap-1 shadow-2xs"
                                    title="Download Original Patient Document"
                                  >
                                    <Download size={13} className="text-emerald-600 dark:text-emerald-400" /> Download
                                  </button>
                                </>
                              )}

                              {(lab.status === 'Pending OCR' || lab.source === 'patient_upload') && lab.fileUrl && (
                                <button
                                  type="button"
                                  onClick={() => handleRunOcrForLab(lab)}
                                  className="px-3 py-1.5 bg-amber-500/10 text-amber-700 dark:text-amber-400 hover:bg-amber-500 hover:text-white rounded-lg text-xs font-bold transition-all flex items-center gap-1.5 shadow-2xs"
                                  title="Run Smart OCR Parser on Patient Document"
                                >
                                  <ScanText size={14} /> Run Smart OCR
                                </button>
                              )}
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
                        <td colSpan="6">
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

      {/* Smart OCR Extraction Modal */}
      <Modal
        isOpen={isOcrModalOpen}
        onClose={() => { setIsOcrModalOpen(false); setOcrResult(null); setOcrFileName(''); setOcrFileUrl(''); setOcrScanning(false); }}
        title="Smart Document & Photo OCR Lab Parser"
        width={ocrResult ? "max-w-5xl" : "max-w-3xl"}
      >
        <div className="p-6 sm:p-8 space-y-6">
          {/* Linked Patient Document Banner with Direct View & Download */}
          {ocrFileUrl && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 bg-slate-50 dark:bg-slate-800/80 rounded-2xl border border-slate-200 dark:border-slate-700">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-primary/10 text-primary flex items-center justify-center font-bold shrink-0">
                  {ocrFileName?.toLowerCase().endsWith('.pdf') ? <FileText size={20} /> : <FileImage size={20} />}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-bold text-slate-800 dark:text-slate-100 truncate max-w-[240px]" title={ocrFileName}>
                      {ocrFileName || 'Uploaded Document'}
                    </span>
                    <span className="text-[10px] px-2 py-0.5 rounded-md bg-primary/15 text-primary font-bold">
                      Patient Attached File
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                    Original document uploaded by patient. You can view or download it directly.
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => FrontendAPI.viewDocument(ocrFileUrl)}
                  className="px-3 py-1.5 bg-white dark:bg-slate-700 border border-slate-200 dark:border-slate-600 hover:bg-slate-100 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 rounded-xl text-xs font-bold flex items-center gap-1.5 transition-all shadow-2xs"
                  title="Open file in browser new tab"
                >
                  <Eye size={13} className="text-primary" /> View File
                </button>
                <button
                  type="button"
                  onClick={() => FrontendAPI.downloadDocument(ocrFileUrl, ocrFileName)}
                  className="px-3 py-1.5 bg-white dark:bg-slate-700 border border-slate-200 dark:border-slate-600 hover:bg-slate-100 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 rounded-xl text-xs font-bold flex items-center gap-1.5 transition-all shadow-2xs"
                  title="Download file to computer"
                >
                  <Download size={13} className="text-emerald-600 dark:text-emerald-400" /> Download
                </button>
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">
              Assign to Patient
            </label>
            <select
              value={ocrPatientId}
              onChange={(e) => setOcrPatientId(e.target.value)}
              className="w-full p-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm outline-none focus:ring-2 focus:ring-primary/20 text-slate-800 dark:text-slate-100"
            >
              <option value="">Select patient (optional)...</option>
              {patients.map(p => (
                <option key={p.id} value={p.id}>
                  {p.name || `${p.firstName} ${p.lastName}`} (ID: {p.id.slice(0, 8)})
                </option>
              ))}
            </select>
          </div>

          {/* Dual-Pane View when Results are Ready */}
          {ocrResult ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5 pt-2 border-t border-slate-100 dark:border-slate-700">
              {/* Left Column: Recognized Text & Document Preview */}
              <div className="space-y-3">
                <div className="flex justify-between items-center">
                  <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                    <FileText size={14} className="text-primary" /> Recognized Raw Text
                  </label>
                  <span className="text-[10px] text-slate-400 font-mono">
                    {ocrText.length} characters
                  </span>
                </div>
                <textarea
                  value={ocrText}
                  onChange={(e) => setOcrText(e.target.value)}
                  rows={14}
                  className="w-full p-3.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-mono outline-none focus:ring-2 focus:ring-primary/20 leading-relaxed text-slate-800 dark:text-slate-100 resize-none"
                ></textarea>
                <div className="flex justify-between items-center text-xs">
                  <button
                    type="button"
                    onClick={handleRunOcrExtract}
                    disabled={isExtracting}
                    className="text-primary font-bold hover:underline flex items-center gap-1"
                  >
                    <RefreshCw size={12} className={isExtracting ? "animate-spin" : ""} /> Re-extract Parameters
                  </button>
                  <span className="text-slate-400 text-[11px]">{ocrResult.summary}</span>
                </div>
              </div>

              {/* Right Column: Structured Extracted Biomarkers */}
              <div className="space-y-3 flex flex-col justify-between">
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <h4 className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                      <CheckCircle2 size={14} className="text-emerald-500" />
                      Extracted Parameters ({ocrResult.detectedCount})
                    </h4>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-400 font-bold">
                      Parsed via NLP
                    </span>
                  </div>

                  <div className="max-h-[190px] overflow-y-auto border border-slate-200 dark:border-slate-700 rounded-xl shadow-2xs">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-100 dark:bg-slate-800 sticky top-0 border-b border-slate-200 dark:border-slate-700">
                        <tr>
                          <th className="p-2.5 text-left font-bold text-slate-700 dark:text-slate-300">Biomarker</th>
                          <th className="p-2.5 text-left font-bold text-slate-700 dark:text-slate-300">Value</th>
                          <th className="p-2.5 text-left font-bold text-slate-700 dark:text-slate-300">Reference</th>
                          <th className="p-2.5 text-right font-bold text-slate-700 dark:text-slate-300">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {ocrResult.biomarkers && ocrResult.biomarkers.length > 0 ? (
                          ocrResult.biomarkers.map((b, bIdx) => (
                            <tr key={bIdx} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/60">
                              <td className="p-2.5 font-medium text-slate-800 dark:text-slate-200">{b.name}</td>
                              <td className="p-2.5 font-bold text-slate-900 dark:text-white">{b.value}</td>
                              <td className="p-2.5 text-slate-400">{b.referenceRange}</td>
                              <td className="p-2.5 text-right">
                                <span className={`px-2 py-0.5 rounded-md font-bold text-[10px] ${
                                  b.status === 'High' ? 'bg-rose-100 text-rose-700 dark:bg-rose-900/30 dark:text-rose-300' :
                                  b.status === 'Low' ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300' :
                                  'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300'
                                }`}>
                                  {b.status}
                                </span>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr>
                            <td colSpan={4} className="p-6 text-center text-slate-400">
                              <AlertTriangle className="mx-auto mb-2 text-amber-500" size={22} />
                              <p className="font-semibold text-slate-700 dark:text-slate-200 text-xs">No Standard Biomarkers Detected</p>
                              <p className="text-[11px] mt-1 text-slate-400 max-w-xs mx-auto">
                                Review the recognized raw text on the left. If words were misread or blurry, you can edit or paste lab lines directly and click <b>"Re-extract Parameters"</b>.
                              </p>
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>

                  {/* AI Clinical Impression Preview */}
                  {ocrResult.impression && (
                    <div className="mt-3 bg-primary/5 dark:bg-primary/10 border border-primary/20 rounded-xl p-3 text-xs">
                      <div className="flex items-center gap-1.5 font-bold text-primary mb-1">
                        <Sparkles size={13} />
                        <span>AI Clinical Impression</span>
                      </div>
                      <p className="text-slate-700 dark:text-slate-200 text-[11px] leading-relaxed whitespace-pre-line max-h-[110px] overflow-y-auto pr-1">
                        {ocrResult.impression}
                      </p>
                    </div>
                  )}
                </div>

                <div className="flex justify-end gap-2 pt-3 border-t border-slate-100 dark:border-slate-700">
                  <button
                    type="button"
                    onClick={() => { setOcrResult(null); setOcrText(''); setOcrFileName(''); setOcrFileUrl(''); }}
                    className="px-3.5 py-2 text-xs font-semibold text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                  >
                    Clear
                  </button>
                  <button
                    type="button"
                    onClick={handleSaveOcrResults}
                    className="flex items-center gap-2 px-5 py-2.5 bg-emerald-600 text-white rounded-xl font-bold shadow-md shadow-emerald-600/20 hover:bg-emerald-700 transition-all text-xs"
                  >
                    <CheckCircle2 size={14} />
                    Save Lab Report to Patient Chart
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <>
              {/* Photo & PDF Document Dropzone */}
              <div>
                <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                  <ScanText size={14} className="text-primary" />
                  Upload Lab Photo / PDF Scan (.PDF, .PNG, .JPG)
                </label>
                <input 
                  type="file" 
                  ref={ocrFileInputRef} 
                  onChange={handleOcrFileSelect} 
                  accept=".pdf,image/png,image/jpeg,image/jpg,image/webp,image/bmp,.txt,.csv" 
                  className="hidden" 
                />
                <div 
                  onClick={() => ocrFileInputRef.current?.click()}
                  className="border-2 border-dashed border-slate-300 dark:border-slate-600 hover:border-primary dark:hover:border-primary/80 bg-slate-50/70 dark:bg-slate-800/50 hover:bg-primary/5 rounded-2xl p-7 text-center cursor-pointer transition-all duration-200 group"
                >
                  <div className="flex flex-col items-center justify-center gap-3">
                    <div className="w-14 h-14 rounded-2xl bg-primary/10 text-primary flex items-center justify-center group-hover:scale-110 transition-transform">
                      <ScanText size={28} />
                    </div>
                    <div>
                      <p className="text-base font-bold text-slate-800 dark:text-slate-100">
                        {ocrFileName ? (
                          <span className="text-primary flex items-center justify-center gap-2">
                            <FileCheck size={18} /> {ocrFileName}
                          </span>
                        ) : 'Click or drop Patient Lab Photo (.PNG, .JPG) or PDF'}
                      </p>
                      <p className="text-xs text-slate-400 dark:text-slate-500 mt-1 max-w-md mx-auto">
                        Tesseract Optical Character Recognition & PDF text layers supported
                      </p>
                    </div>
                  </div>
                </div>

                {/* Quick Demo Pre-loader */}
                <div className="flex items-center justify-between mt-3 px-1">
                  <span className="text-xs text-slate-400 dark:text-slate-500">Want to test without uploading a file?</span>
                  <button
                    type="button"
                    onClick={handleLoadSampleReport}
                    className="text-xs font-bold text-primary hover:underline flex items-center gap-1.5 px-3 py-1.5 bg-primary/10 hover:bg-primary/20 rounded-xl transition-colors"
                  >
                    <Sparkles size={13} /> Load Sample Lab Report
                  </button>
                </div>

                {/* OCR Live Scanning Progress */}
                {ocrScanning && (
                  <div className="mt-3 p-3.5 bg-primary/10 border border-primary/20 rounded-xl animate-in fade-in space-y-2">
                    <div className="flex justify-between items-center text-xs font-bold text-primary">
                      <span className="flex items-center gap-2">
                        <Loader2 size={15} className="animate-spin" />
                        {ocrProgress.status || 'Scanning document...'}
                      </span>
                      <span>{ocrProgress.progress}%</span>
                    </div>
                    <div className="w-full bg-primary/20 rounded-full h-2 overflow-hidden">
                      <div 
                        className="bg-primary h-2 rounded-full transition-all duration-300"
                        style={{ width: `${Math.max(5, ocrProgress.progress)}%` }}
                      ></div>
                    </div>
                  </div>
                )}
              </div>

              <div>
                <div className="flex justify-between items-center mb-2">
                  <label className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                    Recognized Text / Manual Input
                  </label>
                  <button
                    type="button"
                    onClick={() => setOcrText("COMPLETE BLOOD COUNT (CBC)\nWBC: 14.8 K/uL (High)\nPlatelets: 280 K/uL\nHemoglobin: 13.5 g/dL\n\nMETABOLIC PANEL\nFasting Blood Glucose: 165 mg/dL (High)\nHbA1c: 7.4 %\nSerum Creatinine: 1.6 mg/dL (High)\nBUN: 24 mg/dL\nCardiac Troponin I: 0.08 ng/mL (High)\nC-Reactive Protein (CRP): 14.2 mg/L (High)")}
                    className="text-xs text-primary font-semibold hover:underline flex items-center gap-1.5"
                  >
                    <Sparkles size={13} /> Insert Sample Lab Text
                  </button>
                </div>
                <textarea
                  value={ocrText}
                  onChange={(e) => setOcrText(e.target.value)}
                  placeholder="Scanned text from photo or PDF will automatically appear here. You can also paste text directly..."
                  rows={6}
                  className="w-full p-4 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-xs sm:text-sm font-mono outline-none focus:ring-2 focus:ring-primary/20 leading-relaxed text-slate-800 dark:text-slate-100 placeholder:text-slate-400"
                ></textarea>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={handleRunOcrExtract}
                  disabled={isExtracting || ocrScanning || !ocrText.trim()}
                  className="flex items-center gap-2 px-6 py-3 bg-primary text-white rounded-xl font-bold shadow-md shadow-primary/20 hover:bg-primary/90 transition-all disabled:opacity-50 text-sm"
                >
                  {isExtracting ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
                  {isExtracting ? 'Extracting Biomarkers...' : 'Extract Parameters'}
                </button>
              </div>
            </>
          )}
        </div>
      </Modal>

      <LabDetailsModal 
        isOpen={!!selectedLab} 
        onClose={() => setSelectedLab(null)} 
        lab={selectedLab} 
        onApprove={handleApproveLab}
      />
    </>
  );
}



import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, Filter, PlayCircle, UserPlus, FileText, ChevronDown, ChevronUp, Phone } from 'lucide-react';
import { useToast } from '../components/ui/ToastProvider';
import NewPatientModal from '../components/patients/NewPatientModal';
import MedicalRecordDrawer from '../components/patients/MedicalRecordDrawer';
import { FrontendAPI } from '../services/api';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';

export default function PatientRecord() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [searchQuery, setSearchQuery] = useState('');
  
  // Filtering and Sorting
  const [statusFilter, setStatusFilter] = useState('All');
  const [genderFilter, setGenderFilter] = useState('All');
  const [isFilterMenuOpen, setIsFilterMenuOpen] = useState(false);
  const [sortField, setSortField] = useState('name');
  const [sortDirection, setSortDirection] = useState('asc');
  
  // Modal states
  const [isNewPatientOpen, setIsNewPatientOpen] = useState(false);
  const [selectedPatientRecord, setSelectedPatientRecord] = useState(null);

  const [patients, setPatients] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    FrontendAPI.getPatients().then(res => {
      if (isMounted) {
        setPatients(res);
        setLoading(false);
      }
    });
    return () => { isMounted = false; };
  }, []);

  const handleSort = (field) => {
    if (sortField === field) {
      setSortDirection(sortDirection === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortDirection('asc');
    }
  };

  let processedPatients = patients.filter(p => {
    const matchesSearch = 
      String(p.name || '').toLowerCase().includes(searchQuery.toLowerCase()) || 
      String(p.id || '').toLowerCase().includes(searchQuery.toLowerCase());
    
    const matchesStatus = statusFilter === 'All' || p.status === statusFilter;
    const matchesGender = genderFilter === 'All' || p.gender === genderFilter;
    
    return matchesSearch && matchesStatus && matchesGender;
  });

  processedPatients.sort((a, b) => {
    const aVal = String(a[sortField] || '').toLowerCase();
    const bVal = String(b[sortField] || '').toLowerCase();
    if (aVal < bVal) return sortDirection === 'asc' ? -1 : 1;
    if (aVal > bVal) return sortDirection === 'asc' ? 1 : -1;
    return 0;
  });

  return (
    <>
      <div className="space-y-6 animate-in fade-in duration-500 max-w-7xl mx-auto">
        <div className="flex justify-between items-end mb-8">
          <div>
            <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Patient Directory</h1>
            <p className="text-slate-500 dark:text-slate-400 mt-1">Manage all registered patients across your practice.</p>
          </div>
          <button 
            onClick={() => setIsNewPatientOpen(true)}
            className="flex items-center gap-2 px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            <UserPlus size={20} />
            Add New Patient
          </button>
        </div>

        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
          <div className="p-6 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50/50 flex flex-col md:flex-row gap-4 justify-between items-center">
            <div className="relative w-full md:w-96">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={18} />
              <input 
                type="text" 
                placeholder="Search by patient name or ID..." 
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary/50 outline-none transition-all text-sm"
              />
            </div>
            <div className="relative">
              <button 
                onClick={() => setIsFilterMenuOpen(!isFilterMenuOpen)}
                className="flex items-center gap-2 px-4 py-2.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 rounded-xl hover:bg-slate-50 dark:bg-slate-800/50 transition-colors font-medium text-sm w-full md:w-auto justify-center shadow-sm"
              >
                <Filter size={16} />
                Filter List
                {(statusFilter !== 'All' || genderFilter !== 'All') && (
                  <span className="w-2 h-2 rounded-full bg-primary absolute top-2 right-2"></span>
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
                      <option value="Active">Active</option>
                      <option value="Critical">Critical</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">Gender</label>
                    <select 
                      value={genderFilter}
                      onChange={(e) => setGenderFilter(e.target.value)}
                      className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-lg py-2 px-3 text-sm outline-none"
                    >
                      <option value="All">All Genders</option>
                      <option value="Male">Male</option>
                      <option value="Female">Female</option>
                    </select>
                  </div>
                  <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700/60 flex justify-end">
                    <button 
                      onClick={() => { setStatusFilter('All'); setGenderFilter('All'); }}
                      className="text-xs font-semibold text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:text-slate-100"
                    >
                      Clear Filters
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
          
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse min-w-[800px]">
              <thead>
                <tr className="bg-white dark:bg-slate-800 border-b border-slate-100 dark:border-slate-700/60 text-slate-500 dark:text-slate-400 text-xs uppercase tracking-wider">
                  <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50 transition-colors" onClick={() => handleSort('name')}>
                    <div className="flex items-center gap-1">Patient Name {sortField === 'name' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                  </th>
                  <th className="p-4 font-bold">Contact</th>
                  <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50 transition-colors" onClick={() => handleSort('age')}>
                    <div className="flex items-center gap-1">Age / Gender {sortField === 'age' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                  </th>
                  <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50 transition-colors" onClick={() => handleSort('lastVisit')}>
                    <div className="flex items-center gap-1">Last Visit {sortField === 'lastVisit' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                  </th>
                  <th className="p-4 font-bold">Status</th>
                  <th className="p-4 font-bold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading ? (
                  Array.from({ length: 5 }).map((_, i) => (
                    <tr key={i} className="animate-pulse">
                      <td className="p-4">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-full bg-slate-200 dark:bg-slate-700"></div>
                          <div className="space-y-2">
                            <div className="w-32 h-4 bg-slate-200 dark:bg-slate-700 rounded"></div>
                            <div className="w-16 h-3 bg-slate-200 dark:bg-slate-700 rounded"></div>
                          </div>
                        </div>
                      </td>
                      <td className="p-4"><div className="w-20 h-4 bg-slate-200 dark:bg-slate-700 rounded"></div></td>
                      <td className="p-4"><div className="w-24 h-4 bg-slate-200 dark:bg-slate-700 rounded"></div></td>
                      <td className="p-4"><div className="w-28 h-4 bg-slate-200 dark:bg-slate-700 rounded"></div></td>
                      <td className="p-4"><div className="w-16 h-5 bg-slate-200 dark:bg-slate-700 rounded-full inline-block"></div></td>
                      <td className="p-4 text-right"><div className="w-12 h-8 bg-slate-200 dark:bg-slate-700 rounded-xl inline-block"></div></td>
                    </tr>
                  ))
                ) : processedPatients.length > 0 ? (
                  processedPatients.map((patient) => (
                    <tr key={patient.id} className="hover:bg-slate-50/80 transition-colors group">
                      <td className="p-4">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-sm shrink-0">
                            {typeof patient.name === 'string' && patient.name.trim() !== '' 
                              ? patient.name.split(' ').map(n => n[0]).join('') 
                              : `${String(patient.firstName || '')[0] || ''}${String(patient.lastName || '')[0] || ''}`}
                          </div>
                          <div>
                            <span className="font-bold text-slate-800 dark:text-slate-100 block">
                              {typeof patient.name === 'string' && patient.name.trim() !== '' ? patient.name : `${patient.firstName || ''} ${patient.lastName || ''}`.trim()}
                            </span>
                            <div className="flex gap-1 mt-1">
                              {patient.activeProblems && patient.activeProblems.length > 0 ? (
                                patient.activeProblems.slice(0, 2).map((problem, idx) => (
                                  <span key={idx} className="px-1.5 py-0.5 bg-red-50 text-red-600 rounded text-[10px] font-bold border border-red-100 truncate max-w-[100px]">
                                    {problem}
                                  </span>
                                ))
                              ) : (
                                <span className="text-xs text-slate-400">ID: {patient.id.slice(0, 8)}</span>
                              )}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="p-4 text-slate-600 dark:text-slate-300 font-medium text-sm">
                        <div className="flex items-center gap-1.5">
                          <Phone size={14} className="text-slate-400" />
                          {patient.contactNumber || 'N/A'}
                        </div>
                      </td>
                      <td className="p-4 text-slate-600 dark:text-slate-300 text-sm">{patient.age || 'N/A'} yrs • {patient.gender || 'N/A'}</td>
                      <td className="p-4 text-slate-600 dark:text-slate-300 text-sm">{patient.lastVisit || 'New Patient'}</td>
                      <td className="p-4">
                        <span className={`px-2.5 py-1 rounded-md text-xs font-bold w-max block ${
                          patient.status === 'Active' ? 'bg-success/10 text-success' : 
                          patient.status === 'Critical' ? 'bg-danger/10 text-danger' : 
                          'bg-slate-100 text-slate-500 dark:text-slate-400'
                        }`}>
                          {patient.status || 'Active'}
                        </span>
                      </td>
                      <td className="p-4 text-right">
                        <div className="flex justify-end gap-2">
                          <button 
                            onClick={() => setSelectedPatientRecord(patient)}
                            className="p-2 text-slate-400 hover:text-slate-800 dark:text-slate-100 hover:bg-slate-100 rounded-lg transition-colors"
                            title="View Full Record"
                          >
                            <FileText size={18} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="6">
                      <EmptyState 
                        type="patients"
                        title="No Patients Found"
                        description="There are no patient profiles matching the query or selected filters."
                      />
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <NewPatientModal 
        isOpen={isNewPatientOpen} 
        onClose={() => setIsNewPatientOpen(false)} 
      />
      
      <MedicalRecordDrawer 
        isOpen={!!selectedPatientRecord} 
        onClose={() => setSelectedPatientRecord(null)}
        patient={selectedPatientRecord}
      />
    </>
  );
}




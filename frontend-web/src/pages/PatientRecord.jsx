import { useState, useEffect, useCallback, useRef } from 'react';

import { Search, Filter, UserPlus, FileText, ChevronDown, ChevronUp, Phone } from 'lucide-react';
import { useToast } from '../components/ui/ToastProvider';
import NewPatientModal from '../components/patients/NewPatientModal';
import MedicalRecordDrawer from '../components/patients/MedicalRecordDrawer';
import { FrontendAPI } from '../services/api';
import { formatClinicalAge, formatDateOfBirth } from '../utils/clinicalFormatters';

import EmptyState from '../components/ui/EmptyState';

export default function PatientRecord() {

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
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const requestGeneration = useRef(0);
  const [nextCursor, setNextCursor] = useState(null);

  const fetchPatients = useCallback(async (cursor = null, isInitial = false) => {
    const generation = ++requestGeneration.current;
    try {
      if (isInitial) setLoading(true);
      else setLoadingMore(true);

      const params = {
        paginate: true,
        pageSize: 15, search: searchQuery.trim() || undefined, status: statusFilter, gender: genderFilter,
        startAfter: cursor || undefined
      };

      const res = await FrontendAPI.getPatients(params);
      if (requestGeneration.current !== generation) return;

      let incoming = [];
      let moreAvailable = false;
      let cursorVal = null;

      if (Array.isArray(res)) {
        incoming = res;
        moreAvailable = false;
      } else if (res && res.patients) {
        incoming = res.patients;
        moreAvailable = !!res.hasMore;
        cursorVal = res.nextCursor || null;
      }

      if (cursor) {
        setPatients(prev => {
          const existingIds = new Set(prev.map(p => p.id));
          const uniqueIncoming = incoming.filter(p => !existingIds.has(p.id));
          return [...prev, ...uniqueIncoming];
        });
      } else {
        setPatients(incoming);
      }

      setHasMore(moreAvailable);
      setNextCursor(cursorVal);
    } catch (err) {
      if (requestGeneration.current !== generation) return;
      console.error('Failed to fetch patients:', err);
      addToast('Failed to load patient records', 'error');
    } finally {
      if (requestGeneration.current === generation) { setLoading(false); setLoadingMore(false); }
    }
  }, [searchQuery, statusFilter, genderFilter, addToast]);

  useEffect(() => {
    const generationRef = requestGeneration;
    const timer = setTimeout(() => fetchPatients(null, true), 300);
    return () => { clearTimeout(timer); generationRef.current++; };
  }, [fetchPatients]);

  // Optimistic status update with instant UI reflection and rollback safety
  const handleStatusChangeOptimistic = async (patientId, newStatus) => {
    const previousPatients = [...patients];
    setPatients(prev => prev.map(p => p.id === patientId ? { ...p, status: newStatus } : p));

    try {
      await FrontendAPI.updatePatient(patientId, { status: newStatus });
      addToast(`Status saved as ${newStatus}`, 'success');
    } catch (err) {
      console.error('Failed to update patient status on server:', err);
      setPatients(previousPatients);
      addToast('Server sync failed. Status rolled back.', 'error');
    }
  };

  // Optimistic handler for newly registered patient
  const handlePatientCreatedOptimistic = (newPatient) => {
    setPatients(prev => [newPatient, ...prev]);
  };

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

    const matchesStatus = statusFilter === 'All' || String(p.status || 'Active').toLowerCase() === statusFilter.toLowerCase();
    const matchesGender = genderFilter === 'All' || String(p.gender || 'unknown').toLowerCase() === genderFilter.toLowerCase();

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
        <div className="flex flex-wrap gap-3 justify-between items-end mb-8">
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
                aria-label="Search patient name prefix" placeholder="Name starts with..."
                value={searchQuery}
                onChange={(e) => { setLoading(true); setSearchQuery(e.target.value); } }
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
                      aria-label="Patient status" value={statusFilter}
                      onChange={(e) => { setLoading(true); setStatusFilter(e.target.value); } }
                      className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-lg py-2 px-3 text-sm outline-none"
                    >
                      <option value="All">Active directory</option>
                      <option value="Inactive">Inactive records</option>
                      <option value="Active">Active</option>
                      <option value="Critical">Critical</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">Gender</label>
                    <select
                      aria-label="Patient gender" value={genderFilter}
                      onChange={(e) => { setLoading(true); setGenderFilter(e.target.value); } }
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
                              ) : patient.dob ? (
                                <span className="text-xs text-slate-400">DOB: {formatDateOfBirth(patient.dob)}</span>
                              ) : null}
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
                      <td className="p-4 text-slate-600 dark:text-slate-300 text-sm">{formatClinicalAge(patient)} • {patient.gender || 'N/A'}</td>
                      <td className="p-4 text-slate-600 dark:text-slate-300 text-sm">{patient.lastVisit || 'New Patient'}</td>
                      <td className="p-4">
                        <div className="relative group/status inline-block">
                          <select
                            value={patient.status || 'Active'}
                            onChange={(e) => handleStatusChangeOptimistic(patient.id, e.target.value)}
                            className={`text-xs font-bold px-2.5 py-1 rounded-md cursor-pointer appearance-none pr-6 transition-all border ${
                              patient.status === 'Active'
                                ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-400 dark:border-emerald-800'
                                : patient.status === 'Critical'
                                ? 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/40 dark:text-rose-400 dark:border-rose-800 animate-pulse'
                                : 'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-700 dark:text-slate-300 dark:border-slate-600'
                            } focus:outline-none focus:ring-2 focus:ring-primary/40`}
                            title="Click to change status (Instant optimistic sync)"
                          >
                            <option value="Active">Active</option>
                            <option value="Critical">Critical</option>
                            <option value="Inactive">Inactive</option>
                          </select>
                          <ChevronDown size={12} className="absolute right-1.5 top-1/2 -translate-y-1/2 pointer-events-none opacity-60" />
                        </div>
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

          {/* Cursor Pagination & Optimistic Sync Footer */}
          <div className="p-4 border-t border-slate-100 dark:border-slate-700/60 bg-slate-50/50 dark:bg-slate-800/50 flex flex-col sm:flex-row justify-between items-center gap-4">
            <div className="flex items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
              <span>Showing <strong className="text-slate-800 dark:text-slate-200 font-bold">{processedPatients.length}</strong> loaded patients</span>
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
                Optimistic UI Sync
              </span>
            </div>

            <div className="flex items-center gap-3">
              {hasMore ? (
                <button
                  onClick={() => fetchPatients(nextCursor, false)}
                  disabled={loadingMore}
                  className="flex items-center gap-2 px-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700/50 text-slate-700 dark:text-slate-200 rounded-xl text-xs font-bold transition-all shadow-sm disabled:opacity-50"
                >
                  {loadingMore ? (
                    <>
                      <div className="w-3.5 h-3.5 border-2 border-primary border-t-transparent rounded-full animate-spin"></div>
                      Loading Next Page...
                    </>
                  ) : (
                    <>
                      Load More (Next 15)
                      <ChevronDown size={14} />
                    </>
                  )}
                </button>
              ) : (
                <span className="text-xs text-slate-400 dark:text-slate-500 font-medium">
                  All {patients.length} patients loaded
                </span>
              )}
            </div>
          </div>
        </div>
      </div>

      <NewPatientModal
        isOpen={isNewPatientOpen}
        onClose={() => setIsNewPatientOpen(false)}
        onPatientCreated={handlePatientCreatedOptimistic}
      />

      <MedicalRecordDrawer
        isOpen={!!selectedPatientRecord}
        onClose={() => setSelectedPatientRecord(null)}
        patient={selectedPatientRecord}
      />
    </>
  );
}



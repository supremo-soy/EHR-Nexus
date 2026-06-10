import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, Filter, PlayCircle, UserPlus, FileText } from 'lucide-react';
import { useToast } from '../components/ui/ToastProvider';
import NewPatientModal from '../components/patients/NewPatientModal';
import MedicalRecordDrawer from '../components/patients/MedicalRecordDrawer';

export default function PatientRecord() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [searchQuery, setSearchQuery] = useState('');
  
  // Modal states
  const [isNewPatientOpen, setIsNewPatientOpen] = useState(false);
  const [selectedPatientRecord, setSelectedPatientRecord] = useState(null);

  const patients = [
    { id: '4920-1A', name: 'Michael Johnson', age: 45, gender: 'Male', lastVisit: 'Oct 12, 2026', status: 'Active' },
    { id: '1102-3B', name: 'Sarah Smith', age: 34, gender: 'Female', lastVisit: 'Sep 28, 2026', status: 'Active' },
    { id: '8839-4C', name: 'David Lee', age: 52, gender: 'Male', lastVisit: 'Aug 15, 2026', status: 'Inactive' },
    { id: '5512-9D', name: 'Emily Chen', age: 28, gender: 'Female', lastVisit: 'Oct 10, 2026', status: 'Active' },
    { id: '7721-2X', name: 'James Wilson', age: 61, gender: 'Male', lastVisit: 'Jul 04, 2026', status: 'Active' }
  ];

  const filteredPatients = patients.filter(p => 
    p.name.toLowerCase().includes(searchQuery.toLowerCase()) || 
    p.id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <>
      <div className="space-y-6 animate-in fade-in duration-500 max-w-7xl mx-auto">
        <div className="flex justify-between items-end mb-8">
          <div>
            <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Patient Directory</h1>
            <p className="text-slate-500 mt-1">Manage all registered patients across your practice.</p>
          </div>
          <button 
            onClick={() => setIsNewPatientOpen(true)}
            className="flex items-center gap-2 px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            <UserPlus size={20} />
            Add New Patient
          </button>
        </div>

        <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
          <div className="p-6 border-b border-slate-100 bg-slate-50/50 flex flex-col md:flex-row gap-4 justify-between items-center">
            <div className="relative w-full md:w-96">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={18} />
              <input 
                type="text" 
                placeholder="Search by patient name or ID..." 
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary/50 outline-none transition-all text-sm"
              />
            </div>
            <button 
              onClick={() => addToast('Advanced filters panel opened.', 'info')}
              className="flex items-center gap-2 px-4 py-2.5 bg-white border border-slate-200 text-slate-700 rounded-xl hover:bg-slate-50 transition-colors font-medium text-sm w-full md:w-auto justify-center shadow-sm"
            >
              <Filter size={16} />
              Filter List
            </button>
          </div>
          
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse min-w-[800px]">
              <thead>
                <tr className="bg-white border-b border-slate-100 text-slate-500 text-xs uppercase tracking-wider">
                  <th className="p-4 font-bold">Patient Name</th>
                  <th className="p-4 font-bold">ID Number</th>
                  <th className="p-4 font-bold">Age / Gender</th>
                  <th className="p-4 font-bold">Last Visit</th>
                  <th className="p-4 font-bold">Status</th>
                  <th className="p-4 font-bold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredPatients.length > 0 ? (
                  filteredPatients.map((patient) => (
                    <tr key={patient.id} className="hover:bg-slate-50/80 transition-colors group">
                      <td className="p-4">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-sm shrink-0">
                            {patient.name.split(' ').map(n => n[0]).join('')}
                          </div>
                          <span className="font-bold text-slate-800">{patient.name}</span>
                        </div>
                      </td>
                      <td className="p-4 text-slate-600 font-medium text-sm">{patient.id}</td>
                      <td className="p-4 text-slate-600 text-sm">{patient.age} yrs • {patient.gender}</td>
                      <td className="p-4 text-slate-600 text-sm">{patient.lastVisit}</td>
                      <td className="p-4">
                        <span className={`px-2.5 py-1 rounded-md text-xs font-bold w-max block ${
                          patient.status === 'Active' ? 'bg-success/10 text-success' : 'bg-slate-100 text-slate-500'
                        }`}>
                          {patient.status}
                        </span>
                      </td>
                      <td className="p-4 text-right">
                        <div className="flex justify-end gap-2">
                          <button 
                            onClick={() => setSelectedPatientRecord(patient)}
                            className="p-2 text-slate-400 hover:text-slate-800 hover:bg-slate-100 rounded-lg transition-colors"
                            title="View Full Record"
                          >
                            <FileText size={18} />
                          </button>
                          <button 
                            onClick={() => navigate(`/workspace/${patient.id}`)}
                            className="flex items-center gap-1.5 px-3 py-1.5 bg-primary/10 text-primary rounded-lg hover:bg-primary hover:text-white transition-all text-xs font-bold"
                          >
                            <PlayCircle size={14} /> Consult
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="6" className="p-8 text-center text-slate-500">
                      No patients found matching "{searchQuery}"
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




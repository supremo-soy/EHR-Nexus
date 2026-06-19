import React, { useState, useEffect } from 'react';
import { useOutletContext, useNavigate } from 'react-router-dom';
import { PlayCircle, AlertTriangle, FileText, Calendar } from 'lucide-react';
import PatientTimeline from '../../components/ui/PatientTimeline';

export default function WorkspaceOverview() {
  const { patient } = useOutletContext();
  const navigate = useNavigate();
  const [consultations, setConsultations] = useState([]);

  useEffect(() => {
    let isMounted = true;
    import('../../services/api').then(({ FrontendAPI }) => {
      if (patient?.id) {
        FrontendAPI.getConsultations(patient.id).then(res => {
          if (isMounted) setConsultations(res);
        });
      }
    });
    return () => { isMounted = false; };
  }, [patient?.id]);

  const timelineEvents = [
    ...consultations.map(c => ({
      type: 'consultation',
      category: 'Consultation',
      date: c.created_at ? new Date(c.created_at).toLocaleDateString() : 'Recent',
      title: 'Clinical Encounter',
      description: '',
      soap: c.soap,
      doctor: 'Dr. Connor'
    })),
    {
      type: 'consultation',
      category: 'Registration',
      date: patient.created_at ? new Date(patient.created_at).toLocaleDateString() : 'Recently',
      title: 'Patient Registered',
      description: 'Initial registration into the EHR Nexus system.',
      doctor: 'Admin'
    }
  ];

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 max-w-5xl mx-auto">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Patient Overview</h1>
          <p className="text-slate-500 mt-1">Review clinical history before beginning the consultation.</p>
        </div>
        <button 
          onClick={() => navigate(`/workspace/${patient.id}/consultation`)}
          className="flex items-center gap-2 px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
        >
          <PlayCircle size={20} />
          Begin Consultation
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Timeline */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
            <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2 mb-2">
              <Calendar className="text-secondary" size={24} />
              Clinical History
            </h2>
            <PatientTimeline events={timelineEvents} />
          </div>
        </div>

        {/* Right Column: Quick Insights */}
        <div className="space-y-6">
          <div className="bg-danger/5 border border-danger/20 rounded-2xl p-6">
            <h3 className="text-danger font-bold flex items-center gap-2 mb-4">
              <AlertTriangle size={20} />
              Active Warnings
            </h3>
            <ul className="space-y-3">
              {patient.allergies && patient.allergies.length > 0 && patient.allergies[0] !== 'None Known' ? patient.allergies.map((allergy, idx) => (
                <li key={idx} className="flex gap-2 text-sm text-slate-700 bg-white p-3 rounded-lg border border-danger/10 shadow-sm">
                  <span className="font-bold text-danger">•</span>
                  Allergic to {allergy}
                </li>
              )) : (
                <li className="flex gap-2 text-sm text-slate-700 bg-white p-3 rounded-lg border border-slate-100 shadow-sm">
                  <span className="font-bold text-success">•</span>
                  No known allergies or active warnings
                </li>
              )}
            </ul>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
            <h3 className="font-bold text-slate-800 flex items-center gap-2 mb-4">
              <FileText className="text-primary" size={20} />
              Recent Documents
            </h3>
            <div className="space-y-3">
              <div className="w-full text-center p-6 rounded-lg border border-dashed border-slate-200 text-slate-400 text-sm">
                No recent documents available
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

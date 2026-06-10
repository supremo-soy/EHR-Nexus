import React from 'react';
import { useOutletContext, useNavigate } from 'react-router-dom';
import { PlayCircle, AlertTriangle, FileText, Calendar } from 'lucide-react';
import PatientTimeline from '../../components/ui/PatientTimeline';

export default function WorkspaceOverview() {
  const { patient } = useOutletContext();
  const navigate = useNavigate();

  const timelineEvents = [
    {
      type: 'alert',
      category: 'Critical Alert',
      date: 'Today, 08:30 AM',
      title: 'Elevated Blood Pressure',
      description: 'Patient presented with 145/95 mmHg at triage. Monitor closely during consultation.',
      doctor: 'Nurse Station'
    },
    {
      type: 'lab',
      category: 'Laboratory Results',
      date: 'Oct 12, 2023',
      title: 'Comprehensive Metabolic Panel',
      description: 'Glucose levels slightly elevated (105 mg/dL). All other indicators within normal ranges.',
      doctor: 'Lab Dept'
    },
    {
      type: 'consultation',
      category: 'General Checkup',
      date: 'May 05, 2023',
      title: 'Annual Physical Examination',
      description: 'Patient reported occasional migraines. Prescribed mild pain relievers. Vitals stable.',
      doctor: 'Dr. Robert Chen'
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
              <li className="flex gap-2 text-sm text-slate-700 bg-white p-3 rounded-lg border border-danger/10 shadow-sm">
                <span className="font-bold text-danger">•</span>
                Allergic to Penicillin - Severe rash
              </li>
              <li className="flex gap-2 text-sm text-slate-700 bg-white p-3 rounded-lg border border-danger/10 shadow-sm">
                <span className="font-bold text-danger">•</span>
                Elevated BP at triage today
              </li>
            </ul>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6">
            <h3 className="font-bold text-slate-800 flex items-center gap-2 mb-4">
              <FileText className="text-primary" size={20} />
              Recent Documents
            </h3>
            <div className="space-y-3">
              <button className="w-full text-left p-3 rounded-lg border border-slate-100 hover:border-primary/30 hover:bg-primary/5 transition-colors group">
                <p className="font-semibold text-sm text-slate-700 group-hover:text-primary">Echocardiogram Report</p>
                <p className="text-xs text-slate-400 mt-1">Uploaded Oct 10, 2023</p>
              </button>
              <button className="w-full text-left p-3 rounded-lg border border-slate-100 hover:border-primary/30 hover:bg-primary/5 transition-colors group">
                <p className="font-semibold text-sm text-slate-700 group-hover:text-primary">Referral: Cardiology</p>
                <p className="text-xs text-slate-400 mt-1">Uploaded Sep 15, 2023</p>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

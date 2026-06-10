import React from 'react';
import { useNavigate } from 'react-router-dom';
import { PlayCircle, Clock, CheckCircle2, User, FileText } from 'lucide-react';

export default function Consultation() {
  const navigate = useNavigate();

  const queue = [
    { id: '1102-3B', name: 'Sarah Smith', time: '09:00 AM', status: 'waiting', type: 'Follow-up' },
    { id: '4920-1A', name: 'Michael Johnson', time: '10:30 AM', status: 'waiting', type: 'Initial Consult' },
    { id: '8839-4C', name: 'David Lee', time: '11:15 AM', status: 'completed', type: 'Test Results' }
  ];

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in duration-500">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Consultations Queue</h1>
          <p className="text-slate-500 mt-1">Select a patient to enter the consultation workspace.</p>
        </div>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
        <div className="p-4 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between">
          <h2 className="font-bold text-slate-700 flex items-center gap-2">
            <Clock size={18} className="text-primary" />
            Today's Schedule
          </h2>
          <span className="text-sm font-medium text-slate-500">2 Waiting</span>
        </div>
        
        <div className="divide-y divide-slate-100">
          {queue.map((patient, idx) => (
            <div key={idx} className="p-6 flex items-center justify-between hover:bg-slate-50 transition-colors group">
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-lg">
                  <User size={24} />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-slate-800">{patient.name}</h3>
                  <div className="flex items-center gap-3 mt-1 text-sm text-slate-500">
                    <span className="flex items-center gap-1"><Clock size={14} /> {patient.time}</span>
                    <span className="flex items-center gap-1"><FileText size={14} /> {patient.type}</span>
                  </div>
                </div>
              </div>
              
              <div className="flex items-center gap-4">
                {patient.status === 'completed' ? (
                  <span className="px-3 py-1 bg-success/10 text-success text-sm font-bold rounded-full flex items-center gap-1">
                    <CheckCircle2 size={16} /> Completed
                  </span>
                ) : (
                  <button 
                    onClick={() => navigate(`/workspace/${patient.id}`)}
                    className="flex items-center gap-2 px-6 py-2.5 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold opacity-90 group-hover:opacity-100"
                  >
                    <PlayCircle size={18} />
                    Start Session
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}


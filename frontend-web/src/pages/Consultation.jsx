import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { PlayCircle, Clock, CheckCircle2, User, FileText, Loader2 } from 'lucide-react';
import { FrontendAPI } from '../services/api';

export default function Consultation() {
  const navigate = useNavigate();
  const [queue, setQueue] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    FrontendAPI.getAppointments().then(res => {
      if (isMounted) {
        // Only show appointments that have been approved/confirmed or are already completed
        const validQueue = res.filter(app => app.status === 'confirmed' || app.status === 'approved' || app.status === 'completed');
        setQueue(validQueue);
        setLoading(false);
      }
    });
    return () => { isMounted = false; };
  }, []);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64 text-slate-400">
        <Loader2 className="animate-spin" size={32} />
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in duration-500">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Consultations Queue</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Select a patient to enter the consultation workspace.</p>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
        <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50/50 flex items-center justify-between">
          <h2 className="font-bold text-slate-700 dark:text-slate-200 flex items-center gap-2">
            <Clock size={18} className="text-primary" />
            Today's Schedule
          </h2>
          <span className="text-sm font-medium text-slate-500 dark:text-slate-400">{queue.length} Waiting</span>
        </div>
        
        <div className="divide-y divide-slate-100">
          {queue.map((patient, idx) => (
            <div key={idx} className="p-6 flex items-center justify-between hover:bg-slate-50 dark:bg-slate-800/50 transition-colors group">
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-lg">
                  <User size={24} />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100">{patient.name || patient.patientName || patient.patient_name || patient.patient}</h3>
                  <div className="flex items-center gap-3 mt-1 text-sm text-slate-500 dark:text-slate-400">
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
                    onClick={() => navigate(`/workspace/${patient.patientId || patient.patient_id || patient.id}/overview`)}
                    className="flex items-center gap-2 px-6 py-2.5 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold opacity-90 group-hover:opacity-100"
                  >
                    <PlayCircle size={18} />
                    Start Session
                  </button>
                )}
              </div>
            </div>
          ))}
          
          {queue.length === 0 && (
            <div className="p-12 text-center flex flex-col items-center justify-center text-slate-500 dark:text-slate-400">
              <CheckCircle2 size={48} className="text-slate-300 mb-4" />
              <p className="text-xl font-bold text-slate-700 dark:text-slate-200">No patients in the queue.</p>
              <p className="mt-2 text-slate-500 dark:text-slate-400">You can add new appointments from the Appointments tab.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}


import React, { useState, useEffect } from 'react';
import { Pill, Calendar, Clock, Loader2, CheckCircle2, AlertTriangle, Ban } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';

export default function PatientMedications() {
  const { currentUser } = useAuth();
  const [medications, setMedications] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    if (currentUser && currentUser.uid) {
      FrontendAPI.getMedications(currentUser.uid).then(res => {
        if (isMounted) {
          setMedications(res);
          setLoading(false);
        }
      }).catch(err => {
        console.error("Failed to load medications", err);
        if (isMounted) setLoading(false);
      });
    } else {
      if (isMounted) setLoading(false);
    }
    return () => { isMounted = false; };
  }, [currentUser]);

  if (loading) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-slate-400 min-h-[60vh]">
        <Loader2 className="animate-spin mb-4" size={32} />
        <p className="font-medium">Loading Medications...</p>
      </div>
    );
  }

  const getStatusStyle = (status) => {
    switch(status?.toLowerCase()) {
      case 'active': return 'text-success bg-success/10 border-success/20';
      case 'completed': return 'text-slate-600 dark:text-slate-300 bg-slate-100 border-slate-200 dark:border-slate-700';
      case 'discontinued': return 'text-danger bg-danger/10 border-danger/20';
      default: return 'text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-slate-800/50 border-slate-200 dark:border-slate-700';
    }
  };

  const getStatusIcon = (status) => {
    switch(status?.toLowerCase()) {
      case 'active': return <CheckCircle2 size={16} className="text-success" />;
      case 'completed': return <Clock size={16} className="text-slate-500 dark:text-slate-400" />;
      case 'discontinued': return <Ban size={16} className="text-danger" />;
      default: return null;
    }
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-5xl mx-auto">
      <div>
        <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-3">
          <Pill className="text-primary" />
          Medication Tracker
        </h1>
        <p className="text-slate-500 dark:text-slate-400 mt-1">Review active prescriptions, dosages, and refill timelines.</p>
      </div>

      {medications.length === 0 ? (
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 p-12 text-center">
          <Pill className="mx-auto h-12 w-12 text-slate-300 dark:text-slate-500 dark:text-slate-400 mb-4" />
          <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-2">No Prescribed Medications</h3>
          <p className="text-slate-500 dark:text-slate-400 max-w-md mx-auto">
            You don't have any active or previous medication prescriptions recorded.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {medications.map((med) => (
            <div key={med.id} className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 overflow-hidden hover:shadow-md transition-shadow">
              <div className="p-4 border-b border-slate-100 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/50 flex justify-between items-start">
                <div className="flex items-center gap-3">
                  <div className="p-2 rounded-xl bg-primary/10 dark:bg-primary/20 text-primary dark:text-primary-foreground">
                    <Pill size={20} />
                  </div>
                  <div>
                    <span className="text-sm font-bold text-slate-800 dark:text-slate-100 block">{med.name}</span>
                    <span className="text-xs font-medium text-slate-500 dark:text-slate-400">Prescribed: {med.startDate}</span>
                  </div>
                </div>
                <div className={`px-2.5 py-1 rounded-full border text-xs font-bold flex items-center gap-1.5 ${getStatusStyle(med.status)}`}>
                  {getStatusIcon(med.status)}
                  {med.status}
                </div>
              </div>
              <div className="p-5 space-y-4">
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <h4 className="text-xs font-bold text-slate-400 dark:text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Dosage</h4>
                    <p className="text-slate-800 dark:text-slate-200 font-semibold">{med.dosage}</p>
                  </div>
                  <div>
                    <h4 className="text-xs font-bold text-slate-400 dark:text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Frequency</h4>
                    <p className="text-slate-800 dark:text-slate-200 font-semibold">{med.frequency}</p>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4 pt-3 border-t border-slate-100 dark:border-slate-700">
                  <div>
                    <h4 className="text-xs font-bold text-slate-400 dark:text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Refill Date</h4>
                    <p className="text-slate-700 dark:text-slate-300 font-semibold text-sm flex items-center gap-1.5">
                      <Calendar size={14} className="text-primary" />
                      {med.refillDate || 'None'}
                    </p>
                  </div>
                  <div>
                    <h4 className="text-xs font-bold text-slate-400 dark:text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Prescribed By</h4>
                    <p className="text-slate-700 dark:text-slate-300 font-semibold text-sm">
                      Dr. {med.prescribedBy}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

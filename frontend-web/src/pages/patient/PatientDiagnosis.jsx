import React, { useState, useEffect } from 'react';
import { Stethoscope, Calendar, Clock, Activity, Loader2 } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { sanitizeHtml } from '../../utils/sanitize';

export default function PatientDiagnosis() {
  const { currentUser } = useAuth();
  const [consultations, setConsultations] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    if (currentUser && currentUser.uid) {
      FrontendAPI.getConsultations(currentUser.uid).then(res => {
        if (isMounted) {
          // Filter to only show finalized consultations
          const completed = res.filter(c => c.status === 'Finalized' && c.finalDiagnosis);
          // Sort by date descending
          completed.sort((a, b) => new Date(b.date) - new Date(a.date));
          setConsultations(completed);
          setLoading(false);
        }
      }).catch(err => {
        console.error("Failed to load diagnosis history", err);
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
        <p className="font-medium">Loading Diagnosis History...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-4xl mx-auto">
      <div>
        <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-3">
          <Stethoscope className="text-primary" />
          Clinical Diagnoses
        </h1>
        <p className="text-slate-500 dark:text-slate-400 mt-1">Review your finalized diagnoses and doctor's assessments.</p>
      </div>

      {consultations.length === 0 ? (
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 p-12 text-center">
          <Activity className="mx-auto h-12 w-12 text-slate-300 dark:text-slate-500 dark:text-slate-400 mb-4" />
          <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-2">No Diagnoses Found</h3>
          <p className="text-slate-500 dark:text-slate-400 max-w-md mx-auto">
            You don't have any finalized clinical diagnoses yet.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {consultations.map((consultation) => (
            <div key={consultation.id} className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 overflow-hidden">
              <div className="p-4 border-b border-slate-100 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/50 flex flex-wrap justify-between items-center gap-4">
                <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300 font-medium">
                  <Calendar size={16} className="text-primary" />
                  {new Date(consultation.date).toLocaleDateString(undefined, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
                </div>
                {consultation.time && (
                  <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400 text-sm">
                    <Clock size={14} />
                    {consultation.time}
                  </div>
                )}
              </div>
              <div className="p-6">
                <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-4">Final Diagnosis</h3>
                <div 
                  className="prose prose-slate dark:prose-invert max-w-none bg-emerald-50 text-emerald-900 dark:bg-emerald-900/20 dark:text-emerald-200 rounded-xl p-4 border border-emerald-100 dark:border-emerald-800/30 font-medium"
                >
                  {consultation.finalDiagnosis}
                </div>
                
                {consultation.soap?.plan && (
                  <div className="mt-6">
                    <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-4">Treatment Plan</h3>
                    <div 
                      className="prose prose-slate dark:prose-invert max-w-none bg-slate-50 dark:bg-slate-900/50 rounded-xl p-4 border border-slate-100 dark:border-slate-850"
                      dangerouslySetInnerHTML={{ __html: sanitizeHtml(consultation.soap.plan) }}
                    />
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

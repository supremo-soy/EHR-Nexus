import React, { useState, useEffect } from 'react';
import { History, Calendar, Clock, Activity, Loader2, ChevronRight } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { formatDoctorName } from '../../utils/clinicalFormatters';
import { sanitizeHtml } from '../../utils/sanitize';

export default function PatientHistory() {
  const { currentUser } = useAuth();
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    if (currentUser && currentUser.uid) {
      FrontendAPI.getConsultations(currentUser.uid).then(res => {
        if (isMounted) {
          // Sort by date descending
          res.sort((a, b) => new Date(b.date) - new Date(a.date));
          setHistory(res);
          setLoading(false);
        }
      }).catch(err => {
        console.error("Failed to load visit history", err);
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
        <p className="font-medium">Loading Visit History...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-4xl mx-auto">
      <div>
        <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-3">
          <History className="text-primary" />
          Visit History
        </h1>
        <p className="text-slate-500 dark:text-slate-400 mt-1">A chronological timeline of your clinic visits and consultations.</p>
      </div>

      {history.length === 0 ? (
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 p-12 text-center">
          <Activity className="mx-auto h-12 w-12 text-slate-300 dark:text-slate-500 dark:text-slate-400 mb-4" />
          <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-2">No Visits Found</h3>
          <p className="text-slate-500 dark:text-slate-400 max-w-md mx-auto">
            We don't have any recorded visits for you yet.
          </p>
        </div>
      ) : (
        <div className="relative border-l-2 border-slate-200 dark:border-slate-700 ml-4 md:ml-6 space-y-8 pb-8">
          {history.map((visit, index) => (
            <div key={visit.id} className="relative pl-8 md:pl-10">
              {/* Timeline dot */}
              <div className={`absolute -left-[9px] top-1 h-4 w-4 rounded-full border-2 border-white dark:border-slate-900 ${index === 0 ? 'bg-primary ring-4 ring-primary/20' : 'bg-slate-300 dark:bg-slate-600'}`}></div>
              
              <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 overflow-hidden hover:border-primary/30 dark:hover:border-primary/50 transition-colors">
                <div className="p-4 border-b border-slate-100 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/50 flex flex-wrap justify-between items-center gap-4">
                  <div className="flex items-center gap-2 text-slate-700 dark:text-slate-200 font-bold">
                    <Calendar size={16} className={index === 0 ? "text-primary" : "text-slate-400 dark:text-slate-500 dark:text-slate-400"} />
                    {new Date(visit.date).toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' })}
                  </div>
                  {visit.time && (
                    <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400 text-sm font-medium">
                      <Clock size={14} />
                      {visit.time}
                    </div>
                  )}
                </div>
                <div className="p-5">
                  <div className="flex justify-between items-start mb-2">
                    <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100">
                      {visit.type || 'General Consultation'}
                    </h3>
                    <span className={`px-2.5 py-1 rounded-full text-xs font-bold capitalize ${
                      visit.status === 'completed' 
                        ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/40 dark:text-emerald-400' 
                        : 'bg-amber-50 text-amber-600 dark:bg-amber-950/40 dark:text-amber-400'
                    }`}>
                      {visit.status}
                    </span>
                  </div>
                  
                  {visit.status === 'Finalized' ? (
                    <div className="text-slate-600 dark:text-slate-300 mt-3 space-y-3">
                      <div>
                        <h4 className="text-xs font-bold text-slate-400 dark:text-slate-500 uppercase tracking-wider mb-1">Final Diagnosis</h4>
                        <div className="font-medium bg-emerald-50 text-emerald-900 dark:bg-emerald-900/20 dark:text-emerald-200 p-3 rounded-xl border border-emerald-100 dark:border-emerald-800/30">
                          {visit.finalDiagnosis || 'Not specified'}
                        </div>
                      </div>
                      
                      {visit.soap?.plan && (
                         <div>
                           <h4 className="text-xs font-bold text-slate-400 dark:text-slate-500 uppercase tracking-wider mb-1">Doctor's Instructions</h4>
                           <div className="font-medium bg-slate-50 dark:bg-slate-900/50 p-3 rounded-xl border border-slate-100 dark:border-slate-800 prose prose-sm prose-slate dark:prose-invert max-w-none" dangerouslySetInnerHTML={{ __html: sanitizeHtml(visit.soap.plan) }} />
                         </div>
                      )}
                    </div>
                  ) : (
                    <div className="text-slate-600 dark:text-slate-300 mt-3">
                      <p className="font-medium bg-amber-50 text-amber-700 dark:bg-amber-900/20 dark:text-amber-400 p-3 rounded-xl border border-amber-100 dark:border-amber-800/30 text-sm">
                        Consultation is currently in draft. Final diagnosis and instructions will appear here once finalized by the doctor.
                      </p>
                    </div>
                  )}
                  
                  {visit.doctor && (
                    <div className="mt-4 text-sm font-semibold text-slate-500 dark:text-slate-400 flex items-center gap-2">
                      <ChevronRight size={14} />
                      Attending: {formatDoctorName(visit.doctor)}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

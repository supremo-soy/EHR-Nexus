import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Users } from 'lucide-react';
import { formatClinicalAge } from '../../utils/clinicalFormatters';

export default function WaitingRoomQueue({ queue }) {
  const navigate = useNavigate();

  return (
    <div className="mt-8">
      <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2">
        <Users size={20} className="text-primary" />
        Up Next in Waiting Room
      </h2>
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 overflow-hidden transition-colors duration-300">
        <div className="divide-y divide-slate-100 dark:divide-slate-700">
          {queue && queue.length > 0 ? queue.map((patient, index) => (
            <div key={`${patient.id}-${index}`} className="p-4 flex items-center justify-between hover:bg-slate-50 dark:hover:bg-slate-750 transition-colors">
              <div className="flex items-center gap-4">
                <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center font-bold text-primary">
                  {index + 1}
                </div>
                <div>
                  <p className="font-bold text-slate-800 dark:text-slate-200">{patient.name}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">{formatClinicalAge(patient)} • {patient.gender} • {patient.reason}</p>
                </div>
              </div>
              <button 
                onClick={() => navigate(`/workspace/${patient.id}`)}
                className="px-4 py-2 bg-primary/10 text-primary text-sm font-semibold rounded-xl hover:bg-primary hover:text-white transition-all hover-lift"
              >
                Start Consult
              </button>
            </div>
          )) : (
            <div className="p-8 text-center text-slate-500 dark:text-slate-400">No patients waiting.</div>
          )}
        </div>
      </div>
    </div>
  );
}

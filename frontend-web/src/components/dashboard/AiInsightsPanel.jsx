import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity } from 'lucide-react';

export default function AiInsightsPanel({ alerts }) {
  const navigate = useNavigate();

  return (
    <div className="glass-panel p-6 sticky top-6">
      <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-6 flex items-center gap-2">
        <Activity className="text-indigo-500" size={20} />
        AI Insights & Alerts
      </h2>
      
      <div className="space-y-4">
        {alerts && alerts.map(alert => (
          <div 
            key={alert.id} 
            className={`p-4 rounded-xl border transition-all hover:scale-[1.02] dark:bg-slate-800/80 ${
              alert.type === 'critical' ? 'border-danger/30 bg-gradient-to-br from-white to-danger/5 dark:from-slate-800/50 dark:to-danger/10 shadow-sm' : 
              alert.type === 'warning' ? 'border-warning/30 bg-gradient-to-br from-white to-warning/5 dark:from-slate-800/50 dark:to-warning/10 shadow-sm' : 
              alert.type === 'insight' ? 'border-indigo-200 bg-gradient-to-br from-indigo-50 to-purple-50 dark:border-indigo-500/30 dark:from-slate-800/50 dark:to-indigo-500/10 shadow-sm' :
              'border-success/30 bg-gradient-to-br from-white to-success/5 dark:from-slate-800/50 dark:to-success/10 shadow-sm'
            }`}
          >
            <div className="flex justify-between items-start mb-1">
              <span className={`text-xs font-bold bg-white dark:bg-slate-700 px-2 py-0.5 rounded shadow-sm ${
                alert.type === 'critical' ? 'text-danger' : 
                alert.type === 'warning' ? 'text-yellow-700 dark:text-yellow-400' : 
                alert.type === 'insight' ? 'text-indigo-600 dark:text-indigo-400' :
                'text-success'
              }`}>
                {alert.title}
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400">{alert.time}</span>
            </div>
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 mt-2">Patient: {alert.patient}</p>
            <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">{alert.message}</p>
          </div>
        ))}
      </div>
      
      <button 
        onClick={() => navigate('/dashboard/consultations')}
        className="w-full mt-6 py-2.5 text-sm text-slate-600 dark:text-slate-300 font-bold bg-white dark:bg-slate-700 border border-slate-200 dark:border-slate-600 hover:bg-slate-50 dark:hover:bg-slate-600 rounded-xl transition-all shadow-sm hover-lift"
      >
        View All Insights
      </button>
    </div>
  );
}

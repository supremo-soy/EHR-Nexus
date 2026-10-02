import React, { useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function VitalsChart({ vitalsHistory = [] }) {
  const [activeTab, setActiveTab] = useState('bp'); // 'bp', 'hr', 'sugar', 'temp'

  const hasData = vitalsHistory && vitalsHistory.length > 0;
  const chartData = hasData ? vitalsHistory : [];

  return (
    <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 transition-colors duration-300">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-6">
        <div>
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Physiological Telemetry Trends</h2>
          <p className="text-xs text-slate-500 mt-0.5">Historical vital signs tracking</p>
        </div>
        <div className="flex bg-slate-100 dark:bg-slate-700 rounded-xl p-1 shadow-inner border border-slate-200/50">
          <button 
            onClick={() => setActiveTab('bp')}
            className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
              activeTab === 'bp' ? 'bg-white dark:bg-slate-800 text-primary shadow-sm' : 'text-slate-500'
            }`}
          >
            Blood Pressure
          </button>
          <button 
            onClick={() => setActiveTab('hr')}
            className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
              activeTab === 'hr' ? 'bg-white dark:bg-slate-800 text-primary shadow-sm' : 'text-slate-500'
            }`}
          >
            Heart Rate
          </button>
          <button 
            onClick={() => setActiveTab('sugar')}
            className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
              activeTab === 'sugar' ? 'bg-white dark:bg-slate-800 text-primary shadow-sm' : 'text-slate-500'
            }`}
          >
            Blood Sugar
          </button>
          <button 
            onClick={() => setActiveTab('temp')}
            className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
              activeTab === 'temp' ? 'bg-white dark:bg-slate-800 text-primary shadow-sm' : 'text-slate-500'
            }`}
          >
            Temp
          </button>
        </div>
      </div>

      <div className="h-72 w-full">
        {!hasData ? (
          <div className="h-full flex flex-col items-center justify-center text-slate-400 border border-dashed border-slate-200 dark:border-slate-700 rounded-xl p-6 text-center">
            <p className="text-sm font-bold text-slate-600 dark:text-slate-300">No physiological telemetry recorded</p>
            <p className="text-xs text-slate-400 mt-1">Recorded vitals from clinical visits will generate longitudinal trends here.</p>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" className="dark:stroke-slate-700" />
              <XAxis dataKey="date" axisLine={false} tickLine={false} tick={{fill: '#64748b'}} dy={10} />
              <YAxis axisLine={false} tickLine={false} tick={{fill: '#64748b'}} dx={-10} />
              <Tooltip 
                contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
              />
              {activeTab === 'bp' && (
                <>
                  <Line 
                    type="monotone" 
                    dataKey="systolic" 
                    name="Systolic"
                    stroke="#EF4444" 
                    strokeWidth={3} 
                    dot={{ r: 4 }}
                  />
                  <Line 
                    type="monotone" 
                    dataKey="diastolic" 
                    name="Diastolic"
                    stroke="#3B82F6" 
                    strokeWidth={3} 
                    dot={{ r: 4 }}
                  />
                </>
              )}
              {activeTab === 'hr' && (
                <Line 
                  type="monotone" 
                  dataKey="hr" 
                  name="Heart Rate (BPM)"
                  stroke="#EC4899" 
                  strokeWidth={3} 
                  dot={{ r: 4 }}
                />
              )}
              {activeTab === 'sugar' && (
                <Line 
                  type="monotone" 
                  dataKey="sugar" 
                  name="Blood Sugar (mg/dL)"
                  stroke="#F59E0B" 
                  strokeWidth={3} 
                  dot={{ r: 4 }}
                />
              )}
              {activeTab === 'temp' && (
                <Line 
                  type="monotone" 
                  dataKey="temp" 
                  name="Temperature (°C)"
                  stroke="#10B981" 
                  strokeWidth={3} 
                  dot={{ r: 4 }}
                />
              )}
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}

import React, { useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function VitalsChart({ vitalsHistory = [] }) {
  const [activeTab, setActiveTab] = useState('bp'); // 'bp', 'hr', 'sugar', 'temp'

  const getChartData = () => {
    // If no history, return sample data to prevent empty states looking broken
    if (!vitalsHistory || vitalsHistory.length === 0) {
      return [
        { date: 'May 1', systolic: 120, diastolic: 80, hr: 72, sugar: 95, temp: 36.6 },
        { date: 'May 15', systolic: 118, diastolic: 78, hr: 75, sugar: 98, temp: 36.7 },
        { date: 'Jun 1', systolic: 125, diastolic: 82, hr: 80, sugar: 104, temp: 37.0 },
        { date: 'Jun 15', systolic: 122, diastolic: 80, hr: 74, sugar: 99, temp: 36.8 }
      ];
    }
    return vitalsHistory;
  };

  const chartData = getChartData();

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
      </div>
    </div>
  );
}

import { useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function VitalsChart({ vitalsHistory = [] }) {
  const [activeTab, setActiveTab] = useState('bp'); // 'bp', 'hr', 'sugar', 'temp'

  const hasData = vitalsHistory.some(row => activeTab === 'bp' ? row.systolic !== null : row[activeTab] !== null);
  const chartData = hasData ? vitalsHistory : [];

  return (
    <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 transition-colors duration-300">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-6">
        <div>
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Recorded vital signs</h2>
          <p className="text-xs text-slate-500 mt-0.5">Signed structured measurements; clinic dates in Asia/Manila. BP: mmHg, heart rate: beats/min, temperature: C (converted from recorded F when applicable).</p>
        </div>
        <div className="flex bg-slate-100 dark:bg-slate-700 rounded-xl p-1 inset-shadow-sm border border-slate-200/50">
          <button
            aria-pressed={activeTab === 'bp'} onClick={() => setActiveTab('bp')}
            className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
              activeTab === 'bp' ? 'bg-white dark:bg-slate-800 text-primary shadow-xs' : 'text-slate-500'
            }`}
          >
            Blood Pressure
          </button>
          <button
            aria-pressed={activeTab === 'hr'} onClick={() => setActiveTab('hr')}
            className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
              activeTab === 'hr' ? 'bg-white dark:bg-slate-800 text-primary shadow-xs' : 'text-slate-500'
            }`}
          >
            Heart Rate
          </button>
          <button
            aria-pressed={activeTab === 'temp'} onClick={() => setActiveTab('temp')}
            className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
              activeTab === 'temp' ? 'bg-white dark:bg-slate-800 text-primary shadow-xs' : 'text-slate-500'
            }`}
          >
            Temp
          </button>
        </div>
      </div>

      <div className="h-72 w-full">
        {!hasData ? (
          <div className="h-full flex flex-col items-center justify-center text-slate-400 border border-dashed border-slate-200 dark:border-slate-700 rounded-xl p-6 text-center">
            <p className="text-sm font-bold text-slate-600 dark:text-slate-300">No structured measurements recorded for this vital sign</p>
            <p className="text-xs text-slate-400 mt-1">Signed measurements with known units appear here. Historical note text is available in the visit record.</p>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} accessibilityLayer>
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
      {hasData && <details className="mt-3 text-sm"><summary>View measurements</summary><table className="w-full"><caption>Signed measurements with known units</caption><thead><tr><th scope="col">Clinic date</th><th scope="col">BP (mmHg)</th><th scope="col">Heart rate (beats/min)</th><th scope="col">Temperature (C)</th></tr></thead><tbody>{chartData.map((row, index) => <tr key={row.consultationId || index}><th scope="row">{row.date}</th><td>{row.systolic === null ? 'Not recorded' : `${row.systolic}/${row.diastolic}`}</td><td>{row.hr ?? 'Not recorded'}</td><td>{row.temp === null ? 'Not recorded' : row.temp.toFixed(1)}</td></tr>)}</tbody></table></details>}
    </div>
  );
}

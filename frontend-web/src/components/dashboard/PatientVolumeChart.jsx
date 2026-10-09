import { useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function PatientVolumeChart({ data = [], previousData = [] }) {
  const [period, setPeriod] = useState('current');
  const chart = period === 'current' ? data : previousData;

  return (
    <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 transition-colors duration-300">
      <div className="flex flex-wrap justify-between items-center gap-3 mb-3">
        <h2 className="text-base font-semibold text-slate-800 dark:text-slate-100">Patients with signed visits</h2>
        <select
          aria-label="Chart date range" value={period} onChange={event => setPeriod(event.target.value)}
          className="bg-slate-50 dark:bg-slate-700 border border-slate-200 dark:border-slate-600 text-sm rounded-lg min-h-10 py-1 px-2 text-slate-600 dark:text-slate-300 outline-none focus:ring-2 focus:ring-primary/50 transition-colors"
        >
          <option value="current">Last 7 clinic days</option>
          <option value="previous">Previous 7 clinic days</option>
        </select>
      </div>
      <p className="mb-4 text-xs text-slate-500 dark:text-slate-400">{chart.length ? `${chart[0].date} to ${chart.at(-1).date} (Asia/Manila)` : 'No chart data available for this period.'}</p>
      {chart.length > 0 && chart.every(row => row.patients === 0) && <p className="mb-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600 dark:bg-slate-900/40 dark:text-slate-300">No signed visits recorded in this period.</p>}
      <div className="h-52 sm:h-60 w-full">
        <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0}>
          <LineChart data={chart} accessibilityLayer margin={{ top: 10, right: 12, left: -24, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" className="dark:stroke-slate-700" />
            <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{fill: '#64748b', fontSize: 11}} dy={10} />
            <YAxis allowDecimals={false} domain={[0, 'auto']} axisLine={false} tickLine={false} tick={{fill: '#64748b', fontSize: 11}} dx={-10} />
            <Tooltip
              contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)', backgroundColor: '#fff', color: '#334155' }}
              itemStyle={{ color: '#2563EB' }}
            />
            <Line
              isAnimationActive={false}
              type="monotone"
              dataKey="patients"
              stroke="#2563EB"
              strokeWidth={3}
              dot={{ r: 4, strokeWidth: 2, fill: '#fff' }}
              activeDot={{ r: 6, strokeWidth: 0, fill: '#2563EB' }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-600 dark:border-slate-700 dark:text-slate-300"><summary className="cursor-pointer rounded py-1 font-medium">View chart data</summary><table className="mt-3 w-full text-left leading-7"><caption>Unique patients with signed consultations</caption><thead><tr><th scope="col">Clinic date</th><th scope="col">Patients</th></tr></thead><tbody>{chart.map(row => <tr key={row.date}><th scope="row">{row.date}</th><td>{row.patients}</td></tr>)}</tbody></table></details>
    </div>
  );
}

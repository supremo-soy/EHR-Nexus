import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import StatCard from '../components/ui/StatCard';
import { useToast } from '../components/ui/ToastProvider';
import { Users, Calendar, Activity, FlaskConical, Clock, PlayCircle, Search, Loader2 } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { useAuth } from '../context/AuthContext';
import { FrontendAPI } from '../services/api';

export default function DoctorDashboard() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { currentUser } = useAuth();
  
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    FrontendAPI.getDashboardData().then((res) => {
      if (isMounted) {
        setData(res);
        setLoading(false);
      }
    });
    return () => { isMounted = false };
  }, []);

  const handleFindPatient = () => {
    const searchInput = document.getElementById('global-search-input');
    if (searchInput) {
      searchInput.focus();
    } else {
      addToast('Opening global patient search...', 'info');
    }
  };

  if (loading) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-slate-400">
        <Loader2 className="animate-spin mb-4" size={32} />
        <p className="font-medium">Loading Dashboard Data...</p>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Overview</h1>
          <p className="text-slate-500 mt-1">Welcome back, {currentUser?.email || 'Dr. Connor'}. Here's what's happening today.</p>
        </div>
        
        <div className="flex gap-3">
          <button 
            onClick={handleFindPatient}
            className="flex items-center gap-2 px-4 py-2 bg-white border border-slate-200 text-slate-700 rounded-xl hover:bg-slate-50 transition-colors shadow-sm font-medium"
          >
            <Search size={18} />
            Find Patient
          </button>
          <button 
            onClick={() => navigate('/dashboard/consultations')}
            className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 transition-colors shadow-sm font-medium"
          >
            <PlayCircle size={18} />
            Start Consultation
          </button>
        </div>
      </div>

      {/* Recent Patients */}
      {data.recentPatients && data.recentPatients.length > 0 && (
        <div className="flex items-center gap-4 overflow-x-auto no-scrollbar pb-2">
          <span className="text-sm font-semibold text-slate-500 whitespace-nowrap">Recent Patients:</span>
          {data.recentPatients.map(patient => (
            <button 
              key={`recent-${patient.id}`}
              onClick={() => navigate(`/workspace/${patient.id}`)}
              className="flex items-center gap-2 px-3 py-1.5 bg-white border border-slate-200 rounded-full hover:bg-primary/5 hover:border-primary/30 transition-colors shrink-0"
            >
              <div className="w-6 h-6 rounded-full bg-slate-100 flex items-center justify-center text-[10px] font-bold text-slate-600">
                {patient.initials}
              </div>
              <span className="text-sm font-medium text-slate-700">{patient.name}</span>
            </button>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard title="Today's Appointments" value={data.stats.appointments.value} icon={Calendar} trend={data.stats.appointments.trend} trendValue={data.stats.appointments.trendValue} colorTheme="blue" />
        <StatCard title="Pending Consultations" value={data.stats.consultations.value} icon={Clock} trend={data.stats.consultations.trend} trendValue={data.stats.consultations.trendValue} colorTheme="purple" />
        <StatCard title="New Lab Results" value={data.stats.labResults.value} icon={FlaskConical} trend={data.stats.labResults.trend} trendValue={data.stats.labResults.trendValue} colorTheme="emerald" />
        <StatCard title="Active Patients" value={data.stats.activePatients.value} icon={Users} trend={data.stats.activePatients.trend} trendValue={data.stats.activePatients.trendValue} colorTheme="amber" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        <div className="lg:col-span-2">
          <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
            <div className="flex justify-between items-center mb-6">
              <h2 className="text-lg font-bold text-slate-800">Patient Volume Trend</h2>
              <select 
                onChange={(e) => addToast(`Updated chart view to ${e.target.value}`, 'info')}
                className="bg-slate-50 border border-slate-200 text-sm rounded-lg py-1 px-2 text-slate-600 outline-none"
              >
                <option>This Week</option>
                <option>Last Week</option>
              </select>
            </div>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.chartData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                  <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{fill: '#64748b'}} dy={10} />
                  <YAxis axisLine={false} tickLine={false} tick={{fill: '#64748b'}} dx={-10} />
                  <Tooltip 
                    contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
                  />
                  <Line 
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
          </div>

          {/* Up Next Queue */}
          <div className="mt-8">
            <h2 className="text-lg font-bold text-slate-800 mb-4 flex items-center gap-2">
              <Users size={20} className="text-primary" />
              Up Next in Waiting Room
            </h2>
            <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
              <div className="divide-y divide-slate-100">
                {data.upNext && data.upNext.length > 0 ? data.upNext.map((patient, index) => (
                  <div key={patient.id} className="p-4 flex items-center justify-between hover:bg-slate-50 transition-colors">
                    <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center font-bold text-primary">
                        {index + 1}
                      </div>
                      <div>
                        <p className="font-bold text-slate-800">{patient.name}</p>
                        <p className="text-xs text-slate-500">{patient.age} yrs • {patient.gender} • {patient.reason}</p>
                      </div>
                    </div>
                    <button 
                      onClick={() => navigate(`/workspace/${patient.id}`)}
                      className="px-4 py-2 bg-primary/10 text-primary text-sm font-semibold rounded-xl hover:bg-primary hover:text-white transition-colors"
                    >
                      Start Consult
                    </button>
                  </div>
                )) : (
                  <div className="p-8 text-center text-slate-500">No patients waiting.</div>
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-1">
          <div className="bg-white/70 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-slate-200/60 sticky top-6">
            <h2 className="text-lg font-bold text-slate-800 mb-6 flex items-center gap-2">
              <Activity className="text-indigo-500" size={20} />
              AI Insights & Alerts
            </h2>
            
            <div className="space-y-4">
              {data.alerts.map(alert => (
                <div 
                  key={alert.id} 
                  className={`p-4 rounded-xl border transition-all hover:scale-[1.02] ${
                    alert.type === 'critical' ? 'border-danger/30 bg-gradient-to-br from-white to-danger/5 shadow-sm' : 
                    alert.type === 'warning' ? 'border-warning/30 bg-gradient-to-br from-white to-warning/5 shadow-sm' : 
                    alert.type === 'insight' ? 'border-indigo-200 bg-gradient-to-br from-indigo-50 to-purple-50 shadow-sm' :
                    'border-success/30 bg-gradient-to-br from-white to-success/5 shadow-sm'
                  }`}
                >
                  <div className="flex justify-between items-start mb-1">
                    <span className={`text-xs font-bold bg-white px-2 py-0.5 rounded shadow-sm ${
                      alert.type === 'critical' ? 'text-danger' : 
                      alert.type === 'warning' ? 'text-yellow-700' : 
                      alert.type === 'insight' ? 'text-indigo-600' :
                      'text-success'
                    }`}>
                      {alert.title}
                    </span>
                    <span className="text-xs text-slate-500">{alert.time}</span>
                  </div>
                  <p className="text-sm font-semibold text-slate-800 mt-2">Patient: {alert.patient}</p>
                  <p className="text-xs text-slate-600 mt-1">{alert.message}</p>
                </div>
              ))}
            </div>
            
            <button 
              onClick={() => navigate('/dashboard/consultations')}
              className="w-full mt-6 py-2.5 text-sm text-slate-600 font-bold bg-white border border-slate-200 hover:bg-slate-50 rounded-xl transition-colors shadow-sm"
            >
              View All Insights
            </button>
          </div>
        </div>

      </div>
    </div>
  );
}


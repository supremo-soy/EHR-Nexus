import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import StatCard from '../components/ui/StatCard';
import { useToast } from '../components/ui/ToastProvider';
import { Users, Calendar, Activity, FlaskConical, Clock, PlayCircle, Search, Loader2 } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { useAuth } from '../context/AuthContext';
import { FrontendAPI } from '../services/api';
import PatientVolumeChart from '../components/dashboard/PatientVolumeChart';
import WaitingRoomQueue from '../components/dashboard/WaitingRoomQueue';
import AiInsightsPanel from '../components/dashboard/AiInsightsPanel';
import Skeleton from '../components/ui/Skeleton';

export default function DoctorDashboard() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { currentUser } = useAuth();
  
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!currentUser) return;
    
    let isMounted = true;
    FrontendAPI.getDashboardData().then((res) => {
      if (isMounted) {
        setData(res);
        setLoading(false);
      }
    });
    return () => { isMounted = false };
  }, [currentUser]);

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
      <div className="space-y-8">
        <Skeleton.StatCard count={4} />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2">
            <Skeleton.Chart />
          </div>
          <div>
            <Skeleton.Card className="h-full min-h-[300px]" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Overview</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Welcome back, {currentUser?.displayName || currentUser?.email || 'Dr. Connor'}. Here's what's happening today.</p>
        </div>
        
        <div className="flex gap-3">
          <button 
            onClick={handleFindPatient}
            className="flex items-center gap-2 px-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 rounded-xl hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700 transition-all shadow-sm font-medium hover-lift"
          >
            <Search size={18} />
            Find Patient
          </button>
          <button 
            onClick={() => navigate('/dashboard/consultations')}
            className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-sm font-medium hover-lift"
          >
            <PlayCircle size={18} />
            Start Consultation
          </button>
        </div>
      </div>

      {/* Recent Patients */}
      {data.recentPatients && data.recentPatients.length > 0 && (
        <div className="flex items-center gap-4 overflow-x-auto no-scrollbar pb-2">
          <span className="text-sm font-semibold text-slate-500 dark:text-slate-400 whitespace-nowrap">Recent Patients:</span>
          {data.recentPatients.map(patient => (
            <button 
              key={`recent-${patient.id}`}
              onClick={() => navigate(`/workspace/${patient.id}`)}
              className="flex items-center gap-2 px-3 py-1.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-full hover:bg-primary/5 dark:hover:bg-primary/10 hover:border-primary/30 transition-colors shrink-0"
            >
              <div className="w-6 h-6 rounded-full bg-slate-100 dark:bg-slate-700 flex items-center justify-center text-[10px] font-bold text-slate-600 dark:text-slate-300">
                {patient.initials}
              </div>
              <span className="text-sm font-medium text-slate-700 dark:text-slate-200">{patient.name}</span>
            </button>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard title="Today's Appointments" value={data.stats.appointments.value} icon={Calendar} trend={data.stats.appointments.trend} trendValue={data.stats.appointments.trendValue} colorTheme="blue" onClick={() => navigate('/dashboard/appointments')} />
        <StatCard title="Pending Consultations" value={data.stats.consultations.value} icon={Clock} trend={data.stats.consultations.trend} trendValue={data.stats.consultations.trendValue} colorTheme="purple" onClick={() => navigate('/dashboard/consultations')} />
        <StatCard title="New Lab Results" value={data.stats.labResults.value} icon={FlaskConical} trend={data.stats.labResults.trend} trendValue={data.stats.labResults.trendValue} colorTheme="emerald" onClick={() => navigate('/dashboard/laboratories')} />
        <StatCard title="Active Patients" value={data.stats.activePatients.value} icon={Users} trend={data.stats.activePatients.trend} trendValue={data.stats.activePatients.trendValue} colorTheme="amber" onClick={() => navigate('/dashboard/patients')} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        <div className="lg:col-span-2">
          <PatientVolumeChart data={data.chartData} />
          <WaitingRoomQueue queue={data.upNext} />
        </div>

        <div className="lg:col-span-1">
          <AiInsightsPanel alerts={data.alerts} />
        </div>

      </div>
    </div>
  );
}


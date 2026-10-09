import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import StatCard from '../components/ui/StatCard';
import { Users, Calendar, FlaskConical, Clock, PlayCircle, Search } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { FrontendAPI } from '../services/api';
import PatientVolumeChart from '../components/dashboard/PatientVolumeChart';
import WaitingRoomQueue from '../components/dashboard/WaitingRoomQueue';
import AiInsightsPanel from '../components/dashboard/AiInsightsPanel';
import Skeleton from '../components/ui/Skeleton';
import RequestState from '../components/ui/RequestState';

export default function DoctorDashboard() {
  const navigate = useNavigate();
  const { currentUser } = useAuth();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    if (!currentUser) return;

    let isMounted = true;
    FrontendAPI.getDashboardData().then((res) => {
      if (isMounted) {
        setData(res);
        setError(null);
        setLoading(false);
      }
    }).catch(error => { if (isMounted) { setError(error); setLoading(false); } });
    return () => { isMounted = false };
  }, [currentUser, reload]);

  const handleFindPatient = () => navigate('/dashboard/patients');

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

  if (error) return <RequestState error={error} onRetry={() => { setLoading(true); setError(null); setReload(value => value + 1); }} />;
  if (!data) return null;

  return (
    <div className="mx-auto max-w-[1600px] space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">

      <div className="flex flex-wrap gap-4 justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Clinical overview</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Welcome back, {currentUser?.displayName || currentUser?.email || 'colleague'}. Here's what's happening today.</p>
        </div>

        <div className="flex flex-wrap gap-2">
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

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/80 bg-white/70 px-4 py-3 text-xs text-slate-500 dark:border-slate-700 dark:bg-slate-800/50 dark:text-slate-400">
        <span className="inline-flex items-center gap-2 font-medium text-slate-700 dark:text-slate-200"><Calendar size={15} className="text-primary" />{data.clinicDate}<span className="font-normal text-slate-500 dark:text-slate-400">{data.timezone}</span></span>
        <details className="max-w-full"><summary className="cursor-pointer rounded font-medium">About these counts</summary><p className="mt-2 max-w-xl leading-5">{data.scope}. Chart: {data.chartMetric}. {data.metricLabel || 'Counts reflect persisted records.'}</p></details>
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

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard title="Today's Appointments" value={data.stats.appointments.value} icon={Calendar} trend={data.stats.appointments.trend} trendValue={data.stats.appointments.trendValue} colorTheme="blue" onClick={() => navigate('/dashboard/appointments')} />
        <StatCard title="Draft Consultations" value={data.stats.consultations.value} icon={Clock} trend={data.stats.consultations.trend} trendValue={data.stats.consultations.trendValue} colorTheme="purple" onClick={() => navigate('/dashboard/consultations')} />
        <StatCard title="Results Awaiting Review" value={data.stats.labResults.value} icon={FlaskConical} trend={data.stats.labResults.trend} trendValue={data.stats.labResults.trendValue} colorTheme="emerald" onClick={() => navigate('/dashboard/laboratories')} />
        <StatCard title="Active Patients" value={data.stats.activePatients.value} icon={Users} trend={data.stats.activePatients.trend} trendValue={data.stats.activePatients.trendValue} colorTheme="amber" onClick={() => navigate('/dashboard/patients')} />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_360px] items-start gap-6">

        <div className="min-w-0 space-y-6">
          <WaitingRoomQueue queue={data.upNext} label={data.queueLabel} />
          <PatientVolumeChart data={data.chartData} previousData={data.previousChartData} />
        </div>

        <div className="min-w-0">
          <AiInsightsPanel alerts={data.alerts} />
        </div>

      </div>
    </div>
  );
}


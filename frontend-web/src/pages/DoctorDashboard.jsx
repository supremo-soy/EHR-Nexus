import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import StatCard from '../components/ui/StatCard';
import { Users, Calendar, FlaskConical, Clock, PlayCircle, RefreshCw, Search, Stethoscope } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { FrontendAPI } from '../services/api';
import PatientVolumeChart from '../components/dashboard/PatientVolumeChart';
import UpcomingAppointments, { WeekCalendar } from '../components/dashboard/UpcomingAppointments';
import ClinicRequests from '../components/settings/ClinicRequests';
import Skeleton from '../components/ui/Skeleton';
import RequestState from '../components/ui/RequestState';
import useDashboardRefresh from '../hooks/useDashboardRefresh';
import { readView } from '../utils/viewCache';

function Overview() {
  const navigate = useNavigate();
  const { currentUser, userProfile } = useAuth();
  const uid = currentUser?.uid;

  // The last dashboard shown opens at once and refreshes in the background (utils/viewCache).
  const [data, setData] = useState(() => { const saved = readView('getDashboardData', uid); return saved?.stats && Array.isArray(saved.alerts) && Array.isArray(saved.chartData) ? saved : null; });
  const [loading, setLoading] = useState(() => data === null);
  const [error, setError] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const active = useRef(false), pending = useRef(false);
  const load = useCallback(async () => {
    if (!uid || pending.current) return;
    pending.current = true; setRefreshing(true); setError(null);
    try {
      const res = await FrontendAPI.getDashboardData();
      if (!res?.stats || !Array.isArray(res.alerts) || !Array.isArray(res.chartData)) throw new Error('Dashboard records could not be read.');
      if (active.current) setData(res);
    } catch (cause) { if (active.current) setError(cause); }
    finally { pending.current = false; if (active.current) { setLoading(false); setRefreshing(false); } }
  }, [uid]);
  useEffect(() => { active.current = true; load(); return () => { active.current = false; }; }, [load]);
  useDashboardRefresh(load);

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

  if (error && !data) return <RequestState error={error} onRetry={load} />;
  if (!data) return null;

  return (
    <div className="mx-auto max-w-[1600px] space-y-6">
      <ClinicRequests />

      <div className="flex flex-wrap gap-4 justify-between items-center">
        <div>
          <p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-primary dark:text-blue-300"><Stethoscope size={16} aria-hidden="true" />Doctor workspace</p><h1 className="text-2xl sm:text-3xl font-semibold text-slate-900 dark:text-slate-100 tracking-tight">Clinical overview</h1>
          <p className="mt-1 text-sm leading-relaxed text-slate-600 dark:text-slate-300">Welcome back, {userProfile?.name || currentUser?.displayName || currentUser?.email || 'colleague'}. Here's what's happening today.</p>
        </div>

        <div className="flex w-full items-center gap-2 sm:w-auto"><button type="button" aria-label="Refresh clinical overview" disabled={refreshing} onClick={load} className="inline-flex min-h-10 shrink-0 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"><RefreshCw size={15} className={refreshing ? 'motion-safe:animate-spin' : ''} aria-hidden="true" /><span className="hidden sm:inline">Refresh</span></button>
          <button
            onClick={handleFindPatient}
            className="flex min-h-10 flex-1 items-center justify-center gap-1.5 whitespace-nowrap px-3 sm:flex-none sm:gap-2 sm:px-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 rounded-xl hover:bg-slate-50 dark:hover:bg-slate-700 transition-colors text-xs sm:text-sm font-semibold"
          >
            <Search size={18} aria-hidden="true" />
            Find Patient
          </button>
          <button
            onClick={() => navigate('/dashboard/consultations')}
            className="flex min-h-10 flex-1 items-center justify-center gap-1.5 whitespace-nowrap px-3 sm:flex-none sm:gap-2 sm:px-4 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 transition-colors text-xs sm:text-sm font-semibold"
          >
            <PlayCircle size={18} aria-hidden="true" />
            Start Consultation
          </button>
        </div>
      </div>

      {error && <div role="alert" className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">The overview could not be refreshed. Previously loaded records may be out of date.<button type="button" disabled={refreshing} onClick={load} className="ml-2 font-semibold underline">Retry overview</button></div>}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-3 sm:gap-4">
        <StatCard plain title="Today's Appointments" value={data.stats.appointments.value} icon={Calendar} colorTheme="default" className="rounded-xl tabular-nums [&_svg]:text-blue-600 dark:[&_svg]:text-blue-300 [&_div.p-3]:bg-blue-50 dark:[&_div.p-3]:bg-blue-900/30" description="Open today's schedule" onClick={() => navigate('/dashboard/appointments')} />
        <StatCard plain title="Draft Consultations" value={data.stats.consultations.value} icon={Clock} colorTheme="default" className="rounded-xl tabular-nums [&_svg]:text-blue-600 dark:[&_svg]:text-blue-300 [&_div.p-3]:bg-blue-50 dark:[&_div.p-3]:bg-blue-900/30" description="Continue unfinished visit notes" onClick={() => navigate('/dashboard/consultations')} />
        <StatCard plain title="Documents Awaiting Review" value={data.stats.labResults.value} icon={FlaskConical} colorTheme="default" className="rounded-xl tabular-nums [&_svg]:text-blue-600 dark:[&_svg]:text-blue-300 [&_div.p-3]:bg-blue-50 dark:[&_div.p-3]:bg-blue-900/30" description="Review uploaded patient documents" onClick={() => navigate('/dashboard/laboratories')} />
        <StatCard plain title="Active Patients" value={data.stats.activePatients.value} icon={Users} colorTheme="default" className="rounded-xl tabular-nums [&_svg]:text-blue-600 dark:[&_svg]:text-blue-300 [&_div.p-3]:bg-blue-50 dark:[&_div.p-3]:bg-blue-900/30" description="Browse your patient directory" onClick={() => navigate('/dashboard/patients')} />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.7fr)_minmax(340px,1fr)] items-stretch gap-6">

        <div className="min-w-0">
          <PatientVolumeChart data={data.chartData} previousData={data.previousChartData} />
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          <WeekCalendar />
          <UpcomingAppointments queue={data.upNext} />
        </div>

      </div>
    </div>
  );
}


export default function DoctorDashboard() {
  const { currentUser } = useAuth();
  return <Overview key={currentUser?.uid} />;
}

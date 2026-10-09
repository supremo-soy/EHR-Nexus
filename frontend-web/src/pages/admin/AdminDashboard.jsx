import { useState, useEffect } from 'react';
import { FrontendAPI } from '../../services/api';
import { Server, Users, Activity, ShieldCheck, Database, Cpu } from 'lucide-react';
import StatCard from '../../components/ui/StatCard';
import Skeleton from '../../components/ui/Skeleton';

export default function AdminDashboard() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [apiHealth, setApiHealth] = useState(null);

  useEffect(() => {
    let isMounted = true;

    // Check API Health
    const apiBase = import.meta.env.VITE_API_URL || 'http://localhost:5000/api/v1';
    fetch(`${apiBase}/health`)
      .then(res => { if (!res.ok) throw new Error('Heartbeat unavailable'); return res.json(); })
      .then(data => {
        if (isMounted) setApiHealth(data.status === 'success');
      })
      .catch(() => {
        if (isMounted) setApiHealth(false);
      });

    // Fetch total users
    FrontendAPI.adminGetUsers()
      .then(data => {
        if (isMounted) setUsers(data);
      })
      .catch(console.error)
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => { isMounted = false; };
  }, []);

  const totalUsers = users.length;
  const activeDoctors = users.filter(u => u.role === 'Doctor' && u.isActive !== false).length;
  const activeSecretaries = users.filter(u => u.role === 'Secretary' && u.isActive !== false).length;

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="flex justify-between items-center">
          <div className="space-y-2">
            <div className="h-8 w-48 bg-slate-200 dark:bg-slate-700 animate-pulse rounded-lg"></div>
            <div className="h-4 w-64 bg-slate-200 dark:bg-slate-700 animate-pulse rounded-lg"></div>
          </div>
        </div>
        <Skeleton.StatCard count={4} />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
          <Skeleton.Card />
          <Skeleton.Card />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">System Dashboard</h1>
          <p className="text-slate-500 dark:text-slate-400">Account counts and API heartbeat. Database, AI release, and system load require operational monitoring.</p>
        </div>
        <div className="flex items-center gap-2 px-4 py-2 bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-200 dark:border-slate-700">
          <div className={`w-3 h-3 rounded-full ${apiHealth ? 'bg-emerald-500' : 'bg-red-500 animate-pulse'}`}></div>
          <span className="text-sm font-bold text-slate-700 dark:text-slate-200">API heartbeat: {apiHealth ? 'Responding' : 'Unavailable'}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard
          title="Total Users"
          value={loading ? "..." : totalUsers}
          icon={Users}
          color="bg-blue-500"
        />
        <StatCard
          title="Active Doctors"
          value={loading ? "..." : activeDoctors}
          icon={Activity}
          color="bg-emerald-500"
        />
        <StatCard
          title="Secretaries"
          value={loading ? "..." : activeSecretaries}
          icon={ShieldCheck}
          color="bg-amber-500"
        />
        <StatCard
          title="System Load"
          value="Unmonitored"
          icon={Cpu}
          color="bg-purple-500"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700">
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2">
            <Server className="text-blue-500" size={20}/> Server Infrastructure
          </h2>
          <div className="space-y-4">
            <div className="flex justify-between items-center p-4 bg-slate-50 dark:bg-slate-800/50 rounded-xl">
              <div>
                <p className="font-bold text-slate-700 dark:text-slate-200">Main API Server</p>
                <p className="text-sm text-slate-500 dark:text-slate-400">Flask • Port 5000</p>
              </div>
              <span className="px-3 py-1 bg-emerald-100 text-emerald-700 rounded-lg text-xs font-bold">{apiHealth === null ? 'Checking' : apiHealth ? 'Responding' : 'Unavailable'}</span>
            </div>
            <div className="flex justify-between items-center p-4 bg-slate-50 dark:bg-slate-800/50 rounded-xl">
              <div>
                <p className="font-bold text-slate-700 dark:text-slate-200">AI Diagnostic Engine</p>
                <p className="text-sm text-slate-500 dark:text-slate-400">TensorFlow/Sklearn</p>
              </div>
              <span className="px-3 py-1 bg-emerald-100 text-emerald-700 rounded-lg text-xs font-bold">Release status not monitored</span>
            </div>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700">
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2">
            <Database className="text-purple-500" size={20}/> Database Connectivity
          </h2>
          <div className="space-y-4">
            <div className="flex justify-between items-center p-4 bg-slate-50 dark:bg-slate-800/50 rounded-xl border border-slate-100 dark:border-slate-700/60">
              <div>
                <p className="font-bold text-slate-700 dark:text-slate-200">Firestore (Cloud)</p>
                <p className="text-sm text-slate-500 dark:text-slate-400">Throughput telemetry not configured</p>
              </div>
              <span className="px-3 py-1 bg-emerald-100 text-emerald-700 rounded-lg text-xs font-bold">Not independently monitored</span>
            </div>
            <div className="flex justify-between items-center p-4 bg-slate-50 dark:bg-slate-800/50 rounded-xl border border-slate-100 dark:border-slate-700/60">
              <div>
                <p className="font-bold text-slate-700 dark:text-slate-200">Firebase Auth</p>
                <p className="text-sm text-slate-500 dark:text-slate-400">Identity Provider</p>
              </div>
              <span className="px-3 py-1 bg-emerald-100 text-emerald-700 rounded-lg text-xs font-bold">Not independently monitored</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

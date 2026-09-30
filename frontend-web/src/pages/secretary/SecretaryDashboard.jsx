import React, { useState, useEffect } from 'react';
import StatCard from '../../components/ui/StatCard';
import { Calendar, Users, FileCheck, Activity } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { FrontendAPI } from '../../services/api';
import { collection, onSnapshot } from 'firebase/firestore';
import { db } from '../../lib/firebase';

export default function SecretaryDashboard() {
  const navigate = useNavigate();

  const [stats, setStats] = useState({ todayAppts: 0, pendingAppts: 0, pendingRecords: 0, totalPatients: 0 });
  const [upcoming, setUpcoming] = useState([]);
  const [pendingRequests, setPendingRequests] = useState([]);

  useEffect(() => {
    let unsubscribe;

    async function loadDashboard() {
      try {
        const [patients, reqs, apptsData] = await Promise.all([
          FrontendAPI.getPatients(),
          FrontendAPI.getRequests(),
          FrontendAPI.getAppointments()
        ]);
        
        const pendingRecs = (reqs || []).filter(r => r.status !== 'Released');
        setPendingRequests(pendingRecs.slice(0, 5));

        const updateWithAppointments = (appts) => {
          const list = Array.isArray(appts) ? appts : [];
          const pendingAppts = list.filter(a => {
            const s = (a.status || '').toLowerCase();
            return s === 'pending' || s === 'pending approval';
          });
          
          setStats({
            todayAppts: list.length,
            pendingAppts: pendingAppts.length,
            pendingRecords: pendingRecs.length,
            totalPatients: (patients || []).length
          });
          
          const confirmedAppts = list.filter(a => {
            const s = (a.status || '').toLowerCase();
            return s === 'confirmed' || s === 'approved';
          });
          confirmedAppts.sort((a, b) => {
            const dateA = new Date(`${a.date} ${a.time}`);
            const dateB = new Date(`${b.date} ${b.time}`);
            return dateA - dateB;
          });
          
          setUpcoming(confirmedAppts.slice(0, 5));
        };

        // Populate immediately from REST API
        if (apptsData) {
          updateWithAppointments(apptsData);
        }

        // Real-time listener enhancement
        try {
          unsubscribe = onSnapshot(collection(db, 'appointments'), (snapshot) => {
            const liveAppts = snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
            updateWithAppointments(liveAppts);
          }, (err) => {
            console.warn("Firestore snapshot unavailable on dashboard, using REST API data:", err);
          });
        } catch (e) {
          console.warn("Firestore snapshot init failed:", e);
        }
      } catch (err) {
        console.error("Dashboard fetch error:", err);
      }
    }
    loadDashboard();

    return () => {
      if (unsubscribe) unsubscribe();
    };
  }, []);

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Secretary Overview</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Manage today's clinic flow and administrative tasks.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard title="Total Appointments" value={stats.todayAppts} icon={Calendar} trend="up" trendValue="15%" />
        <StatCard title="Pending Appointments" value={stats.pendingAppts} icon={Users} trend="down" trendValue="2%" />
        <StatCard title="Pending Records" value={stats.pendingRecords} icon={FileCheck} trend="up" trendValue="5%" />
        <StatCard title="Total Patients" value={stats.totalPatients} icon={Activity} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60">
          <div className="flex justify-between items-center mb-6">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <Calendar className="text-teal-600" size={20} />
              Upcoming Scheduled
            </h2>
            <button onClick={() => navigate('/secretary/appointments')} className="text-sm font-medium text-teal-600 hover:text-teal-800 transition-colors">View Schedule</button>
          </div>
          <div className="space-y-4">
            {upcoming.length === 0 ? (
              <p className="text-sm text-slate-500 dark:text-slate-400 text-center py-4">No upcoming appointments.</p>
            ) : (
              upcoming.map((appt, i) => (
                <div key={i} className="p-4 bg-slate-50 dark:bg-slate-800/50 rounded-xl border border-slate-100 dark:border-slate-700/60 flex justify-between items-center">
                  <div>
                    <span className="text-sm font-bold text-slate-800 dark:text-slate-100">{appt.patientName || appt.patient || 'Unknown Patient'}</span>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{appt.doctor || 'Any Doctor'} • {appt.time || 'Time TBD'}</p>
                  </div>
                  <span className="text-xs font-bold text-teal-700 bg-teal-100 px-2 py-1 rounded">Scheduled</span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60">
          <div className="flex justify-between items-center mb-6">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <FileCheck className="text-teal-600" size={20} />
              Action Required: Records
            </h2>
            <button onClick={() => navigate('/secretary/requests')} className="text-sm font-medium text-teal-600 hover:text-teal-800 transition-colors">View All</button>
          </div>
          <div className="space-y-3">
            {pendingRequests.length === 0 ? (
              <p className="text-sm text-slate-500 dark:text-slate-400 text-center py-4">No pending requests.</p>
            ) : (
              pendingRequests.map(req => (
              <div key={req.id} className="flex gap-4 items-center justify-between p-3 hover:bg-slate-50 dark:bg-slate-800/50 rounded-lg transition-colors border border-transparent hover:border-slate-100 dark:border-slate-700/60">
                <div>
                  <p className="text-sm font-bold text-slate-800 dark:text-slate-100">{req.patient}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">{req.type} • {req.id}</p>
                </div>
                <button className="px-3 py-1.5 bg-teal-50 text-teal-700 rounded-md text-xs font-bold hover:bg-teal-100 transition-colors">Process</button>
              </div>
            )))}
          </div>
        </div>
      </div>
    </div>
  );
}

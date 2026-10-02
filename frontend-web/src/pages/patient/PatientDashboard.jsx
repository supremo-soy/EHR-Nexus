import React, { useState, useEffect } from 'react';
import StatCard from '../../components/ui/StatCard';
import { Calendar, Activity, ClipboardList, BellRing } from 'lucide-react';
import VitalsChart from '../../components/dashboard/VitalsChart';
import { useNavigate } from 'react-router-dom';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import Skeleton from '../../components/ui/Skeleton';
import EmptyState from '../../components/ui/EmptyState';
import { formatDoctorName } from '../../utils/clinicalFormatters';

export default function PatientDashboard() {
  const navigate = useNavigate();

  const { currentUser } = useAuth();
  const [stats, setStats] = useState({ appointments: 0, diagnoses: 0, orders: 0, visits: 0 });
  const [nextAppointment, setNextAppointment] = useState(null);
  const [activeOrders, setActiveOrders] = useState([]);
  const [consultations, setConsultations] = useState([]);
  const [loading, setLoading] = useState(true);

  const parseVitalsFromConsultations = (conlist) => {
    if (!conlist || conlist.length === 0) return [];
    const validPoints = [];
    conlist.forEach(c => {
      const objText = c.soap?.objective || '';
      const bpMatch = objText.match(/(?:bp|blood pressure|pressure)[:\s]*(\d+\/\d+)/i);
      const hrMatch = objText.match(/(?:hr|heart rate|pulse)[:\s]*(\d+)/i);
      const sugarMatch = objText.match(/(?:sugar|glucose)[:\s]*(\d+)/i);
      const tempMatch = objText.match(/(?:temp|temperature)[:\s]*(\d+(?:\.\d+)?)/i);

      let systolic = null;
      let diastolic = null;
      if (bpMatch) {
        const [sys, dia] = bpMatch[1].split('/').map(Number);
        if (sys && dia) {
          systolic = sys;
          diastolic = dia;
        }
      }

      const hr = hrMatch ? parseInt(hrMatch[1], 10) : null;
      const sugar = sugarMatch ? parseInt(sugarMatch[1], 10) : null;
      const temp = tempMatch ? parseFloat(tempMatch[1]) : null;

      if (systolic !== null || hr !== null || sugar !== null || temp !== null) {
        validPoints.push({
          date: c.date || (c.created_at ? new Date(c.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : 'Recent'),
          systolic,
          diastolic,
          hr,
          sugar,
          temp
        });
      }
    });
    return validPoints.reverse();
  };

  useEffect(() => {
    async function loadDashboard() {
      if (!currentUser) return;
      setLoading(true);
      try {
        const [appts, ordersRes, consultations] = await Promise.all([
          FrontendAPI.getAppointments(),
          FrontendAPI.getOrders(),
          FrontendAPI.getConsultations(currentUser.uid)
        ]);
        
        const myAppts = appts.filter(a => a.patientId === currentUser.uid || a.patientEmail === currentUser.email);
        const myOrders = ordersRes.filter(o => o.patientId === currentUser.uid || o.patient === currentUser.displayName || o.patient === currentUser.email);
        
        setStats({
          appointments: myAppts.filter(a => a.status !== 'cancelled').length,
          diagnoses: consultations.length, // Simplified for prototype
          orders: myOrders.length,
          visits: consultations.length
        });
        
        setConsultations(consultations);
        
        const upcoming = myAppts.filter(a => a.status === 'confirmed' || a.status === 'pending');
        if (upcoming.length > 0) {
          setNextAppointment(upcoming[0]);
        }
        
        setActiveOrders(myOrders.slice(0, 3));
      } catch (err) {
        console.error("Dashboard fetch error:", err);
      } finally {
        setLoading(false);
      }
    }
    loadDashboard();
  }, [currentUser]);

  if (loading) {
    return (
      <div className="space-y-8">
        <Skeleton.StatCard count={4} />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <Skeleton.Card />
          <Skeleton.Card />
        </div>
        <Skeleton.Chart />
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Patient Overview</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Good morning, {currentUser?.displayName || currentUser?.email?.split('@')[0] || 'Patient'}. Here is your health summary.</p>
        </div>
        <button 
          onClick={() => navigate('/patient/appointments')}
          className="px-4 py-2 bg-blue-600 text-white rounded-xl hover:bg-blue-700 transition-colors shadow-sm font-medium"
        >
          Request Appointment
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard title="Upcoming Appointments" value={stats.appointments} icon={Calendar} />
        <StatCard title="Recent Diagnoses" value={stats.diagnoses} icon={Activity} />
        <StatCard title="Active Orders" value={stats.orders} icon={ClipboardList} />
        <StatCard title="Total Visits" value={stats.visits} icon={Activity} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60">
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-6 flex items-center gap-2">
            <Calendar className="text-blue-500" size={20} />
            Next Appointment
          </h2>
          <div className="p-4 bg-slate-50 dark:bg-slate-900/50 rounded-xl border border-slate-100 dark:border-slate-800/80">
            {nextAppointment ? (
              <>
                <div className="flex justify-between items-start mb-2">
                  <span className="text-sm font-bold text-slate-800 dark:text-slate-100">{nextAppointment.specialty || nextAppointment.type}</span>
                  <span className={`text-xs font-bold px-2 py-1 rounded ${
                    nextAppointment.status === 'confirmed' 
                      ? 'text-blue-600 bg-blue-100 dark:text-blue-400 dark:bg-blue-950/40' 
                      : 'text-slate-600 dark:text-slate-300 bg-slate-200 dark:text-slate-400 dark:bg-slate-700'
                  }`}>
                    {nextAppointment.status}
                  </span>
                </div>
                <p className="text-sm text-slate-600 dark:text-slate-300">{nextAppointment.doctor ? formatDoctorName(nextAppointment.doctor) : 'Any Available Doctor'}</p>
                <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">{nextAppointment.date} at {nextAppointment.time}</p>
              </>
            ) : (
              <EmptyState 
                type="appointments"
                title="No Appointments Scheduled"
                description="You have no upcoming consults or follow-ups scheduled."
                className="py-4"
              />
            )}
          </div>
        </div>

        <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60">
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-6 flex items-center gap-2">
            <ClipboardList className="text-blue-500" size={20} />
            Active Doctor's Orders
          </h2>
          <div className="space-y-3">
            {activeOrders.length === 0 ? (
              <EmptyState 
                type="orders"
                title="No Active Orders"
                description="Your doctor has not prescribed any active orders or laboratory tests."
                className="py-4"
              />
            ) : (
              activeOrders.map((order, i) => (
                <div key={order.id || i} className="flex gap-3 items-start p-3 hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700/30 rounded-lg transition-colors border border-transparent hover:border-slate-100 dark:border-slate-700/60 dark:hover:border-slate-700/50">
                  <div className="w-2 h-2 mt-1.5 rounded-full bg-blue-500 flex-shrink-0"></div>
                  <div>
                    <p className="text-sm text-slate-700 dark:text-slate-200 font-medium">{order.text || `${order.type} - ${order.details || order.name || order.test}`}</p>
                    <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">{order.date || 'Recently added'}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      <VitalsChart vitalsHistory={parseVitalsFromConsultations(consultations)} />
    </div>
  );
}

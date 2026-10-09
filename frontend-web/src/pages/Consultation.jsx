import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { PlayCircle, Clock, CheckCircle2, User, FileText, Loader2, Calendar, Search } from 'lucide-react';
import { FrontendAPI } from '../services/api';
import ConsultationCard from '../components/consultations/ConsultationCard';

export default function Consultation() {
  const navigate = useNavigate();
  const [queue, setQueue] = useState([]);
  const [loading, setLoading] = useState(true);

  const [activeTab, setActiveTab] = useState('queue');
  const [history, setHistory] = useState([]);
  const [orders, setOrders] = useState([]);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');



  const fetchQueue = useCallback(() => {
    setLoading(true);
    FrontendAPI.getAppointments().then(res => {
      const today = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'Asia/Manila',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit'
      }).format(new Date());
      const validQueue = res.filter(app => {
        // Only show pending/approved/confirmed for the queue, completed go to history
        const isActive = app.status === 'confirmed' || app.status === 'approved' || app.status === 'pending';
        let appDateStr = '';
        if (app.date) {
          if (typeof app.date === 'string') {
            appDateStr = app.date.split('T')[0];
          } else if (app.date._seconds) {
            appDateStr = new Date(app.date._seconds * 1000).toISOString().split('T')[0];
          } else {
            appDateStr = new Date(app.date).toISOString().split('T')[0];
          }
        }
        return isActive && appDateStr === today;
      });

      // Sort by time
      validQueue.sort((a, b) => {
        if (!a.time) return 1;
        if (!b.time) return -1;
        return a.time.localeCompare(b.time);
      });
      setQueue(validQueue);
      setLoading(false);
    });
  }, []);

  const fetchHistory = useCallback(() => {
    setLoading(true);
    Promise.all([FrontendAPI.getDoctorConsultations(startDate, endDate), FrontendAPI.getOrders()]).then(([consRes, ordersRes]) => {
      setHistory(consRes);
      setOrders(Array.isArray(ordersRes) ? ordersRes : []);
      setLoading(false);
    }).catch(err => {
      console.error("Failed to fetch history or orders", err);
      setLoading(false);
    });
  }, [startDate, endDate]);
  useEffect(() => {
    if (activeTab === 'queue') {
      fetchQueue();
    } else {
      fetchHistory();
    }
  }, [activeTab, fetchHistory, fetchQueue]);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64 text-slate-400">
        <Loader2 className="animate-spin" size={32} />
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in duration-500">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Consultations</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Manage your active queue and view consultation history.</p>
        </div>
      </div>

      <div className="flex space-x-1 bg-slate-100 dark:bg-slate-800 p-1 rounded-xl mb-6 max-w-sm">
        <button
          onClick={() => setActiveTab('queue')}
          className={`flex-1 py-2 text-sm font-bold rounded-lg transition-all ${
            activeTab === 'queue'
              ? 'bg-white dark:bg-slate-700 text-primary shadow-sm'
              : 'text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200 hover:bg-slate-200/50 dark:hover:bg-slate-700/50'
          }`}
        >
          Active Queue
        </button>
        <button
          onClick={() => setActiveTab('history')}
          className={`flex-1 py-2 text-sm font-bold rounded-lg transition-all ${
            activeTab === 'history'
              ? 'bg-white dark:bg-slate-700 text-primary shadow-sm'
              : 'text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200 hover:bg-slate-200/50 dark:hover:bg-slate-700/50'
          }`}
        >
          History
        </button>
      </div>

      {activeTab === 'queue' ? (
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
          <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50/50 flex items-center justify-between">
            <h2 className="font-bold text-slate-700 dark:text-slate-200 flex items-center gap-2">
              <Clock size={18} className="text-primary" />
              Today's Schedule
            </h2>
            <span className="text-sm font-medium text-slate-500 dark:text-slate-400">{queue.length} Waiting</span>
          </div>
        
          <div className="divide-y divide-slate-100">
          {queue.map((patient, idx) => (
            <div key={idx} className="p-6 flex items-center justify-between hover:bg-slate-50 dark:bg-slate-800/50 transition-colors group">
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-lg">
                  <User size={24} />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100">{patient.name || patient.patientName || patient.patient_name || patient.patient}</h3>
                  <div className="flex items-center gap-3 mt-1 text-sm text-slate-500 dark:text-slate-400">
                    <span className="flex items-center gap-1"><Clock size={14} /> {patient.time}</span>
                    <span className="flex items-center gap-1"><FileText size={14} /> {patient.type}</span>
                  </div>
                </div>
              </div>
              
              <div className="flex items-center gap-4">
                {patient.status === 'completed' ? (
                  <span className="px-3 py-1 bg-success/10 text-success text-sm font-bold rounded-full flex items-center gap-1">
                    <CheckCircle2 size={16} /> Completed
                  </span>
                ) : (
                  <button 
                    onClick={() => navigate(`/workspace/${patient.patientId || patient.patient_id || patient.id}/overview?appointmentId=${encodeURIComponent(patient.id)}`)}
                    className="flex items-center gap-2 px-6 py-2.5 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold opacity-90 group-hover:opacity-100"
                  >
                    <PlayCircle size={18} />
                    Start Session
                  </button>
                )}
              </div>
            </div>
          ))}
          
          {queue.length === 0 && (
            <div className="p-12 text-center flex flex-col items-center justify-center text-slate-500 dark:text-slate-400">
              <CheckCircle2 size={48} className="text-slate-300 mb-4" />
              <p className="text-xl font-bold text-slate-700 dark:text-slate-200">No patients in the queue.</p>
              <p className="mt-2 text-slate-500 dark:text-slate-400">You can add new appointments from the Appointments tab.</p>
            </div>
          )}
        </div>
      </div>
      ) : (
        <div className="animate-in fade-in duration-300">
          <div className="flex flex-col md:flex-row gap-4 mb-6 bg-white dark:bg-slate-800 p-4 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm items-end">
            <div className="flex-1 w-full">
              <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Start Date</label>
              <div className="relative">
                <Calendar className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
                <input 
                  type="date" 
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="w-full pl-10 pr-4 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-sm"
                />
              </div>
            </div>
            <div className="flex-1 w-full">
              <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">End Date</label>
              <div className="relative">
                <Calendar className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
                <input 
                  type="date" 
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="w-full pl-10 pr-4 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-sm"
                />
              </div>
            </div>
            <button 
              onClick={fetchHistory}
              className="px-6 py-2 bg-primary text-white rounded-lg font-bold hover:bg-primary/90 flex items-center gap-2 h-10 w-full md:w-auto justify-center"
            >
              <Search size={16} /> Filter
            </button>
          </div>

          <div className="space-y-6">
            {history.length > 0 ? history.map(cons => (
              <ConsultationCard key={cons.id} consultation={cons} orders={orders.filter(o => o.patientId === cons.patientId)} />
            )) : (
              <div className="p-12 text-center flex flex-col items-center justify-center text-slate-500 bg-white rounded-2xl border">
                <FileText size={48} className="text-slate-300 mb-4" />
                <p className="text-xl font-bold text-slate-700">No completed consultations found.</p>
                <p className="mt-2 text-slate-500">Try adjusting your date filters.</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}


import React, { useState, useEffect } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import { Calendar as CalendarIcon, Clock, CheckCircle, XCircle, Search, List, ChevronLeft, ChevronRight } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { collection, onSnapshot } from 'firebase/firestore';
import { db } from '../../lib/firebase';
import NewAppointmentModal from '../../components/appointments/NewAppointmentModal';
import { Plus } from 'lucide-react';

export default function SecretaryAppointments() {
  const { addToast } = useToast();

  const [allAppointments, setAllAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isNewAppointmentOpen, setIsNewAppointmentOpen] = useState(false);
  const [currentDate, setCurrentDate] = useState(new Date());
  const [searchTerm, setSearchTerm] = useState('');

  const fetchAppointments = async () => {
    setLoading(true);
    try {
      const data = await FrontendAPI.getAppointments();
      setAllAppointments(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error("Failed to load appointments:", err);
      addToast('Failed to load appointments', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAppointments();

    let unsubscribe = () => {};
    try {
      unsubscribe = onSnapshot(collection(db, 'appointments'), (snapshot) => {
        const data = snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
        setAllAppointments(data);
        setLoading(false);
      }, (err) => {
        console.warn("Firestore real-time subscription unavailable, using REST API:", err);
      });
    } catch (err) {
      console.warn("Firestore listener initialization failed:", err);
    }

    return () => unsubscribe();
  }, []);

  const [view, setView] = useState('list'); // 'list' or 'calendar'
  const [calendarView, setCalendarView] = useState('monthly'); // 'monthly' or 'weekly'

  const getStartOfWeek = (date) => {
    const d = new Date(date);
    const day = d.getDay();
    const diff = d.getDate() - day;
    return new Date(d.setDate(diff));
  };

  const renderWeeklyView = () => {
    const startOfWeek = getStartOfWeek(currentDate);
    const weekDays = Array.from({ length: 7 }, (_, i) => {
      const d = new Date(startOfWeek);
      d.setDate(startOfWeek.getDate() + i);
      return d;
    });

    return (
      <div className="flex flex-col flex-1 h-full bg-white dark:bg-slate-800">
        <div className="grid grid-cols-7 border-b border-slate-100 dark:border-slate-700/60 bg-white dark:bg-slate-800">
          {weekDays.map((day, i) => (
            <div key={i} className="py-3 text-center border-r border-slate-100 dark:border-slate-700/60 last:border-0">
              <span className="text-xs font-bold text-slate-400 uppercase tracking-wider block">{daysOfWeek[i]}</span>
              <span className={`text-sm font-bold mt-1 inline-flex w-7 h-7 items-center justify-center rounded-full ${
                day.toDateString() === new Date().toDateString() ? 'bg-teal-600 text-white shadow-sm' : 'text-slate-700 dark:text-slate-200'
              }`}>{day.getDate()}</span>
            </div>
          ))}
        </div>
        <div className="grid grid-cols-7 flex-1 bg-slate-50/50 min-h-[400px]">
          {weekDays.map((day, i) => {
            const dateStr = day.toISOString().split('T')[0];
            const dayAppointments = allAppointments.filter(a => a.date === dateStr);
            return (
              <div key={i} className="border-r border-slate-100 dark:border-slate-700/60 last:border-0 p-2 bg-white dark:bg-slate-800 flex flex-col gap-2 overflow-y-auto max-h-[450px]">
                {dayAppointments.map(app => (
                  <div key={app.id} className="p-2 rounded-lg border text-xs bg-white dark:bg-slate-800 hover:shadow-sm transition-all border-slate-200 dark:border-slate-700">
                    <div className="font-bold text-slate-800 dark:text-slate-100 truncate">{app.patientName || app.patient}</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5">{app.time}</div>
                    <div className="text-[9px] font-semibold mt-1 px-1.5 py-0.5 rounded bg-slate-50 dark:bg-slate-800/50 w-max border">{app.type}</div>
                    <div className="mt-1">
                      <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold ${
                        app.status === 'confirmed' || app.status === 'approved' ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'
                      }`}>{app.status}</span>
                    </div>
                  </div>
                ))}
                {dayAppointments.length === 0 && (
                  <div className="text-[10px] text-slate-400 text-center py-8">Free</div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  const handleApprove = async (id) => {
    try {
      await FrontendAPI.updateAppointment(id, { status: 'confirmed' });
      setAllAppointments(prev => prev.map(a => a.id === id ? { ...a, status: 'confirmed' } : a));
      addToast(`Appointment approved and added to calendar.`, 'success');
      fetchAppointments();
    } catch (err) {
      addToast('Failed to approve appointment.', 'error');
    }
  };

  const handleDecline = async (id) => {
    try {
      await FrontendAPI.updateAppointment(id, { status: 'cancelled' });
      setAllAppointments(prev => prev.map(a => a.id === id ? { ...a, status: 'cancelled' } : a));
      addToast(`Appointment request declined.`, 'info');
      fetchAppointments();
    } catch (err) {
      addToast('Failed to decline appointment.', 'error');
    }
  };

  const filteredAppointments = allAppointments.filter(app => {
    if (!searchTerm.trim()) return true;
    const term = searchTerm.toLowerCase();
    const name = (app.patientName || app.patient || '').toLowerCase();
    const doc = (app.doctorName || app.doctor || '').toLowerCase();
    const type = (app.type || '').toLowerCase();
    return name.includes(term) || doc.includes(term) || type.includes(term);
  });

  const pendingRequests = filteredAppointments.filter(app => {
    const s = (app.status || '').toLowerCase();
    return s === 'pending' || s === 'pending approval';
  });
  const scheduledAppointments = filteredAppointments.filter(app => {
    const s = (app.status || '').toLowerCase();
    return s === 'confirmed' || s === 'approved';
  });

  const handlePrevMonth = () => setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1));
  const handleNextMonth = () => setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1));
  const handleToday = () => setCurrentDate(new Date());

  const daysOfWeek = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const year = currentDate.getFullYear();
  const month = currentDate.getMonth();
  const firstDay = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const calendarDays = Array.from({ length: daysInMonth }, (_, i) => i + 1);
  const emptyStart = Array.from({ length: firstDay }, (_, i) => i);
  const totalCells = emptyStart.length + calendarDays.length;
  const remainingCells = totalCells % 7 === 0 ? 0 : 7 - (totalCells % 7);
  const emptyEnd = Array.from({ length: remainingCells }, (_, i) => i);
  
  const realToday = new Date();

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Appointment Management</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Review requests, schedule patients, and manage calendars.</p>
        </div>
        <div className="flex gap-3">
          <button 
            onClick={() => setIsNewAppointmentOpen(true)}
            className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 transition-colors shadow-sm font-bold"
          >
            <Plus size={18} /> Book Appointment
          </button>
          {view === 'list' && (
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <input 
                type="text" 
                placeholder="Filter..." 
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-9 pr-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/10 text-sm" 
              />
            </div>
          )}
          <button 
            onClick={() => setView(view === 'list' ? 'calendar' : 'list')}
            className="flex items-center gap-2 px-4 py-2 bg-teal-600 text-white rounded-xl hover:bg-teal-700 transition-colors shadow-sm font-medium"
          >
            {view === 'list' ? <><CalendarIcon size={18} /> Calendar View</> : <><List size={18} /> List View</>}
          </button>
        </div>
      </div>

      {view === 'list' ? (
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 overflow-hidden">
          <div className="p-6 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50 dark:bg-slate-800/50">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Pending Requests</h2>
          </div>
          <div className="divide-y divide-slate-100">
            {pendingRequests.length === 0 && (
              <div className="p-8 text-center text-slate-500 dark:text-slate-400">All caught up! No pending requests.</div>
            )}
            {pendingRequests.map((req) => (
              <div key={req.id} className="p-6 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-slate-50 dark:bg-slate-800/50 transition-colors">
                <div className="flex items-start gap-4">
                  <div className="w-12 h-12 rounded-xl bg-teal-50 flex items-center justify-center text-teal-600 flex-shrink-0">
                    <Clock size={24} />
                  </div>
                  <div>
                    <h3 className="font-bold text-slate-800 dark:text-slate-100">{req.patientName || req.patient}</h3>
                    <p className="text-sm text-slate-500 dark:text-slate-400">Requested: {req.doctorName || req.doctor || 'Any Available'} • {req.type}</p>
                    <div className="flex items-center gap-4 mt-2 text-sm font-medium text-slate-600 dark:text-slate-300">
                      <span className="flex items-center gap-1.5"><CalendarIcon size={14} className="text-slate-400" /> {req.date}</span>
                      <span className="flex items-center gap-1.5"><Clock size={14} className="text-slate-400" /> Prefers {req.time}</span>
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <button 
                    onClick={() => handleApprove(req.id)}
                    className="px-4 py-2 bg-teal-600 text-white text-sm font-bold rounded-lg hover:bg-teal-700 transition-colors flex items-center gap-2"
                  >
                    <CheckCircle size={16} /> Approve & Schedule
                  </button>
                  <button 
                    onClick={() => handleDecline(req.id)}
                    className="px-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 text-sm font-bold rounded-lg hover:bg-slate-50 dark:bg-slate-800/50 transition-colors flex items-center gap-2"
                  >
                    <XCircle size={16} /> Decline
                  </button>
                </div>
              </div>
            ))}
          </div>
          
          <div className="p-6 border-y border-slate-100 dark:border-slate-700/60 bg-slate-50 dark:bg-slate-800/50 mt-8">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Scheduled Appointments</h2>
          </div>
          <div className="divide-y divide-slate-100">
            {scheduledAppointments.length === 0 && (
              <div className="p-8 text-center text-slate-500 dark:text-slate-400">No scheduled appointments.</div>
            )}
            {scheduledAppointments.map((app) => (
              <div key={app.id} className="p-6 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-slate-50 dark:bg-slate-800/50 transition-colors border-l-4 border-emerald-500">
                <div className="flex items-start gap-4">
                  <div className="w-12 h-12 rounded-xl bg-slate-100 flex items-center justify-center text-slate-600 dark:text-slate-300 flex-shrink-0">
                    <CalendarIcon size={24} />
                  </div>
                  <div>
                    <h3 className="font-bold text-slate-800 dark:text-slate-100">{app.patientName || app.patient}</h3>
                    <p className="text-sm text-slate-500 dark:text-slate-400">With: {app.doctorName || app.doctor} • {app.type}</p>
                    <div className="flex items-center gap-4 mt-2 text-sm font-bold text-emerald-600">
                      <span className="flex items-center gap-1.5"><CalendarIcon size={14} /> {app.date}</span>
                      <span className="flex items-center gap-1.5"><Clock size={14} /> {app.time}</span>
                    </div>
                  </div>
                </div>
                <div>
                  <span className="px-3 py-1 bg-emerald-100 text-emerald-700 text-xs font-bold rounded-full">Confirmed</span>
                </div>
              </div>
            ))}
          </div>

        </div>
      ) : (
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 overflow-hidden flex flex-col">
          <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 flex items-center justify-between bg-slate-50 dark:bg-slate-800/50">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 flex items-center gap-4">
              {currentDate.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })}
              <div className="flex bg-slate-200 rounded-lg p-0.5 text-xs shadow-inner">
                <button onClick={() => setCalendarView('monthly')} className={`px-3 py-1 rounded font-bold transition-all ${calendarView === 'monthly' ? 'bg-white dark:bg-slate-800 text-teal-700 shadow-sm' : 'text-slate-500 dark:text-slate-400'}`}>Monthly</button>
                <button onClick={() => setCalendarView('weekly')} className={`px-3 py-1 rounded font-bold transition-all ${calendarView === 'weekly' ? 'bg-white dark:bg-slate-800 text-teal-700 shadow-sm' : 'text-slate-500 dark:text-slate-400'}`}>Weekly</button>
              </div>
            </h2>
            <div className="flex gap-2">
              <button onClick={handlePrevMonth} className="p-2 text-slate-500 dark:text-slate-400 hover:bg-slate-200 rounded-lg transition-colors"><ChevronLeft size={20} /></button>
              <button onClick={handleToday} className="px-4 py-2 text-sm font-bold text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:bg-slate-800/50 rounded-lg transition-colors">Today</button>
              <button onClick={handleNextMonth} className="p-2 text-slate-500 dark:text-slate-400 hover:bg-slate-200 rounded-lg transition-colors"><ChevronRight size={20} /></button>
            </div>
          </div>
          {calendarView === 'weekly' ? renderWeeklyView() : (
            <>
              <div className="grid grid-cols-7 border-b border-slate-100 dark:border-slate-700/60 bg-white dark:bg-slate-800">
                {daysOfWeek.map(day => (
                  <div key={day} className="py-3 text-center text-xs font-bold text-slate-400 uppercase tracking-wider border-r border-slate-100 dark:border-slate-700/60 last:border-0">
                    {day}
                  </div>
                ))}
              </div>
              <div className="grid grid-cols-7 flex-1 min-h-[500px] bg-slate-50/50">
                {emptyStart.map((_, i) => (
                  <div key={`empty-start-${i}`} className="border-r border-b border-slate-100 dark:border-slate-700/60 p-2 min-h-[100px] opacity-50 bg-slate-100/50"></div>
                ))}
                
                {calendarDays.map((day) => {
                  const currentCellDate = new Date(year, month, day);
                  const cellDateStr = new Date(currentCellDate.getTime() - (currentCellDate.getTimezoneOffset() * 60000)).toISOString().split('T')[0];
                  const dayAppointments = allAppointments.filter(app => app.date === cellDateStr);
                  
                  const isToday = day === realToday.getDate() && month === realToday.getMonth() && year === realToday.getFullYear();
                  
                  return (
                    <div key={day} className={`border-r border-b border-slate-100 dark:border-slate-700/60 p-2 min-h-[100px] transition-colors hover:bg-slate-50 dark:bg-slate-800/50 cursor-pointer ${isToday ? 'bg-teal-50/30' : 'bg-white dark:bg-slate-800'}`}>
                      <div className="flex justify-between items-start">
                        <span className={`text-sm font-bold w-7 h-7 flex items-center justify-center rounded-full ${isToday ? 'bg-teal-600 text-white shadow-sm' : 'text-slate-700 dark:text-slate-200'}`}>
                          {day}
                        </span>
                      </div>
                      {dayAppointments.length > 0 && (
                        <div className="mt-2 space-y-1">
                          {dayAppointments.slice(0, 3).map((app, idx) => (
                            <div key={idx} className={`text-xs px-2 py-1 rounded border font-medium truncate ${
                              app.status === 'confirmed' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 
                              'bg-amber-50 text-amber-700 border-amber-200'
                            }`}>
                              {app.time} - {app.patientName || app.patient}
                            </div>
                          ))}
                          {dayAppointments.length > 3 && (
                            <div className="text-xs text-center text-slate-500 dark:text-slate-400 font-medium">
                              +{dayAppointments.length - 3} more
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
                
                {emptyEnd.map((_, i) => (
                  <div key={`empty-end-${i}`} className="border-r border-b border-slate-100 dark:border-slate-700/60 p-2 min-h-[100px] opacity-50 bg-slate-100/50"></div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      <NewAppointmentModal 
        isOpen={isNewAppointmentOpen}
        onClose={() => setIsNewAppointmentOpen(false)}
        onAppointmentCreated={(newApp) => {
          fetchAppointments();
          addToast('Appointment booked successfully.', 'success');
        }}
      />
    </div>
  );
}

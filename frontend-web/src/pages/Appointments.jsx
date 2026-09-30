import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Calendar as CalendarIcon, Clock, User, Check, X, Loader2, Video, RefreshCw } from 'lucide-react';
import { cn } from '../lib/utils';
import { FrontendAPI } from '../services/api';
import { collection, onSnapshot } from 'firebase/firestore';
import { db } from '../lib/firebase';
import { useToast } from '../components/ui/ToastProvider';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';

export default function Appointments() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [view, setView] = useState('daily');
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [currentDate, setCurrentDate] = useState(new Date());

  const fetchAppointments = async () => {
    setLoading(true);
    try {
      const res = await FrontendAPI.getAppointments();
      setAppointments(Array.isArray(res) ? res : []);
    } catch (err) {
      console.error("Failed to load appointments:", err);
      addToast('Failed to fetch appointments', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAppointments();

    let unsubscribe = () => {};
    try {
      unsubscribe = onSnapshot(collection(db, 'appointments'), (snapshot) => {
        const live = snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
        setAppointments(live);
      }, (err) => {
        console.warn("Firestore snapshot unavailable for doctor, using REST API:", err);
      });
    } catch (e) {
      console.warn("Firestore listener initialization failed:", e);
    }

    return () => unsubscribe();
  }, []);

  const handleApprove = async (id) => {
    try {
      await FrontendAPI.updateAppointment(id, { status: 'confirmed' });
      setAppointments(prev => prev.map(a => a.id === id ? { ...a, status: 'confirmed' } : a));
      addToast('Appointment request approved.', 'success');
      fetchAppointments();
    } catch (error) {
      addToast('Failed to approve appointment.', 'error');
    }
  };

  const handleDecline = async (id) => {
    try {
      await FrontendAPI.deleteAppointment(id);
      setAppointments(prev => prev.filter(a => a.id !== id));
      addToast('Appointment request declined.', 'info');
      fetchAppointments();
    } catch (error) {
      addToast('Failed to decline appointment.', 'error');
    }
  };

  const handlePrevDay = () => {
    const newDate = new Date(currentDate);
    newDate.setDate(newDate.getDate() - 1);
    setCurrentDate(newDate);
  };

  const handleNextDay = () => {
    const newDate = new Date(currentDate);
    newDate.setDate(newDate.getDate() + 1);
    setCurrentDate(newDate);
  };

  const handleToday = () => {
    setCurrentDate(new Date());
  };

  const parseTimeToSlot = (timeStr) => {
    if (!timeStr) return null;
    const str = String(timeStr).trim();
    const isPM = /pm/i.test(str);
    const isAM = /am/i.test(str);
    
    const [rawH] = str.split(':');
    let hour = parseInt(rawH, 10);
    if (isNaN(hour)) return null;

    if (isPM && hour < 12) hour += 12;
    if (isAM && hour === 12) hour = 0;

    const ampm = hour >= 12 ? 'PM' : 'AM';
    const hour12 = hour % 12 || 12;
    return `${hour12 < 10 ? '0' : ''}${hour12}:00 ${ampm}`;
  };

  const isSameDay = (appDateStr, targetDate) => {
    if (!appDateStr) return false;
    const targetStr = new Date(targetDate.getTime() - (targetDate.getTimezoneOffset() * 60000)).toISOString().split('T')[0];
    if (appDateStr === targetStr) return true;
    
    try {
      const parsed = new Date(appDateStr);
      if (!isNaN(parsed.getTime())) {
        const parsedStr = new Date(parsed.getTime() - (parsed.getTimezoneOffset() * 60000)).toISOString().split('T')[0];
        return parsedStr === targetStr;
      }
    } catch (_) {}
    return false;
  };

  const isConfirmed = (status) => {
    const s = String(status || '').toLowerCase();
    return s === 'confirmed' || s === 'approved';
  };

  const isPending = (status) => {
    const s = String(status || '').toLowerCase();
    return s === 'pending' || s === 'pending approval';
  };

  const dailyAppointments = appointments.filter(app => isSameDay(app.date, currentDate));
  
  const realToday = new Date();
  const isActuallyToday = currentDate.getDate() === realToday.getDate() && 
                          currentDate.getMonth() === realToday.getMonth() && 
                          currentDate.getFullYear() === realToday.getFullYear();

  const getStartOfWeek = (date) => {
    const d = new Date(date);
    const day = d.getDay();
    const diff = d.getDate() - day;
    return new Date(d.setDate(diff));
  };

  const renderWeeklyView = () => {
    const startOfWeek = getStartOfWeek(currentDate);
    const daysOfWeek = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    const weekDays = Array.from({ length: 7 }, (_, i) => {
      const d = new Date(startOfWeek);
      d.setDate(startOfWeek.getDate() + i);
      return d;
    });

    return (
      <div className="flex flex-col flex-1 h-full">
        <div className="grid grid-cols-7 border-b border-slate-100 dark:border-slate-700/60 bg-white dark:bg-slate-800">
          {weekDays.map((day, i) => (
            <div key={i} className="py-3 text-center border-r border-slate-100 dark:border-slate-700/60 last:border-0">
              <span className="text-xs font-bold text-slate-400 uppercase tracking-wider block">{daysOfWeek[i]}</span>
              <span className={`text-sm font-bold mt-1 inline-flex w-7 h-7 items-center justify-center rounded-full ${
                day.toDateString() === new Date().toDateString() ? 'bg-primary text-white shadow-sm' : 'text-slate-700 dark:text-slate-200'
              }`}>{day.getDate()}</span>
            </div>
          ))}
        </div>
        <div className="grid grid-cols-7 flex-1 bg-slate-50/50 min-h-[400px]">
          {weekDays.map((day, i) => {
            const dayAppointments = appointments.filter(a => isSameDay(a.date, day));
            return (
              <div key={i} className="border-r border-slate-100 dark:border-slate-700/60 last:border-0 p-2 bg-white dark:bg-slate-800 flex flex-col gap-2 overflow-y-auto max-h-[450px]">
                {dayAppointments.map(app => (
                  <div key={app.id} onClick={() => app.patientId && navigate(`/workspace/${app.patientId}`)} className={cn(
                    "p-2 rounded-lg border text-xs cursor-pointer hover:shadow-sm transition-all",
                    isConfirmed(app.status) ? "bg-primary/10 text-primary border-primary/20" : 
                    isPending(app.status) ? "bg-warning/10 text-warning-dark border-warning/20" : 
                    "bg-slate-50 dark:bg-slate-800/50 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700"
                  )}>
                    <div className="font-bold truncate">{app.patientName || app.patient}</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5">{app.time}</div>
                    <div className="text-[9px] font-semibold mt-1 px-1.5 py-0.5 rounded bg-white dark:bg-slate-800 w-max border">{app.type}</div>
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

  const renderMonthlyView = () => {
    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();
    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const calendarDays = Array.from({ length: daysInMonth }, (_, i) => i + 1);
    const daysOfWeek = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    
    // Create empty cells for start of month
    const emptyStart = Array.from({ length: firstDay }, (_, i) => i);
    
    // Calculate empty cells for end of month to complete the grid
    const totalCells = emptyStart.length + calendarDays.length;
    const remainingCells = totalCells % 7 === 0 ? 0 : 7 - (totalCells % 7);
    const emptyEnd = Array.from({ length: remainingCells }, (_, i) => i);
    
    return (
      <div className="flex flex-col flex-1 h-full">
        <div className="grid grid-cols-7 border-b border-slate-100 dark:border-slate-700/60 bg-white dark:bg-slate-800">
          {daysOfWeek.map(day => (
            <div key={day} className="py-3 text-center text-xs font-bold text-slate-400 uppercase tracking-wider border-r border-slate-100 dark:border-slate-700/60 last:border-0">
              {day}
            </div>
          ))}
        </div>
        <div className="grid grid-cols-7 flex-1 bg-slate-50/50">
          {emptyStart.map(i => (
            <div key={`empty-start-${i}`} className="border-r border-b border-slate-100 dark:border-slate-700/60 p-2 min-h-[100px] opacity-50 bg-white dark:bg-slate-800"></div>
          ))}
          {calendarDays.map(day => {
            const currentCellDate = new Date(year, month, day);
            const dayAppointments = appointments.filter(a => isSameDay(a.date, currentCellDate));
            const isToday = day === currentDate.getDate() && month === currentDate.getMonth() && year === currentDate.getFullYear();
            
            return (
              <div 
                key={day} 
                onClick={() => {
                  setCurrentDate(new Date(year, month, day));
                  setView('daily');
                }}
                className={`border-r border-b border-slate-100 dark:border-slate-700/60 p-2 min-h-[100px] transition-colors hover:bg-slate-50 dark:bg-slate-800/50 cursor-pointer ${isToday ? 'bg-primary/5' : 'bg-white dark:bg-slate-800'}`}
              >
                <div className="flex justify-between items-start">
                  <span className={`text-sm font-bold w-7 h-7 flex items-center justify-center rounded-full ${isToday ? 'bg-primary text-white shadow-sm' : 'text-slate-700 dark:text-slate-200'}`}>
                    {day}
                  </span>
                </div>
                <div className="mt-1 flex flex-col gap-1 overflow-hidden h-[70px]">
                  {dayAppointments.slice(0, 3).map(app => (
                    <div key={app.id} className={cn(
                      "text-[10px] px-1.5 py-0.5 rounded border truncate font-medium",
                      isConfirmed(app.status) ? "bg-primary/10 text-primary border-primary/20" : 
                      isPending(app.status) ? "bg-warning/10 text-warning-dark border-warning/20" : 
                      "bg-slate-100 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700"
                    )}>
                      {app.time} - {app.patientName || app.patient}
                    </div>
                  ))}
                  {dayAppointments.length > 3 && (
                    <div className="text-[10px] text-slate-500 dark:text-slate-400 font-medium pl-1">+{dayAppointments.length - 3} more</div>
                  )}
                </div>
              </div>
            );
          })}
          {emptyEnd.map(i => (
            <div key={`empty-end-${i}`} className="border-r border-b border-slate-100 dark:border-slate-700/60 p-2 min-h-[100px] opacity-50 bg-white dark:bg-slate-800"></div>
          ))}
        </div>
      </div>
    );
  };

  if (loading) {
    return (
      <div className="space-y-6 max-w-7xl mx-auto h-full flex flex-col">
        <Skeleton.StatCard count={3} />
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          <div className="lg:col-span-3">
            <Skeleton.Chart className="min-h-[400px]" />
          </div>
          <div>
            <Skeleton.Card className="h-full min-h-[400px]" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-7xl mx-auto h-full flex flex-col">
      
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Appointments</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Manage schedules, approve requests, and view daily agenda.</p>
        </div>
        <div className="flex gap-4">
          <div className="flex bg-slate-100 rounded-xl p-1 shadow-inner border border-slate-200 dark:border-slate-700/60">
            <button 
              onClick={() => setView('daily')}
              className={cn("px-5 py-1.5 text-sm font-bold rounded-lg transition-all", view === 'daily' ? "bg-white dark:bg-slate-800 text-primary shadow-sm" : "text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:text-slate-200")}
            >Daily</button>
            <button 
              onClick={() => setView('weekly')}
              className={cn("px-5 py-1.5 text-sm font-bold rounded-lg transition-all", view === 'weekly' ? "bg-white dark:bg-slate-800 text-primary shadow-sm" : "text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:text-slate-200")}
            >Weekly</button>
            <button 
              onClick={() => setView('monthly')}
              className={cn("px-5 py-1.5 text-sm font-bold rounded-lg transition-all", view === 'monthly' ? "bg-white dark:bg-slate-800 text-primary shadow-sm" : "text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:text-slate-200")}
            >Monthly</button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 flex-1">
        
        <div className="lg:col-span-2 bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden flex flex-col">
          <div className="p-6 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50/50 flex justify-between items-center">
            <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <CalendarIcon className="text-primary" /> {isActuallyToday ? 'Today, ' : ''}{currentDate.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
            </h2>
            <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400 font-bold">
              <button onClick={handlePrevDay} className="px-3 py-1 hover:bg-slate-200 rounded-lg transition-colors">&lt; Prev</button>
              <button onClick={handleToday} className="text-slate-800 dark:text-slate-100 bg-white dark:bg-slate-800 px-4 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 shadow-sm hover:bg-slate-50 dark:bg-slate-800/50 transition-colors">Today</button>
              <button onClick={handleNextDay} className="px-3 py-1 hover:bg-slate-200 rounded-lg transition-colors">Next &gt;</button>
              <button onClick={fetchAppointments} className="p-2 hover:bg-slate-200 dark:hover:bg-slate-700 rounded-lg transition-colors ml-1 text-slate-600 dark:text-slate-300" title="Refresh Appointments"><RefreshCw size={15} /></button>
            </div>
          </div>
          
          {view === 'monthly' ? renderMonthlyView() : view === 'weekly' ? renderWeeklyView() : (
            <div className="flex-1 overflow-y-auto p-6 space-y-4">
              {(() => {
                const standardSlots = [
                  '08:00 AM', '09:00 AM', '10:00 AM', '11:00 AM', 
                  '12:00 PM', '01:00 PM', '02:00 PM', '03:00 PM', 
                  '04:00 PM', '05:00 PM', '06:00 PM'
                ];
                const mappedSlots = new Set(standardSlots);
                const unmappedAppointments = dailyAppointments.filter(app => !mappedSlots.has(parseTimeToSlot(app.time)));

                return (
                  <>
                    {standardSlots.map((time) => (
                      <div key={time} className="flex gap-4">
                        <div className="w-20 text-right text-xs font-bold text-slate-400 pt-3">{time}</div>
                        <div className="flex-1 border-t border-slate-100 dark:border-slate-700/60 pt-2 pb-6 relative group">
                          {dailyAppointments.map(app => {
                            const matches = parseTimeToSlot(app.time) === time;
                            
                            return matches ? (
                            <div key={app.id} className={cn(
                              "relative mb-2 w-full p-4 rounded-xl border-l-4 shadow-sm transition-all hover:shadow-md z-10",
                              isConfirmed(app.status) ? "bg-primary/5 border-primary" : 
                              isPending(app.status) ? "bg-warning/10 border-warning-dark" : 
                              "bg-slate-50 dark:bg-slate-800/50 border-slate-300 opacity-60"
                            )}>
                              <div className="flex justify-between items-start">
                                <div>
                                  <p className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
                                    {app.patientName || app.patient}
                                    <button 
                                      onClick={() => app.patientId ? navigate(`/workspace/${app.patientId}`) : addToast('Patient ID missing', 'error')}
                                      className="text-slate-400 hover:text-primary transition-colors p-1 rounded hover:bg-white dark:bg-slate-800"
                                      title="View Patient Workspace"
                                    >
                                      <User size={14} />
                                    </button>
                                  </p>
                                  <div className="flex items-center gap-3 mt-1">
                                    <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">{app.time} • {app.type}</span>
                                    {isConfirmed(app.status) && (
                                       <span className="text-xs text-primary flex items-center gap-1 font-bold bg-primary/10 px-2 py-0.5 rounded-md">
                                         <Video size={12} /> Telehealth
                                       </span>
                                    )}
                                  </div>
                                </div>
                                {isPending(app.status) && (
                                  <div className="flex gap-1.5">
                                    <button onClick={() => handleApprove(app.id)} className="p-1.5 bg-white dark:bg-slate-800 rounded-lg shadow-sm text-success hover:bg-success/10 border border-slate-100 dark:border-slate-700/60 transition-colors" title="Approve"><Check size={16} /></button>
                                    <button onClick={() => handleDecline(app.id)} className="p-1.5 bg-white dark:bg-slate-800 rounded-lg shadow-sm text-danger hover:bg-danger/10 border border-slate-100 dark:border-slate-700/60 transition-colors" title="Decline"><X size={16} /></button>
                                  </div>
                                )}
                              </div>
                            </div>
                          ) : null})}
                        </div>
                      </div>
                    ))}

                    {unmappedAppointments.length > 0 && (
                      <div className="pt-4 border-t border-slate-200 dark:border-slate-700">
                        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3">Other Scheduled Times</h4>
                        <div className="space-y-2">
                          {unmappedAppointments.map(app => (
                            <div key={app.id} className={cn(
                              "p-4 rounded-xl border-l-4 shadow-sm",
                              isConfirmed(app.status) ? "bg-primary/5 border-primary" : 
                              isPending(app.status) ? "bg-warning/10 border-warning-dark" : 
                              "bg-slate-50 dark:bg-slate-800/50 border-slate-300"
                            )}>
                              <div className="flex justify-between items-start">
                                <div>
                                  <p className="font-bold text-slate-800 dark:text-slate-100">{app.patientName || app.patient}</p>
                                  <p className="text-xs text-slate-500 mt-1">{app.time} • {app.type}</p>
                                </div>
                                {isPending(app.status) && (
                                  <div className="flex gap-1.5">
                                    <button onClick={() => handleApprove(app.id)} className="p-1.5 bg-white dark:bg-slate-800 rounded-lg shadow-sm text-success" title="Approve"><Check size={16} /></button>
                                    <button onClick={() => handleDecline(app.id)} className="p-1.5 bg-white dark:bg-slate-800 rounded-lg shadow-sm text-danger" title="Decline"><X size={16} /></button>
                                  </div>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </>
                );
              })()}
            </div>
          )}
        </div>

        <div className="space-y-6">
          <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
            <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50/50">
              <h3 className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
                 <Clock size={18} className="text-primary" /> Pending Requests
              </h3>
            </div>
            <div className="p-6 space-y-4">
              {appointments.filter(a => isPending(a.status)).map(app => (
                <div key={app.id} className="p-4 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl shadow-sm relative overflow-hidden">
                  <div className="absolute top-0 left-0 w-1 h-full bg-warning-dark"></div>
                  <div className="flex items-center gap-2 mb-2">
                    <div className="w-8 h-8 rounded-full bg-slate-100 flex items-center justify-center">
                      <User size={14} className="text-slate-500 dark:text-slate-400" />
                    </div>
                    <span className="font-bold text-slate-800 dark:text-slate-100 text-sm">{app.patientName || app.patient}</span>
                  </div>
                  <div className="flex items-center gap-2 mb-4 text-xs text-slate-500 dark:text-slate-400 font-medium ml-10">
                    <Clock size={12} /> {app.date} • {app.time} • {app.type}
                  </div>
                  <div className="flex gap-2">
                    <button onClick={() => handleApprove(app.id)} className="flex-1 py-2 bg-primary text-white text-xs font-bold rounded-lg hover:bg-primary/90 transition-colors">Approve</button>
                  </div>
                </div>
              ))}
              {appointments.filter(a => isPending(a.status)).length === 0 && (
                <EmptyState 
                  type="appointments"
                  title="No Pending Appointments"
                  description="All appointment requests have been processed. You're all caught up!"
                />
              )}
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}


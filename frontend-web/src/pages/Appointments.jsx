import React, { useState, useEffect } from 'react';
import { Calendar as CalendarIcon, Clock, User, Check, X, Plus, Loader2 } from 'lucide-react';
import { cn } from '../lib/utils';
import { FrontendAPI } from '../services/api';

export default function Appointments() {
  const [view, setView] = useState('daily');
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    FrontendAPI.getAppointments().then(res => {
      if (isMounted) {
        setAppointments(res);
        setLoading(false);
      }
    });
    return () => { isMounted = false };
  }, []);

  if (loading) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-slate-400 min-h-[60vh]">
        <Loader2 className="animate-spin mb-4" size={32} />
        <p className="font-medium">Loading Schedule...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-7xl mx-auto h-full flex flex-col">
      
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Appointments</h1>
          <p className="text-slate-500 mt-1">Manage schedules, approve requests, and view daily agenda.</p>
        </div>
        <div className="flex gap-3">
          <div className="flex bg-slate-100 rounded-lg p-1">
            <button 
              onClick={() => setView('daily')}
              className={cn("px-4 py-1.5 text-sm font-bold rounded-md transition-all", view === 'daily' ? "bg-white text-primary shadow-sm" : "text-slate-500 hover:text-slate-700")}
            >Daily</button>
            <button 
              onClick={() => setView('weekly')}
              className={cn("px-4 py-1.5 text-sm font-bold rounded-md transition-all", view === 'weekly' ? "bg-white text-primary shadow-sm" : "text-slate-500 hover:text-slate-700")}
            >Weekly</button>
            <button 
              onClick={() => setView('monthly')}
              className={cn("px-4 py-1.5 text-sm font-bold rounded-md transition-all", view === 'monthly' ? "bg-white text-primary shadow-sm" : "text-slate-500 hover:text-slate-700")}
            >Monthly</button>
          </div>
          <button className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-xl shadow-sm hover:bg-primary/90 transition-colors font-medium">
            <Plus size={18} /> New Appointment
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 flex-1">
        
        <div className="lg:col-span-2 bg-white p-6 rounded-2xl shadow-sm border border-slate-100 flex flex-col">
          <div className="flex justify-between items-center mb-6">
            <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2">
              <CalendarIcon className="text-primary" /> Today, Oct 12
            </h2>
            <div className="flex items-center gap-2 text-sm text-slate-500">
              <button className="hover:text-primary transition-colors">&lt; Prev</button>
              <span className="font-bold text-slate-700 px-2">Today</span>
              <button className="hover:text-primary transition-colors">Next &gt;</button>
            </div>
          </div>
          
          <div className="flex-1 overflow-y-auto pr-2 space-y-4">
            {['08:00 AM', '09:00 AM', '10:00 AM', '11:00 AM', '12:00 PM', '01:00 PM', '02:00 PM'].map((time, idx) => (
              <div key={time} className="flex gap-4">
                <div className="w-20 text-right text-xs font-bold text-slate-400 pt-3">{time}</div>
                <div className="flex-1 border-t border-slate-100 pt-2 pb-6 relative group">
                  {appointments.map(app => app.time === time ? (
                    <div key={app.id} className={cn(
                      "absolute top-2 left-0 right-0 p-3 rounded-lg border-l-4 shadow-sm",
                      app.status === 'confirmed' ? "bg-primary/5 border-primary" : 
                      app.status === 'pending' ? "bg-warning/5 border-warning" : 
                      "bg-slate-100 border-slate-300 opacity-60"
                    )}>
                      <div className="flex justify-between items-start">
                        <div>
                          <p className="font-bold text-slate-800 text-sm">{app.patient}</p>
                          <p className="text-xs text-slate-500">{app.type}</p>
                        </div>
                        {app.status === 'pending' && (
                          <div className="flex gap-1">
                            <button className="p-1 bg-white rounded shadow-sm text-green-600 hover:bg-green-50"><Check size={14} /></button>
                            <button className="p-1 bg-white rounded shadow-sm text-red-600 hover:bg-red-50"><X size={14} /></button>
                          </div>
                        )}
                      </div>
                    </div>
                  ) : null)}
                  
                  <div className="absolute inset-0 top-2 opacity-0 group-hover:opacity-100 bg-slate-50/50 rounded-lg flex items-center justify-center border border-dashed border-slate-300 cursor-pointer transition-opacity">
                    <span className="text-xs font-bold text-slate-400 flex items-center gap-1"><Plus size={14} /> Add</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
            <h3 className="font-bold text-slate-800 mb-4">Pending Requests</h3>
            <div className="space-y-3">
              {appointments.filter(a => a.status === 'pending').map(app => (
                <div key={app.id} className="p-3 bg-white border border-slate-100 rounded-xl shadow-sm">
                  <div className="flex items-center gap-2 mb-2">
                    <User size={14} className="text-slate-400" />
                    <span className="font-bold text-slate-700 text-sm">{app.patient}</span>
                  </div>
                  <div className="flex items-center gap-2 mb-3 text-xs text-slate-500">
                    <Clock size={12} /> {app.time} • {app.type}
                  </div>
                  <div className="flex gap-2">
                    <button className="flex-1 py-1.5 bg-primary text-white text-xs font-bold rounded-lg hover:bg-primary/90">Approve</button>
                    <button className="flex-1 py-1.5 bg-slate-100 text-slate-600 text-xs font-bold rounded-lg hover:bg-slate-200">Reschedule</button>
                  </div>
                </div>
              ))}
              {appointments.filter(a => a.status === 'pending').length === 0 && (
                <p className="text-sm text-slate-500 text-center py-4">No pending requests.</p>
              )}
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}

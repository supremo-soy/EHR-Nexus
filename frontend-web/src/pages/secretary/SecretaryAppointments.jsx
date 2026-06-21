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

  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isNewAppointmentOpen, setIsNewAppointmentOpen] = useState(false);

  useEffect(() => {
    setLoading(true);
    const unsubscribe = onSnapshot(collection(db, 'appointments'), (snapshot) => {
      const data = snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
      setRequests(data.filter(app => app.status === 'pending' || app.status === 'Pending Approval'));
      setLoading(false);
    }, (err) => {
      console.error(err);
      addToast('Failed to load appointments', 'error');
      setLoading(false);
    });

    return () => unsubscribe();
  }, []);

  const [view, setView] = useState('list'); // 'list' or 'calendar'

  const handleApprove = async (id) => {
    try {
      await FrontendAPI.updateAppointment(id, { status: 'confirmed' });
      addToast(`Appointment approved and added to calendar.`, 'success');
    } catch (err) {
      addToast('Failed to approve appointment.', 'error');
    }
  };

  const handleDecline = async (id) => {
    try {
      await FrontendAPI.updateAppointment(id, { status: 'cancelled' });
      addToast(`Appointment request declined.`, 'info');
    } catch (err) {
      addToast('Failed to decline appointment.', 'error');
    }
  };

  // Dummy Calendar Data
  const daysOfWeek = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const calendarDays = Array.from({ length: 30 }, (_, i) => i + 1);

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Appointment Management</h1>
          <p className="text-slate-500 mt-1">Review requests, schedule patients, and manage calendars.</p>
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
              <input type="text" placeholder="Filter..." className="pl-9 pr-4 py-2 bg-white border border-slate-200 rounded-xl outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/10 text-sm" />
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
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
          <div className="p-6 border-b border-slate-100 bg-slate-50">
            <h2 className="text-lg font-bold text-slate-800">Pending Requests</h2>
          </div>
          <div className="divide-y divide-slate-100">
            {requests.length === 0 && (
              <div className="p-8 text-center text-slate-500">All caught up! No pending requests.</div>
            )}
            {requests.map((req) => (
              <div key={req.id} className="p-6 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-slate-50 transition-colors">
                <div className="flex items-start gap-4">
                  <div className="w-12 h-12 rounded-xl bg-teal-50 flex items-center justify-center text-teal-600 flex-shrink-0">
                    <Clock size={24} />
                  </div>
                  <div>
                    <h3 className="font-bold text-slate-800">{req.patientName || req.patient}</h3>
                    <p className="text-sm text-slate-500">Requested: {req.doctor || 'Any Available'} • {req.type}</p>
                    <div className="flex items-center gap-4 mt-2 text-sm font-medium text-slate-600">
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
                    className="px-4 py-2 bg-white border border-slate-200 text-slate-600 text-sm font-bold rounded-lg hover:bg-slate-50 transition-colors flex items-center gap-2"
                  >
                    <XCircle size={16} /> Decline
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden flex flex-col">
          <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-slate-50">
            <h2 className="text-lg font-bold text-slate-800">June 2026</h2>
            <div className="flex gap-2">
              <button className="p-2 text-slate-500 hover:bg-slate-200 rounded-lg transition-colors"><ChevronLeft size={20} /></button>
              <button className="px-4 py-2 text-sm font-bold text-slate-700 bg-white border border-slate-200 hover:bg-slate-50 rounded-lg transition-colors">Today</button>
              <button className="p-2 text-slate-500 hover:bg-slate-200 rounded-lg transition-colors"><ChevronRight size={20} /></button>
            </div>
          </div>
          <div className="grid grid-cols-7 border-b border-slate-100 bg-white">
            {daysOfWeek.map(day => (
              <div key={day} className="py-3 text-center text-xs font-bold text-slate-400 uppercase tracking-wider border-r border-slate-100 last:border-0">
                {day}
              </div>
            ))}
          </div>
          <div className="grid grid-cols-7 flex-1 min-h-[500px] bg-slate-50/50">
            {/* Empty slots for start of month */}
            <div className="border-r border-b border-slate-100 p-2 min-h-[100px] opacity-50"></div>
            
            {calendarDays.map((day) => {
              const hasEvent = day === 11 || day === 15 || day === 18;
              const isToday = day === 11;
              return (
                <div key={day} className={`border-r border-b border-slate-100 p-2 min-h-[100px] transition-colors hover:bg-slate-50 cursor-pointer ${isToday ? 'bg-teal-50/30' : 'bg-white'}`}>
                  <div className="flex justify-between items-start">
                    <span className={`text-sm font-bold w-7 h-7 flex items-center justify-center rounded-full ${isToday ? 'bg-teal-600 text-white shadow-sm' : 'text-slate-700'}`}>
                      {day}
                    </span>
                  </div>
                  {hasEvent && (
                    <div className="mt-2 space-y-1">
                      {day === 11 && <div className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded border border-blue-200 font-medium truncate">10:00 - Michael J.</div>}
                      {day === 11 && <div className="text-xs px-2 py-1 bg-purple-100 text-purple-700 rounded border border-purple-200 font-medium truncate">14:30 - Emily C.</div>}
                      {day === 15 && <div className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded border border-blue-200 font-medium truncate">09:00 - David L.</div>}
                      {day === 18 && <div className="text-xs px-2 py-1 bg-yellow-100 text-yellow-700 rounded border border-yellow-200 font-medium truncate">11:00 - Sarah S.</div>}
                    </div>
                  )}
                </div>
              );
            })}
            
            {/* Empty slots for end of month */}
            <div className="border-r border-b border-slate-100 p-2 min-h-[100px] opacity-50 bg-white"></div>
            <div className="border-b border-slate-100 p-2 min-h-[100px] opacity-50 bg-white"></div>
          </div>
        </div>
      )}

      <NewAppointmentModal 
        isOpen={isNewAppointmentOpen}
        onClose={() => setIsNewAppointmentOpen(false)}
        onAppointmentCreated={(newApp) => {
          addToast('Appointment booked successfully.', 'success');
        }}
      />
    </div>
  );
}

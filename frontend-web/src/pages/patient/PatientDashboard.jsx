import React from 'react';
import StatCard from '../../components/ui/StatCard';
import { Calendar, Activity, ClipboardList, BellRing } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export default function PatientDashboard() {
  const navigate = useNavigate();

  const activeOrders = [
    { id: 1, text: 'Take Amoxicillin 500mg twice daily for 7 days', date: 'Today' },
    { id: 2, text: 'Schedule follow-up appointment in 2 weeks', date: 'Yesterday' }
  ];

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Patient Overview</h1>
          <p className="text-slate-500 mt-1">Good morning, Michael. Here is your health summary.</p>
        </div>
        <button 
          onClick={() => navigate('/patient/appointments')}
          className="px-4 py-2 bg-blue-600 text-white rounded-xl hover:bg-blue-700 transition-colors shadow-sm font-medium"
        >
          Request Appointment
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard title="Upcoming Appointments" value="1" icon={Calendar} />
        <StatCard title="Recent Diagnoses" value="2" icon={Activity} />
        <StatCard title="Active Orders" value="3" icon={ClipboardList} />
        <StatCard title="Total Visits" value="14" icon={Activity} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <h2 className="text-lg font-bold text-slate-800 mb-6 flex items-center gap-2">
            <Calendar className="text-blue-500" size={20} />
            Next Appointment
          </h2>
          <div className="p-4 bg-slate-50 rounded-xl border border-slate-100">
            <div className="flex justify-between items-start mb-2">
              <span className="text-sm font-bold text-slate-800">Cardiology Follow-up</span>
              <span className="text-xs font-bold text-blue-600 bg-blue-100 px-2 py-1 rounded">Confirmed</span>
            </div>
            <p className="text-sm text-slate-600">Dr. Sarah Connor</p>
            <p className="text-sm text-slate-600 mt-1">June 15, 2026 at 10:00 AM</p>
          </div>
        </div>

        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <h2 className="text-lg font-bold text-slate-800 mb-6 flex items-center gap-2">
            <ClipboardList className="text-blue-500" size={20} />
            Active Doctor's Orders
          </h2>
          <div className="space-y-3">
            {activeOrders.map(order => (
              <div key={order.id} className="flex gap-3 items-start p-3 hover:bg-slate-50 rounded-lg transition-colors border border-transparent hover:border-slate-100">
                <div className="w-2 h-2 mt-1.5 rounded-full bg-blue-500 flex-shrink-0"></div>
                <div>
                  <p className="text-sm text-slate-700">{order.text}</p>
                  <p className="text-xs text-slate-400 mt-1">{order.date}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

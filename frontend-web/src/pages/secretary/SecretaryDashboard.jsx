import React from 'react';
import StatCard from '../../components/ui/StatCard';
import { Calendar, Users, FileCheck, Activity } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export default function SecretaryDashboard() {
  const navigate = useNavigate();

  const pendingRequests = [
    { id: 'REQ-005', patient: 'Sarah Smith', type: 'Medical Certificate', status: 'Pending Review' },
    { id: 'REQ-006', patient: 'David Lee', type: 'Record Copy', status: 'Processing' }
  ];

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Secretary Overview</h1>
          <p className="text-slate-500 mt-1">Manage today's clinic flow and administrative tasks.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard title="Today's Appointments" value="12" icon={Calendar} trend="up" trendValue="15%" />
        <StatCard title="Pending Appointments" value="5" icon={Users} trend="down" trendValue="2%" />
        <StatCard title="Pending Records" value="8" icon={FileCheck} trend="up" trendValue="5%" />
        <StatCard title="Total Patients" value="1,204" icon={Activity} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <div className="flex justify-between items-center mb-6">
            <h2 className="text-lg font-bold text-slate-800 flex items-center gap-2">
              <Calendar className="text-teal-600" size={20} />
              Upcoming Today
            </h2>
            <button onClick={() => navigate('/admin/appointments')} className="text-sm font-medium text-teal-600 hover:text-teal-800 transition-colors">View Schedule</button>
          </div>
          <div className="space-y-4">
            <div className="p-4 bg-slate-50 rounded-xl border border-slate-100 flex justify-between items-center">
              <div>
                <span className="text-sm font-bold text-slate-800">Michael Johnson</span>
                <p className="text-xs text-slate-500 mt-1">Dr. Sarah Connor • 10:00 AM</p>
              </div>
              <span className="text-xs font-bold text-teal-700 bg-teal-100 px-2 py-1 rounded">Checked In</span>
            </div>
            <div className="p-4 bg-slate-50 rounded-xl border border-slate-100 flex justify-between items-center">
              <div>
                <span className="text-sm font-bold text-slate-800">Emily Chen</span>
                <p className="text-xs text-slate-500 mt-1">Dr. Sarah Connor • 11:30 AM</p>
              </div>
              <span className="text-xs font-bold text-slate-600 bg-slate-200 px-2 py-1 rounded">Scheduled</span>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
          <div className="flex justify-between items-center mb-6">
            <h2 className="text-lg font-bold text-slate-800 flex items-center gap-2">
              <FileCheck className="text-teal-600" size={20} />
              Action Required: Records
            </h2>
            <button onClick={() => navigate('/admin/requests')} className="text-sm font-medium text-teal-600 hover:text-teal-800 transition-colors">View All</button>
          </div>
          <div className="space-y-3">
            {pendingRequests.map(req => (
              <div key={req.id} className="flex gap-4 items-center justify-between p-3 hover:bg-slate-50 rounded-lg transition-colors border border-transparent hover:border-slate-100">
                <div>
                  <p className="text-sm font-bold text-slate-800">{req.patient}</p>
                  <p className="text-xs text-slate-500">{req.type} • {req.id}</p>
                </div>
                <button className="px-3 py-1.5 bg-teal-50 text-teal-700 rounded-md text-xs font-bold hover:bg-teal-100 transition-colors">Process</button>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

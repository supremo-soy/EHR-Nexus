import React, { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import Modal from '../components/ui/Modal';
import { 
  LayoutDashboard, 
  Users, 
  Calendar, 
  FileCheck,
  Settings, 
  LogOut,
  Bell,
  Search,
  UserCog,
  X,
  Activity
} from 'lucide-react';

const navItems = [
  { path: '/secretary', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/secretary/appointments', label: 'Appointments', icon: Calendar },
  { path: '/secretary/patients', label: 'Patients', icon: Users },
  { path: '/secretary/requests', label: 'Record Requests', icon: FileCheck },
];

export default function SecretaryLayout() {
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [isProfileOpen, setIsProfileOpen] = useState(false);

  const handleLogout = () => {
    navigate('/');
    addToast('Successfully logged out.', 'success');
  };

  return (
    <div className="flex h-screen bg-[#F8FAFC]">
      <aside className="w-64 bg-white border-r border-slate-100 flex flex-col shadow-sm z-10">
        <div className="p-6 flex items-center gap-2 border-b border-slate-100">
          <div className="w-8 h-8 bg-teal-600 rounded-lg flex items-center justify-center text-white font-bold shadow-sm">
            <Activity size={20} />
          </div>
          <span className="text-xl font-bold text-slate-800 tracking-tight">EHR <span className="text-teal-600">Nexus</span></span>
        </div>
        
        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/secretary'}
              className={({ isActive }) => `
                flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 font-medium
                ${isActive 
                  ? 'bg-teal-50 text-teal-700' 
                  : 'text-slate-500 hover:bg-slate-50 hover:text-slate-800'}
              `}
            >
              <item.icon size={20} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        
        <div className="p-4 border-t border-slate-100">
          <button 
            onClick={() => setIsSettingsOpen(true)}
            className="flex items-center gap-3 px-4 py-3 text-slate-500 hover:text-slate-900 hover:bg-slate-50 w-full rounded-xl transition-colors font-medium"
          >
            <Settings size={20} />
            Settings
          </button>
          <button 
            onClick={handleLogout}
            className="flex items-center gap-3 px-4 py-3 text-danger hover:bg-danger/10 w-full rounded-xl transition-colors font-medium mt-1"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col h-screen overflow-hidden">
        <header className="h-20 bg-white/80 backdrop-blur-md border-b border-slate-100 flex items-center justify-between px-8 z-10">
          <div className="relative w-96 group">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 group-focus-within:text-teal-600 transition-colors" size={20} />
            <input 
              type="text" 
              placeholder="Search patients, requests..." 
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-transparent rounded-xl focus:bg-white focus:border-teal-600/30 focus:ring-4 focus:ring-teal-600/10 outline-none transition-all placeholder:text-slate-400"
            />
          </div>
          <div className="flex items-center gap-6">
            <button 
              onClick={() => setIsNotificationsOpen(!isNotificationsOpen)}
              className="relative p-2 text-slate-400 hover:text-slate-600 transition-colors rounded-full hover:bg-slate-50"
            >
              <Bell size={24} />
              <span className="absolute top-1.5 right-1.5 w-2.5 h-2.5 bg-danger rounded-full ring-2 ring-white"></span>
            </button>
            <div 
              className="flex items-center gap-3 border-l pl-6 cursor-pointer group"
              onClick={() => setIsProfileOpen(true)}
            >
              <div className="w-10 h-10 rounded-full bg-teal-100 flex items-center justify-center text-teal-700 group-hover:bg-teal-200 transition-colors">
                <UserCog size={24} />
              </div>
              <div>
                <p className="text-sm font-bold text-slate-800 group-hover:text-teal-700 transition-colors">Lisa Admin</p>
                <p className="text-xs text-slate-500">Secretary / Front Desk</p>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-8 relative">
          <Outlet />
        </main>
      </div>

      {/* Notifications Dropdown */}
      {isNotificationsOpen && (
        <div className="absolute top-20 right-8 w-80 bg-white rounded-2xl shadow-2xl border border-slate-100 z-50 overflow-hidden animate-in fade-in slide-in-from-top-4 duration-200">
          <div className="p-4 border-b border-slate-100 bg-slate-50 flex justify-between items-center">
            <h3 className="font-bold text-slate-800">System Alerts</h3>
            <button onClick={() => setIsNotificationsOpen(false)} className="text-slate-400 hover:text-slate-600"><X size={16}/></button>
          </div>
          <div className="divide-y divide-slate-100 max-h-96 overflow-y-auto">
            <div className="p-4 hover:bg-slate-50 transition-colors cursor-pointer border-l-4 border-l-danger">
              <p className="text-sm font-bold text-slate-800">Urgent Request Pending</p>
              <p className="text-xs text-slate-500 mt-1">Medical record request for Sarah Smith exceeds 48h SLA.</p>
              <p className="text-xs text-teal-600 font-bold mt-2">10 mins ago</p>
            </div>
            <div className="p-4 hover:bg-slate-50 transition-colors cursor-pointer border-l-4 border-l-teal-500">
              <p className="text-sm font-bold text-slate-800">New Patient Registered</p>
              <p className="text-xs text-slate-500 mt-1">Michael Johnson registered via portal.</p>
              <p className="text-xs text-teal-600 font-bold mt-2">1 hour ago</p>
            </div>
          </div>
          <div className="p-3 border-t border-slate-100 text-center">
            <button className="text-sm text-teal-700 font-bold hover:text-teal-900">Mark all as read</button>
          </div>
        </div>
      )}

      {/* Profile Modal */}
      <Modal isOpen={isProfileOpen} onClose={() => setIsProfileOpen(false)} title="Secretary Profile" width="max-w-md">
        <div className="p-6">
          <div className="flex flex-col items-center mb-6">
            <div className="w-24 h-24 rounded-full bg-teal-100 flex items-center justify-center text-teal-700 mb-4">
              <UserCog size={48} />
            </div>
            <h2 className="text-xl font-bold text-slate-800">Lisa Admin</h2>
            <p className="text-sm text-slate-500">Department: Front Desk Operations</p>
          </div>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">Email Address</label>
              <input type="email" defaultValue="lisa.admin@hospital.org" className="w-full px-3 py-2 border border-slate-200 rounded-lg outline-none focus:border-teal-500" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">Ext Number</label>
              <input type="text" defaultValue="x492" className="w-full px-3 py-2 border border-slate-200 rounded-lg outline-none focus:border-teal-500" />
            </div>
            <button className="w-full mt-4 py-2 bg-teal-600 text-white font-bold rounded-xl hover:bg-teal-700 transition-colors" onClick={() => {setIsProfileOpen(false); addToast('Profile updated successfully', 'success')}}>
              Save Changes
            </button>
          </div>
        </div>
      </Modal>

      {/* Settings Modal */}
      <Modal isOpen={isSettingsOpen} onClose={() => setIsSettingsOpen(false)} title="System Settings" width="max-w-md">
        <div className="p-6 space-y-6">
          <div>
            <h3 className="font-bold text-slate-800 mb-3">Workspace Preferences</h3>
            <label className="flex items-center justify-between p-3 border border-slate-200 rounded-lg cursor-pointer hover:bg-slate-50">
              <span className="text-sm font-medium text-slate-700">Auto-refresh Dashboard</span>
              <input type="checkbox" defaultChecked className="h-4 w-4 text-teal-600 rounded" />
            </label>
            <label className="flex items-center justify-between p-3 border border-slate-200 rounded-lg mt-2 cursor-pointer hover:bg-slate-50">
              <span className="text-sm font-medium text-slate-700">Desktop Notifications</span>
              <input type="checkbox" defaultChecked className="h-4 w-4 text-teal-600 rounded" />
            </label>
          </div>
          <div>
            <h3 className="font-bold text-slate-800 mb-3">Security</h3>
            <button className="w-full py-2 bg-slate-100 text-slate-700 font-bold rounded-xl hover:bg-slate-200 transition-colors">
              Change Password
            </button>
          </div>
        </div>
      </Modal>

    </div>
  );
}

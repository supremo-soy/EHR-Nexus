import React, { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import Modal from '../components/ui/Modal';
import { 
  LayoutDashboard, 
  History, 
  ActivitySquare, 
  ClipboardList, 
  Calendar, 
  FileCheck,
  LogOut,
  Bell,
  UserCircle,
  X,
  Activity,
  MessageSquare,
  Settings
} from 'lucide-react';

const navItems = [
  { path: '/patient', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/patient/appointments', label: 'Appointments', icon: Calendar },
  { path: '/patient/diagnosis', label: 'Clinical Diagnosis', icon: ActivitySquare },
  { path: '/patient/orders', label: 'Doctor\'s Orders', icon: ClipboardList },
  { path: '/patient/history', label: 'Visit History', icon: History },
  { path: '/patient/records', label: 'Records & Certificates', icon: FileCheck },
  { path: '/patient/messages', label: 'Messages', icon: MessageSquare },
];

export default function PatientLayout() {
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
          <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center text-white font-bold text-xl shadow-sm">
            <Activity size={20} />
          </div>
          <span className="text-xl font-bold text-slate-800 tracking-tight">EHR <span className="text-blue-500">Nexus</span></span>
        </div>
        
        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/patient'}
              className={({ isActive }) => `
                flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 font-medium
                ${isActive 
                  ? 'bg-blue-500/10 text-blue-600' 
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
        <header className="h-20 bg-white/80 backdrop-blur-md border-b border-slate-100 flex items-center justify-end px-8 z-10">
          <div className="flex items-center gap-6">
            <button 
              onClick={() => setIsNotificationsOpen(!isNotificationsOpen)}
              className="relative p-2 text-slate-400 hover:text-slate-600 transition-colors rounded-full hover:bg-slate-50"
            >
              <Bell size={24} />
              <span className="absolute top-1.5 right-1.5 w-2.5 h-2.5 bg-blue-500 rounded-full ring-2 ring-white"></span>
            </button>
            <div 
              className="flex items-center gap-3 border-l pl-6 cursor-pointer group"
              onClick={() => setIsProfileOpen(true)}
            >
              <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 group-hover:bg-blue-200 transition-colors">
                <UserCircle size={24} />
              </div>
              <div>
                <p className="text-sm font-bold text-slate-800 group-hover:text-blue-600 transition-colors">Michael Johnson</p>
                <p className="text-xs text-slate-500">Patient ID: 4920-1A</p>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-8 relative">
          <Outlet />
        </main>
      </div>

      {/* Notifications Dropdown / Drawer */}
      {isNotificationsOpen && (
        <div className="absolute top-20 right-8 w-80 bg-white rounded-2xl shadow-2xl border border-slate-100 z-50 overflow-hidden animate-in fade-in slide-in-from-top-4 duration-200">
          <div className="p-4 border-b border-slate-100 bg-slate-50 flex justify-between items-center">
            <h3 className="font-bold text-slate-800">Notifications</h3>
            <button onClick={() => setIsNotificationsOpen(false)} className="text-slate-400 hover:text-slate-600"><X size={16}/></button>
          </div>
          <div className="divide-y divide-slate-100 max-h-96 overflow-y-auto">
            <div className="p-4 hover:bg-slate-50 transition-colors cursor-pointer">
              <p className="text-sm font-bold text-slate-800">New Clinical Diagnosis</p>
              <p className="text-xs text-slate-500 mt-1">Dr. Connor has updated your medical record.</p>
              <p className="text-xs text-blue-500 font-bold mt-2">2 hours ago</p>
            </div>
            <div className="p-4 hover:bg-slate-50 transition-colors cursor-pointer">
              <p className="text-sm font-bold text-slate-800">Appointment Confirmed</p>
              <p className="text-xs text-slate-500 mt-1">Your follow-up is scheduled for June 15.</p>
              <p className="text-xs text-blue-500 font-bold mt-2">1 day ago</p>
            </div>
          </div>
          <div className="p-3 border-t border-slate-100 text-center">
            <button className="text-sm text-blue-600 font-bold hover:text-blue-800">Mark all as read</button>
          </div>
        </div>
      )}

      {/* Profile Modal */}
      <Modal isOpen={isProfileOpen} onClose={() => setIsProfileOpen(false)} title="My Profile" width="max-w-md">
        <div className="p-6">
          <div className="flex flex-col items-center mb-6">
            <div className="w-24 h-24 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 mb-4">
              <UserCircle size={48} />
            </div>
            <h2 className="text-xl font-bold text-slate-800">Michael Johnson</h2>
            <p className="text-sm text-slate-500">Patient ID: 4920-1A</p>
          </div>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">Email Address</label>
              <input type="email" defaultValue="michael.j@email.com" className="w-full px-3 py-2 border border-slate-200 rounded-lg outline-none focus:border-blue-500" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 mb-1">Phone Number</label>
              <input type="tel" defaultValue="+1 555-0192" className="w-full px-3 py-2 border border-slate-200 rounded-lg outline-none focus:border-blue-500" />
            </div>
            <button className="w-full mt-4 py-2 bg-blue-600 text-white font-bold rounded-xl hover:bg-blue-700 transition-colors" onClick={() => {setIsProfileOpen(false); addToast('Profile updated successfully', 'success')}}>
              Save Changes
            </button>
          </div>
        </div>
      </Modal>

      {/* Settings Modal */}
      <Modal isOpen={isSettingsOpen} onClose={() => setIsSettingsOpen(false)} title="Account Settings" width="max-w-md">
        <div className="p-6 space-y-6">
          <div>
            <h3 className="font-bold text-slate-800 mb-3">Preferences</h3>
            <label className="flex items-center justify-between p-3 border border-slate-200 rounded-lg cursor-pointer hover:bg-slate-50">
              <span className="text-sm font-medium text-slate-700">Email Notifications</span>
              <input type="checkbox" defaultChecked className="h-4 w-4 text-blue-600 rounded" />
            </label>
            <label className="flex items-center justify-between p-3 border border-slate-200 rounded-lg mt-2 cursor-pointer hover:bg-slate-50">
              <span className="text-sm font-medium text-slate-700">SMS Alerts</span>
              <input type="checkbox" defaultChecked className="h-4 w-4 text-blue-600 rounded" />
            </label>
          </div>
          <div>
            <h3 className="font-bold text-slate-800 mb-3">Security</h3>
            <button className="w-full py-2 bg-slate-100 text-slate-700 font-bold rounded-xl hover:bg-slate-200 transition-colors">
              Change Password
            </button>
            <button className="w-full py-2 bg-slate-100 text-slate-700 font-bold rounded-xl hover:bg-slate-200 transition-colors mt-2">
              Enable Two-Factor Auth
            </button>
          </div>
        </div>
      </Modal>

    </div>
  );
}

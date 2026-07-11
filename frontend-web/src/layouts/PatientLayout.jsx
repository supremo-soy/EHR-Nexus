import React, { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import { useNotifications } from '../hooks/useNotifications';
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
  Settings,
  Pill,
  Moon,
  Sun
} from 'lucide-react';

const navItems = [
  { path: '/patient', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/patient/appointments', label: 'Appointments', icon: Calendar },
  { path: '/patient/diagnosis', label: 'Clinical Diagnosis', icon: ActivitySquare },
  { path: '/patient/medications', label: 'Medications', icon: Pill },
  { path: '/patient/orders', label: 'Doctor\'s Orders', icon: ClipboardList },
  { path: '/patient/history', label: 'Visit History', icon: History },
  { path: '/patient/records', label: 'Records & Certificates', icon: FileCheck },
];

export default function PatientLayout() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { logout, currentUser } = useAuth();

  const { notifications, unreadCount, markAsRead, markAllRead } = useNotifications();
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [isProfileOpen, setIsProfileOpen] = useState(false);

  // Dark mode state
  const [isDarkMode, setIsDarkMode] = useState(() => {
    if (typeof window !== 'undefined') {
      return document.documentElement.classList.contains('dark') || localStorage.getItem('theme') === 'dark';
    }
    return false;
  });

  const toggleDarkMode = () => {
    setIsDarkMode(!isDarkMode);
    if (!isDarkMode) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('theme', 'light');
    }
  };

  React.useEffect(() => {
    const isDark = localStorage.getItem('theme') === 'dark' || 
                   (!('theme' in localStorage) && window.matchMedia('(prefers-color-scheme: dark)').matches);
    if (isDark) {
      document.documentElement.classList.add('dark');
      setIsDarkMode(true);
    } else {
      document.documentElement.classList.remove('dark');
      setIsDarkMode(false);
    }
  }, []);

  const handleLogout = () => {
    logout().then(() => {
      navigate('/');
      addToast('Successfully logged out.', 'success');
    }).catch(err => {
      console.error(err);
      navigate('/');
    });
  };

  return (
    <div className="flex h-screen bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      <aside className="w-64 bg-white dark:bg-slate-800 border-r border-slate-100 dark:border-slate-700/60 flex flex-col shadow-sm z-10 text-slate-800 dark:text-slate-200">
        <div className="p-6 flex items-center gap-2 border-b border-slate-100 dark:border-slate-700">
          <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center text-white font-bold text-xl shadow-sm">
            <Activity size={20} />
          </div>
          <span className="text-xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">EHR <span className="text-blue-500">Nexus</span></span>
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
                  ? 'bg-blue-500/10 text-blue-600 dark:text-blue-400' 
                  : 'text-slate-500 dark:text-slate-400 hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700 hover:text-slate-800 dark:text-slate-100 dark:hover:text-slate-100'}
              `}
            >
              <item.icon size={20} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        
        <div className="p-4 border-t border-slate-100 dark:border-slate-700">
          <button 
            onClick={() => setIsSettingsOpen(true)}
            className="flex items-center gap-3 px-4 py-3 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100 hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700 w-full rounded-xl transition-colors font-medium"
          >
            <Settings size={20} />
            Settings
          </button>
          <button 
            onClick={handleLogout}
            className="flex items-center gap-3 px-4 py-3 text-danger hover:bg-danger/10 dark:hover:bg-danger/20 w-full rounded-xl transition-colors font-medium mt-1"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col h-screen overflow-hidden">
        <header className="h-20 bg-white dark:bg-slate-800/80 dark:bg-slate-800/80 backdrop-blur-md border-b border-slate-100 dark:border-slate-700/60 flex items-center justify-end px-8 z-10 gap-4">
          <div className="flex items-center gap-4">
            <button 
              onClick={toggleDarkMode}
              className="p-2 text-slate-400 hover:text-slate-600 dark:text-slate-300 dark:hover:text-slate-200 transition-colors rounded-full hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700"
              title="Toggle theme"
            >
              {isDarkMode ? <Sun size={24} /> : <Moon size={24} />}
            </button>
            <button 
              onClick={() => setIsNotificationsOpen(!isNotificationsOpen)}
              className="relative p-2 text-slate-400 hover:text-slate-600 dark:text-slate-300 dark:hover:text-slate-200 transition-colors rounded-full hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700"
            >
              <Bell size={24} />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 w-5 h-5 bg-blue-500 rounded-full ring-2 ring-white dark:ring-slate-800 text-[10px] text-white flex items-center justify-center font-bold">
                  {unreadCount}
                </span>
              )}
            </button>
            <div 
              className="flex items-center gap-3 border-l dark:border-slate-700 pl-6 cursor-pointer group"
              onClick={() => setIsProfileOpen(true)}
            >
              <div className="w-10 h-10 rounded-full bg-blue-100 dark:bg-slate-700 flex items-center justify-center text-blue-600 dark:text-blue-400 group-hover:bg-blue-200 dark:group-hover:bg-slate-600 transition-colors">
                <UserCircle size={24} />
              </div>
              <div>
                 <p className="text-sm font-bold text-slate-800 dark:text-slate-200 group-hover:text-blue-600 transition-colors">{currentUser?.displayName || currentUser?.email || 'Patient'}</p>
                 <p className="text-xs text-slate-500 dark:text-slate-400">Patient ID: {currentUser?.uid ? currentUser.uid.substring(0, 8) : '4920-1A'}</p>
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
        <div className="absolute top-20 right-8 w-80 bg-white dark:bg-slate-800 rounded-2xl shadow-2xl border border-slate-100 dark:border-slate-700 z-50 overflow-hidden animate-in fade-in slide-in-from-top-4 duration-200">
          <div className="p-4 border-b border-slate-100 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/60 flex justify-between items-center">
            <h3 className="font-bold text-slate-800 dark:text-slate-100">Notifications</h3>
            <button onClick={() => setIsNotificationsOpen(false)} className="text-slate-400 hover:text-slate-600 dark:text-slate-500 dark:text-slate-400 dark:hover:text-slate-350"><X size={16}/></button>
          </div>
          <div className="divide-y divide-slate-100 dark:divide-slate-700/60 max-h-96 overflow-y-auto">
            {notifications.length > 0 ? (
              notifications.map((n) => (
                <div 
                  key={n.id} 
                  onClick={() => markAsRead(n.id)}
                  className={`p-4 hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700/40 transition-colors cursor-pointer border-l-4 ${
                    n.read ? 'border-l-transparent opacity-60' : 'border-l-blue-500 font-semibold'
                  }`}
                >
                  <p className="text-sm text-slate-800 dark:text-slate-200">{n.title}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{n.message}</p>
                </div>
              ))
            ) : (
              <div className="p-8 text-center text-slate-400 dark:text-slate-500 dark:text-slate-400 text-sm">No new notifications</div>
            )}
          </div>
          <div className="p-3 border-t border-slate-100 dark:border-slate-700 text-center">
            <button onClick={markAllRead} className="text-sm text-blue-600 dark:text-blue-400 font-bold hover:text-blue-800 dark:hover:text-blue-300">Mark all as read</button>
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
            <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100">{currentUser?.displayName || currentUser?.email || 'Patient'}</h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">Patient ID: {currentUser?.uid ? currentUser.uid.substring(0, 8) : '4920-1A'}</p>
          </div>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Email Address</label>
              <input type="email" defaultValue={currentUser?.email || 'michael.j@email.com'} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-blue-500" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Phone Number</label>
              <input type="tel" defaultValue="+1 555-0192" className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-blue-500" />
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
            <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-3">Preferences</h3>
            <label className="flex items-center justify-between p-3 border border-slate-200 dark:border-slate-700 rounded-lg cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50">
              <span className="text-sm font-medium text-slate-700 dark:text-slate-200">Email Notifications</span>
              <input type="checkbox" defaultChecked className="h-4 w-4 text-blue-600 rounded" />
            </label>
            <label className="flex items-center justify-between p-3 border border-slate-200 dark:border-slate-700 rounded-lg mt-2 cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50">
              <span className="text-sm font-medium text-slate-700 dark:text-slate-200">SMS Alerts</span>
              <input type="checkbox" defaultChecked className="h-4 w-4 text-blue-600 rounded" />
            </label>
          </div>
          <div>
            <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-3">Security</h3>
            <button className="w-full py-2 bg-slate-100 text-slate-700 dark:text-slate-200 font-bold rounded-xl hover:bg-slate-200 transition-colors">
              Change Password
            </button>
            <button className="w-full py-2 bg-slate-100 text-slate-700 dark:text-slate-200 font-bold rounded-xl hover:bg-slate-200 transition-colors mt-2">
              Enable Two-Factor Auth
            </button>
          </div>
        </div>
      </Modal>

    </div>
  );
}

import React, { useRef } from 'react';
import { Outlet, NavLink } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { 
  LayoutDashboard, 
  Users, 
  FileText, 
  Calendar, 
  FlaskConical, 
  Settings, 
  LogOut,
  Bell,
  Search
} from 'lucide-react';

const navItems = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/patients', label: 'Patients', icon: Users },
  { path: '/consultations', label: 'Consultations', icon: FileText },
  { path: '/appointments', label: 'Appointments', icon: Calendar },
  { path: '/laboratories', label: 'Laboratory', icon: FlaskConical },
];

export default function DashboardLayout() {
  const { addToast } = useToast();
  const searchInputRef = useRef(null);

  const handleSearchFocus = () => {
    if (searchInputRef.current) {
      searchInputRef.current.focus();
    }
  };

  const handleSettings = () => {
    addToast('Opening settings panel...', 'info');
  };

  const handleLogout = () => {
    addToast('Successfully logged out.', 'success');
  };
  return (
    <div className="flex h-screen bg-[#F8FAFC]">
      <aside className="w-64 bg-white border-r border-slate-100 flex flex-col shadow-sm z-10">
        <div className="p-6 flex items-center gap-2 border-b border-slate-100">
          <div className="w-8 h-8 bg-primary rounded-lg flex items-center justify-center text-white font-bold text-xl shadow-sm">
            +
          </div>
          <span className="text-xl font-bold text-slate-800 tracking-tight">EHR <span className="text-primary">Nexus</span></span>
        </div>
        
        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) => `
                flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 font-medium
                ${isActive 
                  ? 'bg-primary/10 text-primary' 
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
            onClick={handleSettings}
            className="flex items-center gap-3 px-4 py-3 text-slate-500 hover:text-slate-900 w-full rounded-xl transition-colors font-medium"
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
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 group-focus-within:text-primary transition-colors" size={20} />
            <input 
              ref={searchInputRef}
              id="global-search-input"
              type="text" 
              placeholder="Search patients, results, ID..." 
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-transparent rounded-xl focus:bg-white focus:border-primary/30 focus:ring-4 focus:ring-primary/10 outline-none transition-all placeholder:text-slate-400"
            />
          </div>
          
          <div className="flex items-center gap-6">
            <button 
              onClick={() => addToast('You have 3 unread notifications.', 'info')}
              className="relative p-2 text-slate-400 hover:text-slate-600 transition-colors rounded-full hover:bg-slate-50"
            >
              <Bell size={24} />
              <span className="absolute top-1.5 right-1.5 w-2.5 h-2.5 bg-danger rounded-full ring-2 ring-white"></span>
            </button>
            <div className="flex items-center gap-3 border-l pl-6">
              <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold">
                SC
              </div>
              <div>
                <p className="text-sm font-bold text-slate-800">Dr. Sarah Connor</p>
                <p className="text-xs text-slate-500">Internal Medicine</p>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-8 relative">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

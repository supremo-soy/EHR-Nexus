import React, { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import { 
  LayoutDashboard, 
  Users, 
  Settings, 
  LogOut,
  ShieldCheck,
  Server
} from 'lucide-react';

const navItems = [
  { path: '/admin', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/admin/users', label: 'User Management', icon: Users },
  { path: '/admin/settings', label: 'System Settings', icon: Settings },
];

export default function AdminLayout() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { currentUser } = useAuth();
  
  const handleLogout = () => {
    navigate('/');
    addToast('Successfully logged out.', 'success');
  };

  return (
    <div className="flex h-screen bg-[#F8FAFC]">
      <aside className="w-64 bg-slate-900 border-r border-slate-800 flex flex-col shadow-xl z-10 text-white">
        <div className="p-6 flex items-center gap-2 border-b border-slate-800">
          <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center text-white font-bold shadow-sm">
            <ShieldCheck size={20} />
          </div>
          <span className="text-xl font-bold tracking-tight">System <span className="text-blue-400">Admin</span></span>
        </div>
        
        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/admin'}
              className={({ isActive }) => `
                flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 font-medium
                ${isActive 
                  ? 'bg-blue-600 text-white shadow-md' 
                  : 'text-slate-400 hover:bg-slate-800 hover:text-white'}
              `}
            >
              <item.icon size={20} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        
        <div className="p-4 border-t border-slate-800">
          <div className="mb-4 px-4 py-2 bg-slate-800 rounded-lg flex items-center gap-3">
             <Server size={16} className="text-emerald-400" />
             <div className="text-xs font-medium">
               <div className="text-slate-300">API Status</div>
               <div className="text-emerald-400">Online & Stable</div>
             </div>
          </div>
          <button 
            onClick={handleLogout}
            className="flex items-center gap-3 px-4 py-3 text-red-400 hover:bg-red-400/10 w-full rounded-xl transition-colors font-medium mt-1"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col h-screen overflow-hidden">
        <header className="h-20 bg-white/80 backdrop-blur-md border-b border-slate-100 flex items-center justify-between px-8 z-10 shadow-sm">
          <div className="text-lg font-bold text-slate-800">IT Administration Portal</div>
          
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-3 border-l pl-6">
              <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 font-bold">
                SA
              </div>
              <div className="hidden md:block text-left">
                <p className="text-sm font-bold text-slate-800">{currentUser?.email || 'admin@ehrnexus.com'}</p>
                <p className="text-xs text-slate-500 font-medium">System Administrator</p>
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

import React from 'react';
import { 
  Users, Calendar, FlaskConical, ClipboardList, 
  Bell, Search, Inbox
} from 'lucide-react';

const ILLUSTRATIONS = {
  patients: {
    icon: Users,
    gradient: 'from-blue-500 to-indigo-600',
    bg: 'bg-blue-50 dark:bg-blue-950/20',
    ring: 'ring-blue-100 dark:ring-blue-900/30',
  },
  appointments: {
    icon: Calendar,
    gradient: 'from-purple-500 to-fuchsia-600',
    bg: 'bg-purple-50 dark:bg-purple-950/20',
    ring: 'ring-purple-100 dark:ring-purple-900/30',
  },
  labs: {
    icon: FlaskConical,
    gradient: 'from-emerald-500 to-teal-600',
    bg: 'bg-emerald-50 dark:bg-emerald-950/20',
    ring: 'ring-emerald-100 dark:ring-emerald-900/30',
  },
  orders: {
    icon: ClipboardList,
    gradient: 'from-amber-500 to-orange-600',
    bg: 'bg-amber-50 dark:bg-amber-950/20',
    ring: 'ring-amber-100 dark:ring-amber-900/30',
  },
  notifications: {
    icon: Bell,
    gradient: 'from-rose-500 to-pink-600',
    bg: 'bg-rose-50 dark:bg-rose-950/20',
    ring: 'ring-rose-100 dark:ring-rose-900/30',
  },
  search: {
    icon: Search,
    gradient: 'from-slate-400 to-slate-600',
    bg: 'bg-slate-50 dark:bg-slate-800',
    ring: 'ring-slate-100 dark:ring-slate-700',
  },
  default: {
    icon: Inbox,
    gradient: 'from-slate-400 to-slate-600',
    bg: 'bg-slate-50 dark:bg-slate-800',
    ring: 'ring-slate-200 dark:ring-slate-700',
  },
};

export default function EmptyState({ 
  type = 'default', 
  title = 'No Data Found', 
  description = 'There are no items to display at this time.', 
  actionLabel, 
  onAction,
  className = '' 
}) {
  const config = ILLUSTRATIONS[type] || ILLUSTRATIONS.default;
  const Icon = config.icon;

  return (
    <div className={`flex flex-col items-center justify-center py-16 px-6 ${className}`}>
      {/* Animated Illustration Circle */}
      <div className={`relative mb-8`}>
        <div className={`w-28 h-28 rounded-full ${config.bg} ring-8 ${config.ring} flex items-center justify-center shadow-lg`}>
          <div className={`w-16 h-16 rounded-2xl bg-gradient-to-br ${config.gradient} flex items-center justify-center shadow-md transform rotate-3 transition-transform hover:rotate-0 hover:scale-110 duration-300`}>
            <Icon size={28} className="text-white" />
          </div>
        </div>
        {/* Decorative floating dots */}
        <div className="absolute -top-2 -right-2 w-4 h-4 rounded-full bg-primary/20 animate-bounce" style={{ animationDelay: '0s', animationDuration: '3s' }} />
        <div className="absolute -bottom-1 -left-3 w-3 h-3 rounded-full bg-primary/15 animate-bounce" style={{ animationDelay: '0.5s', animationDuration: '2.5s' }} />
        <div className="absolute top-1/2 -right-5 w-2 h-2 rounded-full bg-primary/10 animate-bounce" style={{ animationDelay: '1s', animationDuration: '4s' }} />
      </div>

      <h3 className="text-xl font-bold text-slate-700 dark:text-slate-200 mb-2 text-center">
        {title}
      </h3>
      <p className="text-sm text-slate-400 dark:text-slate-500 text-center max-w-sm leading-relaxed">
        {description}
      </p>

      {actionLabel && onAction && (
        <button
          onClick={onAction}
          className="mt-6 px-6 py-2.5 bg-primary text-white rounded-xl font-bold text-sm hover:bg-primary/90 transition-all shadow-md shadow-primary/15 hover:shadow-lg hover:shadow-primary/25 active:scale-95"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

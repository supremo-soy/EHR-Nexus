
import { TrendingUp, TrendingDown } from 'lucide-react';
import { cn } from '../../lib/utils';

export default function StatCard({ title, value, icon: Icon, trend, trendValue, className, colorTheme = 'default', onClick, plain = false, description }) {
  const isPositive = trend === 'up';
  const isNegative = trend === 'down';

  const themeClasses = {
    default: "bg-white border-slate-100 dark:bg-slate-800 dark:border-slate-700",
    blue: "bg-linear-to-br from-blue-50 to-indigo-50 border-blue-100 dark:from-slate-800/60 dark:to-slate-800/40 dark:border-slate-700/50",
    purple: "bg-linear-to-br from-purple-50 to-fuchsia-50 border-purple-100 dark:from-slate-800/60 dark:to-slate-800/40 dark:border-slate-700/50",
    emerald: "bg-linear-to-br from-emerald-50 to-teal-50 border-emerald-100 dark:from-slate-800/60 dark:to-slate-800/40 dark:border-slate-700/50",
    amber: "bg-linear-to-br from-slate-50 to-orange-50 border-slate-100 dark:from-slate-800/60 dark:to-slate-800/40 dark:border-slate-700/50"
  };

  const iconColors = {
    default: "bg-primary/10 text-primary",
    blue: "bg-blue-500/10 text-blue-600",
    purple: "bg-purple-500/10 text-purple-600",
    emerald: "bg-emerald-500/10 text-emerald-600",
    amber: "bg-slate-500/10 text-slate-600"
  };

  return (
    <div role={onClick ? "button" : undefined} tabIndex={onClick ? 0 : undefined} aria-label={onClick ? `${title}: ${value}` : undefined} onKeyDown={event => { if (onClick && ['Enter', ' '].includes(event.key)) { event.preventDefault(); onClick(); } }} onClick={onClick} className={cn(plain ? 'p-3.5 sm:p-5' : 'p-4 sm:p-6', "rounded-2xl border flex flex-col justify-between relative overflow-hidden group transition-colors focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-blue-500", plain ? 'bg-white border-slate-200 dark:bg-slate-800 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-500' : 'shadow-xs duration-300 hover:shadow-md hover:-translate-y-1', onClick && "cursor-pointer", !plain && themeClasses[colorTheme], className)}>
      <div className="flex justify-between items-start gap-2 mb-1 sm:mb-4">
        <div>
          <p className="text-xs sm:text-sm font-medium leading-snug text-slate-600 dark:text-slate-300 mb-1">{title}</p>
          <h3 className="text-2xl sm:text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">{value}</h3>
        </div>
        <div className={cn("p-3 rounded-xl hidden sm:block", iconColors[colorTheme])}>
          <Icon size={20} />
        </div>
      </div>
      {description && <p className="hidden sm:block text-xs leading-relaxed text-slate-500 dark:text-slate-400">{description}</p>}

      {trend && (
        <div className="flex items-center gap-2 mt-2">
          <span className={cn(
            "flex items-center text-xs font-bold px-1.5 py-0.5 rounded-md",
            isPositive && "text-success bg-success/10",
            isNegative && "text-danger bg-danger/10"
          )}>
            {isPositive ? <TrendingUp size={12} className="mr-1" /> : <TrendingDown size={12} className="mr-1" />}
            {trendValue}
          </span>
          <span className="text-xs text-slate-400">vs last month</span>
        </div>
      )}
    </div>
  );
}

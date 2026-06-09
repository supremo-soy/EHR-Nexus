import React from 'react';
import { TrendingUp, TrendingDown } from 'lucide-react';
import { cn } from '../../lib/utils';

export default function StatCard({ title, value, icon: Icon, trend, trendValue, className }) {
  const isPositive = trend === 'up';
  const isNegative = trend === 'down';
  
  return (
    <div className={cn("bg-white p-6 rounded-2xl shadow-sm border border-slate-100 flex flex-col justify-between relative overflow-hidden group", className)}>
      <div className="flex justify-between items-start mb-4">
        <div>
          <p className="text-sm font-medium text-slate-500 mb-1">{title}</p>
          <h3 className="text-3xl font-bold text-slate-800 tracking-tight">{value}</h3>
        </div>
        <div className="p-3 bg-primary/10 rounded-xl text-primary">
          <Icon size={20} />
        </div>
      </div>
      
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

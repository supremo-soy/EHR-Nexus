import React from 'react';

/**
 * Reusable Skeleton loading component with shimmer animation.
 * Usage:
 *   <Skeleton.Card />
 *   <Skeleton.Line width="w-3/4" />
 *   <Skeleton.Circle size={40} />
 *   <Skeleton.Table rows={5} cols={4} />
 *   <Skeleton.StatCard count={4} />
 */

const shimmerClass = "animate-pulse bg-gradient-to-r from-slate-200 via-slate-100 to-slate-200 dark:from-slate-700 dark:via-slate-600 dark:to-slate-700 bg-[length:200%_100%]";

function Line({ width = 'w-full', height = 'h-3', className = '' }) {
  return <div className={`${shimmerClass} rounded-md ${width} ${height} ${className}`} />;
}

function Circle({ size = 40, className = '' }) {
  return (
    <div 
      className={`${shimmerClass} rounded-full ${className}`}
      style={{ width: size, height: size }}
    />
  );
}

function Card({ className = '' }) {
  return (
    <div className={`bg-white dark:bg-slate-800 rounded-2xl border border-slate-100 dark:border-slate-700/60 p-6 shadow-sm ${className}`}>
      <div className="flex items-center gap-4 mb-4">
        <Circle size={44} />
        <div className="flex-1 space-y-2">
          <Line width="w-1/3" height="h-4" />
          <Line width="w-1/2" height="h-3" />
        </div>
      </div>
      <div className="space-y-3 mt-4">
        <Line width="w-full" />
        <Line width="w-5/6" />
        <Line width="w-4/6" />
      </div>
    </div>
  );
}

function StatCard({ count = 4, className = '' }) {
  return (
    <div className={`grid grid-cols-2 lg:grid-cols-${count} gap-4 ${className}`}>
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-100 dark:border-slate-700/60 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <Circle size={36} />
            <Line width="w-16" height="h-5" />
          </div>
          <Line width="w-2/3" height="h-3" />
        </div>
      ))}
    </div>
  );
}

function Table({ rows = 5, cols = 4, className = '' }) {
  return (
    <div className={`bg-white dark:bg-slate-800 rounded-2xl border border-slate-100 dark:border-slate-700/60 shadow-sm overflow-hidden ${className}`}>
      {/* Header */}
      <div className="bg-slate-50 dark:bg-slate-900 border-b border-slate-100 dark:border-slate-700 p-4 flex gap-4">
        {Array.from({ length: cols }).map((_, i) => (
          <Line key={i} width={i === 0 ? "w-1/4" : "w-1/6"} height="h-3" />
        ))}
      </div>
      {/* Rows */}
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="p-4 flex items-center gap-4 border-b border-slate-50 dark:border-slate-700/40">
          {r < 2 && <Circle size={32} />}
          {Array.from({ length: cols - (r < 2 ? 1 : 0) }).map((_, c) => (
            <Line key={c} width={c === 0 ? "w-1/3" : "w-1/5"} height="h-3" />
          ))}
        </div>
      ))}
    </div>
  );
}

function Chart({ className = '' }) {
  return (
    <div className={`bg-white dark:bg-slate-800 rounded-2xl border border-slate-100 dark:border-slate-700/60 p-6 shadow-sm ${className}`}>
      <div className="flex justify-between mb-6">
        <Line width="w-1/4" height="h-5" />
        <div className="flex gap-2">
          <Line width="w-16" height="h-8" />
          <Line width="w-16" height="h-8" />
        </div>
      </div>
      <div className="flex items-end gap-2 h-48">
        {[40, 65, 50, 80, 70, 90, 55, 75, 60, 85, 45, 70].map((h, i) => (
          <div key={i} className="flex-1 flex flex-col justify-end">
            <div className={`${shimmerClass} rounded-t-md w-full`} style={{ height: `${h}%` }} />
          </div>
        ))}
      </div>
    </div>
  );
}

const Skeleton = { Line, Circle, Card, StatCard, Table, Chart };
export default Skeleton;

import React from 'react';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';

export default function BiomarkerSparkline({ points = [], label = '', unit = '', isHighAlert = false }) {
  if (!points || points.length < 2) {
    return (
      <span className="text-[11px] text-slate-400 font-mono italic">
        Baseline
      </span>
    );
  }

  // Filter and parse numbers
  const nums = points.map(p => typeof p === 'number' ? p : parseFloat(String(p).replace(/[^0-9.]/g, ''))).filter(n => !isNaN(n));
  if (nums.length < 2) return null;

  const min = Math.min(...nums);
  const max = Math.max(...nums);
  const range = max - min === 0 ? 1 : max - min;

  // SVG dimensions
  const width = 54;
  const height = 18;
  const padding = 3;

  // Calculate SVG polyline points
  const coords = nums.map((val, idx) => {
    const x = padding + (idx / (nums.length - 1)) * (width - 2 * padding);
    const y = height - padding - ((val - min) / range) * (height - 2 * padding);
    return `${x},${y}`;
  }).join(' ');

  const first = nums[0];
  const last = nums[nums.length - 1];
  const delta = last - first;
  const pctChange = first !== 0 ? Math.round((delta / first) * 100) : 0;

  // Determine trajectory styling
  const isRising = delta > 0.05 * first;
  const isFalling = delta < -0.05 * first;

  let badgeColor = 'text-slate-500 bg-slate-100 dark:bg-slate-700/50 dark:text-slate-400';
  let lineColor = '#94a3b8'; // slate-400
  let TrendIcon = Minus;

  if (isRising) {
    TrendIcon = TrendingUp;
    if (isHighAlert) {
      badgeColor = 'text-rose-700 bg-rose-50 dark:bg-rose-950/30 dark:text-rose-400 border border-rose-200 dark:border-rose-900/40';
      lineColor = '#f43f5e'; // rose-500
    } else {
      badgeColor = 'text-primary bg-primary/10 border border-primary/20';
      lineColor = '#3b82f6'; // primary
    }
  } else if (isFalling) {
    TrendIcon = TrendingDown;
    badgeColor = 'text-emerald-700 bg-emerald-50 dark:bg-emerald-950/30 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-900/40';
    lineColor = '#10b981'; // emerald-500
  }

  return (
    <div className="inline-flex items-center gap-1.5" title={`Trend: ${first} → ${last} ${unit} (${pctChange > 0 ? '+' : ''}${pctChange}%)`}>
      <svg width={width} height={height} className="overflow-visible shrink-0">
        <polyline
          fill="none"
          stroke={lineColor}
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          points={coords}
        />
        {nums.length > 0 && (
          <circle
            cx={coords.split(' ').slice(-1)[0].split(',')[0]}
            cy={coords.split(' ').slice(-1)[0].split(',')[1]}
            r="2.5"
            fill={lineColor}
          />
        )}
      </svg>
      <span className={`inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[10px] font-bold ${badgeColor}`}>
        <TrendIcon size={10} />
        {Math.abs(pctChange)}%
      </span>
    </div>
  );
}

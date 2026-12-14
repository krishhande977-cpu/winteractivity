"use client";

import React, { useState } from "react";
import type { CategoryBreakdown } from "@/lib/types";

const PALETTE = [
  "#8b5cf6", // violet
  "#3b82f6", // electric blue
  "#f43f5e", // rose
  "#06b6d4", // cyan
  "#f59e0b", // amber
  "#10b981", // emerald
];

export function FailureCategoryChart({ items }: { items: CategoryBreakdown[] }) {
  const [activeIdx, setActiveIdx] = useState<number | null>(null);

  if (!items || items.length === 0) {
    return (
      <div className="flex h-56 items-center justify-center text-sm text-slate-500">
        No failed build classifications yet.
      </div>
    );
  }

  const total = items.reduce((acc, item) => acc + item.count, 0);
  const radius = 58;
  const circumference = 2 * Math.PI * radius;

  let cumulativePercent = 0;
  const segments = items.map((item, idx) => {
    const pct = total > 0 ? item.count / total : 0;
    const strokeDasharray = `${pct * circumference} ${circumference}`;
    const strokeDashoffset = -cumulativePercent * circumference;
    cumulativePercent += pct;
    return {
      ...item,
      pct,
      color: PALETTE[idx % PALETTE.length],
      strokeDasharray,
      strokeDashoffset,
    };
  });

  const focused = activeIdx !== null ? segments[activeIdx] : null;

  return (
    <div className="flex flex-col items-center gap-6 sm:flex-row">
      {/* Donut Ring */}
      <div className="relative flex h-40 w-40 shrink-0 items-center justify-center">
        <svg viewBox="0 0 150 150" className="h-40 w-40 -rotate-90">
          <circle
            cx="75"
            cy="75"
            r={radius}
            fill="transparent"
            stroke="rgba(148,163,184,0.1)"
            strokeWidth="18"
          />
          {segments.map((seg, idx) => (
            <circle
              key={seg.category}
              cx="75"
              cy="75"
              r={radius}
              fill="transparent"
              stroke={seg.color}
              strokeWidth={activeIdx === idx ? 22 : 18}
              strokeDasharray={seg.strokeDasharray}
              strokeDashoffset={seg.strokeDashoffset}
              className="cursor-pointer transition-all duration-200"
              onMouseEnter={() => setActiveIdx(idx)}
              onMouseLeave={() => setActiveIdx(null)}
            />
          ))}
        </svg>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-2xl font-bold text-white">
            {focused ? focused.count : total}
          </span>
          <span className="max-w-[80px] truncate text-[10px] uppercase tracking-wider text-slate-400">
            {focused ? focused.category.split(" ")[0] : "Analyzed"}
          </span>
        </div>
      </div>

      {/* Category Bars */}
      <div className="w-full flex-1 space-y-2.5">
        {segments.map((seg, idx) => (
          <div
            key={seg.category}
            onMouseEnter={() => setActiveIdx(idx)}
            onMouseLeave={() => setActiveIdx(null)}
            className={`cursor-pointer rounded-lg px-2.5 py-1.5 transition-colors ${
              activeIdx === idx ? "bg-slate-800/70" : "hover:bg-slate-900/60"
            }`}
          >
            <div className="flex items-center justify-between text-xs">
              <span className="flex items-center gap-2 font-medium text-slate-200">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: seg.color }}
                />
                {seg.category}
              </span>
              <span className="text-slate-400">
                {seg.count} ({Math.round(seg.pct * 100)}%)
              </span>
            </div>
            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800/90">
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{
                  width: `${Math.max(seg.pct * 100, 6)}%`,
                  backgroundColor: seg.color,
                }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

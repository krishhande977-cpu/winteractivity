"use client";

import React, { useState } from "react";
import type { TrendPoint } from "@/lib/types";

export function BuildTrendChart({ data }: { data: TrendPoint[] }) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  if (!data || data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-slate-500">
        No build history available for this period.
      </div>
    );
  }

  const width = 680;
  const height = 240;
  const padL = 34;
  const padR = 16;
  const padT = 18;
  const padB = 34;
  const chartW = width - padL - padR;
  const chartH = height - padT - padB;

  const maxTotal = Math.max(...data.map((d) => d.total), 3);
  const slotW = chartW / data.length;
  const barW = Math.min(26, Math.max(10, slotW * 0.42));

  // Build smooth line path for success count
  const pointsSuccess = data.map((d, idx) => {
    const x = padL + idx * slotW + slotW / 2;
    const y = padT + chartH - (d.success / maxTotal) * chartH;
    return { x, y };
  });

  const linePath = pointsSuccess
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(" ");

  const areaPath =
    pointsSuccess.length > 0
      ? `${linePath} L ${pointsSuccess[pointsSuccess.length - 1].x.toFixed(1)} ${(padT + chartH).toFixed(1)} L ${pointsSuccess[0].x.toFixed(1)} ${(padT + chartH).toFixed(1)} Z`
      : "";

  const activePoint = hoveredIdx !== null ? data[hoveredIdx] : null;

  return (
    <div className="relative">
      {/* Legend & Live Hover Readout */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-4 text-slate-400">
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-blue-500" />
            Successful Builds
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-rose-500" />
            Failed Builds
          </span>
        </div>
        {activePoint ? (
          <div className="flex items-center gap-3 rounded-lg bg-slate-900/90 px-3 py-1 text-slate-200 ring-1 ring-slate-700/80">
            <span className="font-medium text-slate-300">{activePoint.date}</span>
            <span className="text-emerald-400">{activePoint.success} passed</span>
            <span className="text-rose-400">{activePoint.failure} failed</span>
            <span className="text-blue-400">{activePoint.success_rate}% rate</span>
          </div>
        ) : (
          <span className="text-slate-500">Hover bars to inspect daily build telemetry</span>
        )}
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-60 w-full overflow-visible select-none"
        role="img"
        aria-label="Build success and failure trend chart"
      >
        <defs>
          <linearGradient id="successAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#3b82f6" stopOpacity="0.0" />
          </linearGradient>
          <linearGradient id="successBarGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#3b82f6" />
            <stop offset="100%" stopColor="#6366f1" />
          </linearGradient>
          <linearGradient id="failBarGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#f43f5e" />
            <stop offset="100%" stopColor="#be123c" />
          </linearGradient>
        </defs>

        {/* Horizontal grid lines */}
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const y = padT + chartH - t * chartH;
          const label = Math.round(t * maxTotal);
          return (
            <g key={t}>
              <line
                x1={padL}
                y1={y}
                x2={width - padR}
                y2={y}
                stroke="rgba(148,163,184,0.12)"
                strokeDasharray="3 3"
              />
              <text
                x={padL - 8}
                y={y + 4}
                textAnchor="end"
                className="fill-slate-500 text-[10px]"
              >
                {label}
              </text>
            </g>
          );
        })}

        {/* Area curve */}
        {areaPath && <path d={areaPath} fill="url(#successAreaGrad)" />}
        {linePath && (
          <path
            d={linePath}
            fill="none"
            stroke="#60a5fa"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            opacity="0.7"
          />
        )}

        {/* Stacked / Paired Bars */}
        {data.map((d, idx) => {
          const cx = padL + idx * slotW + slotW / 2;
          const succH = (d.success / maxTotal) * chartH;
          const failH = (d.failure / maxTotal) * chartH;
          const isHovered = hoveredIdx === idx;
          const shortDate = d.date.slice(5);

          return (
            <g
              key={d.date}
              onMouseEnter={() => setHoveredIdx(idx)}
              onMouseLeave={() => setHoveredIdx(null)}
              className="cursor-pointer"
            >
              {/* Hover highlight column */}
              <rect
                x={padL + idx * slotW + 2}
                y={padT}
                width={Math.max(slotW - 4, 1)}
                height={chartH}
                rx={6}
                fill={isHovered ? "rgba(59,130,246,0.08)" : "transparent"}
              />

              {/* Success bar */}
              {d.success > 0 && (
                <rect
                  x={cx - barW / 2 - 2}
                  y={padT + chartH - succH}
                  width={barW * 0.6}
                  height={Math.max(succH, 3)}
                  rx={3}
                  fill="url(#successBarGrad)"
                  opacity={isHovered ? 1 : 0.88}
                />
              )}

              {/* Failure bar */}
              {d.failure > 0 && (
                <rect
                  x={cx + barW * 0.12}
                  y={padT + chartH - failH}
                  width={barW * 0.52}
                  height={Math.max(failH, 3)}
                  rx={3}
                  fill="url(#failBarGrad)"
                  opacity={isHovered ? 1 : 0.9}
                />
              )}

              {/* X-axis label */}
              <text
                x={cx}
                y={height - 10}
                textAnchor="middle"
                className={`text-[10px] ${isHovered ? "fill-blue-300 font-semibold" : "fill-slate-500"}`}
              >
                {shortDate}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

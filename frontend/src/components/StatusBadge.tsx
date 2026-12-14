"use client";

import React from "react";
import { CheckCircle2, XCircle, Clock, Ban, AlertTriangle, ShieldAlert } from "lucide-react";

export function StatusBadge({ status }: { status: string }) {
  const s = (status || "").toLowerCase();
  if (s === "success") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-emerald-400 ring-1 ring-inset ring-emerald-500/25">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Success
      </span>
    );
  }
  if (s === "failure") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-500/10 px-2.5 py-0.5 text-xs font-medium text-rose-400 ring-1 ring-inset ring-rose-500/25">
        <XCircle className="h-3.5 w-3.5" />
        Failed
      </span>
    );
  }
  if (s === "in_progress" || s === "queued") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-500/10 px-2.5 py-0.5 text-xs font-medium text-blue-400 ring-1 ring-inset ring-blue-500/25">
        <Clock className="h-3.5 w-3.5 animate-pulse" />
        Running
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-500/10 px-2.5 py-0.5 text-xs font-medium text-slate-400 ring-1 ring-inset ring-slate-500/25">
      <Ban className="h-3.5 w-3.5" />
      {status || "Unknown"}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: string }) {
  const s = (severity || "medium").toLowerCase();
  if (s === "critical") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-rose-500/15 px-2 py-0.5 text-xs font-semibold uppercase tracking-wide text-rose-300 ring-1 ring-rose-500/30">
        <ShieldAlert className="h-3 w-3" />
        Critical
      </span>
    );
  }
  if (s === "high") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-amber-500/15 px-2 py-0.5 text-xs font-semibold uppercase tracking-wide text-amber-300 ring-1 ring-amber-500/30">
        <AlertTriangle className="h-3 w-3" />
        High
      </span>
    );
  }
  if (s === "medium") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-violet-500/15 px-2 py-0.5 text-xs font-semibold uppercase tracking-wide text-violet-300 ring-1 ring-violet-500/30">
        Medium
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-sky-500/15 px-2 py-0.5 text-xs font-semibold uppercase tracking-wide text-sky-300 ring-1 ring-sky-500/30">
      Low
    </span>
  );
}

export function formatRelativeTime(iso: string): string {
  const date = new Date(iso);
  const diffMs = Date.now() - date.getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

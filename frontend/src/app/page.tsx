"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  Bell,
  CheckCircle2,
  Clock,
  GitBranch,
  Layers,
  Play,
  RefreshCw,
  Sparkles,
  TrendingUp,
  XCircle,
  Zap,
} from "lucide-react";
import { SidebarShell } from "@/components/SidebarShell";
import { BuildTrendChart } from "@/components/BuildTrendChart";
import { FailureCategoryChart } from "@/components/FailureCategoryChart";
import { SeverityBadge, StatusBadge, formatRelativeTime } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { DashboardStats, Repository } from "@/lib/types";

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [repos, setRepos] = useState<Repository[]>([]);
  const [days, setDays] = useState(10);
  const [loading, setLoading] = useState(true);
  const [simulating, setSimulating] = useState(false);
  const [scenario, setScenario] = useState("docker_build");
  const [selectedRepoId, setSelectedRepoId] = useState<number>(0);
  const [toast, setToast] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [s, r] = await Promise.all([api.getDashboardStats(days), api.listRepositories()]);
      setStats(s);
      setRepos(r);
      if (r.length > 0 && selectedRepoId === 0) {
        setSelectedRepoId(r[0].id);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [days, selectedRepoId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSimulateFailure = async () => {
    if (!selectedRepoId) return;
    setSimulating(true);
    try {
      const build = await api.simulateFailure(selectedRepoId, {
        scenario,
        branch: "main",
        notify: true,
      });
      setToast(
        `Simulated failure #${build.run_number} analyzed by AI & dispatched to n8n/Slack/Telegram!`
      );
      await loadData();
      setTimeout(() => setToast(null), 6000);
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setSimulating(false);
    }
  };

  return (
    <SidebarShell
      title="DevOps Command Center"
      subtitle="Real-time GitHub Actions telemetry, AI root-cause diagnostics, and alert automation"
      actions={
        <>
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="rounded-xl border border-slate-800 bg-slate-900/90 px-3 py-2 text-xs font-medium text-slate-200 outline-none focus:border-blue-500"
          >
            <option value={7}>Last 7 Days</option>
            <option value={10}>Last 10 Days</option>
            <option value={30}>Last 30 Days</option>
          </select>
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900/90 px-3.5 py-2 text-xs font-medium text-slate-200 transition hover:border-slate-700 hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
          <Link
            href="/analyzer"
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-blue-600/20 transition hover:from-blue-500 hover:to-violet-500"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Analyze Logs
          </Link>
        </>
      }
    >
      {toast && (
        <div className="mb-6 flex items-center justify-between rounded-xl border border-blue-500/35 bg-blue-500/10 px-4 py-3 text-xs text-blue-200">
          <span className="flex items-center gap-2">
            <Zap className="h-4 w-4 text-blue-400" />
            {toast}
          </span>
          <button onClick={() => setToast(null)} className="text-slate-400 hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      {loading || !stats ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="glass-card h-32 animate-pulse rounded-2xl p-5" />
          ))}
        </div>
      ) : (
        <div className="space-y-6">
          {/* KPI Row */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="glass-card glass-card-hover rounded-2xl p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">Total Builds</span>
                <div className="rounded-lg bg-blue-500/10 p-2 text-blue-400">
                  <Layers className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 flex items-baseline gap-2.5">
                <span className="text-3xl font-bold text-white">{stats.total_builds}</span>
                <span className="text-xs text-slate-400">across {stats.total_repositories} repos</span>
              </div>
              <div className="mt-3 flex items-center gap-2 text-[11px] text-slate-400">
                <Clock className="h-3 w-3 text-blue-400" />
                Avg duration: <span className="text-slate-200">{stats.avg_duration_seconds}s</span>
              </div>
            </div>

            <div className="glass-card glass-card-hover rounded-2xl p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">Successful Builds</span>
                <div className="rounded-lg bg-emerald-500/10 p-2 text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 flex items-baseline gap-2.5">
                <span className="text-3xl font-bold text-white">{stats.successful_builds}</span>
                <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-400">
                  {stats.success_rate}% rate
                </span>
              </div>
              <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-cyan-400"
                  style={{ width: `${stats.success_rate}%` }}
                />
              </div>
            </div>

            <div className="glass-card glass-card-hover rounded-2xl p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">Failed Builds</span>
                <div className="rounded-lg bg-rose-500/10 p-2 text-rose-400">
                  <XCircle className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 flex items-baseline gap-2.5">
                <span className="text-3xl font-bold text-white">{stats.failed_builds}</span>
                <span className="text-xs text-violet-300">{stats.total_analyses} AI-analyzed</span>
              </div>
              <div className="mt-3 flex items-center gap-2 text-[11px] text-slate-400">
                <Sparkles className="h-3 w-3 text-violet-400" />
                LLM Mode: <span className="uppercase text-slate-200">{stats.llm_mode}</span>
              </div>
            </div>

            <div className="glass-card glass-card-hover rounded-2xl p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">Alerts Dispatched</span>
                <div className="rounded-lg bg-violet-500/10 p-2 text-violet-400">
                  <Bell className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 flex items-baseline gap-2.5">
                <span className="text-3xl font-bold text-white">{stats.total_notifications_sent}</span>
                <span className="text-xs text-slate-400">n8n · Slack · Telegram</span>
              </div>
              <div className="mt-3 flex items-center gap-2 text-[11px] text-slate-400">
                <Activity className="h-3 w-3 text-emerald-400" />
                Storage: <span className="text-slate-200">{stats.db_backend}</span>
              </div>
            </div>
          </div>

          {/* Interactive Simulation Bar */}
          <div className="glass-card flex flex-col justify-between gap-4 rounded-2xl border-blue-500/20 p-5 md:flex-row md:items-center">
            <div>
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-violet-500/15 px-2 py-0.5 text-[11px] font-semibold text-violet-300 ring-1 ring-violet-500/30">
                  Live Pipeline Simulator
                </span>
                <h2 className="text-sm font-semibold text-white">
                  Trigger End-to-End CI Failure & AI Fix Pipeline
                </h2>
              </div>
              <p className="mt-1 text-xs text-slate-400">
                Simulates a GitHub Actions failure webhook, runs AI root-cause analysis, and dispatches alerts to n8n / Slack / Telegram.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <select
                value={selectedRepoId}
                onChange={(e) => setSelectedRepoId(Number(e.target.value))}
                className="rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-slate-200 outline-none focus:border-blue-500"
              >
                {repos.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.full_name}
                  </option>
                ))}
              </select>
              <select
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
                className="rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-slate-200 outline-none focus:border-blue-500"
              >
                <option value="docker_build">Docker COPY Error</option>
                <option value="pytest_db">PostgreSQL Connection Refused</option>
                <option value="typescript_error">TypeScript TS2345 Error</option>
                <option value="npm_dependency">npm ERESOLVE Conflict</option>
                <option value="k8s_oom">Runner OOMKilled (Exit 137)</option>
                <option value="random">Random Scenario</option>
              </select>
              <button
                onClick={handleSimulateFailure}
                disabled={simulating || !selectedRepoId}
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-rose-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-rose-600/20 transition hover:from-rose-500 hover:to-violet-500 disabled:opacity-60"
              >
                <Play className="h-3.5 w-3.5" />
                {simulating ? "Analyzing..." : "Simulate Failure"}
              </button>
            </div>
          </div>

          {/* Charts Grid */}
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="glass-card rounded-2xl p-6 lg:col-span-7">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="flex items-center gap-2 text-base font-semibold text-white">
                    <TrendingUp className="h-4 w-4 text-blue-400" />
                    Build Execution Trends
                  </h2>
                  <p className="text-xs text-slate-400">
                    Daily successful vs failed workflow runs
                  </p>
                </div>
              </div>
              <BuildTrendChart data={stats.trends} />
            </div>

            <div className="glass-card rounded-2xl p-6 lg:col-span-5">
              <div className="mb-4">
                <h2 className="flex items-center gap-2 text-base font-semibold text-white">
                  <Sparkles className="h-4 w-4 text-violet-400" />
                  AI Failure Classification
                </h2>
                <p className="text-xs text-slate-400">
                  Root-cause categories detected across failed pipelines
                </p>
              </div>
              <FailureCategoryChart items={stats.failure_categories} />
            </div>
          </div>

          {/* Bottom Grid: Repo Health + Recent Activity */}
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Repository Health */}
            <div className="glass-card rounded-2xl p-6 lg:col-span-4">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-base font-semibold text-white">
                  <GitBranch className="h-4 w-4 text-blue-400" />
                  Repository Health
                </h2>
                <Link
                  href="/repositories"
                  className="text-xs font-medium text-blue-400 hover:text-blue-300"
                >
                  Manage
                </Link>
              </div>
              <div className="space-y-3">
                {stats.repo_health.map((repo) => (
                  <div
                    key={repo.id}
                    className="rounded-xl border border-slate-800/80 bg-slate-900/50 p-3.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-medium text-slate-100">
                        {repo.full_name}
                      </span>
                      <StatusBadge status={repo.last_status || "success"} />
                    </div>
                    <div className="mt-2.5 flex items-center justify-between text-xs text-slate-400">
                      <span>
                        {repo.success_builds}/{repo.total_builds} passed
                      </span>
                      <span className="font-semibold text-slate-200">{repo.success_rate}%</span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-blue-500 to-violet-500"
                        style={{ width: `${repo.success_rate}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Recent Builds & AI Explanations */}
            <div className="glass-card rounded-2xl p-6 lg:col-span-8">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    Recent Pipeline Runs & AI Insights
                  </h2>
                  <p className="text-xs text-slate-400">
                    Click any run to view raw logs, plain-English explanation, and code fix
                  </p>
                </div>
                <Link
                  href="/builds"
                  className="inline-flex items-center gap-1 text-xs font-medium text-blue-400 hover:text-blue-300"
                >
                  View all builds
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              </div>

              <div className="divide-y divide-slate-800/70">
                {stats.recent_builds.map((b) => (
                  <Link
                    key={b.id}
                    href={`/builds/${b.id}`}
                    className="group block py-3.5 transition first:pt-0 last:pb-0 hover:bg-slate-900/30"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge status={b.status} />
                          <span className="text-sm font-semibold text-slate-100 group-hover:text-blue-400">
                            {b.repository_full_name}
                          </span>
                          <span className="text-xs text-slate-500">#{b.run_number}</span>
                          <span className="rounded bg-slate-800/80 px-2 py-0.5 text-[11px] font-mono text-slate-300">
                            {b.branch}
                          </span>
                        </div>
                        <p className="mt-1 truncate text-xs text-slate-400">
                          {b.workflow_name} · {b.commit_message}
                        </p>
                      </div>

                      <div className="flex items-center gap-3 text-right text-xs text-slate-400">
                        {b.analysis && <SeverityBadge severity={b.analysis.severity} />}
                        <span>{b.duration_seconds}s</span>
                        <span>{formatRelativeTime(b.created_at)}</span>
                      </div>
                    </div>

                    {b.analysis && (
                      <div className="mt-2.5 rounded-xl border border-rose-500/20 bg-rose-500/5 px-3.5 py-2 text-xs text-slate-300">
                        <span className="font-semibold text-violet-300">
                          AI Diagnosis ({b.analysis.error_category}):
                        </span>{" "}
                        {b.analysis.root_cause}
                      </div>
                    )}
                  </Link>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </SidebarShell>
  );
}

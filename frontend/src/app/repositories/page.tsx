"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Check,
  Copy,
  GitBranch,
  Play,
  Plus,
  RefreshCw,
  Trash2,
  Webhook,
} from "lucide-react";
import { SidebarShell } from "@/components/SidebarShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { Repository } from "@/lib/types";

export default function RepositoriesPage() {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [loading, setLoading] = useState(true);
  const [fullName, setFullName] = useState("");
  const [branch, setBranch] = useState("main");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [copiedWebhook, setCopiedWebhook] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const webhookEndpoint = `${apiBase}/api/v1/webhooks/github`;

  const loadRepos = useCallback(async () => {
    try {
      const data = await api.listRepositories();
      setRepos(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRepos();
  }, [loadRepos]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setCreating(true);
    try {
      await api.createRepository({
        full_name: fullName.trim(),
        default_branch: branch.trim() || "main",
        description: description.trim(),
      });
      setFullName("");
      setDescription("");
      setMessage("Repository connected to DeployBot!");
      await loadRepos();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect repository");
    } finally {
      setCreating(false);
    }
  };

  const handleSync = async (id: number) => {
    setBusyId(id);
    setMessage(null);
    try {
      const synced = await api.syncRepository(id);
      setMessage(`Synced ${synced.length} workflow run(s) from GitHub Actions.`);
      await loadRepos();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setBusyId(null);
    }
  };

  const handleSimulate = async (id: number) => {
    setBusyId(id);
    setMessage(null);
    try {
      const build = await api.simulateFailure(id, { scenario: "random", notify: true });
      setMessage(
        `Simulated failure run #${build.run_number} (${build.analysis?.error_category ?? "Analyzed"}) & dispatched alerts.`
      );
      await loadRepos();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (id: number, name: string) => {
    if (!confirm(`Remove ${name} and its build history?`)) return;
    setBusyId(id);
    try {
      await api.deleteRepository(id);
      await loadRepos();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <SidebarShell
      title="Connected Repositories"
      subtitle="Connect GitHub repositories, configure webhook ingestion, and sync GitHub Actions runs"
    >
      {/* Webhook Info Banner */}
      <div className="glass-card mb-6 rounded-2xl border-blue-500/25 p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Webhook className="h-4 w-4 text-blue-400" />
              GitHub Webhook Endpoint
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              In GitHub Repo Settings -&gt; Webhooks, set Payload URL to this endpoint, Content type{" "}
              <code className="text-slate-200">application/json</code>, and subscribe to{" "}
              <code className="text-blue-300">workflow_run</code> events.
            </p>
          </div>
          <div className="flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2">
            <code className="text-xs text-cyan-300">{webhookEndpoint}</code>
            <button
              onClick={async () => {
                await navigator.clipboard.writeText(webhookEndpoint);
                setCopiedWebhook(true);
                setTimeout(() => setCopiedWebhook(false), 2000);
              }}
              className="rounded-lg bg-slate-800 p-1.5 text-slate-300 hover:text-white"
              title="Copy webhook URL"
            >
              {copiedWebhook ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>
      </div>

      {message && (
        <div className="mb-5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-200">
          {message}
        </div>
      )}
      {error && (
        <div className="mb-5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Connect Repo Form */}
        <form onSubmit={handleCreate} className="glass-card h-fit rounded-2xl p-6 lg:col-span-4">
          <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
            <Plus className="h-4 w-4 text-blue-400" />
            Connect GitHub Repository
          </h3>
          <div className="space-y-3.5">
            <div>
              <label className="mb-1 block text-xs text-slate-400">
                Repository (owner/name)
              </label>
              <input
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="acme-cloud/billing-api"
                pattern="^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Default Branch</label>
              <input
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                placeholder="main"
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Description</label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Short service summary..."
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500"
              />
            </div>
            <button
              type="submit"
              disabled={creating}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 py-2.5 text-xs font-semibold text-white shadow-lg shadow-blue-600/20 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              {creating ? "Connecting..." : "Connect Repository"}
            </button>
          </div>
        </form>

        {/* Repo Cards */}
        <div className="space-y-4 lg:col-span-8">
          {loading ? (
            <div className="glass-card h-40 animate-pulse rounded-2xl" />
          ) : (
            repos.map((repo) => (
              <div key={repo.id} className="glass-card glass-card-hover rounded-2xl p-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2.5">
                      <GitBranch className="h-4 w-4 text-blue-400" />
                      <h3 className="text-base font-semibold text-white">{repo.full_name}</h3>
                      <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                        {repo.default_branch}
                      </span>
                      {repo.last_build_status && <StatusBadge status={repo.last_build_status} />}
                    </div>
                    <p className="mt-1.5 text-xs text-slate-400">
                      {repo.description || "Connected GitHub repository"}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => handleSync(repo.id)}
                      disabled={busyId === repo.id}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-blue-500/50 hover:text-white disabled:opacity-50"
                    >
                      <RefreshCw className={`h-3.5 w-3.5 ${busyId === repo.id ? "animate-spin" : ""}`} />
                      Sync Runs
                    </button>
                    <button
                      onClick={() => handleSimulate(repo.id)}
                      disabled={busyId === repo.id}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600/20 px-3 py-1.5 text-xs font-medium text-rose-300 ring-1 ring-rose-500/30 hover:bg-rose-600/30 disabled:opacity-50"
                    >
                      <Play className="h-3.5 w-3.5" />
                      Simulate Failure
                    </button>
                    <button
                      onClick={() => handleDelete(repo.id, repo.full_name)}
                      disabled={busyId === repo.id}
                      className="rounded-xl p-1.5 text-slate-500 hover:bg-slate-800 hover:text-rose-400"
                      title="Delete repository"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-3 gap-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3 text-center text-xs">
                  <div>
                    <div className="text-slate-400">Total Runs</div>
                    <div className="mt-0.5 text-sm font-bold text-white">{repo.total_builds}</div>
                  </div>
                  <div>
                    <div className="text-slate-400">Failed Runs</div>
                    <div className="mt-0.5 text-sm font-bold text-rose-400">{repo.failed_builds}</div>
                  </div>
                  <div>
                    <div className="text-slate-400">Success Rate</div>
                    <div className="mt-0.5 text-sm font-bold text-emerald-400">
                      {repo.success_rate}%
                    </div>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </SidebarShell>
  );
}

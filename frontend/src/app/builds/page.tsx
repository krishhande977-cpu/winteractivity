"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Filter,
  GitCommit,
  Search,
  Sparkles,
} from "lucide-react";
import { SidebarShell } from "@/components/SidebarShell";
import { SeverityBadge, StatusBadge, formatRelativeTime } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { Build, Repository } from "@/lib/types";

export default function BuildsHistoryPage() {
  const [builds, setBuilds] = useState<Build[]>([]);
  const [repos, setRepos] = useState<Repository[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [repoFilter, setRepoFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [search, setSearch] = useState<string>("");
  const [loading, setLoading] = useState(true);

  const loadBuilds = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listBuilds({
        repository_id: repoFilter ? Number(repoFilter) : undefined,
        status: statusFilter,
        search: search.trim() || undefined,
        page,
        page_size: pageSize,
      });
      setBuilds(res.items);
      setTotal(res.total);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [repoFilter, statusFilter, search, page]);

  useEffect(() => {
    api.listRepositories().then(setRepos).catch(console.error);
  }, []);

  useEffect(() => {
    loadBuilds();
  }, [loadBuilds]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <SidebarShell
      title="Build History"
      subtitle="Searchable ledger of every GitHub Actions workflow run, pipeline log, and AI analysis"
      actions={
        <Link
          href="/analyzer"
          className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-blue-600/20"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Ingest & Analyze Log
        </Link>
      }
    >
      {/* Filters */}
      <div className="glass-card mb-6 flex flex-wrap items-center gap-3 rounded-2xl p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search commit message, workflow, branch, SHA..."
            className="w-full rounded-xl border border-slate-800 bg-slate-950/75 py-2 pl-10 pr-4 text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500"
          />
        </div>

        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-slate-500" />
          <select
            value={repoFilter}
            onChange={(e) => {
              setPage(1);
              setRepoFilter(e.target.value);
            }}
            className="rounded-xl border border-slate-800 bg-slate-950/75 px-3 py-2 text-xs text-slate-200 outline-none focus:border-blue-500"
          >
            <option value="">All Repositories</option>
            {repos.map((r) => (
              <option key={r.id} value={r.id}>
                {r.full_name}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
            className="rounded-xl border border-slate-800 bg-slate-950/75 px-3 py-2 text-xs text-slate-200 outline-none focus:border-blue-500"
          >
            <option value="all">All Statuses</option>
            <option value="success">Success</option>
            <option value="failure">Failed</option>
            <option value="in_progress">Running</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="glass-card overflow-hidden rounded-2xl">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800/80 bg-slate-900/50 text-[11px] uppercase tracking-wider text-slate-400">
                <th className="px-5 py-3.5">Status</th>
                <th className="px-5 py-3.5">Repository & Workflow</th>
                <th className="px-5 py-3.5">Branch / Commit</th>
                <th className="px-5 py-3.5">AI Classification</th>
                <th className="px-5 py-3.5">Duration</th>
                <th className="px-5 py-3.5">Triggered</th>
                <th className="px-5 py-3.5 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-5 py-12 text-center text-slate-400">
                    Loading pipeline runs...
                  </td>
                </tr>
              ) : builds.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-12 text-center text-slate-400">
                    No builds match your filters.
                  </td>
                </tr>
              ) : (
                builds.map((b) => (
                  <tr key={b.id} className="transition hover:bg-slate-900/40">
                    <td className="px-5 py-4">
                      <StatusBadge status={b.status} />
                    </td>
                    <td className="px-5 py-4">
                      <Link
                        href={`/builds/${b.id}`}
                        className="font-semibold text-slate-100 hover:text-blue-400"
                      >
                        {b.repository_full_name}
                      </Link>
                      <div className="mt-0.5 text-slate-400">
                        {b.workflow_name} <span className="text-slate-600">#{b.run_number}</span>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-1.5">
                        <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-blue-300">
                          {b.branch}
                        </span>
                        <span className="inline-flex items-center gap-1 font-mono text-[11px] text-slate-500">
                          <GitCommit className="h-3 w-3" />
                          {b.commit_sha.slice(0, 7)}
                        </span>
                      </div>
                      <p className="mt-1 max-w-xs truncate text-slate-400">{b.commit_message}</p>
                    </td>
                    <td className="px-5 py-4">
                      {b.analysis ? (
                        <div className="space-y-1">
                          <SeverityBadge severity={b.analysis.severity} />
                          <div className="text-[11px] text-slate-300">
                            {b.analysis.error_category}
                          </div>
                        </div>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>
                    <td className="px-5 py-4 text-slate-300">{b.duration_seconds}s</td>
                    <td className="px-5 py-4 text-slate-400">
                      <div>{formatRelativeTime(b.created_at)}</div>
                      <div className="text-[11px] text-slate-500">by {b.actor}</div>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        href={`/builds/${b.id}`}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700/80 bg-slate-800/70 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-blue-500/50 hover:text-white"
                      >
                        Details
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="flex items-center justify-between border-t border-slate-800/75 px-5 py-3.5 text-xs text-slate-400">
          <span>
            Showing page <strong className="text-slate-200">{page}</strong> of{" "}
            <strong className="text-slate-200">{totalPages}</strong> ({total} total runs)
          </span>
          <div className="flex items-center gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-slate-300 disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Prev
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-slate-300 disabled:opacity-40"
            >
              Next
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </SidebarShell>
  );
}

"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Bell,
  Check,
  Clock,
  Copy,
  FileCode2,
  GitBranch,
  GitCommit,
  RefreshCw,
  Send,
  Sparkles,
  Terminal,
  User,
} from "lucide-react";
import { SidebarShell } from "@/components/SidebarShell";
import { SeverityBadge, StatusBadge, formatRelativeTime } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { BuildDetail } from "@/lib/types";

export default function BuildDetailPage() {
  const params = useParams();
  const buildId = Number(params.id);

  const [build, setBuild] = useState<BuildDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [reanalyzing, setReanalyzing] = useState(false);
  const [notifying, setNotifying] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [onlyErrors, setOnlyErrors] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!buildId) return;
    try {
      const data = await api.getBuildDetail(buildId);
      setBuild(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [buildId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleReanalyze = async () => {
    setReanalyzing(true);
    try {
      await api.reanalyzeBuild(buildId);
      await loadDetail();
      setBanner("AI failure analysis regenerated from pipeline logs.");
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Failed to re-analyze");
    } finally {
      setReanalyzing(false);
    }
  };

  const handleSendAlert = async (channel: "slack" | "telegram" | "n8n") => {
    setNotifying(channel);
    try {
      await api.testNotification({ channel, build_id: buildId });
      await loadDetail();
      setBanner(`Dispatched alert to ${channel.toUpperCase()}.`);
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Failed to dispatch notification");
    } finally {
      setNotifying(null);
    }
  };

  const copySnippet = async (text: string) => {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const logLines = (build?.raw_logs || "").split("\n");
  const filteredLines = onlyErrors
    ? logLines.filter((l) => /error|failed|fatal|exception|eresolve|ts\d+/i.test(l))
    : logLines;

  return (
    <SidebarShell
      title={build ? `${build.repository_full_name} #${build.run_number}` : `Build #${buildId}`}
      subtitle={build ? `${build.workflow_name} · ${build.commit_message}` : "Inspect pipeline execution"}
      actions={
        <Link
          href="/builds"
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Builds
        </Link>
      }
    >
      {banner && (
        <div className="mb-5 flex items-center justify-between rounded-xl border border-blue-500/35 bg-blue-500/10 px-4 py-3 text-xs text-blue-200">
          <span>{banner}</span>
          <button onClick={() => setBanner(null)} className="text-slate-400 hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      {loading || !build ? (
        <div className="glass-card h-64 animate-pulse rounded-2xl p-6" />
      ) : (
        <div className="space-y-6">
          {/* Metadata Strip */}
          <div className="glass-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-5">
            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
              <StatusBadge status={build.status} />
              <span className="inline-flex items-center gap-1.5">
                <GitBranch className="h-3.5 w-3.5 text-blue-400" />
                <code className="text-blue-300">{build.branch}</code>
              </span>
              <span className="inline-flex items-center gap-1.5 font-mono">
                <GitCommit className="h-3.5 w-3.5 text-violet-400" />
                {build.commit_sha.slice(0, 10)}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <User className="h-3.5 w-3.5 text-slate-400" />
                {build.actor}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-slate-400" />
                {build.duration_seconds}s · {formatRelativeTime(build.created_at)}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={handleReanalyze}
                disabled={reanalyzing}
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-3.5 py-2 text-xs font-semibold text-white shadow-lg shadow-blue-600/20 disabled:opacity-60"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${reanalyzing ? "animate-spin" : ""}`} />
                {reanalyzing ? "Analyzing..." : "Re-run AI Analysis"}
              </button>
            </div>
          </div>

          {/* AI Failure Analysis Card */}
          {build.analysis ? (
            <div className="glass-card rounded-2xl border-violet-500/30 p-6">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 pb-4">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 text-white">
                    <Sparkles className="h-4 w-4" />
                  </div>
                  <div>
                    <h2 className="text-base font-semibold text-white">
                      AI Root-Cause Diagnosis
                    </h2>
                    <p className="text-xs text-slate-400">
                      Provider: <span className="text-slate-200">{build.analysis.llm_provider}</span> (
                      {build.analysis.model_name}) · Confidence:{" "}
                      <span className="text-emerald-400">
                        {Math.round(build.analysis.confidence_score * 100)}%
                      </span>
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded-lg bg-blue-500/15 px-2.5 py-1 text-xs font-medium text-blue-300 ring-1 ring-blue-500/30">
                    {build.analysis.error_category}
                  </span>
                  <SeverityBadge severity={build.analysis.severity} />
                </div>
              </div>

              <div className="mt-5 grid gap-5 lg:grid-cols-2">
                <div className="space-y-4">
                  <div className="rounded-xl border border-rose-500/25 bg-rose-500/5 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-rose-300">
                      Root Cause
                    </h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-100">
                      {build.analysis.root_cause}
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-blue-300">
                      Plain-English Explanation
                    </h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-300">
                      {build.analysis.plain_english_explanation}
                    </p>
                  </div>

                  <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-emerald-300">
                      Recommended Remediation Steps
                    </h3>
                    <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-slate-200">
                      {build.analysis.suggested_fix}
                    </p>
                  </div>
                </div>

                {/* Fix Code Snippet */}
                <div className="flex flex-col rounded-xl border border-slate-800 bg-[#04070f]">
                  <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2.5">
                    <span className="flex items-center gap-2 text-xs font-medium text-slate-300">
                      <FileCode2 className="h-4 w-4 text-violet-400" />
                      Suggested Fix ·{" "}
                      <code className="text-blue-300">
                        {build.analysis.affected_file || ".github/workflows/ci.yml"}
                      </code>
                    </span>
                    {build.analysis.code_snippet && (
                      <button
                        onClick={() => copySnippet(build.analysis!.code_snippet)}
                        className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-slate-700"
                      >
                        {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                        {copied ? "Copied" : "Copy Fix"}
                      </button>
                    )}
                  </div>
                  <pre className="flex-1 overflow-x-auto p-4 font-mono text-xs leading-relaxed text-cyan-200">
                    <code>{build.analysis.code_snippet || "# No code snippet required."}</code>
                  </pre>
                </div>
              </div>
            </div>
          ) : (
            <div className="glass-card rounded-2xl p-6 text-sm text-slate-300">
              This build succeeded or has not been analyzed yet. Click{" "}
              <strong className="text-white">Re-run AI Analysis</strong> above if you want to inspect the logs with AI.
            </div>
          )}

          {/* Pipeline Logs & Notifications */}
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Terminal Log Viewer */}
            <div className="glass-card overflow-hidden rounded-2xl lg:col-span-8">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900/70 px-5 py-3.5">
                <span className="flex items-center gap-2 text-sm font-semibold text-white">
                  <Terminal className="h-4 w-4 text-blue-400" />
                  GitHub Actions Pipeline Logs
                </span>
                <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={onlyErrors}
                    onChange={(e) => setOnlyErrors(e.target.checked)}
                    className="rounded border-slate-700 bg-slate-900 accent-blue-500"
                  />
                  Highlight error lines only
                </label>
              </div>
              <div className="max-h-96 overflow-y-auto bg-[#03060d] p-4 font-mono text-xs leading-6">
                {filteredLines.map((line, i) => {
                  const isErr = /error|failed|fatal|exception|eresolve|ts\d+/i.test(line);
                  const isGroup = /##\[group\]/i.test(line);
                  return (
                    <div
                      key={i}
                      className={`flex gap-3 rounded px-2 ${
                        isErr
                          ? "bg-rose-500/15 text-rose-300"
                          : isGroup
                            ? "text-blue-400 font-semibold"
                            : "text-slate-300"
                      }`}
                    >
                      <span className="w-7 shrink-0 select-none text-right text-slate-600">
                        {i + 1}
                      </span>
                      <span className="whitespace-pre-wrap break-all">{line}</span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Notification Dispatch Panel */}
            <div className="glass-card rounded-2xl p-5 lg:col-span-4">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                <Bell className="h-4 w-4 text-violet-400" />
                Alert Dispatches
              </h3>
              <p className="mt-1 text-xs text-slate-400">
                Trigger or inspect Slack, Telegram, and n8n notifications for this build.
              </p>

              <div className="mt-4 grid grid-cols-3 gap-2">
                {(["n8n", "slack", "telegram"] as const).map((ch) => (
                  <button
                    key={ch}
                    onClick={() => handleSendAlert(ch)}
                    disabled={notifying !== null}
                    className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-700/80 bg-slate-900 px-2.5 py-2 text-xs font-medium uppercase text-slate-200 transition hover:border-blue-500/50 hover:text-white disabled:opacity-50"
                  >
                    <Send className="h-3 w-3 text-blue-400" />
                    {notifying === ch ? "..." : ch}
                  </button>
                ))}
              </div>

              <div className="mt-4 space-y-2.5">
                {build.notifications.length === 0 ? (
                  <p className="text-xs text-slate-500">No alerts sent for this build yet.</p>
                ) : (
                  build.notifications.map((n) => (
                    <div
                      key={n.id}
                      className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold uppercase text-slate-200">{n.channel}</span>
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                            n.status === "sent"
                              ? "bg-emerald-500/15 text-emerald-300"
                              : n.status === "mocked"
                                ? "bg-blue-500/15 text-blue-300"
                                : "bg-rose-500/15 text-rose-300"
                          }`}
                        >
                          {n.status}
                        </span>
                      </div>
                      <p className="mt-1 truncate text-slate-400">{n.recipient}</p>
                      {n.error_message && (
                        <p className="mt-1 text-[11px] text-slate-500">{n.error_message}</p>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </SidebarShell>
  );
}

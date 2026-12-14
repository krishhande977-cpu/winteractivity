"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Check, Copy, Database, FileCode2, Sparkles, Wand2 } from "lucide-react";
import { SidebarShell } from "@/components/SidebarShell";
import { SeverityBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { DirectAnalysisResult } from "@/lib/types";

const SAMPLE_LOGS: Record<string, { label: string; workflow: string; logs: string }> = {
  docker: {
    label: "Docker COPY Error",
    workflow: "Build & Push Docker Image",
    logs: `2026-12-08T09:10:05Z ##[group]Run docker/build-push-action@v6
2026-12-08T09:10:11Z #8 [stage-1 4/5] RUN npm ci --omit=dev
2026-12-08T09:10:24Z #9 [stage-1 5/5] COPY dist/ ./dist/
2026-12-08T09:10:24Z ERROR: failed to solve: COPY failed: stat /var/lib/buildkit/dist: file does not exist
2026-12-08T09:10:25Z ##[error]Process completed with exit code 1.`,
  },
  postgres: {
    label: "PostgreSQL Refused",
    workflow: "Backend API & Pytest",
    logs: `2026-12-08T08:42:16Z ##[group]Run Alembic Migrations & Pytest
2026-12-08T08:42:18Z sqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: connection to server at "localhost" (127.0.0.1), port 5432 failed: Connection refused
2026-12-08T08:42:19Z FAILED tests/test_billing.py::test_create_invoice
2026-12-08T08:42:19Z ##[error]Process completed with exit code 1.`,
  },
  typescript: {
    label: "TypeScript Error",
    workflow: "Next.js CI Build",
    logs: `2026-12-08T07:15:21Z Creating an optimized production build ...
2026-12-08T07:15:29Z Failed to compile.
2026-12-08T07:15:29Z src/components/BuildChart.tsx(48,27): error TS2345: Argument of type 'string | undefined' is not assignable to parameter of type 'string'.
2026-12-08T07:15:30Z ##[error]Process completed with exit code 1.`,
  },
  npm: {
    label: "npm ERESOLVE",
    workflow: "Web Dependencies CI",
    logs: `2026-12-08T06:04:11Z ##[group]Run npm ci
2026-12-08T06:04:14Z npm ERR! code ERESOLVE
2026-12-08T06:04:14Z npm ERR! Could not resolve dependency: peer react@"^18.0.0" from recharts@2.12.7
2026-12-08T06:04:15Z ##[error]Process completed with exit code 1.`,
  },
};

export default function LogAnalyzerPage() {
  const router = useRouter();
  const [repoName, setRepoName] = useState("acme-cloud/payment-gateway");
  const [workflowName, setWorkflowName] = useState("CI Pipeline");
  const [branch, setBranch] = useState("main");
  const [rawLogs, setRawLogs] = useState(SAMPLE_LOGS.docker.logs);
  const [result, setResult] = useState<DirectAnalysisResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");

  const runDirectAnalysis = async () => {
    setError("");
    setLoading(true);
    try {
      const res = await api.analyzeDirect({
        raw_logs: rawLogs,
        workflow_name: workflowName,
        repository_name: repoName,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed");
    } finally {
      setLoading(false);
    }
  };

  const ingestAndSave = async () => {
    setError("");
    setSaving(true);
    try {
      const detail = await api.ingestBuildLog({
        repository_full_name: repoName,
        workflow_name: workflowName,
        branch,
        raw_logs: rawLogs,
        notify: true,
      });
      router.push(`/builds/${detail.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save build");
      setSaving(false);
    }
  };

  const copyFix = async () => {
    if (!result?.code_snippet) return;
    await navigator.clipboard.writeText(result.code_snippet);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <SidebarShell
      title="AI Log Analyzer"
      subtitle="Paste raw GitHub Actions pipeline logs to diagnose root cause, get plain-English explanations, and generate code fixes"
    >
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Input Column */}
        <div className="glass-card rounded-2xl p-6 lg:col-span-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-white">Pipeline Log Input</h2>
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(SAMPLE_LOGS).map(([key, sample]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => {
                    setRawLogs(sample.logs);
                    setWorkflowName(sample.workflow);
                  }}
                  className="rounded-lg border border-slate-700/80 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300 transition hover:border-blue-500/50 hover:text-white"
                >
                  {sample.label}
                </button>
              ))}
            </div>
          </div>

          <div className="mb-4 grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-400">
                Repository
              </label>
              <input
                value={repoName}
                onChange={(e) => setRepoName(e.target.value)}
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-400">
                Workflow Name
              </label>
              <input
                value={workflowName}
                onChange={(e) => setWorkflowName(e.target.value)}
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-400">
                Branch
              </label>
              <input
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white outline-none focus:border-blue-500"
              />
            </div>
          </div>

          <textarea
            rows={13}
            value={rawLogs}
            onChange={(e) => setRawLogs(e.target.value)}
            placeholder="Paste raw GitHub Actions job logs here..."
            className="w-full rounded-xl border border-slate-800 bg-[#03060d] p-4 font-mono text-xs leading-relaxed text-slate-200 placeholder-slate-600 outline-none focus:border-blue-500"
          />

          {error && (
            <p className="mt-3 text-xs text-rose-400">{error}</p>
          )}

          <div className="mt-4 flex flex-wrap gap-3">
            <button
              onClick={runDirectAnalysis}
              disabled={loading || rawLogs.trim().length < 10}
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2.5 text-xs font-semibold text-white shadow-lg shadow-blue-600/20 disabled:opacity-50"
            >
              <Wand2 className="h-4 w-4" />
              {loading ? "Analyzing Logs..." : "Analyze with AI"}
            </button>
            <button
              onClick={ingestAndSave}
              disabled={saving || rawLogs.trim().length < 10}
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-xs font-semibold text-slate-200 hover:border-blue-500/50 hover:text-white disabled:opacity-50"
            >
              <Database className="h-4 w-4 text-blue-400" />
              {saving ? "Saving..." : "Save to Build History & Notify"}
            </button>
          </div>
        </div>

        {/* Output Column */}
        <div className="glass-card rounded-2xl p-6 lg:col-span-6">
          {!result ? (
            <div className="flex h-full min-h-[360px] flex-col items-center justify-center text-center">
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-500/10 text-blue-400 ring-1 ring-blue-500/25">
                <Sparkles className="h-6 w-6" />
              </div>
              <h3 className="text-base font-semibold text-white">Ready to Explain Failures</h3>
              <p className="mt-1.5 max-w-sm text-xs text-slate-400">
                Choose a sample failure log or paste your own GitHub Actions output and click{" "}
                <strong className="text-slate-200">Analyze with AI</strong>.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                <div className="flex items-center gap-2">
                  <span className="rounded-lg bg-blue-500/15 px-2.5 py-1 text-xs font-semibold text-blue-300">
                    {result.error_category}
                  </span>
                  <SeverityBadge severity={result.severity} />
                </div>
                <span className="text-xs text-slate-400">
                  Confidence:{" "}
                  <strong className="text-emerald-400">
                    {Math.round(result.confidence_score * 100)}%
                  </strong>{" "}
                  · {result.llm_provider}
                </span>
              </div>

              <div className="rounded-xl border border-rose-500/25 bg-rose-500/5 p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-rose-300">
                  Root Cause
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-100">{result.root_cause}</p>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-blue-300">
                  Plain-English Explanation
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-300">
                  {result.plain_english_explanation}
                </p>
              </div>

              <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
                  Suggested Fix
                </div>
                <p className="mt-1 whitespace-pre-line text-xs leading-relaxed text-slate-200">
                  {result.suggested_fix}
                </p>
              </div>

              {result.code_snippet && (
                <div className="overflow-hidden rounded-xl border border-slate-800 bg-[#03060d]">
                  <div className="flex items-center justify-between border-b border-slate-800 px-3.5 py-2 text-xs">
                    <span className="flex items-center gap-1.5 text-slate-300">
                      <FileCode2 className="h-3.5 w-3.5 text-violet-400" />
                      {result.affected_file}
                    </span>
                    <button
                      onClick={copyFix}
                      className="inline-flex items-center gap-1 rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-200 hover:bg-slate-700"
                    >
                      {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                      {copied ? "Copied" : "Copy"}
                    </button>
                  </div>
                  <pre className="overflow-x-auto p-3.5 font-mono text-xs text-cyan-200">
                    <code>{result.code_snippet}</code>
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </SidebarShell>
  );
}

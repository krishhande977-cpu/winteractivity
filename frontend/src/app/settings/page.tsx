"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, KeyRound, Save, ShieldCheck, XCircle } from "lucide-react";
import { SidebarShell } from "@/components/SidebarShell";
import { useAuth } from "@/components/AuthContext";
import { api } from "@/lib/api";
import type { IntegrationSettings } from "@/lib/types";

export default function SettingsPage() {
  const { user } = useAuth();
  const [settings, setSettings] = useState<IntegrationSettings | null>(null);
  const [llmProvider, setLlmProvider] = useState("auto");
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    api.getIntegrations().then((cfg) => {
      setSettings(cfg);
      setLlmProvider(cfg.llm_provider);
    });
  }, []);

  const handleSaveProvider = async () => {
    setSaving(true);
    setNotice(null);
    try {
      const updated = await api.updateIntegrations({ llm_provider: llmProvider });
      setSettings(updated);
      setNotice(`Preferred AI provider updated to "${updated.llm_provider}".`);
    } finally {
      setSaving(false);
    }
  };

  const StatusPill = ({ ok, label }: { ok: boolean; label: string }) => (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${
        ok
          ? "bg-emerald-500/10 text-emerald-400 ring-1 ring-emerald-500/25"
          : "bg-slate-800 text-slate-400 ring-1 ring-slate-700"
      }`}
    >
      {ok ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
      {label}
    </span>
  );

  return (
    <SidebarShell
      title="Workspace Settings"
      subtitle="Manage AI engine preferences, credential health, and security configuration"
    >
      {notice && (
        <div className="mb-6 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-200">
          {notice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Account */}
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
            <ShieldCheck className="h-4 w-4 text-blue-400" />
            Authenticated Operator
          </h2>
          <div className="space-y-3 text-xs">
            <div className="flex justify-between rounded-xl border border-slate-800 bg-slate-900/50 px-4 py-3">
              <span className="text-slate-400">Name</span>
              <span className="font-medium text-white">{user?.full_name}</span>
            </div>
            <div className="flex justify-between rounded-xl border border-slate-800 bg-slate-900/50 px-4 py-3">
              <span className="text-slate-400">Email</span>
              <span className="font-medium text-white">{user?.email}</span>
            </div>
            <div className="flex justify-between rounded-xl border border-slate-800 bg-slate-900/50 px-4 py-3">
              <span className="text-slate-400">Role</span>
              <span className="rounded bg-blue-500/15 px-2 py-0.5 font-semibold uppercase text-blue-300">
                {user?.role}
              </span>
            </div>
          </div>
        </div>

        {/* AI Provider */}
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
            <Cpu className="h-4 w-4 text-violet-400" />
            AI Failure Analysis Engine
          </h2>
          <p className="mb-4 text-xs text-slate-400">
            In <code className="text-slate-200">auto</code> mode, DeployBot uses OpenAI or Gemini when API keys are present in <code className="text-slate-200">.env</code>, and seamlessly falls back to the built-in heuristic analyzer otherwise.
          </p>
          <div className="flex items-center gap-3">
            <select
              value={llmProvider}
              onChange={(e) => setLlmProvider(e.target.value)}
              className="flex-1 rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2.5 text-xs text-white outline-none focus:border-blue-500"
            >
              <option value="auto">Auto (OpenAI -&gt; Gemini -&gt; Smart Mock)</option>
              <option value="openai">OpenAI (GPT-4o-mini)</option>
              <option value="gemini">Google Gemini (2.5 Flash)</option>
              <option value="mock">Built-in Intelligent Heuristic Mock</option>
            </select>
            <button
              onClick={handleSaveProvider}
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2.5 text-xs font-semibold text-white"
            >
              <Save className="h-3.5 w-3.5" />
              {saving ? "Saving..." : "Apply"}
            </button>
          </div>
        </div>

        {/* Environment Credential Status */}
        <div className="glass-card rounded-2xl p-6 lg:col-span-2">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
            <KeyRound className="h-4 w-4 text-blue-400" />
            Environment Credentials & Security Checklist
          </h2>
          {settings && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
                <div className="mb-2 text-xs text-slate-400">GitHub Webhook Secret</div>
                <StatusPill
                  ok={settings.github_webhook_secret_configured}
                  label={settings.github_webhook_secret_configured ? "HMAC Active" : "Unset"}
                />
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
                <div className="mb-2 text-xs text-slate-400">GitHub Actions PAT</div>
                <StatusPill
                  ok={settings.github_token_configured}
                  label={settings.github_token_configured ? "Token Loaded" : "Demo Mode"}
                />
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
                <div className="mb-2 text-xs text-slate-400">OpenAI API Key</div>
                <StatusPill
                  ok={settings.openai_configured}
                  label={settings.openai_configured ? "Configured" : "Not Set"}
                />
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
                <div className="mb-2 text-xs text-slate-400">Gemini API Key</div>
                <StatusPill
                  ok={settings.gemini_configured}
                  label={settings.gemini_configured ? "Configured" : "Not Set"}
                />
              </div>
            </div>
          )}
        </div>
      </div>
    </SidebarShell>
  );
}

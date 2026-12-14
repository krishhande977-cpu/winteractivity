"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Bell,
  Cpu,
  Play,
  Save,
  Send,
  Terminal,
  Webhook,
} from "lucide-react";
import { SidebarShell } from "@/components/SidebarShell";
import { formatRelativeTime } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { IntegrationSettings, MCPToolSpec, NotificationLog } from "@/lib/types";

export default function AutomationsAndMcpPage() {
  const [settings, setSettings] = useState<IntegrationSettings | null>(null);
  const [notifications, setNotifications] = useState<NotificationLog[]>([]);
  const [mcpTools, setMcpTools] = useState<MCPToolSpec[]>([]);

  // Form fields
  const [n8nUrl, setN8nUrl] = useState("");
  const [n8nEnabled, setN8nEnabled] = useState(true);
  const [slackUrl, setSlackUrl] = useState("");
  const [slackEnabled, setSlackEnabled] = useState(true);
  const [tgToken, setTgToken] = useState("");
  const [tgChatId, setTgChatId] = useState("");
  const [tgEnabled, setTgEnabled] = useState(true);

  // MCP Tester
  const [selectedTool, setSelectedTool] = useState("get_recent_builds");
  const [mcpArgsJson, setMcpArgsJson] = useState('{\n  "limit": 5\n}');
  const [mcpOutput, setMcpOutput] = useState<string>("");
  const [runningMcp, setRunningMcp] = useState(false);

  const [saving, setSaving] = useState(false);
  const [testingChannel, setTestingChannel] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [cfg, logs, mcp] = await Promise.all([
        api.getIntegrations(),
        api.listNotifications(20),
        api.listMcpTools(),
      ]);
      setSettings(cfg);
      setN8nUrl(cfg.n8n_webhook_url);
      setN8nEnabled(cfg.n8n_enabled);
      setSlackEnabled(cfg.slack_enabled);
      setTgChatId(cfg.telegram_chat_id);
      setTgEnabled(cfg.telegram_enabled);
      setNotifications(logs);
      setMcpTools(mcp.tools);
    } catch (err) {
      console.error(err);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setBanner(null);
    try {
      const payload: Record<string, unknown> = {
        n8n_webhook_url: n8nUrl,
        n8n_enabled: n8nEnabled,
        slack_enabled: slackEnabled,
        telegram_chat_id: tgChatId,
        telegram_enabled: tgEnabled,
      };
      if (slackUrl.trim()) payload.slack_webhook_url = slackUrl.trim();
      if (tgToken.trim()) payload.telegram_bot_token = tgToken.trim();

      await api.updateIntegrations(payload);
      setSlackUrl("");
      setTgToken("");
      await loadAll();
      setBanner("Automation & notification settings saved.");
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (channel: "n8n" | "slack" | "telegram") => {
    setTestingChannel(channel);
    setBanner(null);
    try {
      const res = await api.testNotification({
        channel,
        custom_message: `Test alert sent from DeployBot Automation Center (${channel})`,
      });
      await loadAll();
      const first = res[0];
      setBanner(
        `${channel.toUpperCase()} test status: ${first?.status.toUpperCase()} (${first?.error_message || "Delivered"})`
      );
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Test failed");
    } finally {
      setTestingChannel(null);
    }
  };

  const handleSelectMcpTool = (name: string) => {
    setSelectedTool(name);
    if (name === "get_build_details" || name === "get_failure_analysis") {
      setMcpArgsJson('{\n  "build_id": 3\n}');
    } else if (name === "get_repository_stats") {
      setMcpArgsJson("{}");
    } else {
      setMcpArgsJson('{\n  "limit": 5\n}');
    }
  };

  const runMcpTool = async () => {
    setRunningMcp(true);
    try {
      const parsed = JSON.parse(mcpArgsJson || "{}");
      const res = await api.executeMcpTool(selectedTool, parsed);
      setMcpOutput(JSON.stringify(res.result, null, 2));
    } catch (err) {
      setMcpOutput(err instanceof Error ? err.message : "Invalid JSON arguments");
    } finally {
      setRunningMcp(false);
    }
  };

  return (
    <SidebarShell
      title="n8n Automation, Alerts & MCP Server"
      subtitle="Configure automated Slack/Telegram/n8n failure workflows and test Model Context Protocol (MCP) tools live"
    >
      {banner && (
        <div className="mb-6 flex items-center justify-between rounded-xl border border-blue-500/35 bg-blue-500/10 px-4 py-3 text-xs text-blue-200">
          <span>{banner}</span>
          <button onClick={() => setBanner(null)} className="text-slate-400 hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Automation Config Form */}
        <form onSubmit={handleSave} className="glass-card rounded-2xl p-6 lg:col-span-6">
          <div className="mb-5 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-semibold text-white">
              <Webhook className="h-4 w-4 text-blue-400" />
              n8n, Slack & Telegram Channels
            </h2>
            <span className="rounded-lg bg-slate-800 px-2.5 py-1 text-[11px] text-slate-300">
              Workflow: n8n/deploybot-failure-workflow.json
            </span>
          </div>

          <div className="space-y-5">
            {/* n8n */}
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
              <div className="mb-2.5 flex items-center justify-between">
                <span className="text-xs font-semibold text-white">n8n Webhook Automation</span>
                <div className="flex items-center gap-3">
                  <label className="flex items-center gap-1.5 text-xs text-slate-300">
                    <input
                      type="checkbox"
                      checked={n8nEnabled}
                      onChange={(e) => setN8nEnabled(e.target.checked)}
                      className="accent-blue-500"
                    />
                    Enabled
                  </label>
                  <button
                    type="button"
                    onClick={() => handleTest("n8n")}
                    disabled={testingChannel !== null}
                    className="inline-flex items-center gap-1 rounded-lg bg-blue-500/15 px-2.5 py-1 text-[11px] font-medium text-blue-300 hover:bg-blue-500/25"
                  >
                    <Send className="h-3 w-3" />
                    {testingChannel === "n8n" ? "Sending..." : "Test n8n"}
                  </button>
                </div>
              </div>
              <input
                value={n8nUrl}
                onChange={(e) => setN8nUrl(e.target.value)}
                placeholder="http://localhost:5678/webhook/deploybot-failure"
                className="w-full rounded-lg border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500"
              />
            </div>

            {/* Slack */}
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
              <div className="mb-2.5 flex items-center justify-between">
                <span className="text-xs font-semibold text-white">
                  Slack Incoming Webhook{" "}
                  {settings?.slack_webhook_url_masked && (
                    <span className="ml-1 font-normal text-emerald-400">
                      ({settings.slack_webhook_url_masked})
                    </span>
                  )}
                </span>
                <div className="flex items-center gap-3">
                  <label className="flex items-center gap-1.5 text-xs text-slate-300">
                    <input
                      type="checkbox"
                      checked={slackEnabled}
                      onChange={(e) => setSlackEnabled(e.target.checked)}
                      className="accent-blue-500"
                    />
                    Enabled
                  </label>
                  <button
                    type="button"
                    onClick={() => handleTest("slack")}
                    disabled={testingChannel !== null}
                    className="inline-flex items-center gap-1 rounded-lg bg-violet-500/15 px-2.5 py-1 text-[11px] font-medium text-violet-300 hover:bg-violet-500/25"
                  >
                    <Send className="h-3 w-3" />
                    {testingChannel === "slack" ? "Sending..." : "Test Slack"}
                  </button>
                </div>
              </div>
              <input
                type="password"
                value={slackUrl}
                onChange={(e) => setSlackUrl(e.target.value)}
                placeholder="https://hooks.slack.com/services/... (leave blank to keep current)"
                className="w-full rounded-lg border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500"
              />
            </div>

            {/* Telegram */}
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
              <div className="mb-2.5 flex items-center justify-between">
                <span className="text-xs font-semibold text-white">
                  Telegram Bot Alerts{" "}
                  {settings?.telegram_configured && (
                    <span className="ml-1 font-normal text-emerald-400">(Configured)</span>
                  )}
                </span>
                <div className="flex items-center gap-3">
                  <label className="flex items-center gap-1.5 text-xs text-slate-300">
                    <input
                      type="checkbox"
                      checked={tgEnabled}
                      onChange={(e) => setTgEnabled(e.target.checked)}
                      className="accent-blue-500"
                    />
                    Enabled
                  </label>
                  <button
                    type="button"
                    onClick={() => handleTest("telegram")}
                    disabled={testingChannel !== null}
                    className="inline-flex items-center gap-1 rounded-lg bg-cyan-500/15 px-2.5 py-1 text-[11px] font-medium text-cyan-300 hover:bg-cyan-500/25"
                  >
                    <Send className="h-3 w-3" />
                    {testingChannel === "telegram" ? "Sending..." : "Test Telegram"}
                  </button>
                </div>
              </div>
              <div className="grid gap-2.5 sm:grid-cols-2">
                <input
                  type="password"
                  value={tgToken}
                  onChange={(e) => setTgToken(e.target.value)}
                  placeholder="Bot Token (from @BotFather)"
                  className="w-full rounded-lg border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500"
                />
                <input
                  value={tgChatId}
                  onChange={(e) => setTgChatId(e.target.value)}
                  placeholder="Telegram Chat ID"
                  className="w-full rounded-lg border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={saving}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 py-2.5 text-xs font-semibold text-white shadow-lg shadow-blue-600/20 disabled:opacity-50"
            >
              <Save className="h-4 w-4" />
              {saving ? "Saving..." : "Save Channel Configuration"}
            </button>
          </div>
        </form>

        {/* Live MCP Server Inspector */}
        <div className="glass-card rounded-2xl p-6 lg:col-span-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="flex items-center gap-2 text-base font-semibold text-white">
                <Cpu className="h-4 w-4 text-violet-400" />
                MCP Server Tool Inspector
              </h2>
              <p className="text-xs text-slate-400">
                Execute the 5 Model Context Protocol tools exposed by <code className="text-slate-200">mcp_server/server.py</code>
              </p>
            </div>
          </div>

          <div className="mb-3 flex flex-wrap gap-1.5">
            {mcpTools.map((t) => (
              <button
                key={t.name}
                onClick={() => handleSelectMcpTool(t.name)}
                className={`rounded-lg px-2.5 py-1.5 font-mono text-[11px] transition ${
                  selectedTool === t.name
                    ? "bg-violet-600/30 text-violet-200 ring-1 ring-violet-500/50"
                    : "border border-slate-800 bg-slate-900 text-slate-400 hover:text-white"
                }`}
              >
                {t.name}
              </button>
            ))}
          </div>

          <p className="mb-3 text-xs text-slate-400">
            {mcpTools.find((t) => t.name === selectedTool)?.description}
          </p>

          <div className="grid gap-3">
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-400">
                JSON Arguments
              </label>
              <textarea
                rows={4}
                value={mcpArgsJson}
                onChange={(e) => setMcpArgsJson(e.target.value)}
                className="w-full rounded-xl border border-slate-800 bg-[#03060d] p-3 font-mono text-xs text-cyan-200 outline-none focus:border-violet-500"
              />
            </div>
            <button
              onClick={runMcpTool}
              disabled={runningMcp}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 py-2 text-xs font-semibold text-white"
            >
              <Play className="h-3.5 w-3.5" />
              {runningMcp ? "Executing Tool..." : `Run ${selectedTool}()`}
            </button>

            <div className="overflow-hidden rounded-xl border border-slate-800 bg-[#03060d]">
              <div className="flex items-center gap-2 border-b border-slate-800 px-3 py-2 text-[11px] text-slate-400">
                <Terminal className="h-3.5 w-3.5 text-violet-400" />
                MCP Tool Response
              </div>
              <pre className="max-h-56 overflow-auto p-3 font-mono text-[11px] text-emerald-300">
                {mcpOutput || "// Click Run above to inspect live MCP output"}
              </pre>
            </div>
          </div>
        </div>
      </div>

      {/* Notification Delivery History */}
      <div className="glass-card mt-6 rounded-2xl p-6">
        <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
          <Bell className="h-4 w-4 text-blue-400" />
          Recent Notification Delivery Logs
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-400">
                <th className="py-3 pr-4">Channel</th>
                <th className="py-3 pr-4">Status</th>
                <th className="py-3 pr-4">Recipient</th>
                <th className="py-3 pr-4">Details</th>
                <th className="py-3 text-right">Sent</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {notifications.map((n) => (
                <tr key={n.id}>
                  <td className="py-3 pr-4 font-semibold uppercase text-slate-200">{n.channel}</td>
                  <td className="py-3 pr-4">
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                        n.status === "sent"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : n.status === "mocked"
                            ? "bg-blue-500/15 text-blue-300"
                            : "bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      {n.status}
                    </span>
                  </td>
                  <td className="py-3 pr-4 text-slate-300">{n.recipient}</td>
                  <td className="py-3 pr-4 text-slate-400">
                    {n.error_message || `HTTP ${n.response_code ?? 200}`}
                  </td>
                  <td className="py-3 text-right text-slate-400">{formatRelativeTime(n.sent_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </SidebarShell>
  );
}

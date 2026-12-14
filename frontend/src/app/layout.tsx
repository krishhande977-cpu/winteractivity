import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/components/AuthContext";

export const metadata: Metadata = {
  title: "DeployBot | AI-Powered CI/CD Failure Explainer & Fix Assistant",
  description:
    "Automated GitHub Actions log ingestion, LLM failure root-cause analysis, n8n/Slack/Telegram alerts, and MCP server observability.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#050811] text-slate-100 antialiased selection:bg-blue-500/30 selection:text-white">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}

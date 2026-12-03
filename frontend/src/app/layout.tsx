import type { Metadata } from "next";
import type { ReactNode } from "react";
import Sidebar from "@/components/Sidebar";
import AuthGate from "@/components/AuthGate";
import KeysWelcomeModal from "@/components/KeysWelcomeModal";
import { AgentProvider } from "@/lib/agent";
import "./globals.css";

export const metadata: Metadata = {
  title: "CareerReach AI",
  description:
    "AI agent that finds live career trends, writes LinkedIn post drafts in your voice, drafts cover letters for live jobs, and tracks what worked. Drafts only — a human approves every post.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AgentProvider>
          <AuthGate>
            <KeysWelcomeModal />
            <div className="shell">
              <Sidebar />
              <div className="main">{children}</div>
            </div>
          </AuthGate>
        </AgentProvider>
      </body>
    </html>
  );
}

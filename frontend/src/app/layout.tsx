import type { Metadata } from "next";
import type { ReactNode } from "react";
import Sidebar from "@/components/Sidebar";
import { AgentProvider } from "@/lib/agent";
import "./globals.css";

export const metadata: Metadata = {
  title: "LinkedIn Reach Agent",
  description:
    "AI agent that finds live AI trends, writes LinkedIn post drafts in your voice, and checks them. Drafts only — a human approves every post.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AgentProvider>
          <div className="shell">
            <Sidebar />
            <div className="main">{children}</div>
          </div>
        </AgentProvider>
      </body>
    </html>
  );
}

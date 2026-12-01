"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import AgentCompanion from "@/components/AgentCompanion";

const LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/trends", label: "Trends" },
  { href: "/draft", label: "Draft Post" },
  { href: "/jobs", label: "Job Radar" },
  { href: "/cover-letters", label: "Cover Letters" },
  { href: "/resumes", label: "My Resumes" },
  { href: "/comments", label: "Comment Drafts" },
  { href: "/history", label: "History / Calendar" },
  { href: "/performance", label: "Performance" },
  { href: "/settings", label: "Settings" },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="sidebar">
      <div className="logo">
        LinkedIn <span>Reach Agent</span>
      </div>
      {/* Reachy lives in the sidebar, so it is visible on every page. */}
      <AgentCompanion />
      <nav>
        {LINKS.map((link) => (
          <Link
            key={link.label}
            href={link.href}
            className={pathname === link.href ? "active" : ""}
          >
            {link.label}
          </Link>
        ))}
      </nav>
      <div className="foot">
        Muhammad Ali Waqas
        <br />
        AI Engineer, Lahore
        <br />
        Drafts only. Never auto-posts.
      </div>
    </aside>
  );
}

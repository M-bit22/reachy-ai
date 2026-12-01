"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import AgentCompanion from "@/components/AgentCompanion";

type NavLink = { href: string; hash?: string; label: string };

const LINKS: NavLink[] = [
  { href: "/", label: "Dashboard" },
  { href: "/trends", label: "Trends" },
  { href: "/draft", label: "Draft Post" },
  { href: "/jobs", label: "Job Radar" },
  { href: "/jobs", hash: "#saved-cover-letters", label: "Cover Letters" },
  { href: "/resumes", label: "My Resumes" },
  { href: "/comments", label: "Comment Drafts" },
  { href: "/history", label: "History / Calendar" },
  { href: "/performance", label: "Performance" },
  { href: "/settings", label: "Settings" },
];

export default function Sidebar() {
  const pathname = usePathname();
  const [hash, setHash] = useState("");

  useEffect(() => {
    const update = () => setHash(window.location.hash);
    update();
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);

  function isActive(link: NavLink): boolean {
    if (link.hash) return pathname === link.href && hash === link.hash;
    // "Job Radar" is not the active one while the Cover Letters anchor is.
    if (link.href === "/jobs") return pathname === "/jobs" && hash !== "#saved-cover-letters";
    return pathname === link.href;
  }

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
            href={link.hash ? `${link.href}${link.hash}` : link.href}
            className={isActive(link) ? "active" : ""}
            onClick={() => {
              // Already on /jobs: jump straight to the section, since a
              // Link to the same hash would not scroll on its own.
              if (link.hash) {
                document
                  .getElementById("saved-cover-letters")
                  ?.scrollIntoView({ behavior: "smooth" });
              }
            }}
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

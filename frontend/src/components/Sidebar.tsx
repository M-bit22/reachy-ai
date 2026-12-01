"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import AgentCompanion from "@/components/AgentCompanion";
import { getProfile, getStoredUser, logout } from "@/lib/api";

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
  { href: "/setup", label: "My Profile" },
  { href: "/demo", label: "Demo / How it works" },
];

export default function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  // The footer shows the current user, not a hardcoded name — every
  // user who sets up their profile sees their own name here.
  const [name, setName] = useState("");
  const [headline, setHeadline] = useState("");
  // Derived during render: a stored user means someone is logged in.
  // (Only then do we load the profile — otherwise the sidebar would
  // show the owner's name to a visitor on the login page, because
  // the legacy token would answer.)
  const loggedIn = getStoredUser() !== null;

  useEffect(() => {
    if (!loggedIn) return;
    getProfile()
      .then((profile) => {
        setName(profile.name);
        setHeadline(profile.headline || profile.location);
      })
      .catch(() => {
        // Offline / backend down: the nav still works, the footer
        // just stays blank until the profile loads.
      });
  }, [loggedIn]);

  return (
    <aside className="sidebar">
      <div className="logo">
        CareerReach <span>AI</span>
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
        {name || "Your name"}
        <br />
        {headline || "Set up your profile"}
        <br />
        Drafts only. Never auto-posts.
        {loggedIn && (
          <>
            <br />
            <button
              type="button"
              className="toast-link"
              onClick={() => {
                logout();
                router.push("/auth");
              }}
            >
              Log out
            </button>
          </>
        )}
      </div>
    </aside>
  );
}

"use client";

import { useEffect } from "react";
import Link from "next/link";
import TopBar from "@/components/TopBar";

/** Visiting the tour marks it as seen, so the first-visit welcome
 *  card on the Dashboard never shows again afterwards. The tour
 *  itself stays in the sidebar for anyone who wants to replay it. */
const TOUR_SEEN_KEY = "careerreach-tour-seen";

const STEPS = [
  {
    title: "Step 1 — Trends",
    text: "See today's live AI and career trends, ranked for you. Pick one you want to write about.",
    href: "/trends",
    link: "Open Trends →",
  },
  {
    title: "Step 2 — Draft Post",
    text: "Generate a draft from the trend. Read it, edit it, approve it, copy it — then post it yourself on LinkedIn.",
    href: "/draft",
    link: "Open Draft Post →",
  },
  {
    title: "Step 3 — Comment Drafts",
    text: "Paste a recruiter's post and get short reply drafts, so their network sees you too.",
    href: "/comments",
    link: "Open Comment Drafts →",
  },
  {
    title: "Step 4 — Job Radar",
    text: "Refresh live job listings, open one that fits you, and generate a cover letter for it.",
    href: "/jobs",
    link: "Open Job Radar →",
  },
  {
    title: "Step 5 — Cover Letters",
    text: "All your saved cover letters live here. View, edit, copy, or download any of them as a PDF.",
    href: "/cover-letters",
    link: "Open Cover Letters →",
  },
  {
    title: "Step 6 — Performance",
    text: "After you post on LinkedIn, paste that post's views, likes and comments here — and see what actually worked.",
    href: "/performance",
    link: "Open Performance →",
  },
  {
    title: "Step 7 — My Profile",
    text: "Keep your name, skills and projects up to date, so every draft and letter sounds like you.",
    href: "/setup",
    link: "Open My Profile →",
  },
];

export default function DemoPage() {
  useEffect(() => {
    window.localStorage.setItem(TOUR_SEEN_KEY, "yes");
  }, []);

  return (
    <>
      <TopBar title="How CareerReach AI works" />
      <main className="content space">
        <div className="card space anim-card">
          <h2>What it is</h2>
          <p className="muted">
            CareerReach AI finds live trends, writes LinkedIn-style drafts from
            your own real projects, drafts replies to recruiters&apos; posts,
            searches live jobs and writes your cover letters, and tracks which
            of your posts actually worked.
          </p>
          <p className="muted">
            It is drafts only — it never auto-posts, and it cannot see LinkedIn
            itself. You read everything, and you post it yourself.
          </p>
          <div className="row">
            <Link href="/setup" className="primary">
              Set up your profile →
            </Link>
            <Link href="/">Go to Dashboard →</Link>
          </div>
        </div>

        <div className="grid two">
          {STEPS.map((step, i) => (
            <article key={step.title} className="card space anim-card" style={{ animationDelay: `${i * 90}ms` }}>
              <h2>{step.title}</h2>
              <p className="muted">{step.text}</p>
              <Link href={step.href}>{step.link}</Link>
            </article>
          ))}
        </div>
      </main>
    </>
  );
}

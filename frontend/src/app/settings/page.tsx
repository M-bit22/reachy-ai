"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import { getProfile } from "@/lib/api";
import type { Profile } from "@/lib/types";

export default function SettingsPage() {
  // NEXT_PUBLIC_ vars are inlined at build time; no state/effect needed.
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  // The "who this is for" card shows the current user, not a
  // hardcoded name — every user sees their own details here.
  const [profile, setProfile] = useState<Profile | null>(null);

  useEffect(() => {
    getProfile()
      .then(setProfile)
      .catch(() => {
        // Offline / backend down: the rest of Settings still works.
      });
  }, []);

  return (
    <>
      <TopBar title="Settings" />
      <main className="content space">
        <div className="card space anim-card">
          <h2>Meet Reachy — your agent companion</h2>
          <p className="muted">
            Reachy lives in the sidebar on every page. Click Reachy any time to wake
            him up. He sleeps when you do nothing for 10 minutes, wakes up when you
            click Generate, searches the web, writes your draft, checks it, and then
            smiles and tells you the draft is ready. If something fails, he looks
            worried and asks you to check the backend.
          </p>
          <p className="muted small">
            Sleeping → Waking up → Collecting from the search engine → Writing your
            draft → Fact-checking &amp; scoring → Done! → Awake for 10 minutes → Sleeping again.
          </p>
        </div>

        <div className="card space">
          <h2>Who this is for</h2>
          {profile ? (
            <>
              <p>
                <strong>{profile.name || "Your name"}</strong>
                {profile.headline ? ` — ${profile.headline}` : ""}
                {profile.location ? `, ${profile.location}` : ""}
              </p>
              {profile.skills.length > 0 && (
                <p className="muted">Skills: {profile.skills.join(" · ")}</p>
              )}
              <p>
                {profile.linkedin && (
                  <a href={profile.linkedin} target="_blank" rel="noreferrer">LinkedIn</a>
                )}
                {profile.linkedin && profile.github && " · "}
                {profile.github && (
                  <a href={`https://github.com/${profile.github}`} target="_blank" rel="noreferrer">GitHub ({profile.github})</a>
                )}
              </p>
              <p className="muted">
                Wrong details? Fix them on the <Link href="/setup">My Profile</Link> page.
              </p>
            </>
          ) : (
            <p className="muted">Loading your profile…</p>
          )}
          <p>
            New here? <Link href="/demo">See how CareerReach AI works →</Link>
          </p>
        </div>

        <div className="card space">
          <h2>Real projects only</h2>
          <p className="muted">
            The agent only mentions these real projects. It never invents a company,
            a job, or a statistic.{" "}
            {profile && profile.projects.length > 0
              ? profile.projects.map((p) => p.name).filter(Boolean).join(" · ")
              : "No projects saved yet — add them on the My Profile page."}
          </p>
        </div>

        <div className="card space">
          <h2>Backend</h2>
          <p>API URL: <code>{apiUrl}</code></p>
          <p className="muted">
            Free keys needed for live mode: TAVILY_API_KEY from tavily.com and
            GEMINI_API_KEY from Google AI Studio. Put them in the backend <code>.env</code> file.
            Without keys the app runs in demo mode with SAMPLE trends and the offline template.
          </p>
          <p className="muted">
            Demo mode is the toggle in the top bar. When it is ON, the frontend asks
            the backend for SAMPLE trends. When it is OFF, it asks for live Tavily trends.
            In v1 the checkbox stayed ticked in live mode — that bug is fixed here.
          </p>
        </div>

        <div className="card space">
          <h2>Safety</h2>
          <p className="muted">
            This app NEVER posts or comments on LinkedIn by itself. Drafts only.
            You read, edit, approve, and post each one yourself. Never use an
            unofficial LinkedIn tool that asks for your password or session cookie.
          </p>
        </div>
      </main>
    </>
  );
}

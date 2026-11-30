"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import TopBar from "@/components/TopBar";
import { getDemo, getDrafts, getStats, getTrends } from "@/lib/api";
import type { Draft, Stats, Trend } from "@/lib/types";

export default function DashboardPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [trends, setTrends] = useState<Trend[]>([]);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setError("");
      const [s, t, d] = await Promise.all([getStats(), getTrends(getDemo()), getDrafts()]);
      setStats(s);
      setTrends(t.trends.slice(0, 3));
      setDrafts(d.drafts.slice(0, 3));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable. Start it with: uvicorn main:app --port 8000 (in backend/).");
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load();
    window.addEventListener("reach-demo-change", load);
    return () => window.removeEventListener("reach-demo-change", load);
  }, [load]);

  return (
    <>
      <TopBar title="Dashboard" />
      <main className="content space">
        <div className="warn">
          Human approval only: this app NEVER posts to LinkedIn. It writes drafts.
          You read it, edit it, and post it yourself.
        </div>
        {error && <div className="error">{error}</div>}
        <div className="grid kpis">
          {/* Reachy greets you here too — the full companion lives in the sidebar. */}
          <div className="card kpi anim-card">
            <div className="value">{stats?.total_drafts ?? "—"}</div>
            <div className="label">Total drafts</div>
          </div>
          <div className="card kpi anim-card">
            <div className="value">{stats?.by_status?.approved ?? 0}</div>
            <div className="label">Approved</div>
          </div>
          <div className="card kpi anim-card">
            <div className="value">{stats?.live_drafts ?? 0}</div>
            <div className="label">Live drafts (Tavily + Gemini)</div>
          </div>
          <div className="card kpi anim-card">
            <div className="value">{stats?.sample_drafts ?? 0}</div>
            <div className="label">Sample drafts (demo)</div>
          </div>
          <div className="card kpi anim-card">
            <div className="value">{stats?.projects ?? "—"}</div>
            <div className="label">Real projects in RAG</div>
          </div>
        </div>

        <div className="grid two">
          <div className="card space anim-card">
            <h2>Top trends today</h2>
            {trends.length === 0 && <p className="muted">No trends yet — check the backend is running.</p>}
            {trends.map((trend) => (
              <div key={trend.title}>
                <div className="row">
                  <strong>{trend.title}</strong>
                  {trend.sample && <span className="badge sample">SAMPLE</span>}
                  {trend.already_used_today && <span className="badge">Used today</span>}
                </div>
                <p className="muted small">{trend.summary}</p>
                <div className="scorebar">
                  <div style={{ width: `${trend.score}%` }} />
                </div>
                <p className="small muted">Rank score {trend.score}/100 · {trend.published_date || "no date"}</p>
              </div>
            ))}
            <Link href="/trends">See all trends →</Link>
          </div>

          <div className="card space anim-card" style={{ animationDelay: "120ms" }}>
            <h2>Recent drafts</h2>
            {drafts.length === 0 && <p className="muted">No drafts saved yet. Generate one from a trend.</p>}
            {drafts.map((draft) => (
              <div key={draft.id}>
                <div className="row">
                  <strong>{draft.trend}</strong>
                  <span className={`badge ${draft.status}`}>{draft.status}</span>
                  {draft.sample && <span className="badge sample">SAMPLE</span>}
                </div>
                <p className="muted small">
                  {draft.date} · Quality {draft.quality_score ?? "—"}/100 · {draft.model || ""}
                </p>
              </div>
            ))}
            <Link href="/history">Open History / Calendar →</Link>
          </div>
        </div>

        <div className="card anim-card" style={{ animationDelay: "200ms" }}>
          <h2>How the agent works</h2>
          <p className="muted">
            Research (Tavily, ranked) → Write (Gemini, with fallback models) →
            Fact-check (sources, no fake jobs, no unsourced stats) → Quality score →
            Revise only if score &lt; 70 → You approve. Nothing is ever posted automatically.
          </p>
          <div className="row">
            <Link href="/draft"><button className="primary" type="button">Generate a draft</button></Link>
            <Link href="/comments"><button type="button">Draft comments</button></Link>
          </div>
        </div>
      </main>
    </>
  );
}

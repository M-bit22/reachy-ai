"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import { getDemo, getTrends, isAlreadyDraftedError, runWorkflow, timeAgo } from "@/lib/api";
import { useAgent } from "@/lib/agent";
import type { Trend, TrendCategory } from "@/lib/types";
import { TREND_CATEGORIES } from "@/lib/types";

export default function TrendsPage() {
  const [trends, setTrends] = useState<Trend[]>([]);
  const [sample, setSample] = useState(true);
  const [error, setError] = useState("");
  // Set when the backend says this trend already has a draft today:
  // not a failure, so it gets a friendly note + History link, never
  // the red error box (the toast is shown by agent.runWorkflow).
  const [alreadyDrafted, setAlreadyDrafted] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [done, setDone] = useState("");
  const [category, setCategory] = useState<TrendCategory>("ai");
  const [refreshing, setRefreshing] = useState(false);
  // When the trends were last fetched live (null = never yet).
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);
  // After a cached refresh the button becomes "Refresh anyway" — the
  // next click forces a live Tavily search.
  const [forceNext, setForceNext] = useState(false);
  const agent = useAgent();

  const load = useCallback(async (cat: TrendCategory = "ai", force = false) => {
    try {
      setError("");
      const result = await getTrends(getDemo(), cat, force);
      setTrends(result.trends);
      setSample(result.sample);
      setLastUpdated(result.last_refresh ?? null);
      return result;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
      return null;
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load(category);
    const reload = () => load(category);
    window.addEventListener("reach-demo-change", reload);
    return () => window.removeEventListener("reach-demo-change", reload);
  }, [load, category]);

  function changeCategory(cat: TrendCategory) {
    setCategory(cat);
    setForceNext(false);
    load(cat);
  }

  // Refresh button: a normal click serves the 6-hour cache (no Tavily
  // call) when the trends are still fresh; the button then becomes
  // "Refresh anyway" for a forced live search.
  async function refreshTrends() {
    setRefreshing(true);
    setDone("");
    setError("");
    try {
      const result = await load(category, forceNext);
      if (!result) return;
      if (result.sample) {
        setDone("Sample trends — switch off Demo mode for live trends.");
        setForceNext(false);
      } else if (result.cached) {
        setDone(
          `Already fresh — last updated ${timeAgo(result.last_refresh)}, no new trends. ` +
            `Click "Refresh anyway" to search live again.`
        );
        setForceNext(true);
      } else {
        setDone(`Trends updated — ${result.trends.length} live trends.`);
        setForceNext(false);
      }
    } finally {
      setRefreshing(false);
    }
  }

  async function generate(trend: Trend) {
    setBusy(trend.title);
    setDone("");
    setError("");
    setAlreadyDrafted(false);
    try {
      const result = await agent.runWorkflow(() => runWorkflow(trend.title, getDemo(), category));
      setDone(
        `Draft saved (${result.draft?.id ?? "?"}) — quality ${result.quality.score}/100` +
          (result.revised ? ", revised once" : "") +
          ". Open Draft Post or History to review it."
      );
      load();
    } catch (err) {
      // "Already drafted today" is handled by agent.runWorkflow (calm
      // awake state + toast to History) — never show it as an error.
      if (isAlreadyDraftedError(err)) {
        setAlreadyDrafted(true);
        load();
      } else {
        setError(err instanceof Error ? err.message : "Draft generation failed.");
      }
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <TopBar title="Trends" />
      <main className="content space">
        <p className="muted">
          Ranked by relevance + freshness. Source URLs and published dates are kept on every trend.
          {sample ? " You are in DEMO mode — these are SAMPLE trends, not live news." : " Live Tavily results."}
        </p>
        <div className="row">
          <label htmlFor="trend-category">Category</label>
          <select
            id="trend-category"
            value={category}
            onChange={(e) => changeCategory(e.target.value as TrendCategory)}
          >
            {TREND_CATEGORIES.map((cat) => (
              <option key={cat.value} value={cat.value}>
                {cat.label}
              </option>
            ))}
          </select>
          {TREND_CATEGORIES.map((cat) => (
            <button
              key={cat.value}
              type="button"
              className={category === cat.value ? "primary" : ""}
              onClick={() => changeCategory(cat.value)}
            >
              {cat.label}
            </button>
          ))}
          <button
            type="button"
            className={`primary ${refreshing ? "working" : ""}`}
            disabled={refreshing}
            onClick={refreshTrends}
          >
            {refreshing ? "Refreshing…" : forceNext ? "Refresh anyway" : "Refresh trends"}
          </button>
        </div>
        {!sample && lastUpdated && (
          <p className="small muted">
            Last updated: {timeAgo(lastUpdated)} — trends are cached for 6 hours,
            so reloading the page in that time costs no Tavily credits.
          </p>
        )}
        {error && <div className="error">{error}</div>}
        {alreadyDrafted && (
          <div className="success">
            You have already created this draft today.{" "}
            <Link href="/history">View in History →</Link>
          </div>
        )}
        {done && <div className="success">{done}</div>}
        {trends.length === 0 && !error && (
          <div className="grid two">
            {[0, 1, 2].map((i) => (<div key={i} className="skeleton" />))}
          </div>
        )}
        <div className="grid two">
          {trends.map((trend, i) => (
            <article key={trend.title} className="card space anim-card trend-card" style={{ animationDelay: `${i * 90}ms` }}>
              <div className="row">
                {!trend.sample && <span className="live-dot" aria-label="Live trend" />}
                <h2>{trend.title}</h2>
                {trend.sample && <span className="badge sample">SAMPLE</span>}
                {trend.already_used_today && <span className="badge">Used today</span>}
              </div>
              <p className="muted">{trend.summary}</p>
              <div className="scorebar">
                <div style={{ width: `${trend.score}%` }} />
              </div>
              <p className="small muted">
                Score {trend.score}/100 (relevance {trend.relevance_score} + freshness {trend.freshness_score})
                · Published {trend.published_date || "unknown"}
              </p>
              <div>
                {trend.sources.map((source) => (
                  <div key={source.url} className="small">
                    <a href={source.url} target="_blank" rel="noreferrer">
                      {source.title || source.url}
                    </a>
                  </div>
                ))}
              </div>
              <div className="row">
                <button
                  type="button"
                  className={`primary ${busy === trend.title ? "working" : ""}`}
                  disabled={busy !== null || trend.already_used_today}
                  onClick={() => generate(trend)}
                >
                  {busy === trend.title ? "Running agent…" : "Generate draft"}
                </button>
              </div>
            </article>
          ))}
        </div>
      </main>
    </>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import { getDemo, getTrends, runWorkflow } from "@/lib/api";
import { useAgent } from "@/lib/agent";
import type { Trend, TrendCategory } from "@/lib/types";
import { TREND_CATEGORIES } from "@/lib/types";

export default function TrendsPage() {
  const [trends, setTrends] = useState<Trend[]>([]);
  const [sample, setSample] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [done, setDone] = useState("");
  const [category, setCategory] = useState<TrendCategory>("ai");
  const agent = useAgent();

  const load = useCallback(async (cat: TrendCategory = "ai") => {
    try {
      setError("");
      const result = await getTrends(getDemo(), cat);
      setTrends(result.trends);
      setSample(result.sample);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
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
    load(cat);
  }

  async function generate(trend: Trend) {
    setBusy(trend.title);
    setDone("");
    setError("");
    try {
      const result = await agent.runWorkflow(() => runWorkflow(trend.title, getDemo(), category));
      setDone(
        `Draft saved (${result.draft?.id ?? "?"}) — quality ${result.quality.score}/100` +
          (result.revised ? ", revised once" : "") +
          ". Open Draft Post or History to review it."
      );
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Draft generation failed.");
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
        </div>
        {error && <div className="error">{error}</div>}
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

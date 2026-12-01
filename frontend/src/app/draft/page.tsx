"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import { approveDraft, getDemo, getTrends, isAlreadyDraftedError, runWorkflow } from "@/lib/api";
import { useAgent } from "@/lib/agent";
import type { Trend, WorkflowResult } from "@/lib/types";

export default function DraftPage() {
  const [trends, setTrends] = useState<Trend[]>([]);
  const [selected, setSelected] = useState("");
  const [result, setResult] = useState<WorkflowResult | null>(null);
  // ONE editable box only. v1 showed the draft twice (textarea + code block).
  const [editedText, setEditedText] = useState("");
  const [error, setError] = useState("");
  // Set when the backend says this trend already has a draft today:
  // not a failure, so it gets a friendly note + History link, never
  // the red error box (the toast is shown by agent.runWorkflow).
  const [alreadyDrafted, setAlreadyDrafted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [approved, setApproved] = useState(false);
  const agent = useAgent();

  const load = useCallback(async () => {
    try {
      const data = await getTrends(getDemo());
      setTrends(data.trends);
      if (data.trends.length > 0) setSelected((prev) => prev || data.trends[0].title);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load();
    window.addEventListener("reach-demo-change", load);
    return () => window.removeEventListener("reach-demo-change", load);
  }, [load]);

  async function generate() {
    setBusy(true);
    setError("");
    setAlreadyDrafted(false);
    setApproved(false);
    setResult(null);
    try {
      const data = await agent.runWorkflow(() => runWorkflow(selected || null, getDemo()));
      setResult(data);
      setEditedText(data.draft?.text || "");
    } catch (err) {
      // "Already drafted today" is handled by agent.runWorkflow (calm
      // awake state + toast to History) — never show it as an error.
      if (isAlreadyDraftedError(err)) {
        setAlreadyDrafted(true);
      } else {
        setError(err instanceof Error ? err.message : "Draft generation failed.");
      }
    } finally {
      setBusy(false);
    }
  }

  async function approve() {
    if (!result?.draft) return;
    try {
      await approveDraft(result.draft.id);
      setApproved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approve failed.");
    }
  }

  return (
    <>
      <TopBar title="Draft Post" />
      <main className="content space">
        <p className="muted">
          Pick a trend, run the agent, then edit the draft in the single box below.
          The saved draft is the agent&apos;s text — your edits here are for copying
          to LinkedIn after you approve.
        </p>
        {error && <div className="error">{error}</div>}
        {alreadyDrafted && (
          <div className="success">
            You have already created this draft today.{" "}
            <Link href="/history">View in History →</Link>
          </div>
        )}
        {approved && <div className="success">Approved. Now copy the draft and post it yourself on LinkedIn.</div>}

        <div className="card space">
          <label htmlFor="trend">Pick a trend</label>
          <select id="trend" value={selected} onChange={(e) => setSelected(e.target.value)}>
            {trends.map((trend) => (
              <option key={trend.title} value={trend.title}>
                {trend.title} {trend.sample ? "(SAMPLE)" : ""} — score {trend.score}
              </option>
            ))}
          </select>
          <div className="row">
            <button type="button" className={`primary ${busy ? "working" : ""}`} disabled={busy || trends.length === 0} onClick={generate}>
              {busy ? "Agent is working…" : "Generate draft"}
            </button>
          </div>
        </div>

        {result && (
          <>
            <div className="card space anim-card">
              <h2>Agent pipeline</h2>
              <ul className="steps">
                {result.steps.map((step) => (
                  <li key={step.name}>
                    <span className={`dot ${step.status}`} />
                    <span>
                      <strong>{step.name}</strong> — {step.detail}{" "}
                      <span className="muted small">({step.seconds}s)</span>
                    </span>
                  </li>
                ))}
              </ul>
              <p className="small">
                Quality: <strong>{result.quality.score}/100</strong> ({result.quality.grade})
                {result.revised ? " · revised once because score was below 70" : " · no revision needed"}
                {" · "}Total {result.seconds}s
              </p>
              {!result.check.passed && (
                <div className="error">
                  Check failed: {result.check.issues.join("; ")}
                </div>
              )}
              {result.check.warnings.map((warning) => (
                <p key={warning} className="small muted">Warning: {warning}</p>
              ))}
            </div>

            <div className="card space anim-card" style={{ animationDelay: "120ms" }}>
              <h2>Draft — edit it here, then copy and post it yourself</h2>
              <textarea
                className="draft-box"
                value={editedText}
                onChange={(e) => setEditedText(e.target.value)}
                aria-label="Draft post, editable"
              />
              <p className="small muted">{editedText.length} characters (LinkedIn limit 3,000)</p>
              <div className="row">
                <button type="button" onClick={() => navigator.clipboard.writeText(editedText)}>
                  Copy draft
                </button>
                <button
                  type="button"
                  className="primary"
                  disabled={!result.check.passed || approved}
                  onClick={approve}
                >
                  Approve and save draft
                </button>
              </div>
            </div>
          </>
        )}
      </main>
    </>
  );
}

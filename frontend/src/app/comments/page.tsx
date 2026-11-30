"use client";

import { useState } from "react";
import TopBar from "@/components/TopBar";
import { generateComments } from "@/lib/api";
import { useAgent } from "@/lib/agent";
import type { CommentResult } from "@/lib/types";

export default function CommentsPage() {
  const [topic, setTopic] = useState("AI agents in production, evals and testing");
  const [postText, setPostText] = useState("");
  const [result, setResult] = useState<CommentResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState<number | null>(null);
  const agent = useAgent();

  async function generate() {
    setBusy(true);
    setError("");
    try {
      setResult(await agent.runComments(() => generateComments(topic, postText)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comment generation failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <TopBar title="Comment Drafts" />
      <main className="content space">
        <p className="muted">
          Paste a recruiter&apos;s post, get 3 short comment drafts. You choose one,
          edit it, and comment yourself. This app never comments automatically.
        </p>
        {error && <div className="error">{error}</div>}
        <div className="card space">
          <label htmlFor="topic">Recruiter post topic</label>
          <input id="topic" value={topic} onChange={(e) => setTopic(e.target.value)} />
          <label htmlFor="post">Recruiter post text (optional — paste the full post for a better analysis)</label>
          <textarea id="post" rows={4} value={postText} onChange={(e) => setPostText(e.target.value)} />
          <div className="row">
            <button type="button" className="primary" disabled={busy || !topic.trim()} onClick={generate}>
              {busy ? "Analysing…" : "Generate comments"}
            </button>
          </div>
        </div>

        {result && (
          <>
            <div className="card space">
              <h2>Post analysis</h2>
              <p><strong>Intent:</strong> {result.analysis.intent}</p>
              <p><strong>Topic:</strong> {result.analysis.topic}</p>
              <p><strong>Tone:</strong> {result.analysis.tone}</p>
              <p className="muted">{result.analysis.suggested_approach}</p>
            </div>
            {result.comments.map((comment, i) => (
              <div key={i} className="card space anim-card" style={{ animationDelay: `${i * 100}ms` }}>
                <h2>Comment {i + 1}</h2>
                <pre className="draft">{comment}</pre>
                <div className="row">
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(comment);
                      setCopied(i);
                    }}
                  >
                    {copied === i ? "Copied" : "Copy comment"}
                  </button>
                </div>
              </div>
            ))}
          </>
        )}
      </main>
    </>
  );
}

"use client";

import { useState } from "react";
import TopBar from "@/components/TopBar";
import { generateComments } from "@/lib/api";
import { useAgent } from "@/lib/agent";
import type { CommentResult } from "@/lib/types";

const EXAMPLE_POST =
  "We are hiring junior AI engineers who can ship real products, not just demos. "
  + "In our team, the first thing we check is whether the candidate has tested their work with real data. "
  + "What do you think matters most when you are starting out in AI?";

export default function CommentsPage() {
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
      setResult(await agent.runComments(() => generateComments(postText)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comment generation failed.");
    } finally {
      setBusy(false);
    }
  }

  const isQuestion = result?.analysis.is_question === true;

  return (
    <>
      <TopBar title="Comment Drafts" />
      <main className="content space">
        <p className="muted">
          Paste a recruiter&apos;s post, get 3 short comment drafts. Reachy reads the
          post itself — if it ends with a question, the drafts answer it. You
          choose one, edit it, and comment yourself. This app never comments
          automatically.
        </p>
        {error && <div className="error">{error}</div>}
        <div className="card space">
          <label htmlFor="post">Paste the recruiter&apos;s post here</label>
          <textarea
            id="post"
            rows={8}
            value={postText}
            placeholder={EXAMPLE_POST}
            onChange={(e) => setPostText(e.target.value)}
          />
          <div className="row">
            <button type="button" className="primary" disabled={busy || !postText.trim()} onClick={generate}>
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
              {isQuestion && (
                <p>
                  <strong>Question detected — these are replies:</strong>{" "}
                  {result.analysis.question}
                </p>
              )}
              <p className="muted">{result.analysis.suggested_approach}</p>
            </div>
            {result.comments.map((comment, i) => (
              <div key={i} className="card space anim-card" style={{ animationDelay: `${i * 100}ms` }}>
                <h2>{isQuestion ? `Reply ${i + 1}` : `Comment ${i + 1}`}</h2>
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

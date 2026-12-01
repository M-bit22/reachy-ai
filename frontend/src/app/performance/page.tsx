"use client";

import { useCallback, useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import {
  addPerformance,
  deletePerformance,
  getPerformance,
  updatePerformance,
} from "@/lib/api";
import type { PerformanceRecord, PerformanceSummary } from "@/lib/types";

function today(): string {
  return new Date().toISOString().slice(0, 10);
}

type FormData = {
  post_text: string;
  posted_date: string;
  views: number;
  likes: number;
  comments: number;
  reposts: number;
  link: string;
  notes: string;
};

function emptyForm(): FormData {
  return {
    post_text: "",
    posted_date: today(),
    views: 0,
    likes: 0,
    comments: 0,
    reposts: 0,
    link: "",
    notes: "",
  };
}

export default function PerformancePage() {
  const [records, setRecords] = useState<PerformanceRecord[]>([]);
  const [summary, setSummary] = useState<PerformanceSummary | null>(null);
  const [form, setForm] = useState<FormData>(emptyForm);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setError("");
      const result = await getPerformance();
      setRecords(result.records);
      setSummary(result.summary);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load();
  }, [load]);

  function setField<K extends keyof FormData>(key: K, value: FormData[K]) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function setNumber(key: "views" | "likes" | "comments" | "reposts", value: string) {
    // Empty input means 0; negatives are not allowed.
    const parsed = value === "" ? 0 : parseInt(value, 10);
    setField(key, Number.isNaN(parsed) ? 0 : Math.max(0, parsed));
  }

  async function onSubmit() {
    if (!form.post_text.trim() || !form.posted_date) {
      setError("Paste your post text and pick the posted date.");
      return;
    }
    setSaving(true);
    setError("");
    setDone("");
    try {
      if (editingId) {
        const updated = await updatePerformance(editingId, { ...form, draft_id: "" });
        setRecords((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
        setDone(`"${updated.title}" updated.`);
      } else {
        const created = await addPerformance({ ...form, draft_id: "" });
        setRecords((prev) => [created, ...prev]);
        setDone(`"${created.title}" saved.`);
      }
      setForm(emptyForm());
      setEditingId(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the numbers.");
    } finally {
      setSaving(false);
    }
  }

  function onEdit(record: PerformanceRecord) {
    setForm({
      post_text: record.post_text || "",
      posted_date: record.posted_date,
      views: record.views,
      likes: record.likes,
      comments: record.comments,
      reposts: record.reposts,
      link: record.link,
      notes: record.notes,
    });
    setEditingId(record.id);
    setDone("");
    setError("");
    document.getElementById("performance-form")?.scrollIntoView({ behavior: "smooth" });
  }

  function onCancelEdit() {
    setForm(emptyForm());
    setEditingId(null);
  }

  async function onDelete(record: PerformanceRecord) {
    if (!window.confirm(`Delete "${record.title}"? This cannot be undone.`)) return;
    setBusyId(record.id);
    setError("");
    try {
      await deletePerformance(record.id);
      setRecords((prev) => prev.filter((r) => r.id !== record.id));
      setDone(`"${record.title}" deleted.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      <TopBar title="Performance" />
      <main className="content space">
        <p className="muted">
          Reachy cannot see LinkedIn, so it cannot measure your reach by
          itself. These numbers are the ones you paste here after posting —
          they show what actually worked.
        </p>
        {error && <div className="error">{error}</div>}
        {done && <div className="success">{done}</div>}

        {summary && summary.total_posts > 0 && (
          <>
            <div className="grid two">
              <div className="card space">
                <h2>Total posts</h2>
                <p>{summary.total_posts}</p>
              </div>
              <div className="card space">
                <h2>Total views</h2>
                <p>{summary.total_views.toLocaleString()}</p>
              </div>
              <div className="card space">
                <h2>Average views per post</h2>
                <p>{summary.avg_views.toLocaleString()}</p>
              </div>
              <div className="card space">
                <h2>Average engagement</h2>
                <p>{summary.avg_engagement}%</p>
              </div>
            </div>
            <p className="muted">
              Best so far:{" "}
              {summary.best_by_views
                ? `most views — "${summary.best_by_views.title}" (${summary.best_by_views.views.toLocaleString()} views)`
                : "no post with views yet"}
              {summary.best_by_engagement
                ? ` · best engagement — "${summary.best_by_engagement.title}" (${summary.best_by_engagement.engagement}%)`
                : ""}
            </p>
          </>
        )}

        <div className="card space" id="performance-form">
          <h2>{editingId ? "Edit post numbers" : "Add your post numbers"}</h2>
          <p className="small muted">
            After you post on LinkedIn, paste the full text of the post
            here, then its numbers. The title is taken from the first
            line of your post.
          </p>
          <label htmlFor="perf-post">Paste your LinkedIn post</label>
          <textarea
            id="perf-post"
            rows={5}
            value={form.post_text}
            onChange={(e) => setField("post_text", e.target.value)}
            placeholder="Paste the full text of the post you published on LinkedIn…"
          />
          <label htmlFor="perf-date">Posted date</label>
          <input
            id="perf-date"
            type="date"
            value={form.posted_date}
            onChange={(e) => setField("posted_date", e.target.value)}
          />
          <div className="row">
            <div>
              <label htmlFor="perf-views">Views</label>
              <input
                id="perf-views"
                type="number"
                min={0}
                value={form.views}
                onChange={(e) => setNumber("views", e.target.value)}
              />
            </div>
            <div>
              <label htmlFor="perf-likes">Likes</label>
              <input
                id="perf-likes"
                type="number"
                min={0}
                value={form.likes}
                onChange={(e) => setNumber("likes", e.target.value)}
              />
            </div>
            <div>
              <label htmlFor="perf-comments">Comments</label>
              <input
                id="perf-comments"
                type="number"
                min={0}
                value={form.comments}
                onChange={(e) => setNumber("comments", e.target.value)}
              />
            </div>
            <div>
              <label htmlFor="perf-reposts">Reposts</label>
              <input
                id="perf-reposts"
                type="number"
                min={0}
                value={form.reposts}
                onChange={(e) => setNumber("reposts", e.target.value)}
              />
            </div>
          </div>
          <label htmlFor="perf-link">LinkedIn post link (optional)</label>
          <p className="small muted">
            Paste the link to your post here — the “View on LinkedIn ↗”
            button on the saved post will open this link.
          </p>
          <input
            id="perf-link"
            type="text"
            value={form.link}
            onChange={(e) => setField("link", e.target.value)}
            placeholder="https://www.linkedin.com/posts/..."
          />
          <label htmlFor="perf-notes">Notes (optional)</label>
          <input
            id="perf-notes"
            type="text"
            value={form.notes}
            onChange={(e) => setField("notes", e.target.value)}
            placeholder="e.g. Posted at 9am, got replies from recruiters"
          />
          <div className="row">
            <button type="button" className="primary" disabled={saving} onClick={onSubmit}>
              {saving ? "Saving…" : editingId ? "Save changes" : "Save post numbers"}
            </button>
            {editingId && (
              <button type="button" disabled={saving} onClick={onCancelEdit}>
                Cancel
              </button>
            )}
          </div>
        </div>

        {records.length === 0 ? (
          <div className="card space">
            <p className="muted">
              No posts tracked yet — after you post on LinkedIn, come back
              here and paste the numbers (views, likes, comments) from that
              post.
            </p>
          </div>
        ) : (
          <div className="grid two">
            {records.map((record) => (
              <article key={record.id} className="card space">
                <div className="row">
                  <h2>{record.title}</h2>
                  <span className="badge">{record.engagement}% engagement</span>
                </div>
                <p className="muted">
                  Posted {record.posted_date} · {record.views.toLocaleString()} views ·{" "}
                  {record.likes} likes · {record.comments} comments · {record.reposts} reposts
                </p>
                {record.post_text && (
                  <>
                    <p className="small muted" style={{ whiteSpace: "pre-wrap" }}>
                      {expandedId === record.id || record.post_text.length <= 200
                        ? record.post_text
                        : `${record.post_text.slice(0, 200)}…`}
                    </p>
                    {record.post_text.length > 200 && (
                      <div className="row">
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedId(expandedId === record.id ? null : record.id)
                          }
                        >
                          {expandedId === record.id ? "Show less" : "Read full post"}
                        </button>
                      </div>
                    )}
                  </>
                )}
                {record.notes && <p className="small muted">{record.notes}</p>}
                <div className="row">
                  {record.link && (
                    <a href={record.link} target="_blank" rel="noreferrer">
                      View on LinkedIn ↗
                    </a>
                  )}
                  <button type="button" disabled={busyId !== null} onClick={() => onEdit(record)}>
                    Edit
                  </button>
                  <button
                    type="button"
                    disabled={busyId !== null}
                    onClick={() => onDelete(record)}
                  >
                    Delete
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </main>
    </>
  );
}

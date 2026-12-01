"use client";

import { useCallback, useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import {
  deleteCoverLetter,
  downloadCoverLetterPdf,
  getCoverLetters,
  updateCoverLetter,
} from "@/lib/api";
import type { SavedCoverLetter } from "@/lib/types";

const PREVIEW_LENGTH = 200;

function preview(text: string): string {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length > PREVIEW_LENGTH ? `${flat.slice(0, PREVIEW_LENGTH)}…` : flat;
}

export default function CoverLettersPage() {
  const [letters, setLetters] = useState<SavedCoverLetter[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const result = await getCoverLetters();
      setLetters(result.cover_letters);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load();
  }, [load]);

  function onView(saved: SavedCoverLetter) {
    setExpandedId((prev) => (prev === saved.job_id ? null : saved.job_id));
    setEditingId(null);
    setError("");
    setDone("");
  }

  function onEdit(saved: SavedCoverLetter) {
    setExpandedId(saved.job_id);
    setEditingId(saved.job_id);
    setEditText(saved.cover_letter);
    setError("");
    setDone("");
  }

  async function onSaveChanges(saved: SavedCoverLetter) {
    setBusyId(saved.job_id);
    setError("");
    try {
      const updated = await updateCoverLetter(saved.job_id, editText);
      setLetters((prev) =>
        prev.map((item) => (item.job_id === saved.job_id ? updated : item))
      );
      setEditingId(null);
      setDone(`Cover letter for ${saved.title} updated.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the letter.");
    } finally {
      setBusyId(null);
    }
  }

  async function onDelete(saved: SavedCoverLetter) {
    if (
      !window.confirm(
        `Delete the cover letter for "${saved.title}"? This cannot be undone.`
      )
    ) {
      return;
    }
    setBusyId(saved.job_id);
    setError("");
    try {
      await deleteCoverLetter(saved.job_id);
      setLetters((prev) => prev.filter((item) => item.job_id !== saved.job_id));
      if (expandedId === saved.job_id) setExpandedId(null);
      if (editingId === saved.job_id) setEditingId(null);
      setDone(`Cover letter for ${saved.title} deleted.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the letter.");
    } finally {
      setBusyId(null);
    }
  }

  async function onDownload(saved: SavedCoverLetter) {
    setError("");
    try {
      await downloadCoverLetterPdf(saved.job_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not download the PDF.");
    }
  }

  return (
    <>
      <TopBar title="Cover Letters" />
      <main className="content space">
        <p className="muted">
          Every cover letter you generate on Job Radar is saved here — for
          every job, in one place. Open it, edit it, copy it, or download
          it as a professional PDF to attach to your application.
          <br />
          Saved letters live on the cloud server and can disappear when it
          restarts — download the PDF for any letter you really need.
        </p>
        {error && <div className="error">{error}</div>}
        {done && <div className="success">{done}</div>}

        {loading && (
          <div className="grid two">
            {[0, 1, 2].map((i) => (
              <div key={i} className="skeleton" />
            ))}
          </div>
        )}

        {!loading && letters.length === 0 && !error && (
          <div className="card space">
            <h2>No cover letters saved yet</h2>
            <p className="muted">
              No cover letters saved yet — generate one from Job Radar and it
              will appear here.
            </p>
          </div>
        )}

        <div className="grid two">
          {letters.map((saved) => (
            <article key={saved.job_id} className="card space anim-card">
              <div className="row">
                <h2>{saved.title}</h2>
                <span className="badge">{saved.model === "offline-template" ? "Template" : saved.model}</span>
              </div>
              <p className="muted">
                {saved.company || "Company not stated"}
                {saved.created ? ` · Saved ${saved.created}` : ""}
              </p>

              {editingId === saved.job_id ? (
                <>
                  <label htmlFor={`cover-letter-${saved.job_id}`}>
                    Edit your cover letter
                  </label>
                  <textarea
                    id={`cover-letter-${saved.job_id}`}
                    rows={12}
                    value={editText}
                    onChange={(e) => setEditText(e.target.value)}
                  />
                  <div className="row">
                    <button
                      type="button"
                      className="primary"
                      disabled={busyId !== null}
                      onClick={() => onSaveChanges(saved)}
                    >
                      Save changes
                    </button>
                    <button
                      type="button"
                      disabled={busyId !== null}
                      onClick={() => {
                        setEditingId(null);
                        setEditText("");
                      }}
                    >
                      Cancel
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <p className="muted">
                    {expandedId === saved.job_id ? saved.cover_letter : preview(saved.cover_letter)}
                  </p>
                  <div className="row">
                    <button
                      type="button"
                      className="primary"
                      onClick={() => onView(saved)}
                    >
                      {expandedId === saved.job_id ? "Hide" : "View"}
                    </button>
                    <button type="button" onClick={() => onEdit(saved)}>
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard.writeText(saved.cover_letter);
                        setCopiedId(saved.job_id);
                        window.setTimeout(() => setCopiedId(null), 3000);
                      }}
                    >
                      {copiedId === saved.job_id ? "Copied" : "Copy"}
                    </button>
                    <button type="button" onClick={() => onDownload(saved)}>
                      Download PDF
                    </button>
                    <button
                      type="button"
                      disabled={busyId !== null}
                      onClick={() => onDelete(saved)}
                    >
                      Delete
                    </button>
                  </div>
                </>
              )}
            </article>
          ))}
        </div>
      </main>
    </>
  );
}

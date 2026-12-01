"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import TopBar from "@/components/TopBar";
import {
  deleteResume,
  getProfileSummary,
  getResumes,
  setPrimaryResume,
  uploadResume,
} from "@/lib/api";
import type { Resume } from "@/lib/types";

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function ResumesPage() {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [uploading, setUploading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [summary, setSummary] = useState("");
  const [copied, setCopied] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    try {
      setError("");
      const result = await getResumes();
      setResumes(result.resumes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
    }
  }, []);

  const loadSummary = useCallback(async () => {
    try {
      const result = await getProfileSummary();
      setSummary(result.summary);
    } catch {
      // The summary is a nice extra — the page works without it.
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load();
    loadSummary();
  }, [load, loadSummary]);

  async function onUpload(file: File | undefined) {
    if (!file) return;
    setUploading(true);
    setError("");
    setDone("");
    try {
      const resume = await uploadResume(file);
      setResumes((prev) => [resume, ...prev]);
      setDone(`${resume.filename} uploaded.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function makePrimary(resume: Resume) {
    setBusyId(resume.id);
    setError("");
    try {
      await setPrimaryResume(resume.id);
      setResumes((prev) =>
        prev.map((r) => ({ ...r, is_primary: r.id === resume.id }))
      );
      setDone(`${resume.filename} is now your primary resume.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not set primary.");
    } finally {
      setBusyId(null);
    }
  }

  async function download(resume: Resume) {
    // A plain link cannot send the X-Reach-Token header, so download
    // with fetch (which sends it) and save the file from the blob.
    setBusyId(resume.id);
    setError("");
    try {
      const token = process.env.NEXT_PUBLIC_REACH_TOKEN || "dev-token-change-me";
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const res = await fetch(`${apiUrl}/api/resumes/${resume.id}/download`, {
        headers: { "X-Reach-Token": token },
      });
      if (!res.ok) throw new Error("Download failed.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = resume.filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function remove(resume: Resume) {
    if (!window.confirm(`Delete ${resume.filename}? This cannot be undone.`)) return;
    setBusyId(resume.id);
    setError("");
    try {
      await deleteResume(resume.id);
      setResumes((prev) => prev.filter((r) => r.id !== resume.id));
      setDone(`${resume.filename} deleted.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      <TopBar title="My Resumes" />
      <main className="content space">
        <p className="muted">
          Keep your resume files here, so Reachy can use the right one when
          you apply. No parsing, no rewriting — just storage.
          <br />
          <strong>
            Files are stored on the cloud server — keep your original resume
            on your own computer too, it can disappear when the server restarts.
          </strong>
        </p>
        {error && <div className="error">{error}</div>}
        {done && <div className="success">{done}</div>}

        <div className="card space">
          <h2>Upload a resume</h2>
          <p className="small muted">PDF, Word (.doc / .docx) or .txt, max 5 MB.</p>
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.doc,.docx,.txt"
            disabled={uploading}
            onChange={(e) => onUpload(e.target.files?.[0])}
          />
          {uploading && <p className="small muted">Uploading…</p>}
        </div>

        {resumes.length === 0 ? (
          <div className="card space">
            <p className="muted">No resumes uploaded yet. Upload your resume above.</p>
          </div>
        ) : (
          <div className="grid two">
            {resumes.map((resume) => (
              <article key={resume.id} className="card space">
                <div className="row">
                  <h2>{resume.filename}</h2>
                  {resume.is_primary && <span className="badge approved">Primary</span>}
                </div>
                <p className="muted">
                  Uploaded {resume.uploaded_date} · {formatSize(resume.size)}
                </p>
                {resume.note && <p className="small muted">{resume.note}</p>}
                <div className="row">
                  <button
                    type="button"
                    disabled={busyId !== null}
                    onClick={() => download(resume)}
                  >
                    Download
                  </button>
                  {!resume.is_primary && (
                    <button
                      type="button"
                      disabled={busyId !== null}
                      onClick={() => makePrimary(resume)}
                    >
                      Set as primary
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={busyId !== null}
                    onClick={() => remove(resume)}
                  >
                    Delete
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}

        <div className="card space">
          <h2>Copy my profile summary</h2>
          <p className="small muted">
            A short summary from your profile — name, education, skills and
            projects. Paste it into a job form when a site asks for a summary.
          </p>
          <label htmlFor="profile-summary">Your profile summary</label>
          <textarea id="profile-summary" rows={10} readOnly value={summary} />
          <div className="row">
            <button
              type="button"
              disabled={!summary}
              onClick={() => {
                navigator.clipboard.writeText(summary);
                setCopied(true);
              }}
            >
              {copied ? "Copied" : "Copy summary"}
            </button>
          </div>
        </div>
      </main>
    </>
  );
}

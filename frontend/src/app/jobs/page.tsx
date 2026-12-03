"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import TopBar from "@/components/TopBar";
import {
  generateCoverLetter,
  getCoverLetters,
  getDemo,
  getJobs,
  refreshJobs,
  setJobStatus,
  timeAgo,
  updateCoverLetter,
} from "@/lib/api";
import { useAgent } from "@/lib/agent";
import type { CoverLetterResult, Job, JobCategory, SavedCoverLetter } from "@/lib/types";
import { JOB_CATEGORIES } from "@/lib/types";

const STATUS_LABELS: Record<Job["status"], string> = {
  new: "New",
  saved: "Saved",
  applied: "Applied",
  closed: "Closed",
};

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [sample, setSample] = useState(true);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [loading, setLoading] = useState(true);
  // When the last LIVE refresh happened (null = never yet). Shown as
  // "Last refreshed: 2 hr ago" under the Refresh button.
  const [lastRefresh, setLastRefresh] = useState<string | null>(null);
  // After a cached refresh the button becomes "Refresh anyway" — the
  // next click forces a live Tavily search.
  const [forceNext, setForceNext] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [letter, setLetter] = useState<CoverLetterResult | null>(null);
  const [letterText, setLetterText] = useState("");
  const [copied, setCopied] = useState(false);
  const [savedLetters, setSavedLetters] = useState<SavedCoverLetter[]>([]);
  const [letterSaved, setLetterSaved] = useState(false);
  const [category, setCategory] = useState<JobCategory>("ai");
  const agent = useAgent();
  const router = useRouter();

  // Saved letters are only needed here for the "Letter saved" badge
  // on job cards — the letters themselves live on the Cover Letters
  // page now (see the sidebar).
  const loadSavedLetters = useCallback(async () => {
    try {
      const result = await getCoverLetters();
      setSavedLetters(result.cover_letters);
    } catch {
      // Saved letters are a bonus — a failure here must not break the page.
      setSavedLetters([]);
    }
  }, []);

  const load = useCallback(async (cat: JobCategory = "ai") => {
    try {
      setLoading(true);
      setError("");
      const result = await getJobs(getDemo(), false, cat);
      setJobs(result.jobs);
      setSample(result.sample);
      setNote(result.note);
      setLastRefresh(result.last_refresh ?? null);
      setForceNext(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load(category);
    loadSavedLetters();
    const reload = () => load(category);
    window.addEventListener("reach-demo-change", reload);
    return () => window.removeEventListener("reach-demo-change", reload);
  }, [load, loadSavedLetters, category]);

  function changeCategory(cat: JobCategory) {
    setCategory(cat);
    setLetter(null);
    load(cat);
  }

  async function refresh() {
    setRefreshing(true);
    setDone("");
    setError("");
    agent.setAgentState("searching");
    try {
      const result = await refreshJobs(getDemo(), category, forceNext);
      setJobs(result.jobs);
      setSample(result.sample);
      setNote(result.note);
      setLastRefresh(result.last_refresh ?? null);
      if (result.sample) {
        // Demo mode: sample jobs, no cache involved.
        agent.setAgentState("delivering");
        setDone(`Found ${result.count} job${result.count === 1 ? "" : "s"} — best match first.`);
        setForceNext(false);
      } else if (result.cached) {
        // The 6-hour cache was still fresh: NO Tavily call was made,
        // so this is not an error — the button becomes "Refresh anyway".
        agent.setAgentState("awake");
        setDone(
          `Already fresh — last refreshed ${timeAgo(result.last_refresh)}, no new jobs. ` +
            `Click "Refresh anyway" to search live again.`
        );
        setForceNext(true);
      } else {
        agent.setAgentState("delivering");
        setDone(
          result.new_count != null && result.new_count > 0
            ? `${result.new_count} new job${result.new_count === 1 ? "" : "s"} since last refresh — ${result.count} total, best match first.`
            : `No new jobs since last refresh — ${result.count} total, best match first.`
        );
        setForceNext(false);
      }
    } catch (err) {
      agent.setAgentState("error");
      setError(err instanceof Error ? err.message : "Job search failed.");
    } finally {
      setRefreshing(false);
    }
  }

  async function changeStatus(job: Job, status: Job["status"]) {
    setBusyId(job.id);
    setError("");
    try {
      const updated = await setJobStatus(job.id, status);
      setJobs((prev) => prev.map((j) => (j.id === job.id ? updated : j)));
      setDone(`${job.title} marked as ${STATUS_LABELS[status]}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update the job.");
    } finally {
      setBusyId(null);
    }
  }

  async function coverLetter(job: Job) {
    setBusyId(job.id);
    setLetter(null);
    setCopied(false);
    setLetterSaved(false);
    setError("");
    setDone("");
    agent.setAgentState("searching");
    try {
      const result = await generateCoverLetter(job.id, job);
      setLetter(result);
      setLetterText(result.cover_letter);
      // The backend saves the letter AND its PDF on generate, so the
      // new letter is already on the Cover Letters page.
      await loadSavedLetters();
      agent.setAgentState("delivering");
      setDone("Cover letter generated and saved as a PDF in Saved cover letters.");
      agent.showToast({
        message:
          "Your cover letter is now saved in the Cover Letters section in the sidebar — tap me and I'll take you there.",
        onAction: () => router.push("/cover-letters"),
        actionLabel: "Go there →",
        autoDismissMs: 8000,
      });
    } catch (err) {
      agent.setAgentState("error");
      setError(err instanceof Error ? err.message : "Cover letter failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function saveLetterChanges() {
    if (!letter) return;
    setError("");
    try {
      await updateCoverLetter(letter.job_id, letterText);
      await loadSavedLetters();
      setLetterSaved(true);
      window.setTimeout(() => setLetterSaved(false), 3000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the letter.");
    }
  }

  return (
    <>
      <TopBar title="Job Radar" />
      <main className="content space">
        <p className="muted">
          Reachy searches live job listings and scores each one against
          your real skills and projects — now for all computer-science
          jobs, not only AI.
          {sample
            ? " You are in DEMO mode — these are SAMPLE jobs, not live listings."
            : " Live Tavily results."}
          <br />
          Reachy finds jobs — <strong>you apply yourself, it never applies for you.</strong>{" "}
          Listings can close without warning, so always check the Apply button
          on the job site itself.
          <br />
          Saved jobs live on the cloud server and can disappear when it
          restarts — click Refresh jobs to find them again.
        </p>
        {note && <p className="small muted">{note}</p>}
        {error && <div className="error">{error}</div>}
        {done && <div className="success">{done}</div>}
        <div className="row">
          <label htmlFor="job-category">Category</label>
          <select
            id="job-category"
            value={category}
            onChange={(e) => changeCategory(e.target.value as JobCategory)}
          >
            {JOB_CATEGORIES.map((cat) => (
              <option key={cat.value} value={cat.value}>
                {cat.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            className={`primary ${refreshing ? "working" : ""}`}
            disabled={refreshing}
            onClick={refresh}
          >
            {refreshing ? "Searching live jobs…" : forceNext ? "Refresh anyway" : "Refresh jobs"}
          </button>
        </div>
        {!sample && lastRefresh && (
          <p className="small muted">
            Last refreshed: {timeAgo(lastRefresh)} — refreshes are cached for 6 hours,
            so clicking again in that time costs no Tavily credits.
          </p>
        )}
        <div className="row">
          {JOB_CATEGORIES.map((cat) => (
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
        {jobs.length === 0 && loading && (
          <div className="grid two">
            {[0, 1, 2].map((i) => (<div key={i} className="skeleton" />))}
          </div>
        )}
        {jobs.length === 0 && !loading && !error && (
          <div className="card space">
            <h2>No jobs saved in this category yet</h2>
            <p className="muted">
              You have not searched this category before, so there is
              nothing saved here yet. Click <strong>Refresh jobs</strong> to
              search live — the first search can take about 30 seconds
              because the backend wakes up from sleep, then it is fast.
            </p>
          </div>
        )}
        <div className="grid two">
          {jobs.map((job, i) => (
            <article key={job.id} className="card space anim-card" style={{ animationDelay: `${i * 90}ms` }}>
              <div className="row">
                <h2>{job.title}</h2>
                {job.sample && <span className="badge sample">SAMPLE</span>}
                {savedLetters.some((saved) => saved.job_id === job.id) && (
                  <span className="badge">Letter saved</span>
                )}
                <span className={`badge ${job.status === "applied" ? "approved" : job.status === "closed" ? "sample" : ""}`}>
                  {STATUS_LABELS[job.status]}
                </span>
              </div>
              <p className="muted">
                {job.company || "Company not stated"}
                {job.location ? ` · ${job.location}` : ""}
                {job.salary ? ` · ${job.salary}` : ""}
                {job.found_date ? ` · Found ${job.found_date}` : ""}
              </p>
              <p className="muted">{job.summary}</p>
              {job.note && <p className="small muted">{job.note}</p>}
              <div className="scorebar">
                <div style={{ width: `${job.match_score}%` }} />
              </div>
              <p className="small muted">Match {job.match_score}/100</p>
              <div className="row">
                {job.match_reasons.map((reason) => (
                  <span key={reason} className="badge">{reason}</span>
                ))}
              </div>
              <div className="row">
                <a href={job.url} target="_blank" rel="noreferrer">
                  View job ↗
                </a>
                <button
                  type="button"
                  disabled={busyId !== null}
                  onClick={() => changeStatus(job, "saved")}
                >
                  Save
                </button>
                <button
                  type="button"
                  disabled={busyId !== null}
                  onClick={() => changeStatus(job, "applied")}
                >
                  Applied
                </button>
                <button
                  type="button"
                  disabled={busyId !== null}
                  onClick={() => changeStatus(job, "closed")}
                >
                  Closed
                </button>
                <button
                  type="button"
                  className="primary"
                  disabled={busyId !== null}
                  onClick={() => coverLetter(job)}
                >
                  {busyId === job.id ? "Writing…" : "Cover letter"}
                </button>
              </div>
            </article>
          ))}
        </div>

        {letter && (
          <div className="card space anim-card" id="letter-editor">
            <h2>Cover letter — {letter.title} at {letter.company || "the company"}</h2>
            <p className="small muted">
              Written with {letter.model === "offline-template" ? "the offline template (no Gemini key)" : letter.model}.
              Read it once, fix anything that does not sound like you, then apply yourself on the job site.
            </p>
            <label htmlFor="cover-letter">Your cover letter (editable)</label>
            <textarea
              id="cover-letter"
              rows={12}
              value={letterText}
              onChange={(e) => setLetterText(e.target.value)}
            />
            <div className="row">
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard.writeText(letterText);
                  setCopied(true);
                }}
              >
                {copied ? "Copied" : "Copy cover letter"}
              </button>
              <button type="button" className="primary" onClick={saveLetterChanges}>
                {letterSaved ? "Saved ✓" : "Save changes"}
              </button>
            </div>
          </div>
        )}
      </main>
    </>
  );
}

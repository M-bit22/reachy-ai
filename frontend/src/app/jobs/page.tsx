"use client";

import { useCallback, useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import {
  generateCoverLetter,
  getDemo,
  getJobs,
  refreshJobs,
  setJobStatus,
} from "@/lib/api";
import { useAgent } from "@/lib/agent";
import type { CoverLetterResult, Job, JobCategory } from "@/lib/types";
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
  const [busyId, setBusyId] = useState<string | null>(null);
  const [letter, setLetter] = useState<CoverLetterResult | null>(null);
  const [letterText, setLetterText] = useState("");
  const [copied, setCopied] = useState(false);
  const [category, setCategory] = useState<JobCategory>("ai");
  const agent = useAgent();

  const load = useCallback(async (cat: JobCategory = "ai") => {
    try {
      setLoading(true);
      setError("");
      const result = await getJobs(getDemo(), false, cat);
      setJobs(result.jobs);
      setSample(result.sample);
      setNote(result.note);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load(category);
    const reload = () => load(category);
    window.addEventListener("reach-demo-change", reload);
    return () => window.removeEventListener("reach-demo-change", reload);
  }, [load, category]);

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
      const result = await refreshJobs(getDemo(), category);
      setJobs(result.jobs);
      setSample(result.sample);
      setNote(result.note);
      agent.setAgentState("delivering");
      setDone(
        `Found ${result.count} job${result.count === 1 ? "" : "s"} — best match first.`
      );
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
    setError("");
    agent.setAgentState("searching");
    try {
      const result = await generateCoverLetter(job.id, job);
      setLetter(result);
      setLetterText(result.cover_letter);
      agent.setAgentState("delivering");
    } catch (err) {
      agent.setAgentState("error");
      setError(err instanceof Error ? err.message : "Cover letter failed.");
    } finally {
      setBusyId(null);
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
            {refreshing ? "Searching live jobs…" : "Refresh jobs"}
          </button>
        </div>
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
          <div className="card space anim-card">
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
            </div>
          </div>
        )}
      </main>
    </>
  );
}

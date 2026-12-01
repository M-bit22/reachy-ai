import type { CommentResult, CoverLetterResult, Draft, Job, JobsResult, Stats, Trend, WorkflowResult } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const TOKEN = process.env.NEXT_PUBLIC_REACH_TOKEN || "dev-token-change-me";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Reach-Token": TOKEN,
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error((body as { detail?: string }).detail || `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function getTrends(demo: boolean): Promise<{ trends: Trend[]; sample: boolean }> {
  return request(`/api/trends?demo=${demo}`);
}

export async function getStats(): Promise<Stats> {
  return request("/api/stats");
}

export async function getDrafts(): Promise<{ drafts: Draft[]; count: number }> {
  return request("/api/drafts");
}

export async function runWorkflow(trendTitle: string | null, demo: boolean): Promise<WorkflowResult> {
  return request("/api/workflow", {
    method: "POST",
    body: JSON.stringify({ trend_title: trendTitle, demo }),
  });
}

export async function approveDraft(id: string): Promise<Draft> {
  return request(`/api/drafts/${id}/approve`, { method: "POST" });
}

export async function setDraftStatus(id: string, status: string): Promise<Draft> {
  return request(`/api/drafts/${id}/status`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export async function generateComments(topic: string, postText: string): Promise<CommentResult> {
  return request("/api/comments", {
    method: "POST",
    body: JSON.stringify({ topic, post_text: postText }),
  });
}

export async function getJobs(demo: boolean, refresh = false): Promise<JobsResult> {
  return request(`/api/jobs?demo=${demo}&refresh=${refresh}`);
}

export async function refreshJobs(demo: boolean): Promise<JobsResult> {
  return request("/api/jobs/refresh", {
    method: "POST",
    body: JSON.stringify({ demo }),
  });
}

export async function setJobStatus(id: string, status: string): Promise<Job> {
  return request(`/api/jobs/${id}/status`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export async function generateCoverLetter(id: string): Promise<CoverLetterResult> {
  return request(`/api/jobs/${id}/cover-letter`, { method: "POST" });
}

export async function getHealth(): Promise<{ status: string }> {
  const res = await fetch(`${API_URL}/health`);
  if (!res.ok) throw new Error("Backend not reachable");
  return res.json();
}

/** Demo mode is a real switch, not a stuck checkbox (v1 bug).
 *  Stored in localStorage; pages listen for "reach-demo-change". */
export function getDemo(): boolean {
  if (typeof window === "undefined") return true;
  return window.localStorage.getItem("reach-demo") !== "false";
}

export function setDemo(value: boolean): void {
  window.localStorage.setItem("reach-demo", String(value));
  window.dispatchEvent(new Event("reach-demo-change"));
}

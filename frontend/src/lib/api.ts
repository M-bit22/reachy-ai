import type { CommentResult, CoverLetterResult, Draft, Job, JobCategory, JobsResult, PerformanceRecord, PerformanceResult, Resume, SavedCoverLetter, Stats, Trend, TrendCategory, WorkflowResult } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const TOKEN = process.env.NEXT_PUBLIC_REACH_TOKEN || "dev-token-change-me";

async function request<T>(path: string, init?: RequestInit, timeoutMs?: number, timeoutMessage?: string): Promise<T> {
  const controller = new AbortController();
  const timer = timeoutMs ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...init,
      signal: controller.signal,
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
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error(timeoutMessage || "Request timed out — the backend took too long. Try again.");
    }
    throw err;
  } finally {
    if (timer) clearTimeout(timer);
  }
}

export async function getTrends(demo: boolean, category: TrendCategory = "ai"): Promise<{ trends: Trend[]; sample: boolean }> {
  return request(`/api/trends?demo=${demo}&category=${category}`);
}

export async function getStats(): Promise<Stats> {
  return request("/api/stats");
}

export async function getDrafts(): Promise<{ drafts: Draft[]; count: number }> {
  return request("/api/drafts");
}

/**
 * The backend refuses a second draft for the same trend on the same day
 * (HTTP 409, detail "Already drafted today"). The draft already exists
 * in History — this is NOT a failure, so callers must not show it as one.
 * The message survives request() because it throws Error(detail).
 */
export function isAlreadyDraftedError(err: unknown): boolean {
  return err instanceof Error && err.message.toLowerCase().includes("already drafted today");
}

export async function runWorkflow(trendTitle: string | null, demo: boolean, category: TrendCategory = "ai"): Promise<WorkflowResult> {
  // 90s timeout: the backend now answers within ~45s (Gemini is
  // bounded, then the offline template answers), so 90s means the
  // backend itself is stuck — show a clear message, not a spinner.
  return request(
    "/api/workflow",
    {
      method: "POST",
      body: JSON.stringify({ trend_title: trendTitle, demo, category }),
    },
    90000,
    "Draft is taking too long — try again."
  );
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

export async function generateComments(postText: string): Promise<CommentResult> {
  // Only the pasted post is sent now — the backend derives the topic
  // from it and detects a trailing question automatically.
  return request("/api/comments", {
    method: "POST",
    body: JSON.stringify({ post_text: postText }),
  });
}

export async function getJobs(demo: boolean, refresh = false, category: JobCategory = "ai"): Promise<JobsResult> {
  return request(`/api/jobs?demo=${demo}&refresh=${refresh}&category=${category}`);
}

export async function refreshJobs(demo: boolean, category: JobCategory = "ai"): Promise<JobsResult> {
  return request("/api/jobs/refresh", {
    method: "POST",
    body: JSON.stringify({ demo, category }),
  });
}

export async function setJobStatus(id: string, status: string): Promise<Job> {
  return request(`/api/jobs/${id}/status`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export async function generateCoverLetter(id: string, job?: Job): Promise<CoverLetterResult> {
  // Send the full job in the body: after a cloud restart the saved
  // job may be gone on the server, and the backend uses the body job
  // instead of returning a 404. 60s timeout — the backend answers
  // with the offline template within ~45s when Gemini is slow.
  return request(
    `/api/jobs/${id}/cover-letter`,
    { method: "POST", body: JSON.stringify({ job: job ?? null }) },
    60000
  );
}

export async function getCoverLetters(): Promise<{ cover_letters: SavedCoverLetter[]; count: number }> {
  return request("/api/cover-letters");
}

export async function updateCoverLetter(id: string, text: string): Promise<SavedCoverLetter> {
  return request(`/api/cover-letters/${id}`, {
    method: "PUT",
    body: JSON.stringify({ cover_letter: text }),
  });
}

export async function deleteCoverLetter(id: string): Promise<{ deleted: string }> {
  return request(`/api/cover-letters/${id}`, { method: "DELETE" });
}

export async function downloadCoverLetterPdf(id: string): Promise<void> {
  // The PDF endpoint needs the token header, so a plain link would
  // 401 — fetch it with the token, then trigger a browser download.
  const res = await fetch(`${API_URL}/api/cover-letters/${id}/pdf`, {
    headers: { "X-Reach-Token": TOKEN },
  });
  if (!res.ok) throw new Error(`Download failed: ${res.status}`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `cover-letter-${id}.pdf`;
  link.click();
  URL.revokeObjectURL(url);
}

export async function getPerformance(): Promise<PerformanceResult> {
  return request("/api/performance");
}

export async function addPerformance(
  data: Omit<PerformanceRecord, "id" | "engagement" | "title">
): Promise<PerformanceRecord> {
  return request("/api/performance", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function updatePerformance(
  id: string,
  data: Omit<PerformanceRecord, "id" | "engagement" | "title">
): Promise<PerformanceRecord> {
  return request(`/api/performance/${id}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export async function deletePerformance(id: string): Promise<{ deleted: string }> {
  return request(`/api/performance/${id}`, { method: "DELETE" });
}

export async function getResumes(): Promise<{ resumes: Resume[]; count: number }> {
  return request("/api/resumes");
}

export async function uploadResume(file: File): Promise<Resume> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_URL}/api/resumes/upload`, {
    method: "POST",
    headers: { "X-Reach-Token": TOKEN },
    body: form,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error((body as { detail?: string }).detail || `Upload failed: ${res.status}`);
  }
  return res.json() as Promise<Resume>;
}

export async function setPrimaryResume(id: string): Promise<Resume> {
  return request(`/api/resumes/${id}/primary`, { method: "POST" });
}

export async function deleteResume(id: string): Promise<{ deleted: string }> {
  return request(`/api/resumes/${id}`, { method: "DELETE" });
}

export async function getProfileSummary(): Promise<{ summary: string }> {
  return request("/api/resumes/profile-summary");
}

export function resumeDownloadUrl(id: string): string {
  return `${API_URL}/api/resumes/${id}/download`;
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
